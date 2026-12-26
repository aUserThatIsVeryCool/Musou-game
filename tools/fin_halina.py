"""The finishers of the Wall (Halina Mur): what stops at her shield, and what the shield does then. See gen_finishers.py (OWN)
for what a module like this holds, finisher_rig.py for the channels and finisher_shots.py for the films.

Her shield (bone shield_L) stands upright round its grip: 0.27 m to the right of it, 0.43 to the left, 0.58 up, 0.70 down to
the lower rim, its face 0.10 ahead. LH is where the grip is, WL which way the face looks (yaw, pitch + down, roll).
"""
import math

import numpy as np

import gen_finishers as F
from finisher_rig import Act, look_matrix, rad
from gen_finishers import LIE, fr, kneel, last_blow, lie_back, rig, throw_weapon, walk
from glb import normalize, rot_y, v3

FACE, RIM, EDGE = (0.08, 0.10, 0.105), (0.08, 0.575, 0.04), (0.08, -0.695, 0.03)      # points of the shield: its middle, upper and lower rim
UP_ARM = dict(RH=(-0.36, 0.14, 0.12), W=(8, -52, 0), RP=(-0.8, -1.0, -0.4))           # the baton ready
ASIDE = dict(LH=(0.36, 0.04, 0.12), WL=(58, 0, 0))                                    # the shield at her side: her face is free
LOW_ARM = dict(RH=(-0.42, 0.00, -0.06), W=(-22, 58, 0), RP=(-0.8, -0.6, -0.8))        # ... and held back


def sh(x, y, z, yaw=0.0, pitch=0.0, roll=0.0):
    return dict(LH=(x, y, z), WL=(yaw, pitch, roll))


THICK = {"brask": 0.18, "general": 0.22, "commodore": 0.09}                                             # from the middle of a hammer's head to its side


def block(a, b, t, u, hold=0.24, up=0.24, lean=-6.0):
    """The blow lands flat on the shield at t: the shield is turned so that the weapon lies along its face. Returns where her
    pelvis belongs then (x, z) and her heading."""
    thick = THICK.get(b.rig.name, 0.03)
    def fn(s):
        d = b.ax("weapon", (0, 0, 1), s)
        n = normalize(np.cross(d, v3(0, 1, 0)))
        n = n if n[2] > 0 else -n
        n = normalize(n + v3(0, math.sin(rad(-lean)), 0))
        n = normalize(n - d * float(n @ d))
        G = look_matrix(n)
        return b.wpt(u, s) - G @ v3(0.10, up, 0.105 + thick), G
    g, G = fn(t)
    a.pin_weapon(t, t + hold, fn, a=0.13, b=0.14, bone="shield_L")
    yaw = 18.0
    o = rot_y(rad(yaw)) @ (v3(0.20, 0, 0.35) * a.rig.k)
    return g[0] - o[0], g[2] - o[2], yaw


def planted(x, z, k, yaw=0.0, wide=0.24, gap=0.30):
    """Feet that nothing moves."""
    H = rot_y(rad(yaw))
    out = {}
    for s, sg in (("L", 1), ("R", -1)):
        p = v3(x, 0, z) + H @ (v3(sg * wide * 0.62, 0, sg * gap * 0.5) * k)
        out[f"f{s}"] = (p[0], p[2], yaw + (8 if s == "L" else -34))
        out[f"lift{s}"] = (0, 0, 0)
    return out


def at(a, u, target, pel, yaw=0.0, aim=(0.0, 0.0, 0.0)):
    """Pelvis and shield so that the point u of the shield is at target."""
    return dict(pel=pel, **a.put(u, target, pel, yaw, aim, "shield_L"))


def gate(a, t, x, target, yaw=0.0, stay=0.44):
    """The shield goes up over her head and comes down with its lower rim on target(t): she stands astride of him, z of her
    pelvis BACK behind the rim. Feet are the caller's business."""
    c = target(t)
    s = math.cos(rad(yaw))
    z = c[2] - BACK * s
    a.key(t - 0.20, "smooth", pel=(x, 0.98, z - 0.06 * s), hips=(-8, -4, 0), spine=(-10, 0, 0), chest=(-8, 0, 0), neck=(4, 0, 0), head=(8, 0, 0), **sh(0.10, 0.88, 0.22, pitch=-10), LP=(1.0, -0.3, 0.4),
          RH=(-0.34, 0.62, 0.06), W=(-30, -60, 0), RP=(-1.0, -0.2, -0.4))
    a.key(t, "in", hips=(14, 0, 0), spine=(14, 0, 0), chest=(4, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), RH=(-0.48, 0.02, -0.06), W=(-40, 40, 0), **at(a, EDGE, c, (x, 0.76, z), yaw))
    a.touch(t, EDGE, target, before=0.10, after=0.22, hard=stay, bone="shield_L", name="the rim comes down", tol=0.05)
    a.key(t + 0.10, "out", hips=(18, 0, 0), spine=(16, 0, 0), chest=(6, 0, 0), **at(a, EDGE, c, (x, 0.71, z + 0.02 * s), yaw))
    a.key(t + stay + 0.06, hips=(14, 0, 0), spine=(14, 0, 0), chest=(4, 0, 0), **at(a, EDGE, c, (x, 0.75, z), yaw))
    return z


BACK = 0.74


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: stopped, opened, rammed - and the gate closes
# ---------------------------------------------------------------------------------------------------------------------------

def boss(victim):
    T = 6.2
    a, b = Act(rig("halina"), T), Act(rig(victim), T, breath=2.0)
    k, ka = b.rig.k, a.rig.k
    q = F.BOSS[victim]
    big = k - 1.0
    tp = fr(0.77)                                   # the blow stops at the shield
    th = fr(tp + 0.52)                              # his weapon is thrown aside
    tr = fr(th + 0.30)                              # the baton in his ribs
    tu = fr(tr + 0.44)                              # the rim under his chin
    tm = fr(tu + 0.90)                              # the ram
    tg = fr(tm + 0.62)                              # he lies on his back
    ts = fr(tg + 0.90)                              # the lower rim comes down
    iron = "grip" in q                              # (an anchor: its stock passes the shield upright, and it falls well clear of him)
    b.apart = iron
    u = last_blow(b, tp, turned=0.33, back=0.10) if iron else last_blow(b, tp)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tp + 0.05, "out", W=(q["hit"][0] + 5, q["hit"][1] - 8, 0))
    for i, dz in enumerate((-0.43, -0.39)):         # he leans on it, it does not move
        b.key(tp + 0.14 + 0.13 * i, pel=(0.02 * k, 0.81, dz * k), hips=(16 + 2 * i, 13, 2), spine=(16, 11, 3), W=(q["hit"][0] + 2, q["hit"][1], 0))
    b.key(th - 0.28, shaft=b.at("shaft", th - 0.28))
    b.key(th - 0.14, shaft=(0, 0.3))
    b.hold(th - 0.12, "RH", "W", "LH", "chest", "neck", "head")
    # the arm flies out and back, his chest is open
    b.key(th + 0.10, "snap", RH=(-0.50, 0.52, 0.06), W=(-116, -34, 0), hips=(2, -16, -4), spine=(2, -14, -4), chest=(-6, -16, -4), LH=(0.34, 0.26, 0.24),
          pel=(0.03 * k, 0.84, -0.30 * k), RP=(-1.0, -0.4, -0.4), head=(-6, 14, 0))
    b.step(th + 0.02, th + 0.20, "R", 0.26 * k, 0.24 * k, 140, h=0.04)
    b.hold(tr + b.lead, "pel", "hips", "spine", "chest", "neck", "head", "LH", "RH", "W")
    # he folds round the baton
    b.key(tr + 0.13, "snap", pel=(0.10 * k, 0.78, -0.24 * k), hips=(26, 6, 10), spine=(26, 6, 12), chest=(16, 4, 8), neck=(6, 0, 0), head=(4, 0, 4), LH=(0.10, 0.02, 0.26), LP=(1.0, -0.6, 0.0),
          RH=(-0.42, 0.10, 0.20), W=(-64, 26, -70 if iron else 0))
    # he looks up, and that is a mistake
    b.key(tu - 0.03, "smooth", pel=(0.09 * k, 0.80, -0.22 * k), hips=(18, 4, 6), spine=(16, 4, 6), chest=(6, 2, 4), neck=(-10, 0, 0), head=(-20, 0, 0), LH=(0.26, 0.06, 0.22))
    b.hold(tu + b.lead * 0.5, "pel", "hips", "spine", "chest", "neck", "head", "LH", "RH", "W")
    # the head goes back, and he after it
    b.key(tu + 0.12, "snap", pel=(0.08 * k, 0.94, -0.16 * k), hips=(-10, 0, 0), spine=(-16, 0, 0), chest=(-20, 0, 0), neck=(-26, 0, 0), head=(-34, 6, 0), LH=(0.46, 0.34, 0.12), RH=(-0.50, 0.40, 0.10),
          W=(-90, -20, 0), openL=1.0)
    b.step(tu + 0.06, tu + 0.26, "L", -0.18 * k, 0.24 * k, 172, h=0.05)
    b.step(tu + 0.26, tu + 0.48, "R", 0.20 * k, 0.62 * k, 156, h=0.05)
    b.key(tu + 0.52, "out", pel=(0.02 * k, 0.84, 0.38 * k), hips=(8, 6, 0), spine=(14, 4, 0), chest=(8, 0, 0), neck=(6, 0, 0), head=(16, 0, 0), LH=(0.20, 0.46, 0.18), RH=(-0.40, 0.04, 0.08))
    b.key(tm - 0.14, pel=(0.02 * k, 0.88, 0.36 * k), hips=(4, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), LH=(0.30, 0.34, 0.30), RH=(-0.38, 0.10, 0.14))
    b.hold(tm + b.lead)
    x1, z1 = 0.02 * k, 0.40 * k + 1.45
    b.path(tm + b.lead, tg, lambda s: (x1, 0.88 + (LIE - 0.88) * s + 4 * 0.34 * s * (1 - s), 0.36 * k + (z1 - 0.36 * k) * (1 - (1 - s) ** 1.3)))
    b.key(tm + 0.11, "snap", hips=(-16, 0, 0), spine=(22, 0, 0), chest=(16, 0, 0), neck=(18, 0, 0), head=(22, 0, 0), armL=1, armR=1, legL=1, legR=1, uaL=(-84, 0, 24), faL=(-18, 0, 0),
          uaR=(-88, 0, -28), faR=(-16, 0, 0), thL=(-46, 0, 10), shL=(34, 0, 0), foL=(20, 0, 0), thR=(-34, 0, -10), shR=(30, 0, 0), foR=(24, 0, 0))
    b.key(tm + 0.34, hips=(-52, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), neck=(10, 0, 0), head=(12, 0, 0), uaL=(-104, 0, 34), uaR=(-112, 0, -38), thL=(-60, 0, 12), shL=(50, 0, 0), thR=(-44, 0, -12), shR=(46, 0, 0))
    lie_back(b, tg, x1, z1, 180, "lin", head=0, thL=(-54, 0, 10), shL=(34, 0, 0), thR=(-42, 0, -10), shR=(36, 0, 0), armL=1, armR=1, uaL=(-26, 0, 60), uaR=(-30, 0, -62), faL=(-10, 0, 0), faR=(-10, 0, 0))
    b.key(tg + 0.10, "out", pel=(x1, 0.22, z1 + 0.12), hips=(-80, 0, 0), thL=(-60, 0, 10), thR=(-50, 0, -10), neck=(-10, 0, 0), head=(-16, 0, 0))
    z2 = z1 + 0.22
    lie_back(b, tg + 0.28, x1, z2, 180, head=10, armL=0.0, armR=0.0)
    b.key(ts - 0.40, neck=(22, 0, 0), head=(26, 0, 0), chest=(10, 0, 0), LH=(0.32, 0.24, -0.30), RH=(-0.42, 0.10, -0.36), thL=(-30, 0, 8), shL=(58, 0, 0), foL=(-20, 0, 0))
    b.key(ts - 0.06, LH=(0.16, 0.50, -0.18), RH=(-0.20, 0.46, -0.20), openL=1.0, neck=(26, 0, 0), head=(18, 8, 0))
    b.hold(ts)
    b.key(ts + 0.07, "snap", pel=(x1, 0.108, z2), hips=(-84, 0, 0), spine=(14, 0, 0), chest=(18, 0, 0), neck=(20, 0, 0), head=(24, 0, 0), LH=(0.46, 0.38, -0.10), RH=(-0.50, 0.34, -0.16),
          thL=(-62, 0, 14), shL=(48, 0, 0), foL=(10, 0, 0), thR=(-48, 0, -12), shR=(36, 0, 0), foR=(10, 0, 0))
    lie_back(b, ts + 0.46, x1, z2, 180, head=-34)
    b.key(0, breath=1.0)
    b.key(ts, breath=1.0)
    b.key(ts + 0.1, breath=0.0)
    if victim == "strahl":                          # (the long end of the shaft goes round before him, not through him)
        b.key(tr + 0.13, "snap", RH=(-0.52, 0.00, 0.24), W=(-117, 12, 0))
        b.key(tu + b.lead * 0.5, RH=(-0.52, 0.00, 0.24), W=(-117, 12, 0))
        b.key(tu + 0.12, "snap", RH=(-0.50, 0.40, 0.18), W=(-126, -20, 0))
    throw_weapon(b, tu + 0.06, tu + 0.74, (1.15 * k, 0.05 * k, 0.55 * k) if not iron else (1.75 * k, 0.0, 0.10 * k), look_matrix((0.8, 0.0, 0.5)), top=0.7, turns=1.0,
                 axis=(0.3, 0.2, 0.9) if victim != "strahl" else (0.15, 1.0, 0.2))
    b.other = a
    b.solve()
    # -- Halina -----------------------------------------------------------------------------------------------------------
    xh, zh, yaw = block(a, b, tp, u, hold=0.30)
    back = 0.80 if victim in F.LONG else 0.0     # (his first swing reaches that far; she walks into the second)
    a.pose(0.0, {}, at=(xh - 0.12 * back, zh - 0.05 - back), yaw=yaw)
    a.key(0.0, **UP_ARM)
    feet = planted(xh, zh, ka, yaw)
    if back:
        a.key(0.22, pel=a.at("pel", 0.0))
        a.step(0.22, 0.46, "L", *feet["fL"], h=0.08)
        a.step(0.44, tp - 0.06, "R", *feet["fR"], h=0.07)
    else:
        a.key(tp - 0.34, **feet)
    a.key(tp - 0.30, pel=(xh, 0.90, zh - 0.02 - 0.42 * back), hips=(6, -10, 0), spine=(8, -4, 0), chest=(2, -4, 0), **sh(0.24, 0.24, 0.32, yaw=30))
    a.key(tp, "in", pel=(xh, 0.84, zh), hips=(8, -4, 0), spine=(10, 0, 0), chest=(4, 0, 0), **sh(0.22, 0.32, 0.36, yaw=40), **LOW_ARM)
    a.key(tp + 0.07, "out", pel=(xh - 0.01, 0.77, zh - 0.05), hips=(12, 0, 0), spine=(14, 2, 0), neck=(2, 0, 0), head=(4, 0, 0))
    a.key(tp + 0.34, pel=(xh, 0.76, zh - 0.02), hips=(14, 4, 0), spine=(14, 4, 0))
    # everything into the left arm: the weapon flies off
    a.key(th - 0.10, pel=(xh, 0.78, zh + 0.04), hips=(10, 12, 0), spine=(12, 8, 0), chest=(4, 6, 0), **sh(0.22, 0.32, 0.36, yaw=42))
    a.key(th + 0.08, "snap", pel=(xh - 0.02, 0.88, zh + 0.16), hips=(0, 26, 0), spine=(2, 12, 0), chest=(-4, 14, 0), **sh(0.46, 0.50, 0.24, yaw=78, pitch=-14))
    # past it with the baton, from her right
    rib = lambda t: b.pt("chest", (0.155, -0.07, 0.05), t)
    pr = rib(tr)
    xr = 0.14                                       # the longer his weapon the further to the side she stood
    zr = pr[2] - 0.93
    a.step(th + 0.02, tr - 0.03, "R", xr - 0.18, zr + 0.24, -8, h=0.06)
    a.key(tr - 0.16, "smooth", pel=((xh + xr) / 2 - 0.02, 0.86, (zh + zr) / 2 + 0.06), yaw=yaw * 0.4, hips=(6, -34, 0), spine=(6, -12, 0), chest=(0, -14, 0), RH=(-0.52, 0.34, 0.00), W=(-112, -6, 0), RP=(-1.0, -0.3, -0.5),
          **sh(0.44, 0.30, 0.16, yaw=74))
    a.key(tr, "in", pel=(xr + 0.02, 0.82, zr), yaw=0, hips=(12, 14, 0), spine=(12, 10, 0), chest=(4, 12, 0), RH=(-0.26, 0.28, 0.42), W=(28, 6, 0), RP=(-1.0, -0.4, 0.0), **sh(0.40, 0.16, 0.06, yaw=80))
    a.touch(tr, 0.74, rib, before=0.11, after=0.10, name="baton in the ribs", tol=0.05)
    a.key(tr + 0.12, "out", RH=(-0.10, 0.22, 0.36), W=(58, 14, 0), hips=(14, 26, 0))
    # down with the shield, and its rim up under his chin
    chin = lambda t: b.pt("head", (0.0, -0.045, 0.075), t)
    c = chin(tu)
    zu = c[2] - 0.62
    a.step(tr + 0.06, tu - 0.06, "L", xr + 0.16, zu + 0.24, 4, h=0.05)
    a.key(tu - 0.17, "smooth", hips=(18, 14, 0), spine=(18, 4, 0), chest=(6, 4, 0), neck=(-10, 0, 0), head=(-10, -8, 0), **at(a, RIM, c - v3(0, 0.33, 0.14), (0.02, 0.70, zu - 0.08), 0, (4, 16, 0)), **LOW_ARM)
    a.key(tu, "in", hips=(4, -8, 0), spine=(2, -4, 0), chest=(0, -6, 0), neck=(-6, 0, 0), head=(-10, 8, 0), **at(a, RIM, c, (0.0, 0.82, zu), 0, (0, 24, 0)))
    a.touch(tu, RIM, chin, before=0.13, after=0.10, bone="shield_L", name="rim under the chin", tol=0.05)
    a.key(tu + 0.15, "out", hips=(-8, -18, 0), spine=(-10, -4, 0), chest=(-8, -6, 0), **at(a, RIM, c + v3(0, 0.40, 0.10), (0.0, 0.99, zu + 0.06), 0, (0, 10, 0)))
    a.key(tu + 0.34, pel=(0.0, 0.92, zu + 0.02), hips=(0, -10, 0), spine=(0, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(-4, 4, 0), **sh(0.20, 0.50, 0.36, pitch=-20))
    # she gathers herself behind the shield, two strides, and through him
    breast = lambda t: b.pt("chest", (0.0, 0.0, 0.135), t)
    c = breast(tm)
    zm = c[2] - 0.60
    up = 0.05 if victim == "general" else 0.0
    a.step(tu + 0.16, tu + 0.34, "R", -0.20, zu - 0.36, -30, h=0.04)
    a.key(tu + 0.54, "smooth", pel=(-0.02, 0.78, zu - 0.12), hips=(18, -24, 0), spine=(16, -8, 0), chest=(4, -4, 0), neck=(-8, 10, 0), head=(-12, 18, 0), **sh(0.12, 0.26, 0.34, yaw=2, pitch=4), **LOW_ARM)
    a.step(tu + 0.48, tu + 0.68, "L", 0.12, (zu + zm) / 2 + 0.22, 0, h=0.08)
    a.step(tu + 0.66, tm - 0.04, "R", -0.12, zm - 0.08, -14, h=0.08)
    a.key(tm - 0.13, "in", pel=(-0.01, 0.81, zm - 0.30), hips=(20, -34, 0), spine=(16, -8, 0), chest=(4, -6, 0), **sh(0.12, 0.30, 0.38, pitch=2))
    a.key(tm, "lin", hips=(14, -30, 0), spine=(12, -8, 0), chest=(2, -8, 0), **at(a, FACE, c, (0.0, 0.84 + up, zm), 0, (0, 0, 0)))
    a.touch(tm, FACE, breast, before=0.12, after=0.06, bone="shield_L", name="the ram", tol=0.05)
    a.step(tm - 0.10, tm + 0.10, "L", 0.14, zm + 0.44, 2, h=0.06)
    a.key(tm + 0.14, "out", hips=(12, -26, 0), spine=(8, -6, 0), chest=(-2, -8, 0), **at(a, FACE, c + v3(0, 0.02, 0.30), (0.0, 0.82, zm + 0.22), 0, (0, -6, 0)))
    a.key(tm + 0.40, pel=(0.0, 0.88, zm + 0.20), hips=(6, -14, 0), spine=(6, 0, 0), chest=(0, 0, 0), **sh(0.20, 0.28, 0.36, yaw=6))
    # after him; the shield goes up, and the gate closes
    heart = lambda t: b.pt("chest", (0.0, 0.0, 0.13), t)
    zs, zn = heart(ts)[2] - BACK, zm + 0.20
    d = zs - zn
    a.step(tm + 0.34, tm + 0.56, "R", -0.24, zn + d * 0.36 + 0.10, -12, h=0.08)
    a.step(tm + 0.56, tm + 0.78, "L", 0.31 * k, zn + d * 0.72 + 0.10, 6, h=0.13)
    a.step(tm + 0.78, tm + 1.02, "R", -0.31 * k, zs - 0.10, -18, h=0.13)
    a.key(tm + 0.62, pel=(-0.02, 0.90, zn + d * 0.36), hips=(6, -4, 0), spine=(8, 0, 0), **sh(0.20, 0.30, 0.36))
    a.key(tm + 0.98, pel=(0.0, 0.92, zs - 0.10), hips=(4, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), **sh(0.18, 0.42, 0.34))
    a.step(tm + 1.02, ts - 0.12, "L", 0.29 * k, zs + 0.20, 8, h=0.10)
    gate(a, ts, 0.0, heart, stay=0.56)
    # up, the baton over the shoulder, and away
    t2 = ts + 1.04
    a.key(t2 - 0.18, pel=(0.0, 0.90, zs - 0.10), hips=(6, -6, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), **sh(0.26, 0.18, 0.34, yaw=20))
    a.key(t2 + 0.06, pel=(0.0, 0.95, zs - 0.16), yaw=0, hips=(0, 0, 0), spine=(2, 0, 0), chest=(-4, 0, 0), RH=(-0.22, 0.24, 0.20), W=(10, -150, 0), RP=(-0.8, -1.0, -0.2), **sh(0.32, 0.06, 0.18, yaw=58))
    a.step(ts + 0.72, ts + 0.96, "R", -0.20, zs - 0.40, -46, h=0.12)
    a.key(t2 + 0.56, "smooth", yaw=-180, **sh(0.34, -0.02, 0.10, yaw=74))
    a.step(ts + 0.98, ts + 1.22, "L", 0.02, zs - 0.50, -112, h=0.10)
    a.step(ts + 1.20, ts + 1.42, "R", 0.12, zs - 0.68, -176, h=0.06)
    a.step(ts + 1.38, ts + 1.60, "L", -0.12, zs - 1.04, -186, h=0.07)
    a.key(t2 + 0.56, pel=(0.0, 0.955, zs - 0.76))
    walk(a, ts + 1.60, zs - 1.04, -180, "R", x=0.0, sway=0.3)
    a.look_at(0.0, tu - 0.1, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.12)
    a.look_at(tu + 0.3, ts + 0.6, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.15, b=0.25)
    b.look_at(tu + 0.6, tm - 0.02, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.05)
    b.look_at(tg + 0.5, ts, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.2, b=0.05)
    return a, b, dict(parry=tp, open=th, rib=tr, rim=tu, ram=tm, thud=tg, blow=ts)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists
# ---------------------------------------------------------------------------------------------------------------------------

def mini1(victim):
    """The door in the face, and the baton after it."""
    tp = fr(0.47)
    a, b, k = F._mini("halina", victim, 2.7, tp)
    ka = a.rig.k
    tb, tc = fr(tp + 0.32), fr(tp + 0.78)
    b.key(tp + 0.06, shaft=b.at("shaft", tp + 0.06))
    b.key(tp + 0.14, shaft=(0, 0.3))
    b.hold(tp + 0.07, "RH", "W", "LH")
    b.key(tp + 0.20, "snap", RH=(-0.52, 0.34, 0.12), W=(-104, -16, 0), LH=(0.36, 0.20, 0.20), chest=(0, -10, -2), RP=(-1.0, -0.5, -0.3))
    b.hold(tb + b.lead)
    b.key(tb + 0.10, "snap", pel=(0.02, 0.88, -0.24 * k), hips=(-8, 6, 0), spine=(-14, 4, 0), chest=(-16, 4, 0), neck=(-22, 0, 0), head=(-32, 0, 0), LH=(0.44, 0.40, 0.18), RH=(-0.46, 0.34, 0.14), W=(-84, -20, 0))
    b.step(tb + 0.05, tb + 0.24, "L", -0.16, 0.02, 176, h=0.04)
    b.key(tc - 0.06, "smooth", pel=(0.02, 0.86, -0.10 * k), hips=(8, 4, 0), spine=(12, 2, 0), chest=(6, 0, 0), neck=(4, 0, 0), head=(10, 0, 0), LH=(0.22, 0.44, 0.24), RH=(-0.40, 0.06, 0.16), W=(-60, 24, 0))
    b.hold(tc + b.lead)
    b.key(tc + 0.12, "snap", hips=(-2, -22, 10), spine=(0, -20, 10), chest=(0, -22, 10), neck=(-4, -16, 16), head=(-8, -34, 18), LH=(0.48, 0.30, 0.10), RH=(-0.50, 0.20, 0.06), yaw=168, pel=(0.10, 0.90, -0.04 * k))
    b.step(tc + 0.05, tc + 0.24, "R", 0.34, 0.12, 118, h=0.05)
    b.key(tc + 0.36, yaw=104, hips=(-4, 0, 0), spine=(4, 0, 0), chest=(4, 0, 0), neck=(4, 0, 4), head=(6, -10, 6), pel=(0.16, 0.86, 0.02))
    b.step(tc + 0.22, tc + 0.40, "L", 0.14, -0.22, 100, h=0.05)
    throw_weapon(b, tc + 0.10, tc + 0.66, (0.95, 0.04, 0.55), look_matrix((0.7, 0.0, 0.7)), top=0.4, turns=1.0, axis=(0.2, 0.3, 0.9))
    te = F.fall_back(b, tc + 0.40, -0.44, 0.16, 100, 0.58, head=24)
    b.solve()
    xh, zh, yaw = block(a, b, tp, 0.5, hold=0.07, up=0.20)
    a.pose(0.0, {}, at=(xh, zh - 0.05), yaw=yaw)
    a.key(0.0, **UP_ARM)
    a.key(tp - 0.20, pel=(xh, 0.88, zh - 0.02), hips=(6, -8, 0), **sh(0.24, 0.26, 0.32, yaw=30), **planted(xh, zh, ka, yaw))
    a.key(tp, "in", pel=(xh, 0.84, zh), hips=(8, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), **sh(0.22, 0.32, 0.36, yaw=40), **LOW_ARM)
    a.key(tp + 0.06, "out", pel=(xh, 0.80, zh - 0.03))
    a.key(tp + 0.17, "snap", pel=(xh * 0.8, 0.85, zh + 0.04), hips=(2, 24, 0), spine=(4, 10, 0), chest=(0, 12, 0), **sh(0.42, 0.42, 0.26, yaw=66, pitch=-6))
    # the shield punched into his face
    face = lambda t: b.pt("head", (0.0, 0.04, 0.115), t)
    zb = face(tb)[2] - 0.105 - 0.56
    a.key(tb - 0.09, "smooth", pel=(xh * 0.5, 0.85, (zh + zb) / 2 + 0.02), yaw=yaw * 0.4, hips=(6, 16, 0), spine=(6, 6, 0), chest=(0, 8, 0), **sh(0.26, 0.46, 0.24, yaw=18, pitch=-4))
    a.step(tb - 0.20, tb - 0.02, "L", xh * 0.5 + 0.14, zb + 0.34, 2, h=0.05)
    a.key(tb, "in", pel=(0.0, 0.88, zb), yaw=0, hips=(4, -26, 0), spine=(8, -8, 0), chest=(0, -10, 0), **sh(0.10, 0.52, 0.52, pitch=-4))
    a.touch(tb, (0.08, 0.26, 0.105), face, before=0.12, after=0.08, bone="shield_L", name="the door in the face", tol=0.05)
    a.key(tb + 0.09, "out", pel=(0.0, 0.88, zb + 0.06), **sh(0.10, 0.52, 0.56, pitch=-6))
    # and the baton from her right
    side = lambda t: b.pt("head", (0.095, 0.05, 0.02), t)
    zc = side(tc)[2] - 0.98
    a.step(tb + 0.06, tc - 0.12, "R", -0.22, zc + 0.10, -10, h=0.06)
    a.key(tc - 0.17, "smooth", pel=(-0.04, 0.90, zc - 0.14), hips=(2, -38, 0), spine=(2, -12, 0), chest=(-2, -16, 0), RH=(-0.50, 0.62, -0.04), W=(-118, -18, 0), RP=(-1.0, -0.2, -0.4), **sh(0.40, 0.28, 0.20, yaw=64))
    a.key(tc, "in", pel=(0.0, 0.88, zc), hips=(8, 16, 0), spine=(8, 10, 0), chest=(2, 14, 0), RH=(-0.22, 0.56, 0.42), W=(26, -4, 0), RP=(-1.0, -0.3, 0.0), **sh(0.42, 0.18, 0.02, yaw=88))
    a.touch(tc, 0.76, side, before=0.10, after=0.10, name="the baton", tol=0.05)
    a.key(tc + 0.14, "out", pel=(0.02, 0.84, zc + 0.10), hips=(12, 34, 0), spine=(10, 14, 0), chest=(4, 16, 0), RH=(0.10, 0.40, 0.36), W=(96, 14, 0), RP=(-0.8, -0.6, 0.2))
    a.step(tc - 0.02, tc + 0.20, "L", 0.22, zc + 0.44, 12, h=0.05)
    a.key(tc + 0.50, "smooth", pel=(0.0, 0.88, zc + 0.12), hips=(4, 6, 0), spine=(4, 0, 0), chest=(0, 0, 0), RH=(-0.30, 0.10, 0.20), W=(14, 20, 0), RP=(-0.8, -1.0, -0.4), **ASIDE)
    a.hold(tc + 0.90)
    a.key(2.7, pel=(0.0, 0.93, zc + 0.10), hips=(0, -14, 0), spine=(4, -4, 0), chest=(0, -4, 0), **ASIDE, **UP_ARM)
    a.look_at(0.0, tc + 0.2, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.2)
    return a, b, dict(parry=tp, bash=tb, blow=tc, thud=te)


def mini2(victim):
    """He charges; she goes in under him, heaves him over herself, turns round and closes the gate."""
    a, b, k = F._mini("halina", victim, 2.8, 0.62)
    ka = a.rig.k
    t1 = fr(0.52)                                   # the shield is under him
    tg = fr(1.20)                                   # he lies behind her
    ti = fr(1.93)
    # -- over the shield ----------------------------------------------------------------------------------------------------
    b.hold(t1 + b.lead)
    p0 = b.at("pel", t1)
    zl = -2.55
    b.path(t1 + b.lead, tg, lambda s: (p0[0] * (1 - s), p0[1] + (LIE - p0[1]) * s + 4 * 1.02 * s * (1 - s), p0[2] + (zl - p0[2]) * s))
    b.key(t1 + 0.10, "out", hips=(56, 0, 0), spine=(20, 0, 0), chest=(8, 0, 0), neck=(-6, 0, 0), head=(-10, 0, 0), legL=1, legR=1, armL=1, uaL=(-70, 0, 30), faL=(-30, 0, 0), uaR=(-60, 0, -40), faR=(-30, 0, 0),
          thL=(-20, 0, 10), shL=(50, 0, 0), foL=(20, 0, 0), thR=(6, 0, -10), shR=(40, 0, 0), foR=(30, 0, 0))
    b.key((t1 + tg) / 2, "lin", hips=(168, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), neck=(6, 0, 0), head=(6, 0, 0), uaL=(-120, 0, 40), uaR=(-130, 0, -46), thL=(-46, 0, 14), shL=(64, 0, 0), thR=(-20, 0, -14), shR=(70, 0, 0))
    b.key(t1 + 0.04, armR=0)                        # (the sabre is still in his fist)
    b.key(t1 + 0.26, "smooth", armR=1)
    lie = dict(hips=(272, 0, 0))
    lie_back(b, tg, 0.0, zl, 180, "lin", head=0, thL=(-50, 0, 10), shL=(34, 0, 0), thR=(-36, 0, -10), shR=(36, 0, 0), armL=1, armR=1, uaL=(-30, 0, 58), uaR=(-34, 0, -62), faL=(-10, 0, 0), faR=(-10, 0, 0), **lie)
    b.key(tg + 0.09, "out", pel=(0.0, 0.20, zl - 0.06), hips=(278, 0, 0), neck=(-8, 0, 0), head=(-14, 0, 0), thL=(-58, 0, 10), thR=(-44, 0, -10))
    lie_back(b, tg + 0.26, 0.0, zl - 0.12, 180, head=0, armL=0.0, armR=0.0, **lie)
    b.key(ti - 0.16, neck=(20, 0, 0), head=(16, 20, 0), LH=(0.24, 0.46, -0.24), RH=(-0.30, 0.40, -0.26))
    b.hold(ti + 0.01)
    b.key(ti + 0.08, "snap", spine=(14, 0, 0), chest=(16, 0, 0), neck=(16, 0, 0), head=(20, 8, 0), LH=(0.48, 0.30, -0.10), RH=(-0.50, 0.28, -0.12), thL=(-56, 0, 12), shL=(52, 0, 0), thR=(-40, 0, -10), shR=(40, 0, 0))
    lie_back(b, ti + 0.44, 0.0, zl - 0.12, 180, head=-30, **lie)
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    throw_weapon(b, t1 + 0.10, tg - 0.06, (1.30, 0.04, -0.30), look_matrix((0.5, 0.0, 0.85)), top=1.3, turns=-1.0, axis=(0.3, 0.2, 0.9))
    b.solve()
    # -- Halina -----------------------------------------------------------------------------------------------------------
    belly = lambda t: b.pt("hips", (0.0, 0.04, 0.13), t)
    z1 = belly(t1)[2] - 0.105 - 0.40
    a.pose(0.0, {}, at=(0.0, z1 - 0.62), yaw=0)
    a.key(0.0, **UP_ARM)
    a.key(0.14, pel=(0.0, 0.80, z1 - 0.62), hips=(16, -20, 0), spine=(14, -6, 0), **sh(0.18, 0.12, 0.28, pitch=4))
    a.step(0.10, 0.30, "L", 0.14, z1 + 0.06, 2, h=0.07)
    a.step(0.28, t1 - 0.02, "R", -0.20, z1 - 0.16, -20, h=0.06)
    a.key(t1 - 0.12, "in", pel=(0.0, 0.62, z1 - 0.16), hips=(34, -14, 0), spine=(28, -4, 0), chest=(8, 0, 0), neck=(-12, 0, 0), head=(-14, 6, 0), **sh(0.16, 0.10, 0.36, pitch=-10), **LOW_ARM)
    a.key(t1, "lin", pel=(0.0, 0.58, z1), hips=(32, -10, 0), spine=(26, -4, 0), chest=(8, 0, 0), **sh(0.14, 0.16, 0.44, pitch=-26))
    a.touch(t1, FACE, belly, before=0.12, after=0.05, bone="shield_L", name="under him", tol=0.05)
    # up with everything: he rolls over the shield
    a.key(t1 + 0.16, "smooth", pel=(0.0, 0.78, z1 + 0.04), hips=(4, 0, 0), spine=(2, 0, 0), chest=(-4, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), **sh(0.12, 0.70, 0.26, pitch=-74), LP=(1.0, -0.4, 0.3))
    a.key(t1 + 0.34, "smooth", pel=(0.0, 0.92, z1 - 0.02), hips=(-14, 0, 0), spine=(-12, 0, 0), chest=(-12, 0, 0), neck=(-8, 0, 0), head=(-14, 0, 0), **sh(0.14, 0.88, -0.02, pitch=-112))
    # round, and down on him
    heart = lambda t: b.pt("chest", (0.0, 0.0, 0.13), t)
    zs = heart(ti)[2] + BACK
    a.key(t1 + 0.38, yaw=0)
    a.key(tg + 0.12, "smooth", yaw=180)
    a.step(t1 + 0.36, t1 + 0.56, "R", -0.02, z1 - 0.46, 110, h=0.06)
    a.step(t1 + 0.54, tg + 0.08, "L", -0.20, z1 - 0.40, 184, h=0.06)
    a.key(tg, pel=(-0.04, 0.88, z1 - 0.30), hips=(4, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), **sh(0.24, 0.34, 0.34, pitch=-10), LP=(0.55, -1.0, -0.4))
    a.step(tg + 0.06, tg + 0.28, "R", 0.28, zs + 0.14, 162, h=0.08)
    a.step(tg + 0.26, ti - 0.10, "L", -0.28, zs - 0.16, 188, h=0.10)
    gate(a, ti, 0.0, heart, 180, stay=0.44)
    a.key(2.8, pel=(0.0, 0.90, zs + 0.08), hips=(4, -8, 0), spine=(4, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(6, 0, 0), **ASIDE, **UP_ARM)
    a.look_at(0.0, t1 - 0.05, lambda t: b.pt("chest", (0, 0.1, 0), t), b=0.12)
    a.look_at(tg, ti + 0.4, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.2, b=0.3)
    return a, b, dict(heave=t1, thud=tg, blow=ti)


# ---------------------------------------------------------------------------------------------------------------------------
# A rider, and the armoured car
# ---------------------------------------------------------------------------------------------------------------------------

def rider():
    """The baton round his neck, down with him, and the rim."""
    a, b, ev, chest = F.thrown("halina")
    th, tg, ti, T = ev["hook"], ev["thud"], ev["blow"], a.length
    ka = a.rig.k
    nk = lambda t: b.pt("neck", (0.0, 0.05, -0.08), t)
    x0, z0 = nk(th)[0] - 0.12, nk(th)[2] - 0.92
    c = chest(ti)
    a.pose(0.0, {}, at=(x0, z0 - 0.55), yaw=0)
    a.key(0.0, **UP_ARM)
    a.step(0.06, 0.30, "R", x0 - 0.12, z0 - 0.30, -18, h=0.08)
    a.step(0.28, 0.50, "L", x0 + 0.16, z0 + 0.20, 2, h=0.08)
    a.key(th - 0.18, "smooth", pel=(x0, 0.94, z0 - 0.14), hips=(-4, -26, 0), spine=(-4, -8, 0), chest=(-4, -10, 0), RH=(-0.46, 0.72, 0.10), W=(-60, -44, 0), RP=(-1.0, -0.3, -0.2), **sh(0.28, 0.20, 0.30, yaw=30))
    a.key(th, "in", pel=(x0, 1.0, z0), hips=(-4, 4, 0), spine=(-6, 2, 0), chest=(-8, 6, 0), neck=(-8, 0, 0), head=(-12, 0, 0), RH=(-0.16, 0.86, 0.34), W=(8, -34, 0), RP=(-1.0, -0.2, 0.0))
    a.touch(th, 0.72, nk, before=0.12, after=0.20, hard=0.05, name="round his neck", tol=0.05)
    a.key(th + 0.22, "smooth", pel=(x0 - 0.04, 0.84, z0 - 0.36), hips=(10, 16, 0), spine=(8, 6, 0), chest=(2, 4, 0), neck=(0, 0, 0), head=(0, 0, 0), RH=(-0.20, 0.20, 0.26), W=(10, 14, 0), **sh(0.34, 0.12, 0.18, yaw=50))
    a.step(th + 0.04, th + 0.24, "R", x0 - 0.28, z0 - 0.76, -30, h=0.05)
    zs = c[2] - BACK
    a.step(th + 0.26, th + 0.48, "L", c[0] + 0.24, zs + 0.02, 0, h=0.06)
    a.step(tg - 0.02, tg + 0.22, "R", c[0] - 0.26, zs - 0.16, -24, h=0.06)
    a.key(tg + 0.06, "smooth", pel=(c[0] * 0.7, 0.86, zs - 0.14), hips=(10, -4, 0), spine=(10, 0, 0), chest=(0, 0, 0), RH=(-0.44, 0.02, 0.00), W=(-26, 50, 0), **sh(0.22, 0.22, 0.34))
    a.step(ti - 0.24, ti - 0.06, "L", c[0] + 0.27, zs + 0.16, 6, h=0.06)
    gate(a, ti, c[0], chest, stay=0.44)
    a.key(T, pel=(c[0], 0.92, zs - 0.06), hips=(2, -10, 0), spine=(4, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), **ASIDE, **UP_ARM)
    a.look_at(0.0, ti + 0.3, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    return a, b, ev


CALM = dict(RH=(-0.40, 0.02, 0.02), W=(-24, 48, 0), armL=0, **sh(0.30, 0.10, 0.20, yaw=44))


def hatch(a, s):
    """The lower rim of the shield, once. Returns when the lid flies."""
    x, z = s.x, s.zb - 0.16
    lid = s.hat + v3(0, 0.10, -0.04)
    a.item(0.0, "weapon", True)
    a.key(s.t2 + 0.26, pel=(x, s.h0, z), hips=(4, -6, 0), spine=(4, 0, 0), chest=(0, 0, 0), **sh(0.20, 0.40, 0.36))
    a.key(s.tb - 0.18, "smooth", pel=(x, s.h0 + 0.03, z), hips=(-8, -4, 0), spine=(-10, 0, 0), chest=(-8, 0, 0), neck=(4, 0, 0), head=(8, 0, 0), **sh(0.10, 0.86, 0.22, pitch=-10), LP=(1.0, -0.3, 0.4),
          RH=(-0.36, 0.60, 0.04), W=(-30, -60, 0), RP=(-1.0, -0.2, -0.4))
    low = (F.DECK + 0.70 * s.k) / s.k
    a.key(s.tb, "in", hips=(22, 0, 0), spine=(18, 0, 0), chest=(6, 0, 0), neck=(-4, 0, 0), head=(-4, 0, 0), **at(a, EDGE, lid, (x, low, z), 0), RH=(-0.48, 0.02, -0.06), W=(-40, 40, 0))
    a.touch(s.tb, EDGE, lambda t: lid, before=0.10, after=0.16, hard=0.08, bone="shield_L", name="the lid", tol=0.05)
    a.key(s.tb + 0.30, "smooth", pel=(x, low + 0.08, z), hips=(14, 0, 0), spine=(14, 0, 0), chest=(4, 0, 0), **sh(0.34, 0.20, 0.22, yaw=56), LP=(0.55, -1.0, -0.4),
          RH=(-0.40, -0.04, 0.02), W=(-24, 60, 0), RP=(-0.8, -0.8, -0.6))
    return s.tb + 0.02


def throw(a, s):
    """The baton goes to her belt, the charge comes from there: her left arm has the shield."""
    a.item(s.topen + 0.30, "weapon", False)
    a.key(s.topen + 0.28, RH=(-0.26, -0.08, -0.04), RP=(-0.8, -0.6, -1.0), hips=(6, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0))
    a.key(s.tt - 0.22, "smooth", RH=(-0.36, 0.52, -0.02), RP=(-1.0, -0.2, -0.3), pel=(s.x, s.h0 - 0.02, s.z1 - 0.04), hips=(-2, -16, 0), spine=(-2, -8, 0), neck=(6, 0, 0), head=(8, 0, 0))
    a.key(s.tt, "in", RH=(-0.14, 0.20, 0.58), RP=(-0.8, -0.8, -0.2), pel=(s.x, s.h0 - 0.10, s.z1 + 0.04), hips=(14, 10, 0), spine=(16, 8, 0), chest=(6, 4, 0))
    a.key(s.tt + 0.14, "out", RH=(-0.14, 0.02, 0.50))


def leave(a, s):
    """Backwards off the tail, and down behind the shield: the blast breaks on it. Returns when she leaps, lands, and it goes up."""
    x, k, D = s.x, s.k, F.DECK
    tj, tl = s.tt + 0.44, s.tt + 0.98
    te = fr(tl + 0.26)
    zl = -5.55
    a.key(s.tt + 0.12, yaw=0)
    a.key(s.tt + 0.30, pel=(x, s.h0 - 0.10, s.z1 - 0.24), hips=(10, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), RH=(-0.44, 0.10, 0.02), RP=(-0.8, -0.8, -0.6), **sh(0.22, 0.24, 0.34, yaw=8))
    a.step(s.tt + 0.14, s.tt + 0.30, "R", x - 0.14, s.z1 - 0.62, -10, h=D + 0.06)
    a.step(s.tt + 0.28, tj - 0.02, "L", x + 0.12, s.z1 - 0.56, 4, h=D + 0.06)
    for t, f in ((s.tt + 0.14, "R"), (s.tt + 0.30, "R"), (s.tt + 0.28, "L"), (tj - 0.02, "L")):
        a.key(t, **{f"lift{f}": (D, 0, 0)})
    a.key(tj, pel=(x, s.h0 - 0.06, s.z1 - 0.62), hips=(4, 0, 0), spine=(6, 0, 0), liftR=(D, 24, 0), liftL=(D, 20, 0))
    z0 = s.z1 - 0.62
    a.path(tj, tl, lambda u: (x, s.h0 - 0.06 + (0.62 - s.h0 + 0.06) * u + 4 * 0.52 * u * (1 - u), z0 + (zl - z0) * u))
    a.key(tj + 0.02, legL=0, legR=0)
    a.key(tj + 0.12, legL=1, legR=1, thL=(-56, 0, 10), shL=(70, 0, 0), foL=(20, 0, 0), thR=(-24, 0, -10), shR=(66, 0, 0), foR=(24, 0, 0), hips=(10, 0, 0), RH=(-0.60, 0.40, 0.02), **sh(0.20, 0.34, 0.36))
    a.key(tl - 0.12, thL=(-46, 0, 12), shL=(40, 0, 0), foL=(4, 0, 0), thR=(-10, 0, -12), shR=(40, 0, 0), foR=(20, 0, 0))
    f, l = F.knee_foot(a, x - 0.16 * k, zl - 0.10, 0)
    a.key(tl - 0.04, fL=(x + 0.17 * k, zl + 0.30 * k, 6), liftL=(0, 0, 0), fR=(x - 0.20, zl - 0.30, -20), liftR=(0, 20, 0))
    a.key(tl, legL=0, legR=0)
    # down on one knee, the whole of her behind it
    stand = v3(x + 0.03, 0.0, zl + 0.60)                      # where the rim stands on the ground
    low = lambda dz=0.0, lean=0.0: at(a, EDGE, stand, (x, 0.50, zl + dz), 0, (0, lean, 0))
    kneel(a, tl + 0.16, x, zl, 0, "R", h=0.50, e="out", hips=(8, -6, 0), spine=(16, 0, 0), chest=(12, 0, 0), neck=(16, 0, 0), head=(22, 0, 0), RH=(0.02, 0.22, 0.40), RP=(-1.0, -0.4, 0.0), **{**low(), "pel": (x, 0.50, zl)})
    a.key(te, hips=(10, -6, 0), spine=(18, 0, 0), **low())
    a.key(te + 0.09, "out", hips=(2, -6, 0), spine=(12, 0, 0), chest=(12, 0, 0), neck=(20, 0, 0), head=(28, 0, 0), **low(-0.10, -9.0))
    a.key(te + 0.62, "smooth", hips=(8, -6, 0), spine=(14, 0, 0), chest=(8, 0, 0), neck=(6, 0, 0), head=(6, 0, 0), **low(-0.04))
    # she looks over the rim, gets up, takes the baton from her belt
    a.key(te + 1.02, "smooth", pel=(x, 0.86, zl - 0.02), hips=(6, -10, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(-4, 0, 0), head=(-6, 6, 0), RH=(-0.26, -0.06, -0.02), RP=(-0.8, -0.6, -1.0), **sh(0.26, 0.16, 0.32, yaw=22))
    a.step(te + 0.70, te + 1.00, "R", x - 0.18, zl - 0.26, -28, h=0.05)
    a.item(te + 1.02, "weapon", True)
    a.key(a.length - 0.5, pel=(x, 0.94, zl - 0.02), hips=(0, -14, 0), spine=(4, -4, 0), chest=(0, -4, 0), **ASIDE, **UP_ARM)
    a.look_at(te + 0.55, a.length, lambda t: v3(0, 1.9, -1.0), a=0.3, b=0.0)
    return tj, tl, te


# ---------------------------------------------------------------------------------------------------------------------------
# How they are filmed
# ---------------------------------------------------------------------------------------------------------------------------

def film_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, th, tr, tu, tm, tg, ts = (m[n] for n in ("parry", "open", "rib", "rim", "ram", "thud", "blow"))
    lie = b.pt("hips", (0, 0, 0), ts)
    g = 4.0 * max(0.0, k - 1.2)
    # behind her shield: it comes down on it
    f.shot(0.0, tp + 0.36, ((-1.35, 1.35, -3.65), (-1.15 - 0.3 * g, 1.28, -3.30 - 0.3 * g)), f.mix(f.B("head"), f.A("head"), 0.42), (42, 38), "")
    # from the side: opened, the baton
    f.shot(tp + 0.36, tr + 0.20, ((-2.55, 0.75, -1.65), (-2.25, 0.70, -1.30)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (48, 45), "")
    # low on the other side: the rim comes up
    f.shot(tr + 0.20, tu + 0.52, ((1.95, 0.42, -1.75), (2.20, 0.46, -1.45)), f.mix(f.A("chest", r=0.25), f.B("head", r=0.3), 0.55), (46, 42), "b")
    # he looks up, and it is a door that comes
    f.shot(tu + 0.52, tm + 0.12, (v3(-0.78 * k, 1.38 * k, 0.62 * k), v3(-0.92 * k, 1.42 * k, 0.72 * k)), f.mix(f.A("head", r=0.3), f.B("chest", r=0.3), 0.30), (54, 50), "a")
    # he flies
    f.shot(tm + 0.12, tg + 0.18, ((-2.75, 0.30, 0.45), (-3.05, 0.28, 1.05)), f.mix(f.B("chest", r=0.25), f.A("chest", r=0.3), 0.30), (56, 52), "b")
    # beside his head: the gate
    r = max(0.0, k - 1.2)
    f.shot(tg + 0.18, ts - 0.05, (v3(-0.62 - 1.6 * r, 0.30 + 0.5 * r, lie[2] + 1.85 + 2.4 * r), v3(-0.52 - r, 0.32 + 0.5 * r, lie[2] + 1.62 + 2.4 * r)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.24), (60, 56), "a")
    f.shot(ts - 0.05, ts + 0.88, ((-2.95, 0.60, lie[2] - 0.35), (-3.20, 0.72, lie[2] - 0.50)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.42), (45, 47), "", hand=1.5)
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(ts + 0.88, f.T, (v3(-0.62, 0.50, e[2] - 2.05), v3(-0.72, 0.56, e[2] - 2.65)), f.mix(f.A("chest", (0, 0.1, 0), 0.4), f.B("chest", r=0.4), 0.08), (38, 36), "a", blur=1.0)
    f.flow(1.16, (tp, 0.24, 0.08, 0.06, 0.14), (tr, 0.40, 0.07, 0.03, 0.12), (tu, 0.24, 0.09, 0.05, 0.14), (tm, 0.22, 0.10, 0.05, 0.12), (ts - 0.18, 0.55, 0.12, 0.05, 0.08), (ts, 0.18, 0.05, 0.05, 0.22))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp, "shield", a.pt("shield_L", v3(FACE) / a.rig.k, tp), (0.4, 0.5, 0.6), 1.0, 0.07)
    f.ev(tp + 0.16, "effort_b", f.eB(tp + 0.2)).ev(th - 0.06, "effort_a", f.eA(th)).ev(th + 0.02, "scrape", a.pt("shield_L", (0.1, 0.2, 0.1), th), (0.7, 0.6, 0.2), 0.8)
    f.ev(tr - 0.12, "swing_a", a.wpt(0.7, tr - 0.1), power=0.8).ev(tr, "bash", b.pt("chest", (0.15, -0.07, 0.05), tr), (1, 0.1, 0.3), 0.8, 0.04).ev(tr + 0.04, "pain_b", f.eB(tr))
    f.ev(tu - 0.12, "swing_s", a.pt("shield_L", (0, 0.5, 0), tu - 0.1)).ev(tu, "ram", b.pt("head", (0, -0.03, 0.09), tu), (0, 1.0, 0.4), 0.9, 0.06)
    f.ev(tm - 0.16, "shout_a", f.eA(tm)).ev(tm, "ram", b.pt("chest", (0, 0.05, 0.13), tm), (0, 0.3, 1.0), 1.0, 0.08).ev(tm + 0.05, "ko_b", f.eB(tm)).ev(min(tu + 0.76, f.T), "clang", b.pt("weapon", (0, 0, 0.3), tu + 0.76))
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.3).ev(ts - 0.42, "effort_a", f.eA(ts - 0.4)).ev(ts - 0.14, "swing_s", a.pt("shield_L", (0, 0, 0), ts - 0.1), power=1.2)
    f.ev(ts, "gate", b.pt("chest", (0, 0.0, 0.12), ts), (0, 1, 0), 1.0, 0.10)
    f.steps(ts + 0.9)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(tp, "b", "angry", tr - tp).face(tr, "b", "pain", 1.2).face(tm, "b", "pain", ts - tm + 0.12).face(ts + 0.12, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", tm - 0.2).face(tm - 0.18, "a", "shout", 0.5).face(tm + 0.3, "a", "angry", ts - tm - 0.75).face(ts - 0.42, "a", "shout", 0.55).face(ts + 0.15, "a", "angry", 1.0)


def film_mini1(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tp, tb, tc, te = m["parry"], m["bash"], m["blow"], m["thud"]
    f.shot(0.0, tb - 0.06, ((-2.05, 1.30, -2.60), (-1.90, 1.25, -2.35)), f.mix(f.B("head"), f.A("head"), 0.45), (44, 41), "")
    f.shot(tb - 0.06, tc - 0.14, ((2.05, 1.05, -0.95), (1.90, 1.10, -0.75)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.55), (44, 42), "b")
    f.shot(tc - 0.14, tc + 0.42, ((-1.95, 0.62, -1.35), (-1.80, 0.60, -1.05)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.55), (48, 45), "")
    f.shot(tc + 0.42, f.T, ((-1.55, 0.34, 1.05), (-1.32, 0.42, 0.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.18), (42, 38), "a", blur=0.9)
    f.flow(1.12, (tp, 0.32, 0.07, 0.02, 0.08), (tb, 0.24, 0.08, 0.04, 0.12), (tc, 0.16, 0.12, 0.05, 0.20))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "shield", b.wpt(0.5, tp), (0.4, 0.5, 0.6), 0.9, 0.04).ev(tb - 0.10, "swing_s", a.pt("shield_L", (0, 0, 0), tb - 0.1)).ev(tb - 0.08, "effort_a", f.eA(tb))
    f.ev(tb, "ram", b.pt("head", (0, 0.03, 0.12), tb), (0, 0.2, 1), 0.8, 0.06).ev(tb + 0.03, "pain_b", f.eB(tb)).ev(tc - 0.12, "swing_a", a.wpt(0.7, tc - 0.1), power=1.0).ev(tc - 0.14, "shout_a", f.eA(tc))
    f.ev(tc, "smash", b.pt("head", (0.09, 0.05, 0.02), tc), (1, 0.3, 0.2), 0.9, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(te, "thud", b.pt("chest", (0, 0, 0), te) * v3(1, 0, 1))
    _faces(f, tc, tc + 0.6, 0.2)


def film_mini2(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    t1, tg, ti = m["heave"], m["thud"], m["blow"]
    f.shot(0.0, t1 + 0.06, ((-2.45, 0.62, -1.75), (-2.25, 0.50, -1.35)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (48, 45), "")
    f.shot(t1 + 0.06, tg + 0.16, ((3.15, 0.42, -1.35), (3.05, 0.36, -1.65)), f.mix(f.A("chest", r=0.3), f.B("hips", r=0.25), 0.5), (56, 52), "b", keep="")
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(tg + 0.16, f.T, (v3(1.62, 0.36, c[2] - 1.02), v3(1.40, 0.44, c[2] - 0.86)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.25), (48, 43), "a", blur=0.8)
    f.flow(1.14, (t1, 0.30, 0.08, 0.05, 0.14), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(t1 - 0.2, "swing_b", b.wpt(0.6, t1 - 0.1)).ev(t1 - 0.06, "effort_a", f.eA(t1)).ev(t1, "ram", b.pt("hips", (0, 0.04, 0.12), t1), (0, 1, -0.3), 0.9, 0.06).ev(t1 + 0.05, "pain_b", f.eB(t1))
    f.ev(t1 + 0.10, "swing_s", a.pt("shield_L", (0, 0, 0), t1 + 0.1)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.2).ev(min(tg + 0.12, f.T), "clang", b.pt("weapon", (0, 0, 0.3), tg + 0.12))
    f.ev(ti - 0.14, "swing_s", a.pt("shield_L", (0, 0, 0), ti - 0.1), power=1.2).ev(ti - 0.18, "shout_a", f.eA(ti)).ev(ti, "gate", b.pt("chest", (0, 0, 0.12), ti), (0, 1, 0), 0.8, 0.09).ev(ti + 0.03, "ko_b", f.eB(ti))
    _faces(f, ti, ti + 0.15, 0.2)


def film_rider(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    th, tg, ti = m["hook"], m["thud"], m["blow"]
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(0.0, th + 0.24, ((2.75, 1.05, -3.35), (2.45, 1.05, -2.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.62), (50, 46), "b")
    f.shot(th + 0.24, tg + 0.22, ((-3.05, 0.45, -3.15), (-2.95, 0.38, -2.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.5), (52, 52), "b", keep="ab")
    f.shot(tg + 0.22, f.T, (v3(c[0] - 0.95, 0.36, c[2] + 1.35), v3(c[0] - 0.80, 0.44, c[2] + 1.10)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.25), (48, 43), "a", blur=0.8)
    f.flow(1.14, (th, 0.28, 0.08, 0.03, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(th - 0.14, "swing_a", a.wpt(0.7, th - 0.1)).ev(th - 0.12, "effort_a", f.eA(th)).ev(th, "bash", b.pt("neck", (0, 0.05, -0.05), th), (0, 0.3, -1), 0.8, 0.06).ev(th + 0.03, "pain_b", f.eB(th)).ev(m["bolt"], "bolt")
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(ti - 0.14, "swing_s", a.pt("shield_L", (0, 0, 0), ti - 0.1), power=1.2).ev(ti - 0.18, "shout_a", f.eA(ti))
    f.ev(ti, "gate", b.pt("chest", (0.02, 0.0, 0.12), ti), (0, 1, 0), 0.8, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    _faces(f, ti, ti + 0.3, 0.0)


def film_car(f, k):
    a, m = f.a, f.m
    tj, t1, t2, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "roof", "hatch", "open", "charge", "off", "land", "boom"))
    hat = v3(-0.5, 2.4, -1.4)
    f.shot(0.0, t2 - 0.02, ((-3.15, 0.55, -6.65), (-3.35, 1.05, -5.35)), f.A("chest", r=0.3), (50, 46), "a")
    f.shot(t2 - 0.02, topen + 0.16, ((2.15, 3.30, -3.35), (1.75, 3.05, -2.95)), f.mix(f.A("chest", r=0.3), lambda t: hat, 0.35), (50, 44), "a")
    f.shot(topen + 0.16, tt + 0.16, ((-2.45, 2.78, -0.55), (-2.20, 2.80, -0.70)), f.mix(f.A("head", r=0.3), lambda t: hat, 0.38), (46, 42), "a")
    # backwards off the car, down behind the shield
    e = a.pt("hips", (0, 0, 0), te)
    f.shot(tt + 0.16, tl + 0.06, (v3(2.75, 0.62, -7.55), v3(2.45, 0.60, -7.75)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.20), (50, 46), "a")
    f.shot(tl + 0.06, te + 0.66, (v3(e[0] + 0.95, 0.72, e[2] - 1.95), v3(e[0] + 0.86, 0.80, e[2] - 1.80)), f.mix(f.A("chest", r=0.35), lambda t: v3(0, 1.9, -2.0), 0.24), (52, 49), "a", hand=1.6, blur=0.5)
    # her eyes come up over the rim, the fire on her face
    f.shot(te + 0.66, f.T, (v3(e[0] - 0.62, 0.92, e[2] + 1.95), v3(e[0] - 0.50, 1.06, e[2] + 1.70)), f.mix(f.A("head", r=0.35), f.A("chest", r=0.4), 0.35), (40, 36), "a", blur=0.9)
    f.flow(1.18, (t1 - 0.12, 0.75, 0.1, 0.06, 0.1), (tb, 0.30, 0.08, 0.03, 0.12), (toff + 0.28, 0.50, 0.14, 0.12, 0.12), (te, 0.18, 0.06, 0.12, 0.34))
    f.ev(tj, "effort_a", f.eA(tj)).ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t2, "roof", a.pt("foot_L", (0, 0, 0), t2), power=1.0).ev(tb - 0.14, "shout_a", f.eA(tb))
    f.ev(tb - 0.12, "swing_s", a.pt("shield_L", (0, 0, 0), tb - 0.1), power=1.0).ev(tb, "hatch", hat, (0, 1, 0), 1.0, 0.06).ev(topen, "open", hat, (0.2, 1, 0.5))
    hand = lambda t: a.pt("hand_R", (0, -0.09, 0), t)
    f.ev(topen + 0.32, "take", hand(topen + 0.3), (-1, 0, 0)).ev(tt + 0.08, "throw", hand(tt + 0.08), hat - hand(tt + 0.08))
    f.ev(toff - 0.02, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.6).ev(toff, "effort_a", f.eA(toff)).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2)
    f.ev(te, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0).ev(te + 0.05, "shield", a.pt("shield_L", v3(FACE) / a.rig.k, te), (0, 0.2, 1), 1.0, 0.0)
    f.steps(0.0, tj + 0.02)
    f.face(0.0, "a", "angry", tb - 0.2).face(tb - 0.2, "a", "shout", 0.45).face(tb + 0.3, "a", "angry", te - tb - 0.3).face(te, "a", "pain", 0.45).face(te + 0.6, "a", "angry", 1.4)
