"""The finishers of the Owl (Runa Lind): she parries nobody. She is not where the blow lands, then she is very close, and she
counts. See gen_finishers.py (OWN) for what a module like this holds, finisher_rig.py for the channels and finisher_shots.py
for the films.

Her rifle lies along its bone's +Z: the butt at -0.40, the eyepiece of the scope 0.095 above the grip and 0.076 behind it, the
left hand on the fore-end at 0.40, the muzzle at 1.05 (0.033 above the axis) and the point of the bayonet at 1.21.
"""
import math

import gen_finishers as F
from finisher_rig import Act, Track, euler_of, look_matrix, rad, sstep
from gen_finishers import REACH, THICK, fr, fwd, grounded, kneel, last_blow, left, rig, throw_weapon, walk
from glb import euler_deg, normalize, rot_x, rot_y, rot_z, v3

FORE, MUZZLE, BORE = 0.40, 1.05, 0.033
HEEL = (0.0, -0.05, -0.40)                        # the butt plate
# the rifle at the shoulder, the eye behind the scope: she turns her side to what she aims at
AIM = dict(hips=(0, -42, 0), spine=(2, -13, 0), chest=(2, -14, 1), neck=(8, 30, 6), head=(-1, 30, 9), RH=(-0.14, 0.585, 0.238), W=(0, 0, 0), shaft=(1, FORE), RP=(-0.2, -0.9, 0.6),
           LP=(0.44, -0.83, -0.33))
HIP = dict(hips=(4, -40, 0), spine=(8, -10, 0), chest=(4, -6, 0), neck=(0, 24, 0), head=(4, 26, 2), RH=(-0.22, 0.12, -0.08), W=(0, 8, 0), shaft=(1, FORE), RP=(-1.0, -0.2, 0.05), LP=(0.5, -0.9, -0.2))
PORT = dict(hips=(0, -8, 0), spine=(3, -4, 0), chest=(0, -2, 0), neck=(2, 0, 0), head=(2, 0, 0), RH=(-0.22, 0.12, 0.16), W=(54, -36, 0), shaft=(1, FORE), RP=(-0.7, -0.8, -0.6),
            LP=(0.8, -0.8, 0.0))                                                      # across the chest, the muzzle up to her left


def tilted(p):
    """The shouldered rifle and everything from the hips up, leaning by p degrees towards what lies lower."""
    q = dict(AIM)
    R = rot_x(rad(p))
    q["hips"] = euler_of(R @ euler_deg(*q["hips"]), q["hips"])
    q["RH"] = tuple(R @ v3(q["RH"]))
    q["W"] = (q["W"][0], q["W"][1] + p, q["W"][2])
    return q


def lean(a, target, pel, yaw=0.0):
    """How far she has to lean so that the shouldered rifle looks at target."""
    p, d = 0.0, None
    for _ in range(8):
        g = v3(pel[0], pel[1] * a.rig.k, pel[2]) + rot_y(rad(yaw)) @ (v3(tilted(p)["RH"]) * a.rig.k)
        d = v3(target) - g - v3(0, BORE, 0)
        p = -math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
    return tilted(p)


def feet(a, x, z, yaw, front=0.22, back=0.44, wide=0.09, turn=(6, -48), heel=0):
    """Where her feet stand when the left one is ahead (x, z: under the pelvis)."""
    k = a.rig.k
    c, f, l = v3(x, 0, z), fwd(yaw), left(yaw)
    p, q = c + f * (front * k) + l * (wide * k), c - f * (back * k) - l * (wide * 0.6 * k)
    return dict(fL=(p[0], p[2], yaw + turn[0]), fR=(q[0], q[2], yaw + turn[1]), liftL=(0, 0, 0), liftR=(0, heel, 0))


def spot(a, u, target, yaw, aim, rel):
    """Where her pelvis has to be so that the point u of the rifle, turned to aim, is at target with the right hand at rel."""
    g = v3(target) - rot_y(rad(yaw)) @ (euler_deg(aim[1], aim[0], aim[2]) @ v3(u))
    return g - rot_y(rad(yaw)) @ (v3(rel) * a.rig.k)


def bore(g, q, up=0.0):
    """Axes of the rifle whose bore looks from the grip g at q; up: how far the muzzle has jumped (degrees)."""
    G = look_matrix(v3(q) - g)
    G = look_matrix(v3(q) - g - G[:, 1] * BORE)
    return G @ rot_x(rad(-up))


def jolt(t, t0, tail=0.10):
    """How a shot at t0 is still felt at t: at once, and over in a moment."""
    s = t - t0
    return 0.0 if s <= 0 else sstep(s / 0.036) * math.exp(-max(0.0, s - 0.036) / tail)


def sight(a, t0, t1, fn, *shots, jump=9.0, before=0.20, after=0.22):
    """From t0 to t1 the bore looks at fn(t), whatever her body does; at every shot the muzzle jumps."""
    def axes(t):
        P, H, _ = a._pelvis(t)
        return None, bore(P + H @ (a.at("RH", t) * a.rig.k), fn(t), jump * sum(jolt(t, s) for s in shots))
    a.pin_weapon(t0, t1, axes, a=before, b=after)


def along(a, t):
    """Which way her rifle points, as she holds it."""
    y, p, _ = a.at("W", t)
    return v3(math.sin(rad(y)) * math.cos(rad(p)), -math.sin(rad(p)), math.cos(rad(y)) * math.cos(rad(p)))


def recoil(a, t, k=1.0):
    """What the shot does to her: the rifle comes back, the shoulder with it, the rest gives way a little."""
    kick = along(a, t) * -0.055 + v3(0, 0.014, 0)
    for c, v, lead in (("RH", kick, 0.0), ("pel", None, a.lead), ("spine", (-4, -4, 0), a.lead / 2), ("chest", (-4, -5, 0), a.lead / 2), ("neck", (4, 3, 0), 0.0), ("head", (2, 5, 0), 0.0)):
        if v is None:
            back = -fwd(a.at("yaw", t)[0]) * 0.03 * k
            a.extra.append((c, lambda s, o=back: o * jolt(s, t + a.lead, 0.12)))
        else:
            a.extra.append((c, lambda s, o=v3(v) * k, d=lead: o * jolt(s, t + d, 0.12)))


def rack(a, t):
    """She works the bolt: the hand goes back with it and forward again, the rifle tips over a little; the case flies at t."""
    if "choke" not in a.keys:
        a.key(0.0, choke=0)

    def w(s):
        s -= t
        return sstep((s + 0.13) / 0.13) if s < 0 else sstep((0.17 - s) / 0.13) if s > 0.04 else 1.0

    def tip(s):
        s -= t
        return sstep((s + 0.22) / 0.16) * sstep((0.30 - s) / 0.18)

    d = 0.075
    a.extra.append(("choke", lambda s: v3(-d * w(s), 0, 0)))
    a.extra.append(("shaft", lambda s: v3(0, d * w(s), 0)))
    a.extra.append(("RH", lambda s: along(a, s) * (-d * w(s) / a.rig.k) + v3(0, 0.012, 0) * tip(s)))
    a.extra.append(("W", lambda s: v3(-5, -3, -22) * tip(s)))


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: not there, one for the knee, and one more
# ---------------------------------------------------------------------------------------------------------------------------

EASY = dict(hips=(0, -10, 0), spine=(3, -2, 0), chest=(0, -2, 0), neck=(2, 6, 0), head=(0, 6, 0), RH=(-0.20, 0.04, 0.14), W=(48, 34, 0), shaft=(1, FORE), RP=(-0.7, -0.8, -0.6), LP=(0.7, -0.9, -0.2))


def boss(victim):
    T = 6.4
    a, b = Act(rig("runa"), T), Act(rig(victim), T, breath=2.0)
    k, ka = b.rig.k, a.rig.k
    q = F.BOSS[victim]
    tp = fr(0.77)                                   # the blow goes into the ground
    t1 = fr(tp + 0.43)                              # the knee
    tk = fr(t1 + 0.30)                              # he is down on it
    tb = fr(tk + 1.10)                              # the butt sends his weapon away
    ts = fr(tb + 1.03)                              # the end of it
    tg = fr(ts + 0.76)
    last_blow(b, tp)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    # nobody stands there: the weapon takes him along, down to the ground
    low = lambda h, w=0.0: math.degrees(math.asin(min(0.9, max(0.0, (h * k - THICK[victim] - w) / REACH[victim]))))      # how far the weapon hangs from a fist at h
    fist = (-0.04, 0.00, 0.52) if victim != "strahl" else (-0.34, 0.00, 0.46)       # (the long end behind his hand goes by his hip)
    w = -0.5 if q["two"] else 1.0                   # which shoulder goes ahead
    b.key(tp, "in", pel=(0.00, 0.76, -0.52 * k), hips=(28, 12 * w, 2), spine=(24, 8 * w, 2), chest=(14, 6 * w, 2), RH=fist, W=(4, low(0.76), 0), LH=(0.38, 0.20, -0.02) if not q["two"] else (0.1, 0.3, 0.5),
          neck=(-10, -4, 0), head=(-14, -4, 0))
    b.key(tp + 0.07, "out", pel=(0.00, 0.745, -0.53 * k), hips=(31, 12 * w, 2), spine=(26, 8 * w, 2))
    # he looks round for her and comes up again, the right foot forward
    b.step(tp + 0.10, t1 - 0.04, "R", 0.15 * k, -0.84 * k, 170, h=0.08)
    b.key(t1, "smooth", pel=(0.02 * k, 0.82, -0.50 * k), hips=(16, 20, 0), spine=(16, 14, 0), chest=(8, 10, 0), RH=(-0.10, 0.02, 0.50) if victim != "strahl" else (-0.31, 0.02, 0.44), W=(-8 if victim != "strahl" else 4, low(0.84), 0), LH=(0.40, 0.24, 0.16))
    if q["two"]:
        b.key(tp + 0.01, shaft=b.at("shaft", tp + 0.01))      # (the left hand is shaken off)
        b.key(tp + 0.08, shaft=(0, 0.3))
    b.hold(t1 + b.lead)
    # the leg is gone from under him
    zk = -0.60 * k
    kneel(b, tk, 0.0, zk + 0.16 * k, 180, "L", h=0.52, e="in", front=0.42, hips=(28, 8, 0), spine=(24, 4, 0), chest=(12, 4, 0), neck=(4, 0, 0), head=(16, 0, 0),
          LH=(0.14, -0.26, 0.36), RH=(-0.32, 0.06, 0.40), W=(-10 if victim != "strahl" else 6, low(0.58), 0), LP=(1.0, -0.4, -0.2))
    b.key(tk, fR=b.at("fR", t1))
    b.key(t1 + 0.14, liftL=(0.09, 50, 0))
    b.key(tk + 0.09, "out", pel=(0.0, 0.50, zk + 0.14 * k), hips=(32, 8, 0), spine=(26, 4, 0))
    b.key(tk + 0.42, pel=(0.0, 0.525, zk + 0.16 * k), hips=(18, 4, 0), spine=(18, 2, 0), chest=(8, 0, 0), neck=(0, 0, 0), head=(4, 0, 0))
    # he drags it back to his side ...
    drag = -10 if victim == "strahl" else -88 if q["two"] else -58
    b.key(tk + 0.44, "smooth", RH=(-0.42, 0.12, 0.22), W=(drag, low(0.64), 0), LH=(0.16, -0.20, 0.36))
    # ... and heaves it up once more
    b.key(tb - 0.42, "smooth", RH=(-0.36, 0.34, 0.28), W=(drag + 12, -40, 0))
    b.key(tb - 0.10, "smooth", pel=(0.0, 0.545, zk + 0.18 * k), hips=(-2, -10, 0), spine=(-2, -8, 0), chest=(-6, -8, 0), RH=(-0.22, 0.44, 0.30), W=(6, -62, 0), RP=(-1.0, -0.3, -0.2), LH=(0.34, 0.10, 0.30))
    b.key(tb, "lin", hips=(0, -8, 0), RH=(-0.21, 0.44, 0.32), W=(6, -58, 0))
    b.hold(tb + 0.01, "RH", "W")
    # it is gone; the arm goes after it
    b.key(tb + 0.12, "snap", RH=(-0.58, 0.40, 0.04), W=(-100, -20, 0), hips=(2, -22, -4), spine=(0, -16, -6), chest=(-6, -14, -6), LH=(0.32, 0.06, 0.32), RP=(-1.0, -0.5, -0.4))
    b.key(tb + 0.46, "smooth", pel=(0.0, 0.52, zk + 0.17 * k), hips=(14, -4, 0), spine=(14, -2, 0), chest=(6, 0, 0), neck=(-4, 0, 0), head=(-6, 0, 0), RH=(-0.36, -0.04, 0.22), LH=(0.18, -0.10, 0.36), RP=(-0.8, -0.8, -0.5))
    b.hold(ts - 0.34)
    # and even so he wants to get up
    b.key(ts, "smooth", pel=(0.0, 0.57, zk + 0.12 * k), hips=(12, 2, 0), spine=(10, 0, 0), chest=(0, 0, 0), neck=(-8, 0, 0), head=(-10, 0, 0), RH=(-0.32, 0.12, 0.40), LH=(0.22, 0.24, 0.46))
    b.hold(ts + b.lead)
    b.key(ts + 0.12, "snap", pel=(0.0, 0.62, zk + 0.26 * k), hips=(-10, 2, 0), spine=(-14, 8, 0), chest=(-16, 8, 0), neck=(-18, 0, 0), head=(-28, 0, 0), RH=(-0.50, 0.46, 0.26), LH=(0.44, 0.34, 0.26))
    F.fall_back(b, ts + 0.15, 0.0, zk + 0.98 * k, 180, tg - ts - 0.15, head=-24)
    b.key(0, breath=1.0)
    b.key(ts, breath=1.0)
    b.key(ts + 0.1, breath=0.0)
    if victim == "strahl":                          # (the long end of the shaft passes by his right side)
        b.key(tp - 0.08, RH=(-0.36, 0.46, 0.38), W=(0, -58, 0))
        b.key(tp - 0.17, shaft=b.at("shaft", tp - 0.17))
        for t in (tp - 0.07, tp + 0.01):
            b.key(t, shaft=(0, 0.3), LH=(0.34, 0.34, 0.40))
        b.key(tb - 0.10, "smooth", RH=(-0.36, 0.44, 0.30), W=(4, -62, 0))
        b.key(tb, "lin", RH=(-0.35, 0.44, 0.32), W=(4, -58, 0))
        b.key(tb + 0.01, RH=(-0.35, 0.44, 0.32), W=(4, -58, 0))
    grounded(b, tp, tk + 0.46, REACH[victim], THICK[victim], tilt=0.8 if "grip" in q else 0.0)
    throw_weapon(b, tb + 0.06, tb + 0.80, (1.75 * k, max(0.05, THICK[victim]), 0.10 * k), look_matrix((0.8, 0.0, 0.5)) @ rot_z(rad(90)), top=0.6, turns=1.0, axis=(0.12, 1.0, 0.1))
    b.other = a
    b.solve()
    # -- Runa -------------------------------------------------------------------------------------------------------------
    knee = lambda t: b.pt("shin_L", (0.0, 0.02, 0.05), t)
    heart = lambda t: b.pt("chest", (0.0, 0.08, 0.12), t)
    x0, z0 = -0.16, max(-2.08, min(-1.86, b.wpt(REACH[victim] + q.get("choke", (0.0, 0.0))[1], tp)[2] + 0.05))
    F.stand(a, 0.0, x0, z0, 0, h=0.965, wide=0.10, front="L", gap=0.16, armL=0, armR=0, **EASY)
    # she is not there any more: once round on her heel, past him, low
    K = knee(t1)
    y1 = 60.0
    p1 = K - fwd(y1) * 1.44
    p1[1] = 0
    s1 = feet(a, p1[0], p1[2], y1 - 360.0)
    ts0 = 0.34
    a.hold(ts0, "pel", "yaw", "hips", "spine", "chest", "neck", "head", "RH", "W")
    a.step(ts0, ts0 + 0.17, "R", x0 - 0.58, z0 - 0.06, -84, h=0.05)
    a.step(ts0 + 0.13, ts0 + 0.32, "L", s1["fL"][0], s1["fL"][1], -222, h=0.07)
    a.key(ts0 + 0.48, fL=s1["fL"])
    a.step(ts0 + 0.30, ts0 + 0.50, "R", s1["fR"][0], s1["fR"][1], s1["fR"][2], h=0.05)
    a.key(ts0 + 0.16, "smooth", pel=(x0 - 0.30, 0.80, z0 + 0.00), yaw=-70, hips=(16, -10, 4), spine=(14, -8, 0), chest=(6, -6, 0), RH=(-0.15, 0.12, 0.26), W=(20, -60, 0))
    a.key(ts0 + 0.32, "lin", pel=(p1[0] * 0.62 + (x0 - 0.30) * 0.38, 0.74, p1[2] * 0.62 + z0 * 0.38), yaw=-205, hips=(18, -14, 0), spine=(14, -8, 0))
    a.key(ts0 + 0.50, "out", pel=(p1[0], 0.80, p1[2]), yaw=y1 - 360.0, **HIP)
    a.key(t1, pel=(p1[0], 0.82, p1[2]))
    sight(a, ts0 + 0.56, t1 + 0.12, lambda t: knee(min(t, t1)), t1, before=0.14, after=0.20)
    recoil(a, t1)
    # she works the bolt and walks round him, her eyes on him
    wy = 40.0
    C = b.wpt(0.36, tb)
    aim = (122, 14, 0)
    p2 = spot(a, HEEL, C, wy, aim, (-0.06, 0.60, 0.40))
    h2 = p2[1] / ka
    a.key(t1 + 0.26, yaw=y1 - 360.0, pel=(p1[0], 0.84, p1[2]))
    a.step(t1 + 0.20, tk + 0.24, "R", p1[0] * 0.70 + p2[0] * 0.30, min(p1[2], p2[2]) - 0.42, 82 - 360, h=0.07)
    a.key(tk + 0.10, "smooth", pel=(p1[0] * 0.86 + p2[0] * 0.14, 0.92, p1[2] - 0.12), yaw=70 - 360, **PORT)
    a.step(tk + 0.20, tk + 0.60, "L", p1[0] * 0.38 + p2[0] * 0.62, p2[2] - 0.12, 62 - 360, h=0.07)
    a.key(tk + 0.46, "smooth", pel=(p1[0] * 0.5 + p2[0] * 0.5, 0.95, p2[2] - 0.18), yaw=66 - 360, **PORT)
    a.step(tk + 0.62, tb - 0.04, "R", p2[0] + 0.10, p2[2] + 0.18, 34 - 360, h=0.08)
    a.key(tb - 0.20, "smooth", pel=(p2[0] - 0.16, 0.86, p2[2] - 0.12), yaw=wy + 6 - 360, hips=(4, -34, 0), spine=(4, -14, 0), chest=(0, -14, 0), neck=(0, 20, 0), head=(0, 20, 0), RH=(-0.34, 0.26, 0.19), W=(92, 18, 0),
          RP=(-1.0, -0.4, -0.4), LP=(0.8, -0.6, 0.2))
    a.key(tb, "in", pel=(p2[0], min(0.98, max(0.80, h2)), p2[2]), yaw=wy - 360, hips=(2, 18, 0), spine=(2, 12, 0), chest=(0, 14, 0), neck=(0, -14, 0), head=(0, -14, 0), **a.put(HEEL, C, (p2[0], min(0.98, max(0.80, h2)), p2[2]), wy, aim))
    a.touch(tb, HEEL, lambda t: b.wpt(0.36, t), before=0.12, after=0.08, name="the butt", tol=0.05)
    a.key(tb + 0.13, "out", hips=(0, 34, 0), spine=(0, 16, 0), chest=(-4, 16, 0), RH=(0.10, 0.62, 0.36), W=(158, 4, 0))
    # back out of his reach, and the muzzle comes round to his chest
    c3 = heart(ts)
    x3, z3 = c3[0] - 0.02, c3[2] - 1.86
    s3 = feet(a, x3, z3, -360.0)
    a.hold(tb + 0.10, "pel", "yaw")
    a.step(tb + 0.08, tb + 0.40, "R", s3["fR"][0], s3["fR"][1], s3["fR"][2], h=0.13)
    a.step(tb + 0.13, tb + 0.44, "L", s3["fL"][0], s3["fL"][1], s3["fL"][2], h=0.10)
    a.key(tb + 0.26, "smooth", pel=((p2[0] + x3) / 2, 0.93, (p2[2] + z3) / 2 - 0.06), yaw=14 - 360, hips=(2, -8, 0), spine=(2, -4, 0), chest=(0, -4, 0), RH=(-0.10, 0.44, 0.28), W=(76, -12, 0), RP=(-0.8, -0.6, -0.2), LP=(0.6, -0.8, 0.0))
    a.key(tb + 0.42, "smooth", pel=(x3, 0.86, z3 - 0.03))
    level = {**AIM, "RH": (-0.15, 0.44, 0.22), "W": (0, 10, 0)}
    a.key(tb + 0.60, "smooth", pel=(x3, 0.92, z3), yaw=-360, **level)
    a.key(ts, pel=(x3, 0.93, z3))
    sight(a, tb + 0.62, ts + 0.14, lambda t: heart(min(t, ts)), ts, before=0.18, after=0.24)
    recoil(a, ts, 1.1)
    # he lies there. The bolt; the case; that is all there is to say
    tr = fr(ts + 1.00)
    a.hold(ts + 0.30, "RH", "W", "hips", "spine", "chest")
    a.key(tr - 0.14, "smooth", pel=(x3, 0.95, z3), RH=(-0.17, 0.32, 0.14), W=(16, 4, 0), hips=(0, -30, 0), spine=(3, -8, 0), chest=(0, -6, 0), RP=(-0.8, -0.35, 0.6))
    rack(a, fr(tk + 0.20))
    rack(a, tr)
    t0 = tr + 0.20
    a.hold(t0, "pel", "yaw", "hips", "spine", "chest", "RH", "W")
    a.key(t0 + 0.50, "smooth", yaw=-540, hips=(0, 0, 0), spine=(2, 0, 0), chest=(0, 0, 0), RH=(-0.20, 0.06, 0.16), W=(44, 26, 0), RP=(-0.7, -0.8, -0.6), LP=(0.7, -0.9, -0.2))
    a.step(t0 - 0.04, t0 + 0.18, "R", x3 - 0.16, z3 - 0.44, -420, h=0.05)
    a.step(t0 + 0.14, t0 + 0.38, "L", x3 + 0.02, z3 - 0.52, -490, h=0.07)
    a.step(t0 + 0.34, t0 + 0.56, "R", x3 + 0.12, z3 - 0.80, -536, h=0.06)
    a.step(t0 + 0.52, t0 + 0.76, "L", x3 - 0.10, z3 - 1.18, -546, h=0.07)
    a.key(t0 + 0.50, pel=(x3, 0.955, z3 - 0.66))
    walk(a, t0 + 0.76, z3 - 1.18, -540, "R", x=x3, sway=0.2, arms=False)
    a.look_at(0.0, ts0 - 0.05, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.12)
    a.look_at(ts0 + 0.50, tb + 0.2, lambda t: b.pt("head", (0, 0.05, 0), t), a=0.12)
    a.look_at(tb + 0.42, t0 + 0.26, lambda t: b.pt("head", (0, 0.05, 0), t), a=0.16, b=0.12)       # her head stays on him while she turns, then it snaps round
    return a, b, dict(dodge=tp, shot1=t1, down=tk, rack1=fr(tk + 0.20), butt=tb, blow=ts, thud=tg, rack2=tr)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists
# ---------------------------------------------------------------------------------------------------------------------------

def mini1(victim):
    """Under the blade, the butt under his chin, once round, and the bullet."""
    T = 2.8
    tp = fr(0.47)
    a, b, k = F._mini("runa", victim, T, tp)
    tb = fr(tp + 0.30)                              # the butt
    tc = fr(tb + 0.63)                              # the shot
    # -- the swing goes on over her, all the way round
    b.looks.clear()
    b.look_at(0.1, tp - 0.06, lambda t: a.pt("head", (0, 0.06, 0), t), a=0.15, b=0.12)
    b.key(tp - 0.05, W=(-60, -4, 0), RH=(-0.20, 0.58, 0.44))
    b.key(tp, "lin", RH=(-0.06, 0.60, 0.54), W=(-20, 0, 0), hips=(6, 14, 2), spine=(8, 12, 3), chest=(4, 14, 3))
    b.key(tp + 0.12, "lin", RH=(0.18, 0.62, 0.42), W=(62, 0, 0), hips=(6, 24, 0), spine=(8, 18, 0), chest=(4, 16, 0), RP=(-0.6, -0.6, 0.6))
    b.key(tp + 0.24, "out", pel=(0.02 * k, 0.86, -0.32 * k), RH=(0.22, 0.26, 0.21), W=(138, 5, 0), hips=(0, 28, 0), spine=(2, 18, 0), chest=(0, 14, 0), neck=(-8, 0, 0), head=(-14, 8, 0))
    b.hold(tb + b.lead * 0.5)
    # the head goes back, and he after it; the arm with the blade flies up, over his head and down on the other side
    b.key(tb + 0.12, "snap", pel=(0.02, 0.94, -0.22 * k), hips=(-10, 6, 0), spine=(-16, 4, 0), chest=(-20, 0, 0), neck=(-26, 0, 0), head=(-34, 6, 0), LH=(0.46, 0.34, 0.12), RH=(0.14, 0.72, 0.08),
          W=(96, -58, 0), RP=(-0.8, -0.3, 0.5))
    b.key(tb + 0.28, "smooth", RH=(-0.18, 0.84, 0.12), W=(10, -84, 0), RP=(-1.0, -0.3, 0.1))
    b.step(tb + 0.05, tb + 0.24, "L", -0.16 * k, 0.10 * k, 172, h=0.05)
    b.step(tb + 0.24, tb + 0.44, "R", 0.20 * k, 0.60 * k, 154, h=0.05)
    b.key(tb + 0.46, "out", pel=(0.02, 0.86, 0.34 * k), hips=(8, 4, 0), spine=(12, 2, 0), chest=(4, 0, 0), neck=(4, 0, 0), head=(8, 0, 0), LH=(0.34, 0.34, 0.26), RH=(-0.48, 0.34, 0.12), W=(-84, -34, 0), RP=(-1.0, -0.4, -0.3))
    # he has just got his balance back
    b.key(tc - 0.03, pel=(0.02, 0.90, 0.30 * k), hips=(0, -12, 0), spine=(0, -8, 0), chest=(-6, -8, 0), neck=(-2, 10, 0), head=(-2, 12, 0), RH=(-0.36, 0.70, 0.08), W=(-24, -92, 0), LH=(0.34, 0.30, 0.34))
    b.hold(tc + b.lead)
    b.key(tc + 0.11, "snap", pel=(0.02, 0.92, 0.46 * k), hips=(-12, 4, 0), spine=(-14, 8, 0), chest=(-16, 8, 0), neck=(-18, 0, 0), head=(-28, 0, 0), RH=(-0.52, 0.48, 0.20), LH=(0.46, 0.40, 0.22), W=(-60, -40, 0))
    b.step(tc + 0.04, tc + 0.20, "L", -0.15 * k, 0.66 * k, 176, h=0.05)
    te = F.fall_back(b, tc + 0.16, 0.0, 1.32 * k, 180, 0.52, head=-22)
    throw_weapon(b, tc + 0.10, tc + 0.62, (0.98, 0.04, 0.95), look_matrix((0.9, 0.0, 0.3)), top=0.3, turns=1.0, axis=(0.2, 1.0, 0.2))
    b.key(0, breath=1.0)
    b.key(tc, breath=1.0)
    b.key(tc + 0.1, breath=0.0)
    b.solve()
    # -- Runa -------------------------------------------------------------------------------------------------------------
    chin = lambda t: b.pt("head", (0.0, 0.0, 0.10), t)
    heart = lambda t: b.pt("chest", (0.0, 0.08, 0.12), t)
    C, wy, aim = chin(tb), 34.0, (134, 40, 0)
    p2 = spot(a, HEEL, C, wy, aim, (0.00, 0.20, 0.52))
    F.stand(a, 0.0, 0.0, p2[2] - 0.62, 0, h=0.965, wide=0.10, front="L", gap=0.16, armL=0, armR=0, **PORT)
    a.hold(0.14, "pel", "yaw", "hips", "spine", "chest", "neck", "head", "RH", "W")
    a.step(0.14, 0.36, "L", p2[0] + 0.16, p2[2] - 0.12, 30, h=0.05)
    a.step(tp + 0.12, tb - 0.04, "R", p2[0] - 0.14, p2[2] + 0.16, 30, h=0.05)
    # low: it hisses past above her
    a.key(tp - 0.04, "smooth", pel=(p2[0] * 0.8, 0.50, p2[2] - 0.30), yaw=22, hips=(20, -30, 0), spine=(18, -14, 0), chest=(8, -10, 0), neck=(-8, 10, 0), head=(-10, 10, 0), RH=(-0.26, 0.08, 0.32), W=(114, 8, 0),
          RP=(-1.0, -0.4, -0.2), LP=(0.9, -0.5, 0.2))
    a.key(tp + 0.12, pel=(p2[0] * 0.95, 0.48, p2[2] - 0.22), hips=(20, -30, 0), RH=(-0.26, 0.06, 0.32), W=(118, 8, 0))
    a.key(tb - 0.07, "smooth", RH=(-0.08, 0.27, 0.32), W=(122, 26, 0))
    # ... and up with everything
    a.key(tb, "in", pel=(p2[0], 0.86, p2[2]), yaw=wy, hips=(2, 16, 0), spine=(-2, 10, 0), chest=(-4, 10, 0), neck=(-6, -10, 0), head=(-8, -10, 0), **a.put(HEEL, C, (p2[0], 0.86, p2[2]), wy, aim))
    a.touch(tb, HEEL, chin, before=0.13, after=0.10, name="the butt under his chin", tol=0.05)
    a.key(tb + 0.10, "out", pel=(p2[0], 0.95, p2[2] - 0.03), yaw=wy + 24, hips=(-4, 26, 0), spine=(-6, 12, 0), chest=(-6, 12, 0), RH=(0.02, 0.48, 0.38), W=(140, 46, 0))
    # once round on her heel, a step back; the muzzle comes round with her
    c = heart(tc)
    x3, z3 = c[0] - 0.02, c[2] - 1.46
    f3 = feet(a, x3, z3, 360.0)
    a.step(tb + 0.07, tb + 0.27, "R", f3["fR"][0], f3["fR"][1], 190, h=0.06)
    a.key(tb + 0.46, fR=f3["fR"])
    a.step(tb + 0.24, tb + 0.46, "L", *f3["fL"], h=0.07)
    a.key(tb + 0.28, "lin", pel=((p2[0] + x3) / 2, 0.88, (p2[2] + z3) / 2 - 0.10), yaw=205, hips=(6, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), RH=(-0.18, 0.14, 0.24), W=(70, -8, 0), RP=(-0.8, -0.6, -0.2), LP=(0.7, -0.8, 0.0))
    a.key(tb + 0.47, "out", pel=(x3, 0.86, z3), yaw=360, **{**HIP, "RH": (-0.20, 0.24, -0.02), "W": (0, -2, 0)})
    sight(a, tb + 0.49, tc + 0.12, lambda t: heart(min(t, tc)), tc, before=0.12, after=0.24)
    recoil(a, tc, 1.2)
    # the bolt
    tr = fr(te + 0.30)
    a.hold(tc + 0.34, "pel", "RH", "W", "hips", "spine", "chest")
    a.key(tr - 0.12, "smooth", pel=(x3, 0.94, z3), hips=(0, -30, 0), spine=(3, -8, 0), chest=(0, -6, 0), RH=(-0.18, 0.28, 0.10), W=(20, 6, 0), RP=(-0.8, -0.35, 0.6))
    rack(a, tr)
    a.look_at(0.0, tb - 0.04, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.10)
    a.look_at(tb + 0.40, T, lambda t: b.pt("chest", (0, 0.2, 0), t), a=0.12)
    return a, b, dict(duck=tp, butt=tb, blow=tc, thud=te, rack=tr)


def mini2(victim):
    """One for the leg in the middle of his step; over his back, and in the air above him the second."""
    T = 3.0
    t1 = fr(0.50)                                   # the leg
    th = fr(0.90)                                   # he is on his hands
    tv = fr(1.10)                                   # her foot on his back
    ti = fr(1.55)                                   # from above
    tl = fr(2.02)                                   # she comes down behind him
    tg = fr(ti + 0.36)
    a, b, k = F._mini("runa", victim, T, 0.66)
    ka = a.rig.k
    b.looks.clear()
    b.look_at(0.1, t1, lambda t: a.pt("head", (0, 0.06, 0), t), a=0.15, b=0.10)
    # -- the leg he wanted to stand on is not there; the blow never comes
    b.hold(t1 + b.lead)
    for c in ("hips", "spine", "chest", "neck", "head", "RH", "W", "LH"):
        b.keys[c] = Track([q for q in b.keys[c] if q[0] < t1 + 0.05])
    p0, zk = b.at("pel", t1 + b.lead), -0.72 * k
    b.key(t1 + 0.13, "snap", hips=(10, 10, -8), spine=(16, 0, -6), chest=(10, 0, -4), neck=(-6, 0, 0), head=(-10, 0, 0), RH=(-0.48, 0.40, 0.16), W=(-118, -48, 0), LH=(0.34, 0.10, 0.44))
    b.key(t1 + 0.20, pel=(p0[0], 0.74, (p0[2] + zk) / 2))
    b.key(th - 0.13, "smooth", RH=(-0.50, 0.10, 0.22), W=(-104, -34, 0))
    F.knees(b, th - 0.03, 0.0, zk, 180, h=0.52, e="in", wide=0.13, hips=(64, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), neck=(-14, 0, 0), head=(-18, 0, 0), LH=(0.22, -0.40, 0.46), RH=(-0.22, -0.40, 0.44), W=(-84, 4, 0),
            LP=(1.0, 0.0, -0.3), RP=(-1.0, 0.0, -0.3))
    b.key(th + 0.08, "out", hips=(72, 0, 0), spine=(18, 0, 0), chest=(10, 0, 0), neck=(8, 0, 0), head=(16, 0, 0), pel=(0.0, 0.50, zk + 0.02))
    b.key(th + 0.17, hips=(70, 0, 0), spine=(15, 0, 0), chest=(7, 0, 0), neck=(14, 0, 0), head=(22, 0, 0), pel=(0.0, 0.50, zk))
    F.on_hands(b, th, ti + 0.02, "L", -0.23 * k, zk - 0.40 * k, 180, a=0.14, out=0.10)
    F.on_hands(b, th, tv + 0.18, "R", 0.23 * k, zk - 0.38 * k, 180, a=0.14, out=0.12)
    F.drop_weapon(b, th - 0.05, (0.74 * k, 0.04, zk - 0.86 * k), look_matrix((0.9, 0.0, 0.42)), th + 0.22, up=0.10)
    # she goes over him; he reaches for his weapon
    b.hold(tv)
    b.key(tv + 0.10, "out", pel=(0.0, 0.46, zk + 0.03), hips=(76, 0, 0), spine=(20, 0, 0), chest=(12, 0, 0), neck=(10, 0, 0), head=(10, 0, 0))
    b.key(ti - 0.04, pel=(0.0, 0.50, zk), hips=(68, 0, 0), spine=(10, -8, 0), chest=(0, -12, 0), neck=(-14, -14, 0), head=(-18, -20, 0), RH=(-0.52, -0.26, 0.50))
    b.hold(ti + b.lead * 0.5)
    te = F.fall_prone(b, ti + 0.03, 0.0, zk - 0.02, 180, dur=tg - ti - 0.03, turn=-50, arms=((0.36, 0.10, 0.60), (-0.52, 0.08, 0.52)))
    for n, q in (("L", 1), ("R", -1)):              # (his shins stay flat on the floor on the way down)
        for t, th_, sh_ in ((ti + 0.03, -84, 114), (ti + 0.03 + (tg - ti - 0.03) * 0.55, 26, 26)):
            b.key(t, **{f"th{n}": (th_, 4 * q, 5 * q), f"sh{n}": (sh_, 0, 0), f"fo{n}": (46, 0, 0)})
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    b.solve()
    # -- Runa: she has had him in her sights for a while ----------------------------------------------------------------------
    shin = lambda t: b.pt("shin_L", (0.0, 0.0, 0.05), t)
    back = lambda t: b.pt("chest", (0.0, 0.02, -0.12), t)
    c = shin(t1)
    z0 = c[2] - 1.92
    x0 = -0.18
    a.pose(0.0, {}, at=(x0, z0), yaw=0)
    a.key(0.0, armL=0, armR=0, pel=(x0, 0.88, z0), **lean(a, c, (x0, 0.88, z0)))
    a.key(0.0, **feet(a, x0, z0, 0, heel=18))
    sight(a, 0.0, t1 + 0.05, lambda t: shin(min(t, t1)), t1, before=0.01, after=0.12)
    recoil(a, t1)
    # two strides past his head, the second one on his back
    sole = lambda t: b.pt("chest", (0.06, -0.06, -0.12), t)
    s0, zb = sole(tv), back(tv)[2]
    a.hold(t1 + 0.06, "pel", "RH", "W", "hips", "spine", "chest", "neck", "head", "RP", "LP")
    a.step(t1 + 0.10, t1 + 0.34, "R", -0.47, zb - 0.65, -2, h=0.12)
    a.key(t1 + 0.17, "smooth", RH=(-0.20, 0.30, 0.18), W=(24, -40, 0))
    a.key(t1 + 0.24, "smooth", RH=(-0.24, 0.10, 0.28), W=(44, -48, 0), RP=(-0.8, -0.7, -0.3), LP=(0.8, -0.8, 0.0))
    a.key(t1 + 0.34, "smooth", pel=(-0.34, 0.84, zb - 0.94), hips=(14, -10, 0), spine=(10, -4, 0), chest=(2, 0, 0), neck=(-4, 4, 0), head=(-4, 4, 0), RH=(-0.24, 0.08, 0.30), W=(44, -46, 0))
    a.key(t1 + 0.35, fL=a.at("fL", t1 + 0.35), liftL=(0.0, 24, 0), legL=0)
    a.key(tv - 0.14, "smooth", pel=(-0.40, 0.96, zb - 0.62))
    a.key(tv - 0.06, "smooth", pel=(-0.35, 1.06, zb - 0.46))
    for u, x, z, h, e in ((0.167, -0.28, -0.76, 0.34, 46), (0.133, -0.34, -0.46, 0.46, 34), (0.10, -0.33, -0.20, 0.58, 18), (0.067, -0.22, -0.06, 0.72, 6), (0.033, -0.10, -0.01, 0.75, 0)):
        a.key(tv - u, "lin", fL=(x, s0[2] + z, 10), liftL=(h, e, 0))               # (the foot goes round his shoulder ...)
    for t, x in ((t1 + 0.26, 0.14), (t1 + 0.36, -0.20), (tv - 0.10, -0.20), (tv, 0.14)):
        a.key(t, kneeL=(x, 0.05, 1.0))                                              # (... and the knee past his head)
    a.key(tv, "lin", fL=(s0[0], s0[2], 14), liftL=(s0[1], 0, 0))
    a.pin_foot("L", tv, tv + 0.15, lambda t: (sole(t), 14.0, 0.0), a=0.05, b=0.05)
    a.hold(tv - 0.02, "fR", "liftR")
    a.key(tv, "lin", pel=(-0.24, 1.05 / ka, zb - 0.28), hips=(16, 0, 0), spine=(12, 0, 0), chest=(4, 0, 0), RH=(-0.24, 0.10, 0.30), W=(46, -40, 0))
    a.key(tv + 0.06, liftR=(0.10, 56, 0), legR=0)
    # up from there, as high as she can
    t2 = tv + 0.16
    h2, zu, zl = s0[1] + 0.80, zb + 0.04, 0.92
    vy = ((0.70 * ka - h2) + 4.9 * (tl - t2) ** 2) / (tl - t2)
    a.key(t2, "lin", pel=(-0.10, h2 / ka, zu))
    a.path(t2, tl, lambda u: (-0.10 * (1 - u), (h2 + vy * u * (tl - t2) - 4.9 * (u * (tl - t2)) ** 2) / ka, zu + (zl - zu) * u))
    a.key(tv + 0.17, legR=1, thR=(-74, 0, -14), shR=(92, 0, 0), foR=(20, 0, 0))
    a.key(t2 + 0.02, legL=0)
    a.key(t2 + 0.10, legL=1, thL=(-14, 0, 10), shL=(56, 0, 0), foL=(34, 0, 0))
    a.key(ti, thL=(-24, 0, 14), shL=(92, 0, 0), foL=(30, 0, 0), thR=(-30, 0, -14), shR=(84, 0, 0), foR=(30, 0, 0))
    # she turns in the air, the muzzle stays on him
    a.key(tv + 0.10, yaw=0)
    a.key(ti - 0.05, "smooth", yaw=180, hips=(8, -26, 0), spine=(8, -8, 0), chest=(2, -6, 0), RH=(-0.27, 0.42, 0.38), W=(0, 74, 0), RP=(-1.0, -0.4, 0.2), LP=(0.6, -0.8, 0.0))
    sight(a, ti - 0.05, ti + 0.06, lambda t: back(min(t, ti)), ti, before=0.16, after=0.12)
    recoil(a, ti, 1.2)
    a.hold(ti + 0.06, "RH", "W")
    a.key(ti + 0.20, "smooth", RH=(-0.20, 0.24, 0.30), W=(14, 12, 0))
    a.key(tl - 0.10, legL=1, legR=1, thL=(-52, 0, 10), shL=(50, 0, 0), foL=(6, 0, 0), thR=(-14, 0, -10), shR=(58, 0, 0), foR=(20, 0, 0))
    a.key(tl - 0.10, fL=(-0.12, zl - 0.34, 186), liftL=(0, 0, 0), fR=(0.12, zl + 0.30, 160), liftR=(0, 24, 0))
    a.key(tl, legL=0, legR=0)
    a.key(tl, hips=(18, -20, 0), spine=(16, -6, 0), chest=(6, -4, 0), RH=(-0.20, 0.10, 0.18), W=(24, 6, 0))
    kneel(a, tl + 0.16, 0.0, zl, 180, "R", h=0.50, e="out", hips=(22, -24, 0), spine=(18, -8, 0), chest=(6, -4, 0), neck=(-4, 10, 0), head=(-8, 12, 0), RH=(-0.22, 0.12, 0.10), W=(20, 4, 0), RP=(-0.8, -0.35, 0.6))
    # and the bolt
    tr = fr(tl + 0.52)
    a.key(tr - 0.12, pel=(0.0, 0.52, zl), hips=(6, -26, 0), spine=(8, -8, 0), chest=(0, -6, 0), RH=(-0.20, 0.22, 0.12), W=(18, -4, 0), RP=(-0.8, -0.35, 0.6))
    rack(a, tr)
    a.look_at(t1 + 0.14, tv + 0.02, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.12, b=0.10)
    a.look_at(ti - 0.10, T, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.14)
    return a, b, dict(shot1=t1, hands=th, vault=tv, blow=ti, land=tl, thud=te, rack=tr)


# ---------------------------------------------------------------------------------------------------------------------------
# The rider
# ---------------------------------------------------------------------------------------------------------------------------

def rider():
    """In under the raised arm, all her weight on his belt; and from the ground, over her boots, the shot."""
    a, b, ev, chest = F.thrown("runa", -0.80)
    th, tg, ti, T = ev["hook"], ev["thud"], ev["blow"], a.length
    # he is not done: up on his elbow, the other hand looks for a weapon
    b.key(tg + 0.40, LH=(0.40, 0.10, 0.02), RH=(-0.44, 0.08, 0.06))
    for t in (ti - 0.12, ti + 0.01):
        b.key(t, "smooth", spine=(10, 6, 0), chest=(12, 8, 0), neck=(20, 0, 0), head=(16, 20, 0), LH=(0.42, 0.02, 0.10), RH=(-0.30, 0.10, 0.24))
    b.key(ti + 0.10, "snap", LH=(0.54, 0.10, 0.16), RH=(-0.50, 0.10, 0.10))
    b.solve()
    belt = lambda t: b.pt("hips", (0.19, 0.0, -0.09), t)
    P, c = belt(th), chest(ti)
    x0, z0 = P[0] - 0.10, P[2] - 0.43
    # low and quick, the rifle over her shoulder
    a.pose(0.0, {}, at=(x0 + 0.12, z0 - 1.32), yaw=0)
    a.key(0.0, armL=0, armR=0, pel=(x0 + 0.12, 0.84, z0 - 1.32), hips=(20, -12, 0), spine=(14, -4, 0), chest=(4, -2, 0), RH=(-0.22, 0.34, 0.24), W=(4, -142, 0), shaft=(0, FORE), LH=(0.26, 0.04, 0.22), RP=(-0.9, -0.6, -0.1), LP=(0.8, -0.8, -0.2),
          fL=(x0 + 0.20, z0 - 1.02, 0), fR=(x0 + 0.02, z0 - 1.72, -10), liftR=(0, 30, 0), liftL=(0, 0, 0))
    a.step(0.02, 0.22, "R", x0 - 0.04, z0 - 0.62, -6, h=0.10)
    a.step(0.20, 0.40, "L", x0 + 0.13, z0 + 0.04, 0, h=0.10)
    a.step(0.38, 0.56, "R", x0 - 0.13, z0 - 0.16, -14, h=0.07)
    a.key(0.24, "lin", pel=(x0 + 0.05, 0.80, z0 - 0.78))
    a.key(th - 0.16, "smooth", pel=(x0 + 0.01, 0.84, z0 - 0.20), hips=(12, -14, 0), LH=(0.08, 0.44, 0.32), RH=(-0.31, 0.22, 0.12), W=(10, -114, 0), RP=(-0.9, -0.8, -0.6))
    a.key(th, "in", pel=(x0, 1.00, z0), hips=(4, -16, 0), spine=(0, -8, 0), chest=(-4, -6, 0), LP=(1.0, -0.5, 0.0))
    a.key(th - 0.04, LH=(0.10, 0.74, 0.40))
    a.pin_hand("L", th, th + 0.26, lambda t: (belt(t), b.ax("hips", (0.1, 0.0, 1.0), t)), a=0.12, b=0.18, name="his belt", tol=0.05)
    # and she lets herself fall
    a.key(th + 0.10, "smooth", pel=(x0 + 0.02, 0.95, z0 - 0.01), hips=(-4, -16, 0), spine=(-4, -6, 0), chest=(-4, -4, 0))
    a.key(th + 0.18, "lin", pel=(x0 + 0.05, 0.87, z0 - 0.05), hips=(-13, -14, 0), liftL=(0, -8, 0), liftR=(0, -6, 0))
    a.key(th + 0.26, "lin", pel=(x0 + 0.10, 0.73, z0 - 0.18), hips=(-23, -12, 0), liftL=(0, -16, 0), liftR=(0, -12, 0))
    a.hold(th + 0.32, "fL", "fR", "liftL", "liftR")
    a.hold(th + 0.16, "RH", "W")
    a.key(th + 0.36, "lin", pel=(x0 + 0.24, 0.45, z0 - 0.47), hips=(-38, -8, 0), spine=(-4, -2, 0), chest=(0, 0, 0), LH=(0.26, 0.48, 0.24))
    a.key(1.07, "lin", pel=(x0 + 0.42, 0.17, z0 - 0.83), hips=(-50, -8, 0), LH=(0.46, 0.02, -0.30), LP=(0.8, 0.2, -0.8))
    a.key(1.20, "smooth", pel=(x0 + 0.56, 0.15, z0 - 1.16), yaw=-12, hips=(-58, -6, 0), spine=(8, 0, 0), chest=(10, 0, 0), LH=(0.46, 0.0, -0.30))
    a.key(th + 0.33, legL=0, legR=0)
    a.key(1.05, legL=1, legR=1, thL=(-98, 0, 12), shL=(78, 0, 0), foL=(0, 0, 0), thR=(-88, 0, -12), shR=(72, 0, 0), foR=(0, 0, 0))
    a.key(1.20, thL=(-78, 0, 14), shL=(86, 0, 0), foL=(0, 0, 0), thR=(-74, 0, -12), shR=(80, 0, 0), foR=(0, 0, 0))
    a.key(1.14, legL=1, legR=1)
    # she skids back on her seat, round towards him; the rifle comes down from her shoulder into the other hand
    x1, z1, yw = 0.52, z0 - 1.60, -40.0
    f, l = fwd(yw), left(yw)
    a.key(1.06, kneeL=(0.14, 0.05, 1.0), kneeR=(-0.14, 0.05, 1.0))
    a.key(1.17, fL=(x0 + 0.52, z0 - 0.44, 0), fR=(x0 + 0.15, z0 - 0.52, -26), liftL=(0.01, -14, 0), liftR=(0.01, -14, 0), kneeL=(0.25, 1.0, 0.25), kneeR=(-0.25, 1.0, 0.25))
    a.key(1.21, legL=0, legR=0)
    a.key(1.44, "out", fL=(x1 + f[0] * 0.56 + l[0] * 0.17, z1 + f[2] * 0.56 + l[2] * 0.17, yw + 12), fR=(x1 + f[0] * 0.50 - l[0] * 0.19, z1 + f[2] * 0.50 - l[2] * 0.19, yw - 22), liftL=(0, -8, 0), liftR=(0, -8, 0))
    a.key(1.48, "smooth", pel=(x1, 0.15, z1), yaw=yw, **lean(a, c, (x1, 0.15, z1), yw))
    a.key(1.20, W=(2, -136, 0), RH=(-0.24, 0.34, 0.12), shaft=(0, FORE))
    a.key(1.34, "in", W=(0, -78, 0), RH=(-0.20, 0.50, 0.16), LH=(0.22, 0.44, 0.34), shaft=(0, FORE), RP=(-0.8, -0.6, 0.2), LP=(0.5, -0.8, -0.2))
    sight(a, 1.56, ti + 0.12, lambda t: chest(min(t, ti)), ti, before=0.12, after=0.24)
    recoil(a, ti, 1.2)
    # the bolt
    tr = fr(ti + 0.52)
    a.hold(ti + 0.32, "pel", "RH", "W", "hips", "spine", "chest")
    a.key(tr - 0.12, "smooth", RH=(-0.18, 0.40, 0.12), W=(16, 0, 0), hips=(2, -30, 0), spine=(3, -8, 0), chest=(0, -6, 0), RP=(-0.8, -0.35, 0.6))
    rack(a, tr)
    a.look_at(0.0, T, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.95)
    return a, b, {**ev, "sit": 1.07, "rack": tr}


# ---------------------------------------------------------------------------------------------------------------------------
# The armoured car
# ---------------------------------------------------------------------------------------------------------------------------

CALM = dict(RH=(-0.22, 0.14, 0.28), W=PORT["W"], shaft=(1, FORE), armL=0, armR=0)
CAN = (-0.42, 1.48, -3.06)                        # the fuel cans on the tail
RACK = 0.70                                       # how long after the last shot she works the bolt


def tread(a, t0, t1, f, x, z, yaw, h0, h1, up=0.06):
    """A step up there: the foot f goes from the height h0 to (x, z) at the height h1."""
    a.key(t0, **{f"f{f}": a.at(f"f{f}", t0), f"lift{f}": (h0, 0, 0)})
    for u, lift in ((0.42, (max(h0, h1) + up, 24, 0)), (0.86, (h1 + up * 0.25, -10, 0)), (1.0, (h1, 0, 0))):
        a.key(t0 + (t1 - t0) * u, "smooth", **{f"lift{f}": lift})
    a.key(t1, "smooth", **{f"f{f}": (x, z, yaw)})
    a.log.append((float(t1), f))


def hatch(a, s):
    """One bullet straight down into the lock; the bolt and the boot go at the same time. Returns when the lid flies."""
    x, z, D, tb, t1, t2 = s.x, s.zb - 0.04, F.DECK, s.tb, s.t2 - 0.32, s.t2
    topen = fr(tb + 0.40)
    lock = s.hat + v3(0, -0.02, -0.24)
    # on the way up: her legs are short, the knees come high over the edge and the rolled tarpaulin
    for t, th, sh in ((t1 + 0.06, -105, 145), (t1 + 0.12, -128, 155), (t1 + 0.18, -126, 155), (t2 - 0.10, -122, 148)):
        a.key(t, legL=1, thL=(th, 0, 6), shL=(sh, 0, 0), foL=(-20, 0, 0))
    for t, kn in ((t1 - 0.20, (-0.14, 0.05, 1.0)), (t1 - 0.04, (-1.0, 0.0, 0.5)), (t1 + 0.14, (-1.0, 0.0, 0.5)), (t1 + 0.34, (-0.14, 0.05, 1.0))):
        a.key(t, kneeR=kn)                          # (the right knee goes out, not into the armour)
    a.key(t1 + 0.14, fR=(x - 0.04, -2.99, 0), liftR=(F.CAN, 34, 0))
    for t, zf, h, heel in ((t1 + 0.22, -3.07, 2.06, 60), (t1 + 0.30, -2.92, 2.50, 60), (t2 + 0.06, -2.56, 2.74, 40), (t2 + 0.16, -2.28, 2.60, 10)):
        a.key(t, fR=(x - 0.20, zf, -14), liftR=(h, heel, 0))
    a.hold(s.t2 + 0.04, "RH", "W", "RP", "LP")
    a.key(s.t2 + 0.32, "smooth", pel=(x, s.h0, z), hips=(2, -26, 0), spine=(6, -8, 0), chest=(2, -4, 0), neck=(8, 12, 0), head=(12, 12, 0), RH=(-0.18, 0.40, 0.11), W=(10, 74, 0), RP=(-1.0, -0.3, -0.2), LP=(0.7, -0.8, 0.0))
    a.hold(tb, "pel", "hips", "spine", "chest", "RH", "W")
    sight(a, tb - 0.20, tb + 0.05, lambda t: lock, tb, jump=5.0, before=0.14, after=0.16)
    recoil(a, tb)
    # the muzzle comes up, the knee comes up
    a.key(tb + 0.24, "smooth", RH=(-0.22, 0.20, 0.16), W=(40, -34, 0), hips=(-4, -14, 0), spine=(-2, -4, 0), chest=(0, 0, 0), pel=(x, s.h0 - 0.01, z - 0.08), RP=(-0.8, -0.6, -0.2), LP=(0.8, -0.8, 0.0))
    a.key(topen - 0.24, liftR=(D, 0, 0), fR=(x - 0.20, s.zt - 0.10, -24))
    a.key(topen - 0.11, "smooth", fR=(x - 0.06, s.zt + 0.08, -6), liftR=(D + 0.46, -20, 0))
    a.key(topen, "in", fR=(x + 0.02, s.hat[2] - 0.22, 0), liftR=(D + 0.08, -10, 0), pel=(x, s.h0 - 0.03, z))
    a.key(topen + 0.15, "smooth", fR=(x - 0.18, s.zt - 0.16, -20), liftR=(D, 0, 0), pel=(x, s.h0 - 0.02, z - 0.08), hips=(2, -4, 0))
    rack(a, fr(tb + 0.24))
    return topen


def throw(a, s):
    """She holds it over the hole and opens her hand."""
    t0, t1 = s.topen + 0.16, s.topen + 0.36
    a.key(t0 + (t1 - t0) * 0.86, liftR=(F.DECK + 0.01, -8, 0))      # (the foot that goes back stays above the roof)
    a.key(s.topen + 0.16, shaft=(1, FORE))
    a.key(s.topen + 0.24, shaft=(0, FORE))
    a.key(s.topen + 0.30, "smooth", RH=(-0.34, 0.10, 0.08), W=(-14, -58, 0), RP=(-0.8, -0.7, -0.6), LH=(0.24, -0.08, 0.00), LP=(0.8, -0.6, -0.8), hips=(4, 6, 0), spine=(4, 0, 0), chest=(0, 0, 0))
    a.key(s.tt - 0.12, "smooth", LH=(0.08, 0.00, 0.58), LP=(0.8, -0.8, -0.2), pel=(s.x, s.h0 - 0.12, s.z1 + 0.03), hips=(24, -16, 0), spine=(16, -8, 0), chest=(4, -6, 0))
    a.key(s.tt + 0.08, "smooth", LH=(0.06, -0.08, 0.60), pel=(s.x, s.h0 - 0.15, s.z1 + 0.04))


def leave(a, s):
    """Off the tail at a run, round in the air, down on one knee; and then she takes her time. Returns when she leaps, lands,
    and it goes up: at her shot."""
    D, tt = F.DECK, s.tt
    x = s.x + 0.14                                  # clear of the aerial
    tj, tl = tt + 0.60, tt + 1.12
    te = fr(tl + 0.86)
    zl, zk = -5.70, -6.30                          # where she comes down, and where she has stopped
    roll = 2.55                                     # the tarpaulin on the tail: the last step is on it
    a.key(tt + 0.10, yaw=0)
    a.key(tt + 0.40, "smooth", yaw=180)
    a.key(tt + 0.32, LH=(0.34, 0.16, 0.18), LP=(0.8, -0.8, -0.4), pel=(x - 0.04, s.h0 - 0.05, -2.12), hips=(8, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0))
    tread(a, tt + 0.08, tt + 0.26, "L", x + 0.08, -1.98, 110, D, D)
    tread(a, tt + 0.24, tt + 0.41, "R", x - 0.10, -2.16, 182, D, D)
    tread(a, tt + 0.38, tj - 0.06, "L", x + 0.06, -2.45, 182, D, roll, 0.10)
    a.key(tj - 0.06, "smooth", pel=(x, s.h0 + 0.06, -2.36), hips=(18, 0, 0), spine=(10, 0, 0))
    a.key(tj, liftL=(roll, 26, 0), pel=(x, s.h0 + 0.12, -2.52))
    a.hold(tj, "fL")
    # both hands on the rifle again
    a.key(tt + 0.34, shaft=(0, FORE), RH=(-0.32, 0.12, 0.12), W=(6, -58, 0))
    a.key(tt + 0.50, "smooth", shaft=(1, FORE), RH=(-0.22, 0.12, 0.20), W=(16, -50, 0), RP=PORT["RP"], LP=PORT["LP"])
    a.hold(tj, "RH", "W")
    a.key(tj + 0.24, "smooth", RH=(-0.22, 0.14, 0.24), W=PORT["W"])
    a.path(tj, tl, lambda u: (x, s.h0 + 0.12 + (0.50 - s.h0) * u + 4 * 0.44 * u * (1 - u), -2.52 + (zl + 2.52) * u))
    a.key(tj - 0.15, legR=0)
    a.key(tj - 0.04, legR=1, thR=(-78, 0, -6), shR=(108, 0, 0), foR=(10, 0, 0))
    a.key(tj + 0.02, legL=0)
    a.key(tj + 0.12, legL=1, legR=1, thL=(26, 0, 10), shL=(40, 0, 0), foL=(40, 0, 0), thR=(-74, 0, -8), shR=(70, 0, 0), foR=(10, 0, 0), hips=(12, 0, 0))
    a.key(tj + 0.18, yaw=180)
    a.key(tl - 0.10, legL=1, legR=1, thL=(-44, 0, 6), shL=(70, 0, 0), foL=(10, 0, 0), thR=(-34, 0, -34), shR=(30, 0, 0), foR=(0, 0, 0))
    a.key(tl, "lin", yaw=266)
    # the right foot brakes, the left one comes down towards the car; the soles slide
    a.key(tl - 0.03, fR=(x + 0.02, zl - 0.42, 262), fL=(x - 0.04, zl + 0.26, 300), liftR=(0, 0, 0), liftL=(0, 10, 0))
    a.key(tl, legL=0, legR=0, hips=(16, -8, 0), spine=(14, -4, 0), chest=(4, 0, 0), RH=(-0.20, 0.16, 0.30), W=(56, -30, 0))
    a.key(tl + 0.14, "lin", pel=(x, 0.56, (zl + zk) / 2 - 0.08), yaw=320, fR=(x - 0.04, zk - 0.36, 300), fL=(x + 0.02, zk + 0.36, 340), liftR=(0, 34, 0), liftL=(0, 0, 0), hips=(24, -20, 0), spine=(16, -6, 0))
    aim = lean(a, CAN, (x, 0.50, zk), 360.0)
    F.kneel(a, tl + 0.34, x, zk, 360, "R", h=0.50, e="out", front=0.44, **{**aim, "RH": (-0.17, 0.44, 0.16), "W": (12, 4, 0)})
    # the rifle comes up; the cans; she breathes out
    a.key(tl + 0.56, "smooth", pel=(x, 0.50, zk), **aim)
    a.hold(te, "pel", "yaw")
    sight(a, tl + 0.62, te + 0.10, lambda t: v3(CAN), te, before=0.16, after=0.24)
    recoil(a, te, 1.2)
    # the wave goes over her; her head comes up from the scope
    a.hold(te + 0.05, "pel", "hips", "spine", "chest")
    a.key(te + 0.13, "out", pel=(x, 0.485, zk - 0.05))
    a.hold(te + 0.22, "pel", "yaw", "hips", "spine", "chest", "neck", "head", "RH", "W", "RP", "LP")
    # she gets up; the bolt
    a.step(te + 0.26, te + 0.52, "R", x - 0.16, zk - 0.14, 318, h=0.06)
    a.key(te + 0.56, "smooth", pel=(x, 0.955, zk + 0.12), hips=(2, -30, 0), spine=(3, -8, 0), chest=(0, -6, 0), RH=(-0.18, 0.32, 0.13), W=(20, -4, 0), RP=(-0.8, -0.35, 0.6))
    rack(a, fr(te + RACK))
    a.look_at(tl - 0.10, tl + 0.36, lambda t: v3(CAN), a=0.12, b=0.14)
    a.look_at(te + 0.30, a.length, lambda t: v3(0, 1.9, -1.4), a=0.24, b=0.0)
    return tj, tl, te


# ---------------------------------------------------------------------------------------------------------------------------
# How they are filmed
# ---------------------------------------------------------------------------------------------------------------------------

def case(f, t):
    """The bolt goes back at t and the empty case flies: out to the right of the breech, up."""
    f.ev(t - 0.02, "rack", f.a.pt("weapon", v3(-0.03, 0.04, 0.04) / f.a.rig.k, t), f.a.ax("weapon", (-1.0, 0.7, -0.2), t))


def film_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, t1, tk, r1, tb, ts, tg, r2 = (m[n] for n in ("dodge", "shot1", "down", "rack1", "butt", "blow", "thud", "rack2"))
    g = 4.0 * max(0.0, k - 1.2)
    p3 = a.pt("hips", (0, 0, 0), ts)
    # over her shoulder: he gets up once more, strikes - and she is not there
    f.shot(0.0, tp + 0.14, ((1.65, 1.30 + 0.2 * g, -3.95 - 0.8 * g), (1.42, 0.85 + 0.2 * g, -3.55 - 0.8 * g)), f.mix(f.B("chest"), f.A("chest", r=0.3), 0.42), (44, 42), "")
    # beside him, at the end of a long rifle: his knee
    f.shot(tp + 0.14, t1 + 0.34, ((0.62 - 3.2 * g, 0.42 + 0.3 * g, -3.45 - 1.5 * g), (0.42 - 3.0 * g, 0.48 + 0.3 * g, -3.25 - 1.5 * g)), f.mix(f.A("chest", r=0.3), f.B("hips", r=0.3), 0.52), (46, 43), "")
    # she comes round him, the bolt, the case; behind her he lifts it again
    f.shot(t1 + 0.34, tb + 0.14, ((2.05, 1.12, -2.85), (2.55, 1.46, -2.20)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.42), (46, 45), "a")
    # over his shoulder: she is out of reach, and the muzzle comes round to him
    f.shot(tb + 0.14, ts - 0.38, (v3(-0.92 * k, 1.29 * k, 0.04 * k), v3(-0.86 * k, 1.26 * k, -0.04 * k)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.30), (48, 44), "a")
    # nothing happens for a moment; then it does
    f.shot(ts - 0.38, tg + 0.06, ((-2.75, 1.00, -2.15), (-3.10, 0.82, -1.65)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.50), (44, 53), "b")
    f.shot(tg + 0.06, r2 + 0.26, (p3 + v3(-1.05, 0.42, 0.85), p3 + v3(-0.95, 0.46, 0.72)), f.mix(f.A("head", r=0.3), f.A("weapon", r=0.3), 0.42), (44, 39), "a", blur=1.0)
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(r2 + 0.26, f.T, (v3(e[0] - 0.75, 0.62, e[2] - 1.80), v3(e[0] - 0.85, 0.70, e[2] - 2.35)), f.mix(f.A("chest", (0, 0.1, 0), 0.4), f.B("chest", r=0.4), 0.08), (38, 36), "a", blur=1.0)
    f.flow(1.14, (tp - 0.06, 0.32, 0.12, 0.05, 0.12), (t1, 0.20, 0.08, 0.05, 0.14), (tb, 0.24, 0.09, 0.05, 0.14), (ts - 0.30, 0.42, 0.15, 0.24, 0.05), (ts, 0.15, 0.05, 0.05, 0.20), (r2, 0.20, 0.10, 0.10, 0.14))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp - 0.20, "shout_b", f.eB(tp - 0.2))
    hit = b.wpt(REACH[b.rig.name] + F.BOSS[b.rig.name].get("choke", (0.0, 0.0))[1], tp)
    if hit[1] < 0.35:
        f.ev(tp, "clang", hit).ev(tp, "land", hit * v3(1, 0, 1), power=1.2)
    f.ev(t1, "shot", b.pt("shin_L", (0, 0.02, 0.05), t1), b.pt("shin_L", (0, 0.02, 0.05), t1) - a.wpt(MUZZLE, t1), 0.7, 0.05).ev(t1 + 0.04, "pain_b", f.eB(t1)).ev(tk, "kneel", b.pt("shin_L", (0, 0, 0), tk) * v3(1, 0, 1))
    case(f, r1)
    f.ev(tb - 0.34, "effort_b", f.eB(tb - 0.3)).ev(tb - 0.12, "swing_s", a.pt("weapon", v3(HEEL) / a.rig.k, tb - 0.1), power=1.0).ev(tb - 0.08, "effort_a", f.eA(tb)).ev(tb, "clash", a.pt("weapon", v3(HEEL) / a.rig.k, tb), (0.8, 0.4, 0.1), 0.8, 0.05)
    f.ev(tb + 0.80, "clang", b.pt("weapon", (0, 0, 0.3), tb + 0.8))
    f.ev(ts, "shot", b.pt("chest", (0, 0.08, 0.12), ts), (0, 0.1, 1), 1.0, 0.09).ev(ts + 0.04, "ko_b", f.eB(ts)).ev(tg, "thud", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1)
    case(f, r2)
    f.steps(0.0)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.5).face(tp + 0.05, "b", "angry", t1 - tp).face(t1, "b", "pain", tb - t1 - 0.5).face(tb - 0.45, "b", "shout", 0.55).face(tb + 0.12, "b", "pain", 0.5).face(ts - 0.38, "b", "angry", 0.4)
    f.face(ts, "b", "pain", tg - ts - 0.1).face(tg - 0.1, "b", "dead", 60.0)
    f.face(0.0, "a", "calm", tb - 0.2).face(tb - 0.18, "a", "angry", 0.5).face(tb + 0.35, "a", "calm", 10.0)


def film_mini1(f, k):
    a, b, m = f.a, f.b, f.m
    tp, tb, tc, te, tr = (m[n] for n in ("duck", "butt", "blow", "thud", "rack"))
    c, e = b.pt("chest", (0, 0, 0), tc), a.pt("hips", (0, 0, 0), f.T)
    # it goes round where her head was
    f.shot(0.0, tb - 0.10, ((2.55, 1.02, -2.10), (2.25, 0.86, -1.95)), f.mix(f.B("head", r=0.3), f.A("head", r=0.3), 0.45), (46, 43), "")
    # from below: the butt
    f.shot(tb - 0.10, tb + 0.26, ((1.55, 0.80, -1.85), (1.65, 0.92, -1.75)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.55), (48, 46), "b")
    # she is round, and there is the muzzle
    f.shot(tb + 0.26, te - 0.12, ((-2.35, 0.92, c[2] - 1.25), (-2.55, 0.74, c[2] - 0.70)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.52), (47, 47), "")
    f.shot(te - 0.12, f.T, (e + v3(-1.10, 0.30, 1.25), e + v3(-0.98, 0.36, 1.08)), f.mix(f.A("head", r=0.3), f.A("weapon", r=0.3), 0.42), (42, 37), "a", blur=1.0)
    f.flow(1.12, (tp - 0.02, 0.34, 0.10, 0.05, 0.10), (tb, 0.22, 0.08, 0.05, 0.14), (tc, 0.16, 0.12, 0.05, 0.20))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp - 0.2, "shout_b", f.eB(tp - 0.2)).ev(tb - 0.10, "swing_s", a.pt("weapon", v3(HEEL) / a.rig.k, tb - 0.1)).ev(tb - 0.08, "effort_a", f.eA(tb))
    f.ev(tb, "butt", b.pt("head", (0, -0.03, 0.09), tb), (0, 1.0, 0.4), 0.8, 0.05).ev(tb + 0.03, "pain_b", f.eB(tb)).ev(tb + 0.20, "swing_a", a.wpt(0.8, tb + 0.2), power=0.6)
    f.ev(tc, "shot", b.pt("chest", (0, 0.08, 0.12), tc), (0, 0.1, 1), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(te, "thud", b.pt("chest", (0, 0, 0), te) * v3(1, 0, 1))
    f.ev(min(tc + 0.62, f.T), "clang", b.pt("weapon", (0, 0, 0.3), tc + 0.62))
    case(f, tr)
    f.steps(0.0)
    f.face(0.0, "b", "pain", 0.2).face(0.2, "b", "shout", tb - 0.2).face(tb, "b", "pain", tc - tb - 0.12).face(tc - 0.12, "b", "angry", 0.12).face(tc, "b", "pain", te - tc - 0.1).face(te - 0.1, "b", "dead", 60.0)
    f.face(0.0, "a", "calm", tb - 0.14).face(tb - 0.14, "a", "angry", 0.45).face(tb + 0.35, "a", "calm", 10.0)


def film_mini2(f, k):
    a, b, m = f.a, f.b, f.m
    t1, th, tv, ti, tl, tg, tr = (m[n] for n in ("shot1", "hands", "vault", "blow", "land", "thud", "rack"))
    e = a.pt("hips", (0, 0, 0), f.T)
    # along the barrel: he comes, and his leg goes
    f.shot(0.0, t1 + 0.22, ((-2.75, 0.88, -2.85), (-2.60, 0.66, -2.40)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.46), (50, 47), "")
    # past his head, up on his back and off: the camera goes down as she goes up
    f.shot(t1 + 0.22, ti + 0.22, ((2.52, 0.78, -2.45), (2.28, 0.20, -1.25)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.45), (49, 57), "a")
    f.shot(ti + 0.22, f.T, (v3(1.55, 0.50, e[2] - 1.55), v3(1.18, 0.62, e[2] - 1.12)), f.mix(f.A("chest", (0, 0.12, 0), 0.35), f.B("chest", r=0.3), 0.08), (48, 40), "a", blur=0.8)
    f.flow(1.14, (t1, 0.24, 0.10, 0.05, 0.14), (tv - 0.02, 0.62, 0.14, 0.08, 0.10), (ti - 0.08, 0.20, 0.16, 0.14, 0.18))
    f.ev(t1 - 0.3, "shout_b", f.eB(t1 - 0.3)).ev(t1, "shot", b.pt("shin_L", (0, 0, 0.05), t1), b.pt("shin_L", (0, 0, 0.05), t1) - a.wpt(MUZZLE, t1), 0.7, 0.05).ev(t1 + 0.04, "pain_b", f.eB(t1))
    f.ev(th - 0.03, "kneel", b.pt("shin_R", (0, 0, 0), th) * v3(1, 0, 1)).ev(th + 0.17, "clang", b.pt("weapon", (0, 0, 0.3), th + 0.2)).ev(tv, "plant", a.pt("foot_L", (0, 0, 0), tv)).ev(tv + 0.02, "gasp_b", f.eB(tv)).ev(tv + 0.10, "effort_a", f.eA(tv + 0.1))
    f.ev(ti, "shot", b.pt("chest", (0, 0.02, -0.12), ti), b.pt("chest", (0, 0.02, -0.12), ti) - a.wpt(MUZZLE, ti), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti)).ev(tg, "thud", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1)).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1))
    case(f, tr)
    f.steps(0.0, tv - 0.1)
    f.face(0.0, "b", "pain", 0.2).face(0.2, "b", "shout", t1 - 0.2).face(t1, "b", "pain", tv + 0.2 - t1).face(tv + 0.2, "b", "angry", ti - tv - 0.2).face(ti, "b", "pain", 0.2).face(ti + 0.2, "b", "dead", 60.0)
    f.face(0.0, "a", "calm", tv).face(tv, "a", "angry", 0.4).face(tv + 0.45, "a", "calm", 10.0)


def film_rider(f, k):
    a, b, m = f.a, f.b, f.m
    th, tg, ti, ts, tr = (m[n] for n in ("hook", "thud", "blow", "sit", "rack"))
    c, e = b.pt("chest", (0, 0, 0), ti), a.pt("hips", (0, 0, 0), ti)
    way = normalize((c - e) * v3(1, 0, 1))
    side = v3(-way[2], 0, way[0]) * -1.0                                  # to her right
    # in under the arm, the hand on his belt
    f.shot(0.0, th + 0.20, ((2.60, 0.95, -2.30), (2.30, 1.15, -1.62)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.55), (52, 47), "", keep="b")
    # her whole weight: he comes down and so does she
    f.shot(th + 0.20, tg + 0.12, ((-2.55, 0.52, -2.55), (-2.45, 0.42, -2.35)), f.mix(f.A("chest", r=0.3), f.B("hips", r=0.25), 0.42), (54, 52), "", keep="a")
    # over him: she sits there, and the rifle comes down
    f.shot(tg + 0.12, ti + 0.34, (c * v3(1, 0, 1) + v3(0.08, 1.02, 1.62), c * v3(1, 0, 1) + v3(0.20, 0.90, 1.42)), f.mix(f.A("head", r=0.3), f.B("chest", r=0.3), 0.45), (50, 45), "a")
    f.shot(ti + 0.34, f.T, (e + way * 1.35 + side * 0.85 + v3(0, 0.42, 0), e + way * 1.10 + side * 0.80 + v3(0, 0.46, 0)), f.mix(f.A("head", r=0.3), f.A("weapon", r=0.3), 0.40), (42, 37), "a", blur=1.0)
    f.flow(1.14, (th + 0.08, 0.34, 0.12, 0.16, 0.14), (ti - 0.22, 0.60, 0.14, 0.12, 0.06), (ti, 0.17, 0.08, 0.05, 0.20))
    f.ev(th - 0.02, "grab", a.pt("hand_L", (0, -0.08, 0), th)).ev(th + 0.10, "effort_a", f.eA(th + 0.1)).ev(th + 0.14, "gasp_b", f.eB(th + 0.1)).ev(m["bolt"], "bolt")
    f.ev(ts, "land", a.pt("hips", (0, 0, 0), ts) * v3(1, 0, 1), power=0.8).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.04, "pain_b", f.eB(tg))
    f.ev(ti, "shot", b.pt("chest", (0.02, 0.05, 0.13), ti), way, 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    case(f, tr)
    f.steps(0.0, th)
    f.face(0.0, "b", "angry", 0.3).face(0.3, "b", "shout", th - 0.3).face(th, "b", "pain", ti - th - 0.3).face(ti - 0.3, "b", "angry", 0.3).face(ti, "b", "pain", 0.25).face(ti + 0.25, "b", "dead", 60.0)
    f.face(0.0, "a", "calm", th - 0.05).face(th - 0.05, "a", "angry", 0.55).face(tg, "a", "calm", 10.0)


def film_car(f, k):
    a, m = f.a, f.m
    tj, t1, t2, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "roof", "hatch", "open", "charge", "off", "land", "boom"))
    r1, r2 = fr(tb + 0.24), fr(te + RACK)
    hat, cans = v3(-0.5, 2.4, -1.4), v3(CAN)
    e = a.pt("hips", (0, 0, 0), te) * v3(1, 0, 1)
    f.shot(0.0, t2 - 0.02, ((-3.15, 0.55, -6.65), (-3.35, 1.05, -5.35)), f.A("chest", r=0.3), (50, 46), "a")
    # straight down into the lock, the bolt, the boot
    f.shot(t2 - 0.02, topen + 0.14, ((-2.45, 3.05, -0.75), (-2.25, 2.92, -0.95)), f.mix(f.A("chest", r=0.3), lambda t: hat, 0.34), (54, 51), "a")
    # she opens her hand
    f.shot(topen + 0.14, tt + 0.12, ((1.75, 2.92, -0.55), (1.55, 2.92, -0.68)), f.mix(f.A("head", r=0.3), lambda t: hat, 0.55), (54, 50), "a")
    # off the tail, round, down on her knee
    f.shot(tt + 0.12, tl + 0.44, (v3(2.75, 0.55, -7.75), v3(2.35, 0.62, -8.15)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.20), (40, 46), "a")
    # and then she takes her time
    f.shot(tl + 0.44, te - 0.05, (e + v3(0.62, 1.06, 2.05), e + v3(0.50, 1.05, 1.80)), f.mix(f.A("head", r=0.3), f.A("weapon", r=0.3), 0.25), (30, 25), "a", blur=1.0)
    f.shot(te - 0.05, te + 0.44, (e + v3(-1.15, 0.80, -2.25), e + v3(-1.22, 0.86, -2.55)), f.mix(f.A("chest", r=0.35), lambda t: v3(0, 1.9, -2.0), 0.28), (52, 50), "a", hand=1.6, blur=0.5)
    # the fire on her face; the bolt
    f.shot(te + 0.44, f.T, (e + v3(-1.05, 0.90, 1.70), e + v3(-0.90, 1.12, 1.50)), f.mix(f.A("head", r=0.35), f.A("weapon", r=0.35), 0.38), (44, 38), "a", blur=1.0)
    f.flow(1.18, (t1 - 0.12, 0.75, 0.10, 0.06, 0.10), (tb, 0.28, 0.08, 0.04, 0.12), (topen, 0.45, 0.06, 0.03, 0.10), (toff + 0.28, 0.50, 0.14, 0.12, 0.12), (te - 0.24, 0.50, 0.14, 0.12, 0.05), (te, 0.17, 0.05, 0.12, 0.30), (r2, 0.45, 0.10, 0.08, 0.10))
    f.ev(tj, "effort_a", f.eA(tj)).ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t2, "roof", a.pt("foot_L", (0, 0, 0), t2), power=1.0)
    f.ev(tb, "shot", hat + v3(0, -0.02, -0.24), (0, -1.0, 0.2), 0.0, 0.05)
    case(f, r1)
    f.ev(topen, "hatch", hat, (0, 1, 0), 1.0, 0.05).ev(topen, "open", hat, (0.2, 1, 0.5))
    hand = lambda t: a.pt("hand_L", (0, -0.09, 0), t)
    f.ev(topen + 0.30, "take", hand(topen + 0.30)).ev(tt + 0.08, "throw", hand(tt + 0.08), hat - hand(tt + 0.08)).ev(tt + 0.42, "drop", hat)
    f.ev(toff - 0.02, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.6).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2).ev(tl + 0.10, "slide", a.pt("foot_R", (0, 0, 0), tl + 0.10) * v3(1, 0, 1))
    f.ev(te - 0.01, "shot", cans, cans - a.wpt(MUZZLE, te), 0.0, 0.0).ev(te + 0.02, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0)
    case(f, r2)
    f.steps(0.0, tj + 0.02)
    f.steps(te + 0.5)
    f.face(0.0, "a", "calm", topen - 0.12).face(topen - 0.12, "a", "angry", 0.35).face(topen + 0.25, "a", "calm", 10.0)
