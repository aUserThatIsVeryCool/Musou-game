"""The rank and file: how they stand guard, close in, stab, shoot, are hit, fall (tools/falls.py) and get up again.

moves(style, S) makes the clips for one way of fighting: "rifle" (with bayonet), "saber" (one-handed), "shield" (strapped to the left
arm, baton in the right hand), "baton", "duel". S is the stance, written as joint angles. Whatever a troop has of its own (a grenade, a
flame projector) stays in its own file; the times of the blows are the ones the game was balanced with."""
import math

import basics
from gen_characters import LEGS_NEUTRAL, LEGS_SQUAT, merge, run_overlay
from glb import Anim
from moves import Fall, Gait, Move, Rise, Style, lay

DROP = {"death": 0.16, "death_head": 0.22, "death_knees": 0.50, "death_spin": 0.20, "death_front": 0.20, "death_left": 0.18, "death_right": 0.18, "death_thrown": 0.12}
CLIP = {"death": "death_back"}
PUSH = lambda t: (0.0, 3.0 * min(0.25, max(0.0, t - 0.33)))         # how the game carries him into the blow (Enemy._attack_control)

SIT_UP = {"root": (0, -0.80, -0.10), "hips": (-44, 0, 6), "spine": (26, 0, 0), "chest": (18, 0, 0), "neck": (10, 0, 0), "head": (6, 0, 0), "upperarm_L": (52, 0, 34),
          "forearm_L": (-14, 0, 0), "upperarm_R": (-34, 0, -16), "forearm_R": (-70, 0, 0), "ikL": (0, 0.42, 0), "thigh_L": (-92, 0, 10), "shin_L": (121, 0, 0),
          "foot_L": (6, 0, 0), "thigh_R": (-80, 0, -14), "shin_R": (92, 0, 0), "foot_R": (20, 0, 0)}
SQUAT = {**LEGS_SQUAT, "root": (0, -0.46, -0.02), "hips": (12, 0, 0), "spine": (28, 0, 0), "chest": (12, 0, 0), "neck": (0, 0, 0), "head": (-18, 0, 0),
         "upperarm_L": (-34, 0, 22), "forearm_L": (-50, 0, 0), "upperarm_R": (-26, 0, -18), "forearm_R": (-58, 0, 0), "ikL": (0, 0.42, 0)}
PUSH_UP = {"root": (0, -0.62, 0.0), "hips": (58, 0, 0), "spine": (4, 0, 0), "chest": (-6, 0, 0), "neck": (-14, 0, 0), "head": (-20, 0, 0), "upperarm_L": (-78, 0, 14),
           "forearm_L": (-18, 0, 0), "upperarm_R": (-72, 0, -18), "forearm_R": (-34, 0, 0), "ikL": (0, 0.42, 0), "thigh_L": (-84, 0, 8), "shin_L": (96, 0, 0),
           "foot_L": (30, 0, 0), "thigh_R": (-20, 0, -8), "shin_R": (70, 0, 0), "foot_R": (34, 0, 0)}


def style_of(kind, S):
    if kind == "rifle":
        return Style(S, hold=0.42, follow=(0.60, 0.40), weight=0.55, tip=1.0)
    if kind == "shield":
        return Style(S, follow=(0.55, 0.36), weight=0.8, left=True)
    if kind == "duel":
        return Style(S, follow=(0.55, 0.34), weight=0.3, edge=1, tip=0.9)
    return Style(S, follow=(0.60, 0.40), weight=0.45, edge=1 if kind == "saber" else 0, tip=0.7)


def common(kind, S, st, drop=True):
    """Standing, steps, blows taken, falls."""
    A = [basics.idle(st, 6.0, look=1.0, sway=0.9, grip=0.8)]
    A += [restless(st), walk(kind, st)]
    for n, way in (("side_l", (1.7, 0)), ("side_r", (-1.7, 0)), ("backstep", (0, -1.7))):
        a = Gait(n, st, way, T=0.56 if way[0] else 0.66, duty=0.55, stand=(0.36, 0.30), lift=0.06, bob=0.016, twist=3.0, carry=0.6)
        a.k(0.0, pose=S)
        a.extra.append(("pel", lambda t: (0.0, -0.035, 0.0)))
        A.append(a)
    for n, yaw, p in (("hit", 8.0, 1.0), ("hit2", -28.0, 0.95), ("hit_b", 180.0, 1.0), ("hit_l", 90.0, 1.0), ("hit_r", -90.0, 1.0)):
        A.append(basics.flinch(st, n, 0.4, yaw, p, travel=(3.0, 16.0)))
    for n, d in DROP.items():
        A.append(Fall(n, CLIP.get(n, n), S, drop=d if drop else None))
    for n in ("knockdown", "knockdown_f"):
        a = Fall(n, n, S)
        a.tail, a.length = a.length - 0.6, 0.6              # (the game counts from 0.6 s on until he gets up)
        A.append(a)
    A += [Fall(n, n, S) for n in ("air", "air_flip", "air_twist")]
    A += [Fall("land", "land", S, blend=0.0), Fall("land_f", "land_f", S, blend=0.0)]
    down = Fall("down", "land", S, blend=0.0, length=0.5, at=1.28, loop=False)
    down.meta["loop"] = True
    A.append(down)
    for n, clip, up in (("getup", "knockdown", SIT_UP), ("getup_land", "land", SIT_UP), ("getup_f", "knockdown_f", PUSH_UP), ("getup_land_f", "land_f", PUSH_UP)):
        A.append(Rise(n, clip, S, [(0.28, up), (0.54, SQUAT)], 0.8))
    return [lay(a) if isinstance(a, (Fall, Rise)) and not a.name.startswith("air") else a for a in A]


def restless(st):
    """What a guard does now and then: looks over one shoulder and the other, rolls his neck, takes a better hold."""
    a = basics.idle(st, 3.6, "idle_b", look=0.0, sway=1.5, grip=1.6)
    a.loop = False
    a.k(3.6, pose={})
    a.extra += [("look", lambda t: (basics.jolt((52.0, 4.0, 0.0), 0.15, 0.75, 1.55)(t))), ("look", lambda t: basics.jolt((-46.0, 2.0, 0.0), 1.45, 2.15, 3.1)(t)),
                ("che", basics.jolt((16.0, -2.0, 2.0), 0.2, 0.85, 1.7)), ("che", basics.jolt((-13.0, 1.0, -2.0), 1.6, 2.25, 3.3)),
                ("r", basics.jolt((0.0, 0.0, 0.035), 2.35, 2.6, 3.0)), ("aim", basics.jolt((4.0, -7.0, 0.0), 2.35, 2.62, 3.1))]
    return a


def walk(kind, st):
    """A patrol's pace, the weapon carried at ease."""
    a = Gait("walk", st, (0, 1.45), T=1.04, duty=0.62, stand=(0.0, 0.17), lift=0.075, bob=0.020, sway=0.024, twist=5.0, carry=1.0)
    if kind == "rifle":
        a.k(0.0, pel=(0, -0.03, 0), r=(-48, 0.32, -0.40), aim=(62, -38), on=(1, 0.40), hip=(0, 2, 0), che=(0, 4, 0))
    elif kind == "shield":
        a.k(0.0, pose=st.stance, pel=(0, -0.04, 0), hip=(0, 2, 0), che=(0, 6, 0))
    else:
        a.k(0.0, pel=(0, -0.03, 0), r=(-72, 0.34, -0.52), aim=(-6, 46), l=(84, 0.30, -0.60), hip=(0, 2, 0), che=(0, 4, 0))
        w = 2 * math.pi / a.length
        a.extra.append(("l", lambda t: (-34.0 * math.sin(w * (t - 0.32)), 0.03, 0.02)))
    return a


def run(kind, S, st, T=0.62, speed=4.8):
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.03, 0), "hips": (4, 0, 0), "spine": (14, 0, 0), "chest": (3, 0, 0), "neck": (0, 0, 0), "head": (-13, 0, 0)})
    arm = 0
    if kind == "rifle":                                     # across the chest, the way one runs with a long gun
        base.update({"upperarm_R": (4, 0, -16), "forearm_R": (-82, 0, 0), "weapon@aim": (58, -34, 0)})
    elif kind == "shield":
        base.update({"hips": (4, 10, 0)})
    else:
        base.update({"upperarm_R": (-12, 0, -14), "forearm_R": (-62, 0, 0), "weapon@aim": (12, -55, 0), "upperarm_L": (0, 0, 10), "forearm_L": (-40, 0, 0)})
        arm = 38
    a = Anim("run", T, base, loop=True)
    a.overlay(run_overlay(T, amp=54, knee=100, bob=0.055, arm=arm, twist=8, lean=3, duty=0.28, speed=speed))
    if kind == "rifle":                                     # it swings with the shoulders and jolts with every step
        w = 2 * math.pi / T
        a.overlay(lambda b, t: (4.0 * math.sin(2 * w * t + 0.6), 0, 0) if b == "upperarm_R" else ((3.0 * math.sin(w * t), 3.5 * math.sin(2 * w * t + 0.3), 0) if b == "weapon@aim" else None))
    return a


def moves(kind, S, run_speed=4.8, drop=True):
    st = style_of(kind, S)
    A = common(kind, S, st, drop)
    A.append(run(kind, S, st, speed=run_speed))
    A += {"rifle": rifle, "saber": saber, "shield": shield, "baton": baton, "duel": duel}[kind](st, S)
    return A


def braced(st, S, **ch):
    """The guard: up at once, it gives under a blow and holds."""
    a = Move("guard", 0.5, st)
    a.k(0.0, **ch)
    a.k(0.5, **ch)
    a.soft = False
    a.extra += [(c, basics.jolt(v, 0.0, 0.05, 0.30)) for c, v in (("pel", (0.0, -0.05, -0.08)), ("che", (-3.0, -8.0, 0.0)), ("r", (0.0, -0.07, 0.02)), ("look", (0.0, -6.0, 0.0)))]
    return a


def cheering(st, up, down):
    """The weapon is thrust into the air, again and again."""
    a = Move("cheer", 1.2, st, loop=True)
    a.k(0.0, **down).k(0.24, "out", **up).k(0.58, **down).k(0.80, "out", **up).k(1.2, **down)
    a.soft = False
    a.stand = [(0.0, 0.20, 0.34)]
    return a


# --- rifle and bayonet ---------------------------------------------------------------------------------------------------------------

def rifle(st, S):
    A = []
    a = Move("attack", 1.0, st, tail=0.25)          # the bayonet: drawn back, a step, all his weight behind it
    a.travel = PUSH
    a.k(0.40, pel=(-0.02, -0.12, -0.17), r=(-102, 0.34, -0.22), aim=(8, -6), on=(1, 0.46), che=(-58, 3, -4), hip=(-38, 3, 0))
    a.k(0.53, "in", pel=(0.0, -0.24, 0.24), r=(-12, 0.60, -0.10), aim=(0, 1), on=(1, 0.30), che=(-4, 25, 0), hip=(-8, 11, 0))
    a.k(0.62, "out", pel=(0.0, -0.25, 0.27), r=(-10, 0.61, -0.11), aim=(0, 2), on=(1, 0.30), che=(-2, 26, 0), hip=(-6, 12, 0))
    a.k(0.80, pel=(0.0, -0.17, 0.12), r=(-54, 0.42, -0.20), aim=(4, -4), on=(1, 0.40), che=(-34, 12, -2), hip=(-24, 6, 0))
    a.k(1.25, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.40, 0.26), (0.34, 0.88, 0.26), (0.72, 0.42, 0.26)]
    a.hit(0.53)
    A.append(a)
    a = Move("attack2", 1.0, st, tail=0.30)         # a slash from the right shoulder down to the left
    a.travel = PUSH
    a.k(0.38, pel=(-0.05, -0.07, -0.10), r=(-74, 0.36, 0.04), aim=(-116, -46), on=(1, 0.40), che=(-58, -4, -7), hip=(-36, -1, -3))
    a.k(0.50, "in", pel=(0.0, -0.18, 0.14), r=(-8, 0.58, -0.16), aim=(-14, 6), on=(1, 0.36), che=(4, 19, 3), hip=(12, 8, 2))
    a.k(0.575, "lin", pel=(0.05, -0.20, 0.18), r=(44, 0.50, -0.36), aim=(70, 34), on=(1, 0.34), che=(46, 22, 10), hip=(32, 9, 4))
    a.k(0.76, "out", pel=(0.05, -0.17, 0.14), r=(56, 0.44, -0.38), aim=(92, 38), on=(1, 0.34), che=(50, 18, 9), hip=(34, 8, 4))
    a.k(1.30, pose=S)
    a.front = [(0.0, "="), (0.32, "R"), (0.86, "=")]
    a.stand = [(0.0, 0.40, 0.26), (0.32, 0.62, 0.30), (0.9, 0.42, 0.26)]
    a.hit(0.5)
    A.append(a)
    A.append(shoot(st, S))
    A.append(braced(st, S, pel=(0, -0.13, -0.02), hip=(-14, 4, 0), che=(-14, 16, 0), look=(0, 0), r=(-46, 0.40, 0.02), aim=(74, -26), on=(1, 0.60)))
    up = dict(pel=(0, 0.015, 0), hip=(-6, -2, 0), che=(-14, -11, -3), look=(0, -18), r=(-22, 0.20, 0.60), aim=(-10, -62), on=(0, 0.42), l=(34, 0.24, 0.46), openL=0.0)
    dn = dict(pel=(0, -0.06, 0), hip=(-6, 3, 0), che=(-10, 3, -1), look=(0, -8), r=(-34, 0.30, 0.30), aim=(-14, -50), on=(0, 0.42), l=(30, 0.34, 0.10), openL=0.0)
    A.append(cheering(st, up, dn))
    A.append(cower(st, S, r=(-20, 0.24, 0.0), aim=(78, -52), on=(1, 0.52)))
    return A


def shoot(st, S, name="shoot"):
    """Up to the shoulder, a breath, the shot, and the kick goes through him."""
    a = Move(name, 1.4, st)
    aim = dict(pel=(-0.01, -0.05, -0.03), hip=(-36, 1, 0), che=(-44, 4, -2), r=(-28, 0.245, -0.055), aim=(0, 0), on=(1, 0.40), look=(0, 3), elR=(-1.0, -0.35, -0.2))
    a.k(0.32, "out", **aim)
    a.k(0.80, **{**aim, "pel": (-0.01, -0.055, -0.02)})
    a.k(0.845, "out", **{**aim, "pel": (-0.01, -0.06, -0.075), "che": (-49, -5, -3), "r": (-34, 0.205, -0.035), "aim": (-3, -13), "look": (0, -3)})
    a.k(1.04, **aim)
    a.k(1.40, pose=S)
    a.stand = [(0.0, 0.42, 0.26)]
    a.soft = False
    a.hit(0.82)
    return a


def cower(st, S, **hands):
    """Small as he can make himself, the weapon before his face, shaking."""
    a = Move("cower", 1.2, st, loop=True)
    a.k(0.0, pel=(0, -0.36, -0.05), hip=(-6, 16, 0), che=(-8, 50, 0), look=(8, 24), **hands)
    a.soft = False
    a.stand = [(0.0, 0.34, 0.26)]
    w = 2 * math.pi / 1.2
    a.extra += [("pel", lambda t: (0.004 * math.sin(11 * w * t), 0.007 * math.sin(w * t), 0.003 * math.sin(9 * w * t + 1))),
                ("che", lambda t: (1.6 * math.sin(10 * w * t), 1.5 * math.sin(w * t), 1.2 * math.sin(12 * w * t + 0.5))),
                ("look", lambda t: (9.0 * math.sin(w * t), 2.0 * math.sin(11 * w * t + 1.0) - 2.0 * math.sin(1.0), 0.0)),
                ("r", lambda t: (1.0 * math.sin(12 * w * t), 0.0, 0.006 * math.sin(10 * w * t))), ("l", lambda t: (1.0 * math.sin(11 * w * t), 0.0, 0.006 * math.sin(9 * w * t)))]
    return a


# --- one hand: sabre, baton, tools ----------------------------------------------------------------------------------------------------

def saber(st, S):
    A = []
    a = Move("attack", 1.0, st, tail=0.30)          # from the right shoulder, slanting down
    a.travel = PUSH
    a.k(0.38, pel=(-0.03, -0.05, -0.10), r=(-58, 0.28, 0.32), aim=(-140, -52), l=(36, 0.46, -0.16), che=(-50, -8, -8), hip=(-32, -3, -3))
    a.k(0.53, "in", pel=(0.02, -0.19, 0.20), r=(4, 0.62, -0.12), aim=(4, 8), l=(104, 0.38, -0.30), che=(20, 21, 4), hip=(18, 9, 2))
    a.k(0.60, "lin", pel=(0.04, -0.21, 0.23), r=(42, 0.54, -0.40), aim=(62, 44), l=(118, 0.36, -0.36), che=(42, 25, 9), hip=(28, 10, 4))
    a.k(0.78, "out", pel=(0.04, -0.17, 0.16), r=(52, 0.46, -0.44), aim=(84, 50), l=(112, 0.34, -0.38), che=(44, 19, 8), hip=(28, 8, 4))
    a.k(1.30, pose=S)
    a.front = [(0.0, "="), (0.32, "R"), (0.86, "=")]
    a.stand = [(0.0, 0.36, 0.24), (0.32, 0.72, 0.26), (0.9, 0.36, 0.24)]
    a.hit(0.53)
    A.append(a)
    a = Move("attack2", 1.0, st, tail=0.30)         # backhand, level, from the left
    a.travel = PUSH
    a.k(0.37, pel=(0.04, -0.12, -0.08), r=(66, 0.38, -0.04), aim=(128, -8), l=(20, 0.38, -0.30), che=(48, 8, 7), hip=(30, 4, 3))
    a.k(0.50, "in", pel=(0.0, -0.17, 0.14), r=(4, 0.64, -0.08), aim=(8, 0), l=(76, 0.42, -0.30), che=(2, 14, 0), hip=(2, 6, 0))
    a.k(0.565, "lin", pel=(-0.03, -0.15, 0.17), r=(-50, 0.64, 0.02), aim=(-80, -10), l=(104, 0.46, -0.24), che=(-34, 8, -6), hip=(-20, 4, -2))
    a.k(0.78, "out", pel=(-0.03, -0.12, 0.13), r=(-66, 0.58, 0.04), aim=(-106, -14), l=(108, 0.44, -0.28), che=(-42, 4, -7), hip=(-24, 3, -3))
    a.k(1.30, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.36, 0.24), (0.34, 0.66, 0.26), (0.9, 0.36, 0.24)]
    a.hit(0.5)
    A.append(a)
    a = Move("shoot", 1.4, st)                      # the order to fire: the blade goes up, then points at the enemy
    a.k(0.36, "out", pel=(0, 0.0, -0.02), r=(-26, 0.20, 0.60), aim=(-4, -88), l=(70, 0.28, -0.50), che=(-20, -10, -2), hip=(-12, -3, 0), look=(0, -8))
    a.k(0.70, pel=(0, 0.0, -0.02), r=(-26, 0.18, 0.61), aim=(-4, -90), l=(70, 0.28, -0.50), che=(-20, -11, -2), hip=(-12, -3, 0), look=(0, -8))
    a.k(0.82, "in", pel=(0, -0.10, 0.12), r=(-4, 0.64, 0.02), aim=(0, -3), l=(96, 0.34, -0.44), che=(-2, 12, 0), hip=(-2, 5, 0), look=(0, 0))
    a.k(1.08, pel=(0, -0.09, 0.11), r=(-4, 0.63, 0.01), aim=(0, -2), l=(94, 0.34, -0.44), che=(-3, 11, 0), hip=(-3, 5, 0))
    a.k(1.40, pose=S)
    a.stand = [(0.0, 0.36, 0.24), (0.72, 0.62, 0.24), (1.1, 0.36, 0.24)]
    a.hit(0.82)
    A.append(a)
    A.append(braced(st, S, pel=(0, -0.12, -0.03), hip=(-12, 3, 0), che=(-14, 10, 0), look=(0, 0), r=(-30, 0.40, 0.10), aim=(62, -34), l=(62, 0.34, -0.34)))
    up = dict(pel=(0, 0.015, 0), hip=(-6, -2, 0), che=(-14, -12, -3), look=(0, -18), r=(-20, 0.16, 0.64), aim=(-6, -80), l=(34, 0.24, 0.46), openL=0.0)
    dn = dict(pel=(0, -0.06, 0), hip=(-6, 3, 0), che=(-10, 3, -1), look=(0, -8), r=(-34, 0.28, 0.32), aim=(-10, -66), l=(30, 0.34, 0.10), openL=0.0)
    A.append(cheering(st, up, dn))
    A.append(cower(st, S, r=(-52, 0.32, -0.30), aim=(20, -58), l=(-4, 0.26, 0.20)))
    return A


def baton(st, S):
    A = saber(st, S)
    A = [a for a in A if a.name not in ("attack", "shoot", "guard")]
    a = Move("attack", 1.0, st, tail=0.30)          # overhead, down on the head
    a.travel = PUSH
    a.k(0.38, pel=(-0.02, -0.02, -0.10), r=(-34, 0.16, 0.42), aim=(-20, -146), l=(22, 0.50, -0.06), che=(-30, -14, -5), hip=(-20, -5, -1), look=(0, 5))
    a.k(0.53, "in", pel=(0.0, -0.21, 0.20), r=(0, 0.60, -0.12), aim=(0, 22), l=(96, 0.38, -0.32), che=(14, 29, 2), hip=(10, 12, 0), look=(0, 3))
    a.k(0.62, "out", pel=(0.0, -0.24, 0.22), r=(8, 0.54, -0.32), aim=(6, 42), l=(104, 0.36, -0.36), che=(20, 32, 4), hip=(14, 13, 1), look=(0, 3))
    a.k(0.80, pel=(0.0, -0.17, 0.14), r=(2, 0.48, -0.36), aim=(2, 34), l=(96, 0.36, -0.38), che=(12, 22, 3), hip=(8, 9, 1))
    a.k(1.30, pose=S)
    a.front = [(0.0, "="), (0.32, "R"), (0.86, "=")]
    a.stand = [(0.0, 0.36, 0.24), (0.32, 0.70, 0.28), (0.9, 0.36, 0.24)]
    a.hit(0.53)
    A.append(a)
    g = Style(S, hold=0.40, follow=st.follow, weight=st.weight)
    A.append(braced(g, S, pel=(0, -0.13, -0.02), hip=(-8, 5, 0), che=(-8, 14, 0), look=(0, 6), r=(-30, 0.36, 0.16), aim=(80, -8), on=(1, 0.42)))
    return A


def shield(st, S):
    """The shield stays between him and the enemy; the baton comes over its edge."""
    fk = lambda ua, fa: {"upperarm_L": ua, "forearm_L": fa}
    A = []
    a = Move("attack", 1.0, st, tail=0.30)
    a.travel = PUSH
    a.k(0.38, pel=(-0.02, -0.06, -0.12), r=(-46, 0.20, 0.38), aim=(-24, -128), che=(4, -6, -4), hip=(10, -2, 0), look=(0, 4), **fk((-46, 0, 10), (0, 0, -98)))
    a.k(0.53, "in", pel=(0.0, -0.20, 0.20), r=(-4, 0.60, -0.10), aim=(0, 24), che=(32, 26, 3), hip=(24, 11, 0), look=(0, 3), **fk((-16, 0, 30), (0, 0, -96)))
    a.k(0.62, "out", pel=(0.0, -0.22, 0.22), r=(4, 0.54, -0.30), aim=(6, 42), che=(38, 29, 5), hip=(26, 12, 1), look=(0, 3), **fk((-12, 0, 34), (0, 0, -96)))
    a.k(0.80, pel=(0.0, -0.15, 0.12), r=(-10, 0.46, -0.32), aim=(0, 20), che=(26, 18, 3), hip=(20, 8, 1), **fk((-24, 0, 24), (0, 0, -96)))
    a.k(1.30, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.38, 0.28), (0.34, 0.80, 0.28), (0.84, 0.38, 0.28)]
    a.hit(0.53)
    A.append(a)
    a = Move("attack2", 1.0, st, tail=0.30)         # rams with the shield, the whole body behind it
    a.travel = PUSH
    a.k(0.37, pel=(-0.04, -0.18, -0.16), r=(-82, 0.34, -0.34), aim=(-20, -30), che=(-34, 16, -6), hip=(-22, 8, -2), look=(0, 0), **fk((-30, 0, 6), (0, 0, -112)))
    a.k(0.50, "in", pel=(0.02, -0.24, 0.30), r=(-96, 0.42, -0.40), aim=(-50, 10), che=(26, 26, 2), hip=(18, 14, 0), look=(0, -4), **fk((-72, 0, 8), (0, 0, -78)))
    a.k(0.58, "out", pel=(0.02, -0.25, 0.32), r=(-98, 0.42, -0.42), aim=(-56, 14), che=(30, 25, 2), hip=(20, 14, 0), look=(0, -4), **fk((-76, 0, 8), (0, 0, -74)))
    a.k(0.78, pel=(0.0, -0.18, 0.16), r=(-86, 0.38, -0.38), aim=(-34, -8), che=(16, 16, 0), hip=(14, 9, 0), **fk((-54, 0, 10), (0, 0, -88)))
    a.k(1.30, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.38, 0.28), (0.33, 0.86, 0.28), (0.84, 0.38, 0.28)]
    a.hit(0.5)
    A.append(a)
    A += [x for x in saber(st, S) if x.name == "shoot"]
    a = braced(st, S, pel=(0, -0.17, -0.02), hip=(10, 8, 0), che=(10, 20, 0), look=(0, 0), r=(-70, 0.34, -0.36), aim=(0, -46), **fk((-52, 0, 8), (0, 0, -102)))
    a.extra.append(("upperarm_L", basics.jolt((14.0, 0.0, 0.0), 0.0, 0.05, 0.3)))
    A.append(a)
    up = dict(pel=(0, 0.015, 0), hip=(6, -2, 0), che=(2, -10, -3), look=(0, -16), r=(-22, 0.16, 0.62), aim=(-6, -80), **fk((-52, 0, 24), (0, 0, -92)))
    dn = dict(pel=(0, -0.06, 0), hip=(6, 3, 0), che=(4, 4, -1), look=(0, -6), r=(-36, 0.28, 0.30), aim=(-10, -66), **fk((-36, 0, 20), (0, 0, -95)))
    A.append(cheering(st, up, dn))
    a = cower(st, S, r=(-60, 0.30, -0.30), aim=(10, -40), **fk((-84, 0, 4), (0, 0, -106)))
    A.append(a)
    return A


def duel(st, S):
    """A fencer: upright, quick, from the front foot."""
    A = []
    a = Move("attack", 1.0, st, tail=0.30)          # a feint high, then the cut across with a lunge
    a.travel = PUSH
    a.k(0.20, "out", pel=(0, -0.05, 0.02), r=(-14, 0.52, 0.10), aim=(10, -40), l=(118, 0.40, -0.10), che=(8, 4, 0), hip=(12, 2, 0))
    a.k(0.40, pel=(0, -0.10, -0.10), r=(-62, 0.30, 0.34), aim=(-136, -46), l=(60, 0.46, 0.06), che=(-36, -8, -7), hip=(-18, -2, -2))
    a.k(0.53, "in", pel=(0, -0.26, 0.30), r=(0, 0.64, -0.06), aim=(4, 6), l=(138, 0.52, -0.02), che=(26, 20, 3), hip=(24, 9, 1))
    a.k(0.60, "lin", pel=(0, -0.27, 0.32), r=(40, 0.58, -0.30), aim=(64, 34), l=(146, 0.50, -0.08), che=(42, 21, 7), hip=(30, 10, 3))
    a.k(0.78, "out", pel=(0, -0.20, 0.20), r=(44, 0.50, -0.32), aim=(76, 36), l=(140, 0.44, -0.16), che=(38, 15, 6), hip=(28, 7, 2))
    a.k(1.30, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.40, 0.16), (0.36, 0.98, 0.16), (0.82, 0.42, 0.16)]
    a.hit(0.53)
    A.append(a)
    a = Move("attack2", 1.0, st, tail=0.32)         # wound up over the left shoulder, a wide flat cut from the longest lunge he has
    a.travel = PUSH
    a.k(0.36, pel=(0.03, -0.16, -0.14), r=(74, 0.32, 0.12), aim=(150, -14), l=(100, 0.30, -0.34), che=(62, 4, 8), hip=(44, 3, 3))
    a.k(0.50, "in", pel=(0.0, -0.32, 0.34), r=(6, 0.66, -0.06), aim=(10, 0), l=(140, 0.50, -0.06), che=(10, 20, 0), hip=(14, 10, 0))
    a.k(0.565, "lin", pel=(-0.02, -0.32, 0.37), r=(-52, 0.66, 0.0), aim=(-84, -4), l=(150, 0.54, -0.02), che=(-26, 16, -6), hip=(-8, 9, -2))
    a.k(0.80, "out", pel=(-0.02, -0.26, 0.26), r=(-66, 0.60, 0.02), aim=(-108, -8), l=(146, 0.50, -0.08), che=(-34, 10, -6), hip=(-12, 6, -2))
    a.k(1.32, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.40, 0.16), (0.34, 1.02, 0.18), (0.84, 0.42, 0.16)]
    a.hit(0.5)
    A.append(a)
    A.append(braced(st, S, pel=(0, -0.10, -0.05), hip=(16, 2, 0), che=(10, 4, 0), look=(0, 0), r=(-18, 0.46, 0.08), aim=(46, -48), l=(124, 0.30, -0.44)))
    up = dict(pel=(0, 0.0, 0), hip=(12, -2, 0), che=(6, -8, 0), look=(0, -14), r=(-10, 0.18, 0.62), aim=(0, -86), l=(140, 0.22, -0.40))
    dn = dict(pel=(0, -0.02, 0), hip=(12, 0, 0), che=(6, 0, 0), look=(0, -6), r=(-10, 0.34, 0.06), aim=(0, -84), l=(140, 0.22, -0.40))
    A.append(cheering(st, up, dn))
    a = Move("taunt", 1.4, st)                      # the point at the enemy's throat, then: come here
    a.k(0.26, "out", pel=(0, -0.01, 0.02), r=(-6, 0.64, 0.02), aim=(0, -2), l=(140, 0.22, -0.44), che=(16, -4, 0), hip=(18, -1, 0), look=(0, -7))
    a.k(0.62, pel=(0, -0.01, 0.02), r=(-6, 0.63, 0.02), aim=(0, -2), l=(140, 0.22, -0.44), che=(16, -5, 0), hip=(18, -1, 0), look=(-3, -8))
    low = dict(pel=(0, -0.02, 0.0), r=(-46, 0.44, -0.44), aim=(-10, 44), che=(-6, -3, 0), hip=(4, 0, 0), look=(0, -6))
    a.k(0.80, l=(8, 0.52, -0.02), openL=0.9, **low)
    a.k(0.92, l=(4, 0.34, 0.08), openL=0.2, **low).k(1.03, l=(8, 0.52, -0.02), openL=0.9, **low).k(1.14, l=(4, 0.34, 0.08), openL=0.2, **low)
    a.k(1.24, l=(8, 0.48, -0.06), openL=0.8, **low)
    a.k(1.40, pose=S)
    a.soft = False
    A.append(a)
    return A


# --- what only some of them do ----------------------------------------------------------------------------------------------------------

def flame(st, S):
    """The lance comes down, he leans into it, and swings the jet slowly from one side to the other; it pushes him back."""
    a = Move("flame", 2.4, st)
    b = dict(on=(1, 0.38), look=(0, 2))
    a.k(0.40, "out", pel=(0, -0.12, 0.02), hip=(-28, 5, 0), che=(-34, 12, 0), r=(-46, 0.33, -0.24), aim=(0, 4), **b)
    a.k(0.56, pel=(0, -0.16, -0.05), hip=(-30, 3, 0), che=(-36, 8, 0), r=(-48, 0.30, -0.23), aim=(0, 2), **b)
    a.k(1.25, pel=(-0.03, -0.17, -0.05), hip=(-40, 4, -2), che=(-50, 10, -3), r=(-62, 0.31, -0.24), aim=(-7, 5), **b)
    a.k(2.02, pel=(0.03, -0.17, -0.05), hip=(-16, 4, 2), che=(-20, 10, 3), r=(-30, 0.32, -0.24), aim=(8, 5), **b)
    a.k(2.40, pose=S)
    a.stand = [(0.0, 0.42, 0.26), (0.2, 0.66, 0.34), (2.1, 0.42, 0.26)]
    on = lambda t: basics.smooth(t, 0.45, 0.55) * basics.smooth(2.1 - t, 0.0, 0.12)
    a.extra += [("aim", lambda t: (0.8 * math.sin(t * 71) * on(t), 0.9 * math.sin(t * 83) * on(t), 0.0)), ("che", lambda t: (0.6 * math.sin(t * 67) * on(t), 0.7 * math.sin(t * 59) * on(t), 0.0)),
                ("r", lambda t: (0.0, 0.003 * math.sin(t * 77) * on(t), 0.003 * math.sin(t * 63) * on(t)))]
    return a


def lob(st, S, item, L, take, back, go, free):
    """A grenade, thrown with the left hand over the shoulder: out of the bag (take), far back (back), and the right foot steps into it."""
    a = Move("throw", L, st, tail=0.45)
    a.travel = lambda t: (0.0, 3.0 * min(0.25, max(0.0, t - go + 0.2)))
    a.k(take - 0.03, "out", pel=(0, -0.05, 0), hip=(6, 4, 2), che=(10, 11, 4), look=(22, 20), l=(82, 0.25, -0.54), openL=0.35, **free[0])
    if back > take + 0.30:                                  # there is time to pull the cord
        a.k(take + 0.22, pel=(0, -0.05, 0), hip=(-4, 3, 0), che=(-6, 9, 0), look=(2, 14), l=(6, 0.30, -0.20), openL=0.0, **free[1])
        a.k(take + 0.30, "out", pel=(0, -0.05, -0.01), hip=(0, 2, 0), che=(6, 5, 1), look=(2, 8), l=(40, 0.38, -0.10), openL=0.0, **free[1])
    a.k(back - 0.10, "out", pel=(-0.02, -0.12, -0.12), hip=(40, -1, 4), che=(58, -8, 8), look=(0, -4), l=(130, 0.42, 0.18), elL=(1, 0.25, -0.3), openL=0.0, **free[2])
    a.k(back, pel=(-0.02, -0.13, -0.14), hip=(42, -2, 4), che=(62, -10, 9), look=(0, -5), l=(136, 0.43, 0.17), elL=(1, 0.25, -0.3), openL=0.0, **free[2])
    a.k(go, "in", pel=(0.0, -0.15, 0.17), hip=(-14, 9, -2), che=(-18, 17, -4), l=(12, 0.45, 0.33), elL=(1, 0.6, 0.4), openL=0.5, **free[3])
    a.k(go + 0.10, "out", pel=(0.0, -0.19, 0.22), hip=(-28, 14, -3), che=(-42, 31, -8), look=(0, -4), l=(-28, 0.46, -0.22), openL=0.9, **free[3])
    a.k(go + 0.30, pel=(0.0, -0.13, 0.13), hip=(-20, 9, -2), che=(-28, 19, -5), look=(0, -2), l=(-6, 0.40, -0.32), openL=0.6, **free[3])
    a.k(L + 0.45, pose=S)
    a.front = [(0.0, "="), (back - 0.06, "R"), (go + 0.34, "=")]
    a.stand = [(0.0, 0.40, 0.26), (back - 0.06, 0.74, 0.28), (go + 0.36, 0.40, 0.26)]
    if item:
        a.show(item, (0.0, False), (take, True), (go + 0.005, False))
    a.hit(go)
    return a


def grenade(S):
    """The grenadier: spade in the right hand; a long wind-up, so that everybody sees it coming."""
    st = style_of("saber", S)
    free = [dict(r=(-60, 0.36, -0.42), aim=(-10, 30)), dict(r=(-12, 0.30, -0.24), aim=(-40, -30)), dict(r=(-4, 0.50, -0.06), aim=(-14, -20)), dict(r=(-96, 0.38, -0.36), aim=(-60, 20))]
    return lob(st, S, "grenade", 1.4, 0.24, 0.90, 1.0, free)


def canister(S):
    """The riot policeman's gas: quick, from the belt."""
    st = style_of("baton", S)
    free = [dict(r=(-60, 0.36, -0.40), aim=(-10, 30)), dict(r=(-12, 0.30, -0.24), aim=(-40, -30)), dict(r=(-14, 0.46, -0.14), aim=(-14, -10)), dict(r=(-92, 0.38, -0.36), aim=(-60, 20))]
    return lob(st, S, None, 0.8, 0.07, 0.24, 0.35, free)
