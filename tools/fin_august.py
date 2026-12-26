"""The finishers of the Fire Chief (August Brand): tools, not weapons - hook, pry, chop, water. See gen_finishers.py (OWN) for what
a module like this holds, finisher_rig.py for the channels and finisher_shots.py for the films.

His axe: the haft runs from the iron cap at -0.45 m to 0.91, the blade sits at 0.72 .. 0.95 and cuts towards the weapon's -Y (roll
0: edge down, 180: up, 90: to his left), the pick is opposite. The nozzle hangs behind his left shoulder at the tank (bone nozzle);
his left hand takes it from there (weapon_L), and the water leaves it along its +Z.
"""
import math

import gen_finishers as F
from finisher_rig import FPS, Act, Track, euler_of, look_matrix, rad, sstep
from gen_finishers import drop_weapon, fr, kneel, last_blow, lie_back, rig, throw_weapon, walk
from glb import euler_deg, rot_x, rot_y, v3

EDGE, BEARD = (0.0, -0.205, 0.834), (0.0, -0.085, 0.765)      # of the blade: its middle, the notch behind it
BUTT = -0.445
SHOULDERED = dict(RH=(-0.396, 0.473, 0.213), W=(-28, -148, 90), RP=(-0.55, -1.0, -0.45))        # the axe on his right shoulder, as he stands and waits
LOW = dict(LH=(0.38, 0.02, 0.14), WL=(18, 46, 0), LP=(0.8, -1.0, -0.5))                          # the nozzle at his side
HANGING = dict(LH=(0.31, -0.06, 0.09), LP=(0.45, -1.0, -0.6))                                   # the empty hand
BELLY = {"brask": 0.185, "general": 0.185, "commodore": 0.20, "strahl": 0.155}                                                     # how far the belly stands out
SHOULDER = {"brask": 0.195, "general": 0.205, "commodore": 0.20}                                                  # ... and how far from the neck he can be hit


def begin(a, x, z, yaw=0.0, nozzle=False):
    """He stands there with the axe on his shoulder; the nozzle at the tank or already in his hand."""
    a.auto_edge = False                             # every roll is keyed: the blade's edge lies far off the haft
    a.pose(0.0, {}, at=(x, z), yaw=yaw)
    a.key(0.0, armL=0, **SHOULDERED)
    a.key(0.0, **(LOW if nozzle else HANGING))
    a.item(0.0, "nozzle", not nozzle)
    a.item(0.0, "weapon_L", nozzle)


def trunk(a, hips, spine, chest):
    """Where the chest is, seen from the hips, and how it is turned."""
    g, G = a.rig.sk.gpos, euler_deg(*hips)
    p = G @ (g["spine"] - g["hips"])
    G = G @ euler_deg(*spine)
    return p + G @ (g["chest"] - g["spine"]), G @ euler_deg(*chest)


def tank(a, t):
    """The channels of a left hand on the nozzle at the tank, for the body as it is keyed at t."""
    p, G = trunk(a, *(a.at(c, t) for c in ("hips", "spine", "chest")))
    p = p + G @ (a.rig.sk.gpos["nozzle"] - a.rig.sk.gpos["chest"])
    return dict(LH=tuple(p / a.rig.k), WL=(math.degrees(math.atan2(G[0, 2], G[2, 2])), -88, 0))


def carry(a, t, tip=0.0):
    """The axe as it lies on his shoulder, for the body as it is keyed at t: it leans over with him, or tips up on the shoulder by so
    many degrees, so that the end of the haft stays clear of what is in front of him."""
    (y, p, r), k = SHOULDERED["W"], a.rig.k
    p0, G0 = trunk(a, (0, -10, 0), (2, -4, 0), (-2, -4, 0))
    p1, G = trunk(a, *(a.at(c, t) for c in ("hips", "spine", "chest")))
    G = G @ G0.T
    h, X = (p1 + G @ (v3(SHOULDERED["RH"]) * k - p0)) / k, G @ euler_deg(p, y, r)
    on = h + X[:, 2] * 0.35                         # (here it lies on the shoulder)
    X = rot_x(rad(-tip)) @ X
    p, y, r = euler_of(X, (p, y, r))
    return dict(RH=tuple(on - X[:, 2] * 0.35), W=(y, p, r), RP=SHOULDERED["RP"])


def clip(a):
    """The nozzle as it hangs there: its place and its axes."""
    return lambda t: (a.pt("nozzle", (0, 0, 0), t), a.mat("chest", t) @ rot_x(rad(-90)))


def draw(a, t):
    """Over the shoulder: at t the hand is at the nozzle and takes it out of the clips. The body has to be keyed before."""
    c = tank(a, t)
    p = c["LH"]
    a.key(t - 0.15, "smooth", LH=(p[0] + 0.10, p[1] + 0.34, p[2] + 0.28), LP=(1.0, 0.5, 0.3))
    a.key(t - 0.07, "smooth", LH=(p[0] + 0.08, p[1] + 0.29, p[2] + 0.07), LP=(1.0, 0.9, 0.4))       # (over the shoulder, not through it)
    a.key(t, "smooth", LP=(0.6, 1.0, 0.45), **c)
    a.pin_hand("L", t - 0.03, t - 0.002, lambda s: (clip(a)(s)[0], clip(a)(s)[1][:, 2]), a=0.05, b=0.0)
    a.pin_weapon(t, t + 0.03, clip(a), a=0.0, b=0.10, bone="weapon_L")
    a.item(t, "nozzle", False)
    a.item(t, "weapon_L", True)
    a.key(t + 0.12, "smooth", LH=(p[0] + 0.12, p[1] + 0.27, p[2] + 0.20), WL=(c["WL"][0], -70, 0), LP=(1.0, 0.4, 0.3))


def stow(a, t):
    """And back into the clips, at t."""
    c = tank(a, t)
    p = c["LH"]
    a.key(t - 0.18, "smooth", LH=(p[0] + 0.12, p[1] + 0.27, p[2] + 0.18), WL=(c["WL"][0], -74, 0), LP=(1.0, 0.5, 0.3))
    a.key(t, "smooth", LP=(0.6, 1.0, 0.45), **c)
    a.pin_weapon(t - 0.05, t, clip(a), a=0.12, b=0.0, bone="weapon_L")
    a.item(t, "weapon_L", False)
    a.item(t, "nozzle", True)
    a.pin_hand("L", t, t + 0.05, lambda s: (clip(a)(s)[0], clip(a)(s)[1][:, 2]), a=0.0, b=0.12)
    a.key(t + 0.17, "smooth", LH=(p[0] + 0.10, p[1] + 0.26, p[2] + 0.24), LP=(1.0, 0.4, 0.3))


def aim(a, t0, t1, target, a_=0.12, b_=0.16):
    """The nozzle points at target(t) from t0 to t1 and trembles with the pressure."""
    a.pin_weapon(t0, t1, lambda t: (None, look_matrix(v3(target(t)) - a.pt("weapon_L", (0, 0, 0), t))), a=a_, b=b_, bone="weapon_L")
    shake = lambda t: sstep((t - t0) / 0.05) * sstep((t1 - t) / 0.08) if t0 < t < t1 else 0.0
    a.extra.append(("LH", lambda t: (0.005 * math.sin(61.0 * t) * shake(t), 0.007 * math.sin(83.0 * t) * shake(t), -0.022 * shake(t))))


def spread(x, z, yaw):
    """Places seen from a man who stands at x, z and looks along yaw: (to his left, height, ahead) -> on the stage."""
    H = rot_y(rad(yaw))
    return lambda dx, y, dz: tuple(v3(x, 0, z) + H @ v3(dx, y, dz))


def split(a, t, spot, x, z, both=False, yaw=0.0):
    """The axe comes down on a man who lies before him, from a long arm's distance; he stands at x, z. The hand goes first."""
    c, tw, m, at = spot(t), 0 if both else 10, 0.08 if both else 0.0, spread(x, z, yaw)
    slip, RP = (-0.08, (-1.0, 0.6, -0.6)) if both else (0.0, (-1.0, 0.7, 0.2))
    if both:                                        # the left hand behind the right one, which slides down to it
        a.key(t - 0.36, shaft=(1, -0.24))
        a.key(t - 0.24, LP=(1.0, -0.4, 0.2))
        a.key(t - 0.12, choke=0)
        a.key(t, choke=slip)
        a.key(t + 0.14, choke=slip)
        a.key(t + 0.30, choke=0)
    a.key(t - 0.24, "smooth", pel=at(0, 0.97, -0.10), yaw=yaw, hips=(-6, -2 * tw, 0), spine=(-8, -0.8 * tw, 0), chest=(-8, -0.8 * tw, 0), neck=(8, 6, 0), head=(12, 8, 0),
          RH=(m - 0.28, 0.86, 0.00), W=(-4, -190, 0), RP=(-1.0, -1.0, 0.4))
    f = at(-0.18, 0, 0.24)
    a.step(t - 0.30, t - 0.05, "R", f[0], f[2], yaw - 12, h=0.07)
    a.key(t - 0.10, "in", RH=(m - 0.26, 0.70, 0.48), W=(6, -106, 0), RP=(-1.0, -0.8, 0.5))
    a.key(t, "lin", pel=(x, 0.82, z), hips=(22, tw, 0), spine=(16, 0.4 * tw, 0), chest=(6, 0.4 * tw, 0), neck=(-8, 0, 0), head=(-6, 0, 0), RP=RP,
          **a.put(v3(EDGE) - v3(0, 0, slip), c, (x, 0.82, z), yaw, (10, 27, 0)))
    a.touch(t, EDGE, spot, before=0.08, after=0.14, hard=0.08, name="the axe", tol=0.05)
    a.key(t + 0.10, "out", pel=at(0, 0.76, 0.03), hips=(28, 1.2 * tw, 0), spine=(20, 0.4 * tw, 0), RP=RP)
    if both:
        a.key(t + 0.10, shaft=(1, -0.24))
        a.key(t + 0.20, shaft=(0, -0.24))
        a.key(t + 0.24, LH=(0.24, 0.16, 0.34))
    a.key(t + 0.24, RP=(-1.0, -0.1, 0.4))
    a.key(t + 0.36, "smooth", pel=at(0, 0.90, -0.06), yaw=yaw, hips=(8, -4, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(8, 0, 0), RH=(-0.36, 0.14, 0.24), W=(6, -18, 10))


def grip(a, t, e, place, W, u=(0.0, 0.0, 0.0)):
    """The axe at this spot of the stage, turned to W: for the body as it is keyed at t and wherever his hand is on the haft."""
    s = t + a.lead
    a.key(t, e, **a.put(v3(u) - v3(0, 0, a.at("choke", t)[0]), place, a.at("pel", s), a.at("yaw", s)[0], W))


def helmet(a, t, stay=0.16):
    """Two fingers at the brim: it sits straight again."""
    a.keys["LH"] = Track([q for q in a.keys["LH"] if not t - 0.18 < q[0] < t + stay + 0.30])       # (it does not swing with his steps meanwhile)
    a.pin_hand("L", t, t + stay, lambda s: (a.pt("head", (0.130, 0.160, 0.105), s), None), a=0.20, b=0.10, name="hand at the helmet", tol=0.05)
    a.key(t, LH=(0.16, 0.72, 0.14), LP=(1.0, -0.3, 0.1), openL=0.25)
    a.key(t + stay + 0.05, LH=(0.18, 0.72, 0.18), LP=(1.0, -0.3, 0.1))
    a.key(t + stay + 0.20, "smooth", LH=(0.37, 0.36, 0.36), LP=(1.0, -0.6, 0.0))        # (down again before him, not past his shoulder)


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: stopped, a jet in the face, the butt in the belly - and the axe
# ---------------------------------------------------------------------------------------------------------------------------

def boss(victim):
    T = 6.5
    a, b = Act(rig("august"), T), Act(rig(victim), T, breath=2.0)
    k, ka = b.rig.k, a.rig.k
    q = F.BOSS[victim]
    tp = fr(0.77)                                   # the blow stops on the haft
    th = fr(tp + 0.48)                              # shoved off
    tn = fr(th + 0.36)                              # his hand is at the nozzle
    tj = fr(tn + 0.30)                              # the water, for 0.7 s
    tw = tj + 0.05                                  # ... which takes a moment to get there
    tb = fr(tj + 1.14)                              # the butt of the axe in the belly
    tc = fr(tb + 0.84)                              # the axe comes down
    tg = fr(tc + 0.56)                              # he lies on his back
    u = last_blow(b, tp)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tp + 0.05, "out", W=(q["hit"][0] + 4, q["hit"][1] - 6, 0))
    for i, dz in enumerate((-0.43, -0.41)):         # he leans on it with all he has
        b.key(tp + 0.14 + 0.14 * i, pel=(0.02 * k, 0.81, dz * k), hips=(16 + 2 * i, 13, 2), spine=(16, 11, 3), W=(q["hit"][0] + 2, q["hit"][1], 0))
    b.key(th - 0.20, shaft=b.at("shaft", th - 0.20))
    b.key(th - 0.06, shaft=(0, 0.3))
    b.hold(th - 0.07)
    # thrown back, the weapon up over his shoulder again
    b.key(th + 0.13, "snap", pel=(0.03 * k, 0.90, -0.24 * k), hips=(-8, -8, -3), spine=(-10, -8, -4), chest=(-10, -10, -4), neck=(4, 0, 0), head=(2, 6, 0), RH=(-0.44, 0.68, 0.00), W=(-66, -84, 0),
          RP=(-1.0, -0.3, -0.3), LH=(0.46, 0.28, 0.20), LP=(1.0, -0.6, -0.1))
    b.step(th + 0.02, th + 0.22, "L", -0.15 * k, -0.24 * k, 184, h=0.06)
    # and he comes on once more, roaring
    b.key(tj - 0.10, "smooth", pel=(0.03 * k, 0.88, -0.30 * k), hips=(4, -26, 0), spine=(-6, -14, -4), chest=(-10, -14, -4), RH=(-0.34, 0.82, -0.04), W=(-30, -112, 0), RP=(-1.0, -0.2, -0.2), LH=(0.36, 0.40, 0.38))
    b.step(tj - 0.24, tj - 0.02, "L", -0.14 * k, -0.58 * k, 186, h=0.10)
    b.hold(tw + b.lead)
    # the jet: the head goes back, the arm comes up before the face, he reels away from it
    b.key(tw + 0.13, "snap", pel=(0.03 * k, 0.91, -0.22 * k), hips=(-8, 8, 0), spine=(-14, 8, 0), chest=(-18, 10, 0), neck=(-18, 8, 0), head=(-26, 22, 6), RH=(-0.58, 0.54, 0.02), W=(-104, -34, 0),
          RP=(-1.0, -0.4, -0.4), LH=(0.14, 0.62, 0.34), LP=(1.0, -0.2, 0.3), openL=1.0)
    b.step(tw + 0.06, tw + 0.24, "L", -0.20 * k, -0.14 * k, 170, h=0.06)
    b.step(tw + 0.22, tw + 0.42, "R", 0.23 * k, 0.36 * k, 150, h=0.06)
    b.key(tw + 0.38, "smooth", pel=(0.04 * k, 0.86, 0.0), hips=(-4, 20, 0), spine=(-6, 12, 0), chest=(-10, 12, 0), neck=(-4, 12, 0), head=(-10, 34, 8), RH=(-0.60, 0.34, 0.00), W=(-112, 6, 0))
    b.key(tw + 0.66, pel=(0.02 * k, 0.83, 0.02 * k), hips=(6, 14, 0), spine=(8, 8, 0), chest=(2, 8, 0), neck=(6, 0, 0), head=(12, 26, 6), RH=(-0.54, 0.20, 0.08), W=(-96, 22, 0))
    b.pin_hand("L", tw + 0.16, tb - 0.42, lambda t: (b.pt("head", (0.03, 0.045, 0.20), t), None), a=0.12, b=0.10)
    # blind as he is he lifts the weapon again and comes on ...
    b.key(tb - 0.22, pel=(0.02 * k, 0.88, -0.06 * k), hips=(2, -4, 0), spine=(2, -4, 0), chest=(-4, -6, 0), neck=(4, 0, 0), head=(6, -24, 0), RH=(-0.44, 0.56, 0.06), W=(-66, -56, 0), RP=(-1.0, -0.4, -0.3),
          LH=(0.46, 0.10, 0.12), LP=(1.0, -0.8, -0.3))
    on = 0.10 if victim in F.LONG else 0.0
    b.step(tb - 0.34, tb - 0.06, "L", -0.16 * k, -0.54 * k - on, 184, h=0.08)
    b.key(tb - 0.05, head=(4, 8, 0))
    b.key(tb, pel=(0.02 * k, 0.87, -0.22 * k - on))
    b.hold(tb + b.lead, "pel", "hips", "spine", "chest", "neck", "LH", "RH", "W")
    # ... into the haft: he folds over it, the weapon falls behind him
    b.key(tb + 0.12, "snap", pel=(0.02 * k, 0.82, 0.20 * k), hips=(24, 0, 0), spine=(34, 0, 0), chest=(22, 0, 0), neck=(4, 0, 0), head=(-2, 0, 0), LH=(0.12, 0.10, 0.34), LP=(1.0, -0.6, 0.1), RH=(-0.40, 0.14, 0.30),
          openL=0.6)
    b.step(tb + 0.01, tb + 0.17, "R", 0.20 * k, 0.62 * k, 160, h=0.05)
    b.step(tb + 0.08, tb + 0.28, "L", -0.15 * k, -0.12 * k, 182, h=0.05)
    low = {"brask": 0.12, "general": 0.11}.get(victim, 0.0)       # (a heavy head props the shaft up)
    if victim == "strahl":                          # (the long end of the shaft goes round before him, not through him)
        b.key(tw + 0.13, "snap", RH=(-0.58, 0.54, 0.06), W=(-138, -34, 0))
        b.key(tw + 0.38, "smooth", RH=(-0.60, 0.34, 0.08), W=(-142, 6, 0))
        b.key(tw + 0.66, RH=(-0.54, 0.20, 0.18), W=(-124, 20, 0))
        for t in (tb - 0.22, tb + b.lead):
            b.key(t, RH=(-0.46, 0.56, 0.24), W=(-116, -62, 0))
    drop_weapon(b, tb + 0.05, (0.84 * k, 0.05 * k, 0.60 * k), look_matrix((0.80, low, 0.60)), tb + 0.42)
    # down on a knee ...
    x1, z1 = 0.02 * k, 0.26 * k
    kneel(b, tb + 0.42, x1, z1, 180, "R", h=0.55, e="in", hips=(24, 0, 0), spine=(26, 0, 0), chest=(14, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), RH=(-0.32, -0.02, 0.34), LH=(0.10, 0.08, 0.28), armL=0, armR=0)
    # ... and up again: he reaches for him
    b.key(tc - 0.10, "smooth", pel=(x1, 0.56 if victim == "general" else 0.62, z1 - 0.05 * k), hips=(8, 10, 0), spine=(8, 8, 0), chest=(0, 8, 0), neck=(-6, 0, 0), head=(-12, 0, 8), RH=(-0.22, 0.50, 0.52), RP=(-1.0, -0.6, 0.0), LH=(0.30, 0.10, 0.22))
    b.hold(tc + b.lead)
    b.key(tc + 0.08, "snap", pel=(x1, 0.53, z1), hips=(4, 6, 0), spine=(4, 8, -4), chest=(-2, 8, -4), neck=(-4, 0, 6), head=(-8, 4, 14), RH=(-0.44, 0.34, 0.36), LH=(0.40, 0.00, 0.20), openL=1.0)
    b.key(tc + 0.20, "smooth", pel=(x1, 0.52, z1 + 0.06 * k), hips=(-12, 4, 0), spine=(-10, 4, -3), chest=(-14, 4, -3), neck=(-10, 0, 6), head=(-20, 0, 10), RH=(-0.52, 0.36, 0.20), LH=(0.48, 0.16, 0.20))
    # over backwards; the leg he knelt on comes out from under him
    x2, z2 = 0.03 * k, z1 + 0.42 * k
    tm = (tc + tg) / 2 + 0.10
    b.key(tm, "in", pel=(x2, 0.40, (z1 + z2) / 2 + 0.05 * k), hips=(-46, 0, 0), spine=(4, 0, 4), chest=(6, 0, 4), neck=(14, 0, 0), head=(14, 0, 0), LH=(0.50, 0.24, 0.24), RH=(-0.52, 0.26, 0.20), LP=(1.0, -0.6, 0.0),
          RP=(-1.0, -0.6, 0.0))
    foot = b.at("fR", tc)
    b.key(tc + 0.14, fR=foot, liftR=b.at("liftR", tc))
    b.key(tc + 0.26, "smooth", fR=(x1 + 0.34 * k, z1 + 0.30 * k, 130), liftR=(0.07, 50, 0))
    b.key(tm, "smooth", fR=(x1 + 0.26 * k, z1 - 0.06 * k, 160), liftR=(0.05, 0, 0))
    b.key(tm, legL=0, legR=0)
    lie_back(b, tg, x2, z2, 180, head=0, pel=(x2, 0.120, z2), thL=(-52, 4, 9), shL=(92, 0, 0), foL=(30, 0, 0), thR=(-40, -4, -8), shR=(66, 0, 0), foR=(26, 0, 0),
             LP=(1.0, -0.8, 0.3), RP=(-1.0, -0.8, 0.3), LH=(0.62, 0.0, -0.30), RH=(-0.64, 0.0, -0.38))
    b.key(tg + 0.09, "out", pel=(x2, 0.155, z2), hips=(-85, 0, 0), neck=(-8, 0, 0), head=(-14, 8, 0))
    lie_back(b, tg + 0.30, x2, z2, 180, head=30, thL=(-44, 6, 9), shL=(88, 0, 0), foL=(44, 0, 0), thR=(-12, -6, -8), shR=(16, 0, 0),
             LH=(0.60, -0.04, -0.30), RH=(-0.66, -0.04, -0.40), LP=(1.0, -0.8, 0.15), RP=(-1.0, -0.8, 0.15))
    b.key(0, breath=1.0)
    b.key(tc, breath=1.0)
    b.key(tc + 0.1, breath=0.0)
    b.other = a
    b.solve()
    # -- August -----------------------------------------------------------------------------------------------------------
    stop = lambda t: b.wpt(u, t) + v3(0, -0.018, -0.030)          # shaft on shaft
    yaw = 22.0
    pc = stop(tp)
    o = rot_y(rad(yaw)) @ (v3(0.49, 0, 0.52) * ka)                 # (past his left shoulder, where it cannot do any harm)
    xh, zh = pc[0] - o[0], pc[2] - o[2]
    begin(a, xh, zh, yaw)
    # he waits for it; then the haft lies across the way, held in both hands
    a.hold(tp - 0.42, "RH", "W", "LH", "pel", "hips", "spine", "chest")
    a.key(tp - 0.16, shaft=(0, 0.30))
    a.key(tp - 0.20, "smooth", pel=(xh, 0.92, zh - 0.02), hips=(2, -8, 0), spine=(2, -4, 0), RH=(-0.32, 0.56, 0.30), W=(26, -84, 40), LH=(0.20, 0.50, 0.36), LP=(0.5, -1.0, 0.0))
    across = (84, -6, -14)
    a.key(tp, "in", hips=(4, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0), shaft=(1, 0.30), RP=(-1.0, 0.6, -0.5), LP=(0.35, -1.0, 0.1), pel=(xh, 0.86, zh), **a.put(0.62, pc, (xh, 0.86, zh), yaw, across))
    a.touch(tp, 0.62, stop, before=0.13, after=0.10, hard=th - tp - 0.06, name="stopped on the haft")
    a.key(tp + 0.08, "out", pel=(xh, 0.83, zh - 0.05), hips=(6, 0, 0), spine=(4, 0, 0), neck=(2, 0, 0), head=(4, 0, 0))
    a.key(th - 0.10, pel=(xh, 0.82, zh - 0.05), hips=(8, -4, 0), spine=(5, 0, 0), chest=(0, 0, 0), RH=a.at("RH", tp), W=across)
    # a door that sticks: both arms, and the whole weight behind it
    a.key(th + 0.08, "snap", pel=(xh, 0.88, zh + 0.08), hips=(4, 8, 0), spine=(4, 4, 0), chest=(0, 0, 0), RH=(-0.16, 0.54, 0.55), W=(70, -16, -14), RP=(-1.0, 0.6, -0.4), LP=(0.8, -1.0, 0.1), shaft=(1, 0.30))
    a.key(th + 0.05, shaft=(1, 0.30))
    a.key(th + 0.08, LH=(0.14, 0.62, 0.62))
    a.key(th + 0.15, shaft=(0, 0.30), LH=(0.33, 0.70, 0.40))
    # the axe goes on the shoulder, the left hand over the other one
    a.key(tn, "smooth", pel=(xh, 0.93, zh + 0.04), yaw=yaw * 0.5, hips=(0, -10, 0), spine=(2, -4, 0), chest=(-2, -4, 0), neck=(0, 0, 0), head=(4, 0, 0), **SHOULDERED)
    draw(a, tn)
    face = lambda t: b.pt("head", (0.0, 0.055, 0.115), t)
    belly = lambda t: b.pt("spine", (0.0, 0.05, BELLY.get(victim, 0.13)), t)
    c = belly(tb)
    slant = 28.0                                                   # (the haft runs past his right hip)
    xb, zb = c[0] + 0.17, c[2] - 0.74
    a.key(tj - 0.03, "smooth", pel=(xh, 0.90, zh + 0.08), yaw=0, hips=(4, -18, 0), spine=(4, -8, 0), chest=(0, -6, 0), LH=(0.21, 0.47, 0.55), WL=(0, 0, 0), LP=(1.0, -0.6, 0.1))
    aim(a, tj - 0.04, tj + 0.72, face)
    # he walks up to him while the water runs
    rz = zh - 0.27
    a.step(tj + 0.06, tj + 0.36, "R", (xh + xb) / 2 - 0.26, rz + (zb + 0.18 - rz) * 0.52, -20, h=0.07)
    a.step(tj + 0.42, tj + 0.72, "L", xb + 0.16, zb - 0.30, 6, h=0.07)
    a.key(tj + 0.38, "smooth", pel=((xh + xb) / 2, 0.92, zh + (zb - 0.24 - zh) * 0.45), LH=(0.21, 0.47, 0.55))
    a.key(tj + 0.74, pel=(xb, 0.92, zb - 0.30), hips=(4, -22, 0), spine=(4, -10, 0), chest=(0, -8, 0), **SHOULDERED)
    a.hold(tj + 0.74, "LH", "WL")
    # the haft comes down from the shoulder, its iron cap goes into his belly
    a.key(tb - 0.17, "smooth", pel=(xb, 0.90, zb - 0.26), hips=(4, -26, 0), spine=(4, -10, 0), chest=(0, -10, 0), RH=(-0.44, 0.24, -0.04), W=(slant - 6, -176, 20), RP=(-1.0, -1.2, -0.6), **LOW)
    a.step(tb - 0.26, tb - 0.02, "R", xb - 0.12, zb + 0.18, -8, h=0.06)
    a.key(tb, "in", hips=(10, 8, 0), spine=(8, 4, 0), chest=(4, 4, 0), RP=(-1.0, 0.4, -0.3), pel=(xb, 0.86, zb), **a.put(BUTT, c, (xb, 0.86, zb), 0, (slant, -182, 0)))
    a.touch(tb, BUTT, belly, before=0.11, after=0.08, hard=0.02, name="the butt in the belly", tol=0.05)
    # he lets the haft swing: the head of the axe comes up behind him and over
    cut = lambda t: b.pt("chest", (SHOULDER.get(victim, 0.165), 0.145, 0.03), t)
    s = cut(tc)
    xs, zs = s[0] + 0.10, s[2] - 1.46
    a.key(tb + 0.12, "out", pel=(xb, 0.88, zb - 0.08), hips=(6, 2, 0), spine=(4, 2, 0), chest=(0, 0, 0), RH=(-0.42, 0.06, 0.06), W=(slant - 8, -186, 0))
    a.key(tb + 0.32, "smooth", pel=((xb + xs) / 2, 0.92, (zb + zs) / 2 - 0.05), hips=(0, -10, 0), spine=(0, -4, 0), chest=(-2, -4, 0))
    for t, RH, W, RP in ((0.20, (-0.50, 0.12, 0.17), (39, -177, 10), (-1.0, 0.0, 0.1)), (0.30, (-0.51, 0.21, 0.17), (39, -184, 9), (-1.0, -0.6, 0.7)),
                         (0.40, (-0.51, 0.42, 0.02), (22, -194, 26), (-1.0, -1.4, -0.1)), (0.50, (-0.39, 0.65, -0.02), (3, -190, 37), (-1.0, -0.7, 0.5)),
                         (0.60, (-0.37, 0.69, 0.03), (-18, -171, 17), (-1.0, -1.0, 0.5))):
        a.key(tb + t, "lin", RH=RH, W=W, RP=RP)
    a.step(tb + 0.20, tb + 0.42, "L", (xb + xs) / 2 + 0.18, zs - 0.30, 14, h=0.06)
    # one step into it, and down: the hand goes first, the axe follows
    a.key(tc - 0.24, "smooth", pel=(xs, 0.97, zs - 0.14), hips=(-8, -20, 0), spine=(-10, -8, 0), chest=(-10, -8, 0), neck=(6, 6, 0), head=(8, 10, 0))
    a.step(tc - 0.32, tc - 0.06, "R", xs - 0.15, zs + 0.26, -10, h=0.07)
    a.key(tc - 0.10, "in", RH=(-0.26, 0.70, 0.48), W=(8, -112, 0), RP=(-1.0, -0.6, 0.6))
    a.key(tc - 0.04, RP=(-1.0, -0.9, 0.0))
    a.key(tc, "lin", pel=(xs, 0.88, zs), hips=(14, 10, 0), spine=(12, 4, 0), chest=(4, 6, 0), neck=(-4, 0, 0), head=(-2, 0, 0), RP=(-1.0, -0.3, 0.2), **a.put(EDGE, s, (xs, 0.88, zs), 0, (14, -31 if victim == "general" else -26, 0)))
    a.touch(tc, EDGE, cut, before=0.08, after=0.14, hard=0.07, name="the axe", tol=0.05)
    a.key(tc + 0.10, "out", pel=(xs, 0.82, zs + 0.08), hips=(20, 12, 0), spine=(16, 5, 0))
    a.key(tc + 0.34, "smooth", pel=(xs, 0.90, zs - 0.04), hips=(8, -4, 0), spine=(8, 0, 0), chest=(0, 0, 0), RH=(-0.34, 0.14, 0.26), W=(10, -24, 0))
    # it goes back on the shoulder, the nozzle into its clips
    ts = tc + 0.92
    a.step(tc + 0.40, tc + 0.62, "R", xs - 0.16, zs + 0.02, -20, h=0.05)
    a.key(tc + 0.66, "smooth", pel=(xs, 0.94, zs - 0.10), hips=(0, -10, 0), spine=(2, -4, 0), chest=(-2, -4, 0), neck=(0, 0, 0), head=(6, 0, 0), RH=(-0.36, 0.46, 0.26), W=(-16, -92, 50), RP=(-1.0, -0.4, -0.2))
    a.key(ts, "smooth", pel=(xs, 0.95, zs - 0.12), hips=(0, -10, 0), spine=(2, -4, 0), chest=(-4, -4, 0), **SHOULDERED)
    stow(a, ts)
    # the helmet sits straight, and he goes
    tm = ts + 0.44
    helmet(a, tm)
    a.key(tm - 0.02, neck=(4, 0, 0), head=(10, 4, 0))
    a.key(tm + 0.12, neck=(0, 0, 0), head=(-4, 0, 0))
    a.key(tm + 0.18, yaw=0, pel=(xs, 0.95, zs - 0.12))
    a.key(tm + 0.60, "smooth", yaw=-180)
    a.step(tm + 0.10, tm + 0.30, "R", xs - 0.14, zs - 0.42, -100, h=0.07)
    a.step(tm + 0.28, tm + 0.50, "L", xs - 0.02, zs - 0.62, -160, h=0.07)
    a.key(tm + 0.54, **HANGING)
    walk(a, tm + 0.50, zs - 0.62, -180, "R", x=xs - 0.06, sway=0.4, beat=0.52)
    a.look_at(0.0, tc + 0.35, lambda t: b.pt("head", (0, 0.05, 0), t), w=0.9, b=0.25)
    b.look_at(tb + 0.50, tc - 0.02, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.05)
    return a, b, dict(parry=tp, open=th, draw=tn, jet=tj, belly=tb, blow=tc, thud=tg, stow=ts, brim=tm)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists
# ---------------------------------------------------------------------------------------------------------------------------

def mini1(victim):
    """The beard of the axe takes the sabre out of his hand, then it takes him by the shoulder and turns him round. One chop."""
    T, tp = 2.9, fr(0.47)
    a, b, k = F._mini("august", victim, T, tp)
    ka = a.rig.k
    to = fr(tp + 0.22)                              # the sabre is out of his hand
    t2 = fr(to + 0.38)                              # the beard is behind his shoulder
    tc = fr(t2 + 0.70)                              # the axe
    tk = tc + 0.24                                  # on his knees
    U = 0.40                                        # (where along his blade it is caught)
    # -- caught: he does not let go at once, and is dragged after it --------------------------------------------------------
    b.key(tp + 0.05, shaft=b.at("shaft", tp + 0.05))
    b.hold(tp + 0.05, "RH", "W", "pel", "hips", "spine", "chest")
    b.key(to, "in", pel=(0.0, 0.83, -0.52 * k), hips=(20, 18, 0), spine=(20, 14, 0), chest=(10, 14, 0), RH=(0.06, 0.34, 0.62), W=(-22, 10, 0), LH=(0.44, 0.24, 0.10))
    b.key(tp + 0.12, shaft=(0, 0.3))
    b.step(tp + 0.10, to + 0.10, "R", 0.17 * k, -0.24 * k, 168, h=0.05)
    throw_weapon(b, to, to + 0.66, (-2.35, 0.03, -2.75), look_matrix((-0.9, 0.0, 0.4)), top=0.75, turns=2.0, axis=(0.3, 1.0, 0.2))
    # his hand is empty, and it hurts
    b.key(to + 0.16, "snap", pel=(0.02 * k, 0.89, -0.44 * k), hips=(4, 4, 0), spine=(4, 2, 0), chest=(-4, 0, 0), neck=(6, 0, 0), head=(14, -8, 0), RH=(-0.18, 0.32, 0.36), RP=(-1.0, -0.8, -0.1), LH=(0.04, 0.28, 0.30), LP=(0.8, -1.0, 0.0))
    b.hold(t2 + b.lead)
    # caught again: the left shoulder comes round, the rest of him has to follow
    x1, z1 = 0.02 * k, -0.56 * k
    b.key(t2 + 0.17, "in", yaw=112, pel=(x1, 0.86, z1), hips=(8, 16, 6), spine=(6, 12, 6), chest=(4, 14, 4), neck=(0, -20, 0), head=(-4, -26, -8), RH=(-0.54, 0.44, 0.16), LH=(0.18, 0.32, 0.32), openL=1.0)
    b.step(t2 + 0.03, t2 + 0.20, "L", 0.14 * k, -0.66 * k, 60, h=0.05)
    b.step(t2 + 0.18, t2 + 0.38, "R", -0.12 * k, -0.42 * k, 6, h=0.05)
    b.key(t2 + 0.36, "out", yaw=22, pel=(x1, 0.84, z1 + 0.06 * k), hips=(14, -8, -6), spine=(12, -6, -4), chest=(6, -6, 0), neck=(4, 0, 0), head=(8, 0, 0), RH=(-0.50, 0.24, 0.34), LH=(0.48, 0.20, 0.34))
    # he staggers away from him
    b.step(t2 + 0.35, t2 + 0.50, "L", 0.17 * k, -0.16 * k, 30, h=0.05)
    b.step(t2 + 0.49, t2 + 0.65, "R", -0.10 * k, -0.02 * k, 12, h=0.05)
    b.key(t2 + 0.50, "lin", pel=(x1, 0.86, z1 + 0.24 * k))
    z1 += 0.32 * k
    b.key(tc - 0.10, "smooth", pel=(x1, 0.90, z1 + 0.06 * k), hips=(4, 0, 0), spine=(2, 0, 0), chest=(-4, 0, 0), neck=(0, -14, 0), head=(-4, -30, 0), RH=(-0.38, 0.10, 0.24), LH=(0.36, 0.12, 0.26))
    b.hold(tc + b.lead)
    b.key(tc + 0.09, "snap", pel=(x1, 0.76, z1 + 0.10 * k), hips=(16, 0, 4), spine=(10, 0, 4), chest=(2, 4, 4), neck=(-10, 0, -6), head=(-20, 8, -12), RH=(-0.50, 0.20, 0.10), LH=(0.48, 0.34, 0.16), openL=1.0)
    # knees, and on his face
    kx, kz = x1 + 0.08 * k, z1 + 0.40 * k
    F.knees(b, tk, kx, kz, 22, h=0.53, e="in", hips=(12, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), neck=(6, 0, 0), head=(10, 0, 0), RH=(-0.40, 0.02, 0.18), LH=(0.40, 0.04, 0.22))
    te = F.fall_prone(b, tk + 0.10, kx + 0.15 * k, kz + 0.40 * k, 22, 0.50)
    b.key(te - 0.16, legL=0, legR=0)                # (the shins stay on the ground)
    b.key(0, breath=1.0)
    b.key(tc, breath=1.0)
    b.key(tc + 0.1, breath=0.0)
    b.solve()
    # -- August -----------------------------------------------------------------------------------------------------------
    blade = lambda t: b.wpt(U, t)
    c = blade(tp)
    hook = (53, 6, 180)                             # across his way, the edge up: the sabre falls in behind it
    H = euler_deg(hook[1], hook[0], hook[2])
    g = c - H @ v3(BEARD)
    xh, zh = g[0] + 0.27 * ka, g[2] - 0.34 * ka
    begin(a, xh, zh - 0.04)
    a.hold(0.08, "RH", "W", "LH", "pel", "hips", "spine", "chest")
    a.key(tp - 0.20, "smooth", pel=(xh, 0.93, zh - 0.05), hips=(2, -14, 0), spine=(2, -6, 0), chest=(0, -4, 0), RH=(-0.32, 0.30, 0.22), W=(64, -34, 150), RP=(-1.0, -0.6, 0.0), LH=(0.10, 0.34, 0.42), LP=(0.8, -1.0, 0.0), shaft=(0, 0.32))
    a.key(tp - 0.06, shaft=(1, 0.32))
    a.key(tp, "in", pel=(xh, 0.88, zh), hips=(6, -4, 0), spine=(6, -2, 0), chest=(2, 0, 0), RP=(-1.0, -0.9, -0.9), **a.put(BEARD, c, (xh, 0.88, zh), 0, hook))
    a.touch(tp, BEARD, blade, before=0.12, after=0.05, hard=to - tp - 0.04, name="the sabre in the beard", tol=0.05)
    # torn out: the hips turn, the axe comes back to his right
    a.key(to, "in", pel=(xh, 0.84, zh - 0.12), hips=(4, -30, 0), spine=(2, -10, 0), chest=(0, -8, 0), RH=(-0.40, 0.20, 0.12), W=(48, 10, 186))
    a.key(to + 0.10, "out", pel=(xh, 0.86, zh - 0.10), hips=(0, -36, 0), spine=(0, -12, 0), RH=(-0.44, 0.26, 0.02), W=(26, -14, 170))
    # up, over, and down behind his shoulder
    back = lambda t: b.pt("chest", (0.225, 0.115, -0.105), t)
    s = back(t2)
    x2, z2 = s[0] + 0.12, s[2] - 1.15
    a.key(to + 0.08, shaft=(1, 0.32))
    a.key(to + 0.20, "smooth", pel=((xh + x2) / 2, 0.93, (zh + z2) / 2 - 0.05), hips=(-2, -26, 0), spine=(-2, -8, 0), chest=(-2, -6, 0), RH=(-0.36, 0.40, 0.16), W=(-6, -84, 100), LH=(0.24, 0.26, 0.30), shaft=(0, 0.32))
    a.step(to + 0.02, to + 0.18, "R", x2 - 0.22, z2 - 0.36, -26, h=0.06)
    a.step(to + 0.15, t2 - 0.03, "L", x2 + 0.14, z2 + 0.21, 4, h=0.07)
    a.key(t2 - 0.09, pel=(x2, 0.91, z2 - 0.02), RH=(-0.41, 0.18, 0.36), W=(-14, -30, 78))                                     # (past his arm, then in)
    a.key(t2, "in", pel=(x2, 0.90, z2), hips=(6, -12, 0), spine=(6, -6, 0), chest=(2, -4, 0), RP=(-1.0, -0.8, -0.3), LH=(0.30, 0.24, 0.30), **a.put(BEARD, s, (x2, 0.90, z2), 0, (10, -24, 80)))
    a.touch(t2, BEARD, back, before=0.10, after=0.10, hard=0.12, name="the beard behind his shoulder", tol=0.05)
    a.key(t2 + 0.17, "in", pel=(x2 + 0.02, 0.84, z2 - 0.10), hips=(2, -30, 0), spine=(2, -12, 0), chest=(0, -8, 0), RH=(-0.42, 0.08, -0.02), W=(18, -26, 84), LH=(0.24, 0.30, 0.34))
    a.step(t2 + 0.06, t2 + 0.24, "L", x2 + 0.16, z2 + 0.04, 6, h=0.05)
    # and down, with both hands
    cut = lambda t: b.pt("chest", (-0.130, 0.150, -0.02), t)
    s = cut(tc)
    xs, zs = s[0] + 0.07, s[2] - 1.50
    a.key(t2 + 0.36, "smooth", pel=((x2 + xs) / 2, 0.93, (z2 + zs) / 2 - 0.10), hips=(-2, -20, 0), spine=(-2, -6, 0), chest=(-4, -6, 0), RH=(-0.34, 0.36, 0.14), W=(0, -76, 30))
    a.key(tc - 0.34, shaft=(0, -0.14))
    a.key(tc - 0.22, "smooth", pel=(xs, 0.98, zs - 0.14), hips=(-8, -14, 0), spine=(-10, -6, 0), chest=(-10, -4, 0), neck=(6, 0, 0), head=(8, 0, 0), RH=(-0.18, 0.86, 0.04), W=(-4, -166, 0), RP=(-1.0, -0.6, 0.4), LP=(1.0, -0.4, 0.2), shaft=(1, -0.14))
    a.step(tc - 0.32, tc - 0.05, "L", xs + 0.15, zs + 0.30, 4, h=0.09)
    a.key(tc - 0.09, "in", RH=(-0.18, 0.72, 0.46), W=(2, -112, 0), RP=(-1.0, -1.0, 0.7))
    a.key(tc, "in", pel=(xs, 0.88, zs), hips=(12, 4, 0), spine=(10, 2, 0), chest=(4, 0, 0), neck=(-4, 0, 0), head=(-2, 0, 0), RP=(-1.0, -0.3, -0.6), LP=(0.8, -1.0, 0.0), shaft=(1, -0.14), **a.put(EDGE, s, (xs, 0.88, zs), 0, (6, -24, 0)))
    a.hold(tc + a.lead, "pel")
    a.touch(tc, EDGE, cut, before=0.08, after=0.08, hard=0.01, name="the axe", tol=0.05)
    a.key(tc + 0.12, "out", pel=(xs, 0.82, zs + 0.12), hips=(18, 0, 0), spine=(16, 0, 0), chest=(6, -4, 0), RH=(-0.18, 0.20, 0.52), W=(7, -19, 0), RP=(-1.0, -0.4, -0.5))
    a.key(tc + 0.34, "smooth", pel=(xs, 0.90, zs - 0.06), hips=(8, -6, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(8, 0, 0))
    for t, RH, W, RP in ((0.20, (-0.14, 0.28, 0.48), (14, -27, 3), (-1.0, 0.3, 0.1)), (0.27, (-0.16, 0.31, 0.43), (16, -33, 9), (-1.0, -0.4, -0.1)),     # (the butt has to pass his belly)
                         (0.37, (-0.19, 0.37, 0.34), (10, -44, 20), (-1.0, -1.2, -0.3)), (0.47, (-0.27, 0.38, 0.30), (2, -59, 26), (-1.0, -1.0, -0.3))):
        a.key(tc + t, "lin", RH=RH, W=W, RP=RP)
    a.key(tc + 0.30, shaft=(1, -0.14))
    a.key(tc + 0.42, shaft=(0, -0.14))
    a.key(tc + 0.62, RH=(-0.36, 0.44, 0.26), W=(-16, -92, 50), LH=(0.30, 0.10, 0.22), LP=(0.7, -1.0, -0.4))
    a.key(tc + 0.86, "smooth", pel=(xs, 0.95, zs - 0.08), hips=(0, -10, 0), spine=(2, -4, 0), chest=(-2, -4, 0), **SHOULDERED, **HANGING)
    a.look_at(0.0, tc + 0.5, lambda t: b.pt("head", (0, 0.05, 0), t), w=0.9, b=0.25)
    return a, b, dict(parry=tp, disarm=to, hook=t2, blow=tc, down=tk, thud=te)


def cut_short(b, t):
    """Whatever he was about to do ends at t."""
    b.hold(t)
    for c, keys in list(b.keys.items()):
        b.keys[c] = Track([q for q in keys if q[0] <= t + 1e-6])
    b.log = [q for q in b.log if q[0] <= t + 1e-6]


def mini2(victim):
    """The water at his legs, and they are gone; the axe finds him on his back."""
    T = 2.9
    a, b, k = F._mini("august", victim, T, 0.74)    # (the blow he gets up for never comes)
    tj = fr(0.37)                                   # the water, for half a second
    tw = tj + 0.07                                  # ... at his ankles
    tg = fr(tw + 0.47)                              # on his back
    ti = fr(1.62)                                   # the axe
    ts = fr(ti + 0.72)                              # the nozzle hangs in its place again
    cut_short(b, tw)
    # -- off his feet -------------------------------------------------------------------------------------------------------
    xl, zl = -0.06 * k, -0.40 * k
    for s in "LR":                                  # the feet go first
        p = b.at("f" + s, tw)
        b.key(tw, **{"f" + s: p, "lift" + s: b.at("lift" + s, tw), "leg" + s: 0})
        b.key(tw + 0.13, "in", **{"f" + s: (p[0] + 0.40, p[1] - 0.05, p[2] - 25), "lift" + s: (0.13 if s == "L" else 0.07, -15, 0), "leg" + s: 0})
    b.key(tw + 0.13, "snap", yaw=146, pel=(0.0, 0.84, -0.26 * k), hips=(-10, 0, -16), spine=(-2, 4, 10), chest=(0, 4, 8), neck=(6, 0, 6), head=(10, 0, 4), RH=(-0.54, 0.66, 0.10), W=(-70, -70, 0), RP=(-1.0, -0.2, 0.0),
          LH=(0.54, 0.46, 0.24), LP=(1.0, -0.4, 0.0), openL=1.0, thL=(-40, 0, 16), shL=(22, 0, 0), foL=(20, 0, 0), thR=(-26, 0, 6), shR=(26, 0, 0), foR=(20, 0, 0))
    b.key(tw + 0.30, "lin", yaw=108, pel=(-0.04 * k, 0.58, -0.34 * k), hips=(-56, 0, -8), spine=(6, 0, 4), chest=(8, 0, 4), neck=(16, 0, 0), head=(18, 0, 0), RH=(-0.56, 0.44, -0.08), LH=(0.54, 0.34, 0.02),
          legL=1, legR=1, thL=(-46, 0, 12), shL=(20, 0, 0), thR=(-30, 0, -4), shR=(16, 0, 0))
    lie_back(b, tg, xl, zl, 90, head=0, pel=(xl, 0.120, zl), thL=(-44, 4, 9), shL=(40, 0, 0), thR=(-30, -4, -8), shR=(24, 0, 0), LH=(0.60, 0.0, -0.26), RH=(-0.62, 0.0, -0.40), LP=(1.0, -0.8, 0.3), RP=(-1.0, -0.8, 0.3))
    b.key(tg + 0.09, "out", pel=(xl - 0.03, 0.175, zl), hips=(-83, 0, 0), neck=(-6, 0, 0), head=(-12, 0, 0), thL=(-56, 4, 9), thR=(-40, -4, -8))
    lie_back(b, tg + 0.26, xl - 0.05, zl, 90, head=0, thL=(-40, 4, 9), shL=(80, 0, 0), foL=(40, 0, 0), thR=(-12, -6, -8), shR=(16, 0, 0), LH=(0.56, -0.04, -0.24), RH=(-0.60, -0.04, -0.36), LP=(1.0, -0.8, 0.15), RP=(-1.0, -0.8, 0.15))
    # he lifts his head: there is a helmet above him
    b.key(ti - 0.16, neck=(24, 0, 0), head=(18, 22, 0), chest=(8, 0, 0), LH=(0.44, 0.24, -0.20), openL=0.6)
    b.hold(ti + 0.01)
    b.key(ti + 0.09, "snap", spine=(12, 0, 0), chest=(16, 0, 0), neck=(16, 0, 0), head=(18, 10, 0), LH=(0.50, 0.32, -0.06), RH=(-0.52, 0.26, -0.10), thL=(-58, 0, 10), shL=(70, 0, 0), thR=(-34, 0, -8), shR=(40, 0, 0))
    lie_back(b, ti + 0.46, xl - 0.05, zl, 90, head=28, thL=(-40, 4, 9), shL=(80, 0, 0), foL=(40, 0, 0), thR=(-12, -6, -8), shR=(16, 0, 0), LH=(0.60, -0.04, -0.28), RH=(-0.64, -0.04, -0.38), LP=(1.0, -0.8, 0.15), RP=(-1.0, -0.8, 0.15))
    throw_weapon(b, tw + 0.20, tg + 0.16, (-1.55, 0.03, 0.75), look_matrix((-0.7, 0.0, 0.7)), top=0.35, turns=1.0, axis=(0.3, 0.6, 0.8))
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    b.solve()
    # -- August -----------------------------------------------------------------------------------------------------------
    heart = lambda t: b.pt("chest", (0.02, 0.05, 0.13), t)
    c = heart(ti)
    x0, z0 = -0.12, -2.02
    begin(a, x0, z0, nozzle=True)
    a.key(tj - 0.06, "smooth", pel=(x0, 0.86, z0 + 0.04), hips=(12, -12, 0), spine=(12, -4, 0), chest=(2, -4, 0), LH=(0.24, 0.10, 0.46), WL=(-10, 32, 0), LP=(1.0, -0.8, -0.2))
    # from one side to the other, a hand's breadth above the ground
    z = b.pt("foot_L", (0, 0, 0), tw)[2]
    low = lambda t: v3(-0.42 + 1.00 * sstep((t - tj) / 0.42), 0.13, z)
    aim(a, tj - 0.04, tj + 0.48, low)
    a.key(tj + 0.46, pel=(x0, 0.86, z0 + 0.06), hips=(12, 12, 0), spine=(12, 6, 0), chest=(2, 4, 0), LH=(0.28, 0.08, 0.44))
    # two steps, no hurry
    xs, zs = c[0] + 0.14, c[2] - 1.34
    a.step(tj + 0.50, tj + 0.76, "R", xs - 0.22, (z0 + zs) / 2 - 0.10, -20, h=0.07)
    a.step(tj + 0.78, tj + 1.04, "L", xs + 0.20, zs - 0.16, 10, h=0.07)
    a.key(tj + 0.80, "smooth", pel=((x0 + xs) / 2, 0.93, (z0 + zs) / 2), hips=(4, -12, 0), spine=(4, -4, 0), chest=(0, -4, 0), **SHOULDERED)
    a.key(tj + 0.80, **LOW)
    split(a, ti, heart, xs, zs)
    # everything back in its place
    a.key(ts - 0.16, "smooth", pel=(xs, 0.95, zs - 0.10), hips=(0, -10, 0), spine=(2, -4, 0), chest=(-4, -4, 0), head=(6, 0, 0), **SHOULDERED)
    a.key(ts, "smooth", pel=(xs, 0.95, zs - 0.10), hips=(0, -10, 0), spine=(2, -4, 0), chest=(-4, -4, 0))
    stow(a, ts)
    a.key(T, **HANGING)
    a.look_at(0.0, ti + 0.3, lambda t: b.pt("head", (0, 0.05, 0), t), w=0.9, b=0.25)
    return a, b, dict(jet=tj, sweep=tw, thud=tg, blow=ti, stow=ts)


# ---------------------------------------------------------------------------------------------------------------------------
# The rider
# ---------------------------------------------------------------------------------------------------------------------------

def rider():
    """The beard of the axe behind his shoulder, both hands at the end of the haft, and back he goes: the horse leaves alone."""
    a, b, ev, chest = F.thrown("august")
    th, ti, T = ev["hook"], ev["blow"], a.length
    hook = lambda t: b.pt("neck", (0.22, -0.08, -0.11), t)            # behind his left shoulder
    tl = th + 0.133                                                 # so long it holds
    c, yaw = chest(ti), -38
    at = spread(*spread(c[0], c[2], yaw)(0.10, 0, -1.34)[::2], yaw)       # where he stands for the end of it: the haft passes his right hip
    begin(a, 0.15, -1.56)
    # one step, and the axe goes up over the horse
    a.step(0.06, 0.34, "R", -0.06, -1.22, -4, h=0.08)
    a.step(0.32, 0.50, "L", 0.36, -1.66, 20, h=0.05)
    a.key(0.24, choke=0, shaft=(0, -0.125))
    a.key(0.46, choke=-0.30)
    a.key(th - 0.10, shaft=(1, -0.125), LP=(1.0, -0.6, 0.0))
    for t, e, pel, hips, spine, up in ((th - 0.20, "smooth", (0.12, 0.97, -1.48), (0, -8, 0), (0, -4, 0), (-2, -2, 0)),
                                       (th, "smooth", (0.09, 1.00, -1.35), (6, 0, 0), (6, 0, 0), (0, 0, 0)),
                                       # the whole of his weight, backwards
                                       (tl, "in", (0.36, 0.91, -1.66), (-8, 0, 0), (-6, 0, 0), (-4, 0, 0)),
                                       (th + 0.20, "lin", (0.38, 0.90, -1.81), (-8, 0, 0), (-6, 0, 0), (-4, 0, 0)),
                                       (th + 0.37, "lin", (0.36, 0.90, -2.12), (-4, -2, 0), (-2, 0, 0), (0, 0, 0)),
                                       (th + 0.50, "lin", (0.33, 0.91, -2.28), (0, -6, 0), (2, -2, 0), (0, -2, 0)),
                                       (th + 0.72, "out", (0.28, 0.94, -2.48), (4, -10, 0), (4, -4, 0), (0, -2, 0))):
        a.key(t, e, pel=pel, hips=hips, spine=spine, chest=up)
    a.key(th + a.lead, pel=a.at("pel", th))
    a.key(th + 0.42, yaw=0)
    a.key(th + 0.80, yaw=yaw)
    # over his shoulder, hooked, pulled - and out of it again, before he falls past
    for t, RH, W, RP in ((th - 0.44, (-0.31, 0.43, 0.24), (-38, -126, 68), (-1.0, -1.1, -0.1)),
                         (th - 0.30, (-0.19, 0.37, 0.29), (-33, -102, 48), (-1.0, -1.3, -0.2)),
                         (th - 0.18, (-0.09, 0.40, 0.35), (-32, -74, 47), (-1.0, -0.9, 0.3)),
                         (th - 0.08, (-0.04, 0.48, 0.44), (-31, -53, 43), (-1.0, -1.4, 0.4)),
                         (th + 0.20, (-0.08, 0.37, 0.30), (-54, -37, 26), (-1.0, -1.4, -0.1)),
                         (th + 0.267, (-0.08, 0.41, 0.26), (-64, -38, 27), (-1.0, -1.4, 0.0)),
                         (th + 0.35, (0.01, 0.53, 0.31), (-68, -40, 22), (-1.0, -1.2, -0.3)),
                         (th + 0.50, (0.03, 0.58, 0.34), (-55, -67, -3), (-1.0, -1.5, 0.3)),
                         (th + 0.64, (-0.05, 0.33, 0.39), (-37, -58, 1), (-1.0, -0.9, 0.5)),
                         (th + 0.76, (-0.11, 0.43, 0.36), (-10, -73, 14), (-1.0, -0.3, -0.4)),
                         (th + 0.86, (-0.17, 0.59, 0.23), (19, -96, 9), (-1.0, -0.8, -0.2)),
                         (th + 0.95, (-0.22, 0.64, 0.08), (51, -135, 7), (-1.0, -1.0, 0.5))):
        a.key(t, "lin", RH=RH, W=W, RP=RP)
    grip(a, th, "lin", hook(th), (-20, -38.5, 34), BEARD)
    grip(a, tl, "lin", hook(tl), (-34, -38, 22), BEARD)
    a.touch(th, BEARD, hook, before=0.05, after=0.05, hard=0.133, name="the beard behind his shoulder", tol=0.05)
    a.key(th, RP=(-1.0, -1.4, 0.3))
    a.key(tl, RP=(-1.0, -1.4, 0.3))
    a.key(th + 0.50, choke=-0.30, shaft=(1, -0.125))
    a.key(th + 0.78, choke=0, shaft=(1, -0.24))
    f, g = at(0.17, 0, -0.14), at(-0.18, 0, 0.24)
    a.step(th - 0.02, th + 0.14, "L", 0.54, -2.16, 24, h=0.05)
    a.step(th + 0.14, th + 0.30, "R", 0.14, -1.90, -8, h=0.05)
    a.step(th + 0.30, th + 0.48, "L", f[0], f[2], yaw + 14, h=0.05)
    a.step(th + 0.47, th + 0.67, "R", g[0], g[2] + 0.05, yaw - 12, h=0.06)
    split(a, ti, chest, *at(0, 0, 0)[::2], both=True, yaw=yaw)
    # he looks after the horse
    f, g = (spread(*at(0, 0, 0)[::2], 14)(*q) for q in ((0.17, 0, 0.02), (-0.17, 0, -0.08)))
    a.key(ti + 0.60, RH=(-0.36, 0.44, 0.26), W=(-16, -92, 50), LH=(0.30, 0.10, 0.22), LP=(0.7, -1.0, -0.4))
    a.step(ti + 0.36, ti + 0.60, "L", f[0], f[2], 30, h=0.06)
    a.step(ti + 0.60, ti + 0.84, "R", g[0], g[2], 2, h=0.06)
    a.key(ti + 0.86, "smooth", pel=at(0, 0.95, -0.08), yaw=14, hips=(0, -6, 0), spine=(2, -2, 0), chest=(-2, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), **SHOULDERED, **HANGING)
    a.look_at(0.0, ti + 0.34, lambda t: b.pt("head", (0, 0.05, 0), t), w=0.9, b=0.25)
    a.look_at(ti + 0.66, T, lambda t: v3(6.0, 1.7, 0.6), w=0.9, a=0.26, b=0.0)
    return a, b, ev


# ---------------------------------------------------------------------------------------------------------------------------
# The armoured car: he does not climb it, he stands on the cans at its tail as on a ladder
# ---------------------------------------------------------------------------------------------------------------------------

CALM = dict(armL=0, LH=(0.32, 0.04, 0.16), RH=(-0.396, 0.44, 0.36), W=(-28, -132, 90))
RUNG = 1.74                                         # the rail over the cans
RIM = (-0.51, 2.335, -1.62)                         # the lid, underneath
TARP = (-0.638, 2.588, -2.50)                       # the haft lies across the rolled tarpaulin
FLAT = (0.0, -0.10, 0.94)                           # the far end of the blade, which goes under the lid


def hatch(a, s):
    """The blade flat under the lid, the haft across the tarpaulin, and all his weight on the end of it: once it creaks, then it flies.
    Returns when."""
    a.auto_edge = False
    a.length = 6.4                                  # (he takes half a second more than the others: he walks)
    a.n = int(round(a.length * FPS)) + 1
    a.dt = a.length / (a.n - 1)
    a.item(0.0, "nozzle", True)
    a.item(0.0, "weapon_L", False)
    k, t1 = s.k, s.t2 - 0.32
    cut_short(a, t1)
    a.key(0.0, RP=SHOULDERED["RP"])
    up = lambda y: (RUNG + y * k) / k               # the hips, so high over the rail
    x, z, yaw = -0.31, -3.13, -33
    # both feet on the rail
    a.key(t1 - 0.02, fR=(s.x - 0.02, -3.11, -52), liftR=(RUNG, 10, 0))
    a.key(t1 + 0.06, legL=1, thL=(-60, 0, 8), shL=(96, 0, 0), foL=(0, 0, 0))
    a.key(t1 + 0.22, fL=(-0.22, -3.11, 16), liftL=(RUNG + 0.12, 10, 0))
    a.key(t1 + 0.30, legL=0, liftL=(RUNG, 10, 0))
    a.key(t1 + 0.16, "lin", pel=(-0.46, up(0.74), -3.14), hips=(16, 0, 0), spine=(12, 0, 0), chest=(4, 0, 0))
    a.key(t1 + 0.36, "out", pel=(x, up(0.88), z), hips=(8, -10, 0), spine=(6, -4, 0), chest=(0, -4, 0), **SHOULDERED)
    # the axe comes over and lies down on the tarpaulin, the blade goes under the rim
    tc = fr(s.tb - 0.12)
    topen = fr(s.tb + 0.34)
    flat = lambda pitch: (1.8 - yaw, pitch, 90)
    a.key(t1 + 0.20, yaw=0)
    a.key(tc - 0.12, "smooth", yaw=yaw)
    a.key(tc - 0.34, choke=0, shaft=(0, -0.11))
    a.key(tc - 0.26, "smooth", LH=(0.24, 0.20, 0.36), LP=(1.0, -0.6, 0.0))
    for t, RH, W, RP in ((tc - 0.35, (-0.34, 0.40, 0.29), (-21, -105, 89), (-1.0, -1.3, -0.3)),
                         (tc - 0.27, (-0.27, 0.39, 0.35), (3, -68, 105), (-1.0, -0.3, 0.8)),
                         (tc - 0.18, (-0.10, 0.26, 0.38), (41, -23, 118), (-1.0, -0.2, 0.0))):
        a.key(t, "lin", RH=RH, W=W, RP=RP)
    a.key(tc - 0.10, "smooth", choke=-0.11, pel=(x, up(0.88), z), hips=(16, -4, 0), spine=(12, 0, 0), chest=(4, 0, 0))
    a.key(tc - 0.10, "lin", RP=(-1.0, -0.4, 0.0))
    grip(a, tc - 0.10, "in", (RIM[0], RIM[1] + 0.07, RIM[2] - 0.20), flat(16), FLAT)
    a.key(tc, "smooth", choke=-0.22, pel=(x, up(0.88), z + 0.04), hips=(20, 0, -3), spine=(14, 0, -3), chest=(6, 0, 0), RP=(-1.0, 0.0, -0.4))
    grip(a, tc, "in", RIM, flat(16), FLAT)
    a.touch(tc, FLAT, lambda t: v3(RIM), before=0.06, after=0.03, hard=topen - tc - 0.04, name="the blade under the lid", tol=0.05)
    a.key(tc + 0.02, shaft=(1, -0.11), LP=(1.0, 0.0, -0.4))
    # his weight comes over it (past the aerial): it creaks ...
    a.key(s.tb + 0.02, "smooth", pel=(x, up(0.90), z + 0.06), hips=(24, 0, -3), spine=(18, 0, -3), chest=(8, 0, 0))
    a.key(s.tb + 0.11, "in", pel=(x, up(0.84), z + 0.05), hips=(28, 0, -3), spine=(20, 0, -3), chest=(10, 0, 0))
    grip(a, s.tb + 0.11, "in", RIM, flat(14.5), FLAT)
    a.key(topen - 0.12, "smooth", pel=(x, up(0.91), z + 0.05), hips=(22, 0, -3), spine=(16, 0, -3), chest=(6, 0, 0))
    grip(a, topen - 0.12, "smooth", RIM, flat(16), FLAT)
    # ... and gives
    a.key(topen, "in", pel=(x, up(0.88), z + 0.04), hips=(24, 0, -3), spine=(17, 0, -3), chest=(8, 0, 0))
    a.key(topen + 0.11, "smooth", pel=(x + 0.04, up(0.72), z + 0.01), hips=(32, 0, -4), spine=(24, 0, -4), chest=(12, 0, 0))
    grip(a, topen, "in", RIM, flat(15), FLAT)
    grip(a, topen + 0.09, "out", TARP, flat(-14), (0, 0, 0.02))
    a.hold(topen + 0.12, "fL", "liftL", "fR", "liftR")             # (both feet stay where they are)
    return topen


def throw(a, s):
    """The axe on the shoulder, the charge goes in like a letter into the box."""
    cut_short(a, s.topen + 0.10)
    up = lambda y: (RUNG + y * s.k) / s.k
    x, z = -0.30, -3.10
    a.key(s.topen + 0.12, shaft=(1, -0.11))
    a.key(s.topen + 0.20, shaft=(0, -0.11))
    a.key(s.topen + 0.10, yaw=a.at("yaw", s.topen))
    a.key(s.topen + 0.44, "smooth", yaw=0)
    a.key(s.topen + 0.30, "smooth", choke=0, LH=(0.26, -0.06, 0.06), LP=(0.8, -0.8, -0.8), openL=0.6, pel=(x, up(0.86), z), hips=(6, -6, 0), spine=(4, -2, 0), chest=(0, 0, 0))
    for t, RH, W, RP in ((s.topen + 0.20, (-0.13, 0.18, 0.40), (24, -34, 91), (-1.0, 0.1, -0.4)),
                         (s.topen + 0.30, (-0.21, 0.27, 0.34), (13, -53, 91), (-1.0, -0.4, 0.3)),
                         (s.topen + 0.41, (-0.30, 0.37, 0.28), (-9, -94, 89), (-1.0, -1.3, -0.3))):
        a.key(t, "lin", RH=RH, W=W, RP=RP)
    a.key(s.tt - 0.20, "lin", **SHOULDERED)
    a.key(s.tt - 0.20, "smooth", LH=(0.36, 0.06, 0.02), LP=(0.8, -0.8, -0.8), openL=0.0, pel=(x, up(0.87), z), hips=(4, -12, 0), spine=(4, -4, 0), chest=(0, -4, 0))
    a.key(s.tt, "in", LH=(0.14, 0.40, 0.62), pel=(x, up(0.88), z + 0.06), hips=(16, 8, 0), spine=(14, 6, 0), chest=(4, 4, 0), neck=(4, 0, 0), head=(6, 0, 0))
    a.key(s.tt, "in", **carry(a, s.tt, 16))
    a.key(s.tt + 0.08, openL=1.0)
    a.key(s.tt + 0.14, "out", LH=(0.14, 0.34, 0.60))


def leave(a, s):
    """Backwards off the tail, round, and away; behind his back it goes up, and he has seen fires before."""
    k = s.k
    up = lambda y: (RUNG + y * k) / k
    x = -0.33
    tj = fr(s.tt + 0.36)
    tl = fr(tj + 0.54)
    te = fr(tl + 1.57)
    zl = -4.10
    a.hold(tj, "fL", "fR")
    a.key(tj - 0.10, "smooth", pel=(x, up(0.74), -3.14), hips=(18, 0, 0), spine=(14, 0, 0), chest=(4, 0, 0), LH=(0.34, 0.16, 0.24), LP=(0.8, -0.8, -0.4), openL=0.3)
    a.key(tj - 0.10, "smooth", **carry(a, tj - 0.10, 20))
    a.key(tj, pel=(x, up(0.80), -3.24), liftL=(RUNG, 36, 0), liftR=(RUNG, 36, 0))
    a.key(tj, "smooth", **carry(a, tj, 28))
    y0 = up(0.80)
    a.path(tj, tl, lambda u: (x, y0 + (0.64 - y0) * u + 4 * 0.24 * u * (1 - u), -3.24 + (zl + 3.24) * u))
    a.key(tj + 0.02, legL=0, legR=0)
    a.key(tj + 0.12, legL=1, legR=1, thL=(-34, 0, 10), shL=(50, 0, 0), foL=(20, 0, 0), thR=(-14, 0, -10), shR=(44, 0, 0), foR=(24, 0, 0), hips=(10, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), LH=(0.54, 0.34, 0.10))
    a.key(tj + 0.12, **carry(a, tj + 0.12, 30))
    a.key(tl - 0.12, thL=(-36, 0, 12), shL=(34, 0, 0), foL=(4, 0, 0), thR=(-26, 0, -12), shR=(34, 0, 0), foR=(6, 0, 0))
    a.key(tl - 0.04, fL=(x + 0.19, zl + 0.10, 14), fR=(x - 0.18, zl - 0.02, -14), liftL=(0, 0, 0), liftR=(0, 0, 0))
    a.key(tl, legL=0, legR=0, hips=(14, 0, 0), spine=(10, 0, 0), chest=(2, 0, 0))
    a.key(tl, **carry(a, tl))
    a.key(tl + 0.10, "out", pel=(x, 0.56, zl - 0.03), hips=(24, 0, 0), spine=(18, 0, 0), chest=(4, 0, 0), neck=(-8, 0, 0), head=(-8, 0, 0), LH=(0.40, -0.06, 0.28))
    a.key(tl + 0.10, "out", **carry(a, tl + 0.10))
    # up, and round
    a.key(tl + 0.14, yaw=0)
    a.key(tl + 0.40, "smooth", pel=(x + 0.02, 0.86, zl - 0.12), hips=(8, 6, 0), spine=(8, 4, 0), chest=(0, 2, 0), neck=(0, 6, 0), head=(0, 10, 0), **HANGING)
    a.key(tl + 0.25, "lin", **carry(a, tl + 0.25))
    a.key(tl + 0.40, "lin", **carry(a, tl + 0.40))
    a.key(tl + 0.62, "smooth", yaw=180)
    a.step(tl + 0.20, tl + 0.42, "L", x + 0.10, zl - 0.26, 92, h=0.06)
    a.step(tl + 0.40, tl + 0.62, "R", x - 0.10, zl - 0.36, 172, h=0.06)
    a.key(tl + 0.60, **SHOULDERED)
    walk(a, tl + 0.62, zl - 0.36, 180, "L", x=x, sway=0.4, beat=0.52)
    # nothing but the helmet moves
    helmet(a, te + 0.36)
    a.key(te, neck=(0, 0, 0), head=(0, 0, 0))
    a.key(te + 0.08, "out", neck=(4, 0, 0), head=(6, 0, 0))
    a.key(te + 0.36, neck=(4, 0, 0), head=(8, 4, 0))
    a.key(te + 0.54, neck=(0, 0, 0), head=(-2, 0, 0))
    a.key(te + 0.84, **HANGING)
    return tj, tl, te


# ---------------------------------------------------------------------------------------------------------------------------
# How they are filmed
# ---------------------------------------------------------------------------------------------------------------------------

def water(f, t, secs, spot=None, every=0.12):
    """The jet from t on, and where it bursts, again and again, as long as it runs."""
    a = f.a
    muzzle = lambda s: a.pt("weapon_L", (0, 0, 0.29), s)
    spot = spot or (lambda s: f.b.pt("head", (0, 0.05, 0.12), s))
    f.ev(t, "jet", muzzle(t), spot(t + 0.05) - muzzle(t), secs)
    for i in range(int((secs - 0.05) / every)):
        s = t + 0.05 + i * every
        f.ev(s, "splash", spot(s), spot(s) - muzzle(s) + v3(0, 0.35, 0), 1.0 if i == 0 else 0.6, 0.03 if i == 0 else 0.0)


def film_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, th, tn, tj, tb, tc, tg, ts, tm = (m[n] for n in ("parry", "open", "draw", "jet", "belly", "blow", "thud", "stow", "brim"))
    tw = tj + 0.05
    g = 4.0 * max(0.0, k - 1.2)                                       # (Vorn needs room)
    mid = lambda t: (a.pt("hips", (0, 0, 0), t)[2] + b.pt("hips", (0, 0, 0), t)[2]) / 2
    # the blow stops, and he does not
    z = mid(tp)
    f.shot(0.0, th + 0.12, ((-2.75 - 0.3 * g, 1.10, z - 0.70), (-2.15 - 0.3 * g, 1.26, z + 0.45)), f.mix(f.B("head"), f.A("head"), 0.5), (47, 42), "")
    # the axe on one shoulder, the hand over the other
    e = a.pt("head", (0, 0, 0), tn)
    f.shot(th + 0.12, tj - 0.02, (v3(e[0] + 0.98, 1.44, e[2] + 1.42), v3(e[0] + 0.82, 1.47, e[2] + 1.26)), f.A("head", (0, -0.05, 0), r=0.3), (44, 40), "a")
    # along the water
    f.shot(tj - 0.02, tj + 0.46, (v3(e[0] + 1.00, 1.62, e[2] - 1.02), v3(e[0] + 0.94, 1.60, e[2] - 0.88)), f.mix(f.B("head", r=0.2), f.A("head", r=0.3), 0.18), (44, 40), "b")
    # from the side: he walks after him, and the butt
    z = mid(tb)
    f.shot(tj + 0.46, tb + 0.34, ((-3.00, 1.05, z - 0.30), (-2.50, 0.95, z - 0.10)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (46, 44), "")
    # from the ground: the axe goes up
    z = b.pt("hips", (0, 0, 0), tc)[2]
    f.shot(tb + 0.34, tc - 0.04, ((-1.85 - 0.2 * g, 0.38, z + 0.32), (-1.62 - 0.2 * g, 0.32, z + 0.18)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.35), (54, 50), "a")
    z = mid(tc)
    f.shot(tc - 0.04, tc + 0.62, ((-2.90, 0.72, z - 0.15), (-3.10, 0.66, z + 0.15)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (46, 48), "", hand=1.5)
    # everything back in its place
    e = a.pt("head", (0, 0, 0), ts)
    f.shot(tc + 0.62, tm + 0.32, (v3(e[0] + 0.55, 1.50, e[2] + 1.75), v3(e[0] + 0.45, 1.52, e[2] + 1.45)), f.A("head", (0, -0.04, 0), 0.3), (40, 36), "a", blur=0.9)
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tm + 0.32, f.T, (v3(e[0] - 0.62, 0.62, e[2] - 1.95), v3(e[0] - 0.72, 0.70, e[2] - 2.35)), f.mix(f.A("chest", (0, 0.1, 0), 0.4), f.B("chest", r=0.4), 0.08), (38, 36), "a", blur=1.0)
    f.flow(1.16, (tp, 0.24, 0.08, 0.06, 0.14), (tw + 0.04, 0.35, 0.08, 0.10, 0.20), (tb, 0.24, 0.09, 0.04, 0.14), (tc, 0.17, 0.10, 0.05, 0.22))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp, "clash", a.wpt(0.62, tp), (0.5, 0.6, -0.3), 1.0, 0.07)
    f.ev(tp + 0.16, "effort_b", f.eB(tp + 0.2)).ev(th - 0.06, "effort_a", f.eA(th)).ev(th, "shove", a.wpt(0.60, th), (0.2, 0.3, 1.0), 0.8).ev(th + 0.20, "step", b.pt("foot_L", (0, -0.08, 0), th + 0.2))
    water(f, tj, 0.7)
    f.ev(tj - 0.20, "shout_b", f.eB(tj - 0.2)).ev(tw + 0.10, "gasp_b", f.eB(tw + 0.1))
    f.ev(tb - 0.12, "swing_s", a.wpt(BUTT, tb - 0.1), power=0.8).ev(tb, "bash", b.pt("spine", (0, 0.05, 0.14), tb), (0, 0.1, 1), 1.0, 0.06).ev(tb + 0.04, "pain_b", f.eB(tb))
    f.ev(tb + 0.42, "clang", b.pt("weapon", (0, 0, 0.3), tb + 0.42)).ev(tb + 0.45, "kneel", b.pt("hips", (0, -0.45, 0.2), tb + 0.45) * v3(1, 0, 1))
    f.ev(tc - 0.18, "swing_a", a.wpt(0.8, tc - 0.12), power=1.0).ev(tc - 0.16, "effort_a", f.eA(tc))
    f.ev(tc, "chop", a.pt("weapon", v3(EDGE) / a.rig.k, tc), (0, -1.0, 0.35), 1.0, 0.10).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.2)
    f.ev(tm - 0.02, "grab", a.pt("hand_L", (0, 0, 0), tm), (0, 0, 1), 0.2)
    f.steps(tj, tb)
    f.steps(tb + 0.1, tc)
    f.steps(ts + 0.2)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(tp, "b", "angry", th - tp).face(th, "b", "shout", tw - th).face(tw, "b", "pain", 0.85).face(tw + 0.85, "b", "angry", tb - tw - 0.85)
    f.face(tb, "b", "pain", tc - tb + 0.05).face(tc + 0.05, "b", "pain", tg - tc - 0.15).face(tg - 0.10, "b", "dead", 60.0)
    f.face(0.0, "a", "calm", tp - 0.05).face(tp - 0.05, "a", "angry", th - tp + 0.25).face(th + 0.25, "a", "calm", tc - th - 0.45).face(tc - 0.18, "a", "angry", 0.6).face(tc + 0.45, "a", "calm", 3.0)


def film_mini1(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tp, to, t2, tc, tk, te = (m[n] for n in ("parry", "disarm", "hook", "blow", "down", "thud"))
    f.shot(0.0, to + 0.18, ((2.35, 1.20, -2.55), (2.10, 1.25, -2.30)), f.mix(f.B("head"), f.A("head"), 0.45), (44, 41), "")
    f.shot(to + 0.18, tc - 0.14, ((-2.35, 1.45, 0.15), (-2.10, 1.35, 0.35)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.5), (46, 44), "")
    f.shot(tc - 0.14, tc + 0.40, ((2.45, 0.80, -0.95), (2.60, 0.72, -0.72)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (48, 46), "")
    e = a.pt("head", (0, 0, 0), f.T)
    f.shot(tc + 0.40, f.T, (v3(e[0] + 2.35, 0.58, e[2] + 2.15), v3(e[0] + 2.10, 0.66, e[2] + 1.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.40), (46, 43), "a", blur=0.9)
    f.flow(1.12, (tp, 0.32, 0.07, 0.03, 0.08), (t2, 0.34, 0.08, 0.04, 0.12), (tc, 0.17, 0.12, 0.05, 0.20))
    beard = lambda t: a.pt("weapon", v3(BEARD) / a.rig.k, t)
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.20, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp - 0.14, "swing_a", beard(tp - 0.1), power=0.6)
    f.ev(tp, "hook", beard(tp), (0.4, 0.7, -0.3), 1.0, 0.05).ev(to - 0.08, "effort_a", f.eA(to)).ev(to, "scrape", beard(to), (-0.3, 0.4, -1.0)).ev(to + 0.06, "gasp_b", f.eB(to))
    f.ev(t2 - 0.12, "swing_a", beard(t2 - 0.1), power=0.6).ev(t2, "grab", beard(t2), (0, 0.1, -1), 0.9, 0.04).ev(t2 + 0.06, "effort_a", f.eA(t2)).ev(t2 + 0.12, "pain_b", f.eB(t2)).ev(to + 0.66, "clang", b.pt("weapon", (0, 0, 0.3), to + 0.66))
    f.ev(tc - 0.18, "swing_a", a.wpt(0.8, tc - 0.12), power=1.0).ev(tc - 0.16, "effort_a", f.eA(tc))
    f.ev(tc, "chop", a.pt("weapon", v3(EDGE) / a.rig.k, tc), (0, -0.9, 0.4), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc))
    f.ev(tk, "kneel", b.pt("hips", (0, -0.45, 0.2), tk) * v3(1, 0, 1)).ev(te, "thud", b.pt("chest", (0, 0, 0), te) * v3(1, 0, 1))
    f.steps(to, tc)
    _faces(f, tc, tk + 0.12, 0.2)


def film_mini2(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    tj, tw, tg, ti, ts = (m[n] for n in ("jet", "sweep", "thud", "blow", "stow"))
    f.shot(0.0, tg + 0.12, ((2.65, 0.45, -2.45), (2.45, 0.38, -2.10)), f.mix(f.A("hips", r=0.3), f.B("hips", r=0.3), 0.5), (52, 48), "")
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(tg + 0.12, ti + 0.40, (v3(c[0] - 0.75, 0.50, c[2] + 1.85), v3(c[0] - 0.60, 0.56, c[2] + 1.65)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.30), (50, 46), "a")
    e = a.pt("head", (0, 0, 0), ts)
    f.shot(ti + 0.40, f.T, (v3(e[0] + 0.55, 1.45, e[2] + 1.70), v3(e[0] + 0.45, 1.48, e[2] + 1.50)), f.A("head", (0, -0.05, 0), 0.3), (42, 39), "a", blur=0.9)
    f.flow(1.12, (tw + 0.04, 0.36, 0.08, 0.08, 0.14), (ti, 0.17, 0.12, 0.05, 0.20))
    ankles = lambda t: (b.pt("foot_L", (0, 0.05, 0), t) + b.pt("foot_R", (0, 0.05, 0), t)) / 2
    f.ev(0.08, "gasp_b", f.eB(0.1)).ev(tj - 0.10, "effort_b", f.eB(tj))
    water(f, tj, 0.5, ankles)
    f.ev(tw + 0.05, "gasp_b", f.eB(tw)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.03, "pain_b", f.eB(tg)).ev(tg + 0.16, "clang", b.pt("weapon", (0, 0, 0.3), tg + 0.16))
    f.ev(ti - 0.18, "swing_a", a.wpt(0.8, ti - 0.12), power=1.0).ev(ti - 0.16, "effort_a", f.eA(ti))
    f.ev(ti, "chop", a.pt("weapon", v3(EDGE) / a.rig.k, ti), (0, -1.0, 0.3), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.steps(tj + 0.45, ti)
    _faces(f, ti, ti + 0.15, 0.2)


def film_rider(f, k):
    from finisher_shots import _faces
    a, b, m = f.a, f.b, f.m
    th, tg, ti = m["hook"], m["thud"], m["blow"]
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(0.0, th + 0.24, ((3.55, 1.20, -2.75), (3.05, 1.10, -2.55)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.55), (50, 46), "b", keep="ab")
    f.shot(th + 0.24, tg + 0.22, ((-3.25, 0.55, -3.05), (-3.15, 0.45, -2.85)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.5), (52, 52), "b", keep="ab")
    f.shot(tg + 0.22, ti + 0.42, (v3(c[0] - 0.95, 0.40, c[2] + 1.55), v3(c[0] - 0.80, 0.46, c[2] + 1.35)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.28), (50, 46), "a")
    e = a.pt("head", (0, 0, 0), f.T)
    f.shot(ti + 0.42, f.T, (v3(e[0] + 0.95, 1.30, e[2] + 1.75), v3(e[0] + 0.85, 1.38, e[2] + 1.55)), f.A("head", (0, -0.06, 0), 0.3), (42, 38), "a", blur=0.9)
    f.flow(1.12, (th, 0.28, 0.08, 0.03, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(th - 0.16, "swing_a", a.wpt(0.8, th - 0.1), power=0.7).ev(th - 0.02, "effort_a", f.eA(th)).ev(th, "hook", a.pt("weapon", v3(BEARD) / a.rig.k, th), (0, 0.4, -1), 0.9, 0.06).ev(th + 0.05, "gasp_b", f.eB(th)).ev(m["bolt"], "bolt")
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.03, "pain_b", f.eB(tg)).ev(th + 0.74, "clang", b.pt("weapon", (0, 0, 0.3), th + 0.74))
    f.ev(ti - 0.18, "swing_a", a.wpt(0.8, ti - 0.12), power=1.0).ev(ti - 0.16, "effort_a", f.eA(ti))
    f.ev(ti, "chop", a.pt("weapon", v3(EDGE) / a.rig.k, ti), (0, -1.0, 0.3), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.steps(0.0, ti)
    _faces(f, ti, ti + 0.3, 0.0)


def film_car(f, k):
    a, m = f.a, f.m
    leap, t1, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "hatch", "open", "charge", "off", "land", "boom"))
    hat = v3(-0.5, 2.4, -1.4)
    tc = tb - 0.13                                  # the blade is under the lid
    f.shot(0.0, t1 + 0.32, ((-3.15, 0.55, -6.65), (-3.35, 1.05, -5.55)), f.A("chest", r=0.3), (50, 46), "a")
    # the whole lever in the picture: he at one end of it, the lid at the other (and the aerial beside his face, not before it)
    f.shot(t1 + 0.32, topen + 0.16, ((-2.25, 3.05, -3.50), (-2.00, 2.95, -3.40)), f.mix(f.A("chest", r=0.3), lambda t: hat, 0.43), (56, 53), "a")
    # his face, his hand and the hole, until it is in
    f.shot(topen + 0.16, tt + 0.38, ((-1.75, 2.80, -0.95), (-1.62, 2.86, -1.00)), f.mix(f.A("head", r=0.3), lambda t: hat, 0.50), (48, 46), "a")
    f.shot(tt + 0.38, tl + 0.40, ((2.10, 0.62, -6.75), (1.80, 0.70, -6.45)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.15), (50, 46), "a")
    # he walks away from it
    e = lambda t: a.pt("hips", (0, 0, 0), t)
    f.shot(tl + 0.40, te + 0.30, (v3(e(tl + 0.4)[0] + 0.55, 0.85, e(tl + 0.4)[2] - 2.60), v3(e(te)[0] + 0.45, 0.95, e(te + 0.3)[2] - 2.25)), f.mix(f.A("chest", r=0.35), lambda t: v3(0, 1.9, -2.0), 0.22), (46, 44), "a", hand=1.6)
    h = a.pt("head", (0, 0, 0), f.T)
    f.shot(te + 0.30, f.T, (v3(h[0] + 0.42, 1.50, h[2] - 1.75), v3(h[0] + 0.34, 1.54, h[2] - 1.45)), f.A("head", (0, -0.03, 0), 0.3), (42, 39), "a", blur=0.9)
    f.flow(1.16, (t1 - 0.12, 0.75, 0.1, 0.06, 0.1), (topen, 0.28, 0.08, 0.04, 0.14), (tl, 0.60, 0.10, 0.04, 0.12), (te, 0.18, 0.06, 0.12, 0.34))
    f.ev(leap, "effort_a", f.eA(leap)).ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t1 + 0.30, "roof", a.pt("foot_L", (0, 0, 0), t1 + 0.3), power=0.5)
    f.ev(tc - 0.06, "swing_a", a.wpt(0.8, tc - 0.1), power=0.5).ev(tc, "scrape", RIM, (0.2, 0.5, -1.0)).ev(tb + 0.06, "effort_a", f.eA(tb)).ev(tb + 0.11, "scrape", RIM, (-0.3, 0.6, -1.0))
    f.ev(topen - 0.10, "shout_a", f.eA(topen)).ev(topen, "hatch", hat, (0, 1, 0), 1.0, 0.06).ev(topen, "open", hat, (0.2, 1, 0.5))
    hand = lambda t: a.pt("hand_L", (0, -0.09, 0), t)
    f.ev(topen + 0.32, "take", hand(topen + 0.32)).ev(tt + 0.08, "throw", hand(tt + 0.08), hat - hand(tt + 0.08)).ev(tt + 0.42, "drop", hat - v3(0, 0.6, 0))
    f.ev(toff - 0.02, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.5).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2)
    f.ev(te, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0).ev(te + 0.36, "grab", hand(te + 0.36), (0, 0, 1), 0.2)
    f.steps(0.0, leap + 0.02)
    f.steps(tl + 0.1)
    f.face(0.0, "a", "calm", tb).face(tb, "a", "angry", topen - tb).face(topen - 0.05, "a", "shout", 0.35).face(topen + 0.30, "a", "calm", 6.0)
