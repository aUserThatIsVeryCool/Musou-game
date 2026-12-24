"""The tyrants: Overseer Brask with his club and the furnace door, Warden Marr with the baton, Colonel Kreutz the fencer and Grand Marshal Vorn
with the gear mace (Commodore Skarn has a file of his own, gen_skarn.py). Their blows land when they always did; the game drives them forward
round the first hit (Enemy._attack_control, Boss._attack_control), push() and the like say the same to their feet."""
import math

import basics
from basics import jolt
from gen_characters import LEGS_NEUTRAL, merge, run_overlay
from glb import Anim
from moves import Fall, Gait, Move, Rise, Style, lay, smooth

HIDE = 0.001
TAU = 2 * math.pi


def push(first, v=3.0, a=0.2, b=0.05):
    return lambda t: (0.0, v * min(a + b, max(0.0, t - (first - a))))


def run(S, T, speed, lean=5, arm=0, amp=48, knee=94, bob=0.07, twist=9, duty=0.29, name="run", **pose):
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.05, 0), "hips": (5, 0, 0), "spine": (15, 0, 0), "chest": (4, 0, 0), "neck": (0, 0, 0), "head": (-14, 0, 0)}, pose)
    a = Anim(name, T, base, loop=True)
    a.overlay(run_overlay(T, amp=amp, knee=knee, bob=bob, arm=arm, twist=twist, lean=lean, duty=duty, speed=speed))
    return a


def gaits(st, S, speed=1.9, T=0.72, stand=(0.44, 0.38)):
    A = []
    for n, way, T_ in (("walk", (0, speed * 1.18), T * 1.33), ("side_l", (speed, 0), T), ("side_r", (-speed, 0), T), ("backstep", (0, -speed * 0.9), T)):
        a = Gait(n, st, way, T=T_, duty=0.60, stand=stand if way[0] or way[1] < 0 else (0.0, 0.22), lift=0.075, bob=0.022, sway=0.032, twist=5.0, carry=0.8)
        a.k(0.0, pose=S)
        a.extra.append(("pel", lambda t: (0.0, -0.03, 0.0)))
        A.append(a)
    return A


def beaten(S, st, hit=0.45, death="death_knees", drop=0.55, death_len=2.2):
    """Blows taken, thrown down, up again, the end."""
    A = []
    for n, yaw in (("hit", 6.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(st, n, hit, yaw, 0.9, travel=(2.0, 16.0)))
    for n in ("knockdown", "knockdown_f"):
        a = Fall(n, n, S)
        a.tail, a.length = a.length - 0.7, 0.7
        A.append(a)
    import moves_soldiers as R
    for n, c, p in (("getup", "knockdown", R.SIT_UP), ("getup_land", "land", R.SIT_UP), ("getup_f", "knockdown_f", R.PUSH_UP), ("getup_land_f", "land_f", R.PUSH_UP)):
        A.append(Rise(n, c, S, [(0.32, p), (0.62, R.SQUAT)], 0.9))
    A += [Fall("land", "land", S, blend=0.0), Fall("land_f", "land_f", S, blend=0.0)]
    A.append(Fall("death", death, S, drop=drop, length=death_len))
    return [lay(a) if isinstance(a, (Fall, Rise)) else a for a in A]


# ---------------------------------------------------------------------------
# Brask: a furnace door strapped to the left arm, a club in the right hand
# ---------------------------------------------------------------------------

def brask(S):
    st = Style(S, follow=(0.60, 0.42), weight=1.4, left=True, tip=1.1)
    fk = lambda ua, fa: {"upperarm_L": ua, "forearm_L": fa}
    guard, low = fk((-62, 0, 18), (0, 0, -100)), fk((-40, 0, 24), (0, 0, -96))
    A = []
    a = basics.idle(st, 6.0, breath=1.7, look=0.8, sway=1.4, grip=1.2)
    A.append(a)
    A.append(run(S, 0.72, 4.3, amp=44, knee=88, twist=9, duty=0.32, upperarm_R=(-10, 0, -22), forearm_R=(-60, 0, 0), **{"weapon@aim": (-20, 40, 0)}))
    A += gaits(st, S)

    a = Move("attack", 1.2, st, tail=0.35)          # the club goes round from the right: he has to turn his whole bulk for it
    a.travel = push(0.66)
    a.k(0.30, pel=(-0.05, -0.10, -0.08), r=(-70, 0.40, -0.26), aim=(-96, 20), che=(-48, 10, -8), hip=(-32, 6, -3), **low)
    a.k(0.52, pel=(-0.08, -0.17, -0.14), r=(-88, 0.46, -0.20), aim=(-146, 6), che=(-68, 7, -10), hip=(-44, 5, -4), **low)
    a.k(0.66, "in", pel=(0.02, -0.23, 0.14), r=(-8, 0.62, -0.20), aim=(-18, 4), che=(8, 22, 3), hip=(14, 10, 2), **fk((-24, 0, 40), (0, 0, -88)))
    a.k(0.735, "lin", pel=(0.08, -0.22, 0.20), r=(50, 0.58, -0.20), aim=(80, 6), che=(54, 20, 11), hip=(38, 9, 5), **fk((-14, 0, 50), (0, 0, -84)))
    a.k(0.90, "out", pel=(0.10, -0.18, 0.18), r=(80, 0.48, -0.20), aim=(130, 8), che=(70, 14, 12), hip=(46, 7, 5), **fk((-16, 0, 48), (0, 0, -86)))
    a.k(1.10, pel=(0.08, -0.16, 0.12), r=(74, 0.46, -0.24), aim=(124, 14), che=(60, 13, 9), hip=(40, 7, 4), **low)
    a.k(1.55, pose=S)
    a.front = [(0.0, "="), (0.44, "R"), (1.08, "=")]
    a.stand = [(0.0, 0.50, 0.40), (0.44, 0.66, 0.44), (1.1, 0.50, 0.38)]
    a.hit(0.66)
    A.append(a)

    a = Move("attack2", 0.8, st, tail=0.35)         # the door, with the shoulder behind it
    a.travel = lambda t: (0.0, 5.0 * min(t, 0.4))
    a.k(0.24, pel=(-0.05, -0.20, -0.12), r=(-84, 0.42, -0.34), aim=(-40, 24), che=(-36, 14, -8), hip=(-22, 9, -3), **fk((-44, 0, 6), (0, 0, -116)))
    a.k(0.40, "in", pel=(0.03, -0.27, 0.32), r=(-104, 0.46, -0.38), aim=(-70, 30), che=(30, 30, 3), hip=(20, 16, 1), look=(0, -4), **fk((-82, 0, 8), (0, 0, -80)))
    a.k(0.50, "out", pel=(0.03, -0.28, 0.34), r=(-104, 0.46, -0.40), aim=(-76, 32), che=(34, 30, 4), hip=(22, 16, 1), look=(0, -4), **fk((-84, 0, 8), (0, 0, -76)))
    a.k(0.80, pel=(0.0, -0.20, 0.18), r=(-90, 0.42, -0.36), aim=(-54, 30), che=(18, 20, 0), hip=(14, 11, 0), **guard)
    a.k(1.15, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.50, 0.38), (0.2, 0.92, 0.38), (0.84, 0.50, 0.38)]
    a.hit(0.4)
    A.append(a)

    a = Move("attack3", 1.5, st, tail=0.40)         # both hands on the club, over the head, and down: the ground gives
    a.travel = push(0.86)
    a.k(0.30, pel=(0.0, -0.18, 0.0), r=(-34, 0.44, -0.44), aim=(-10, 40), on=(1, 0.30), che=(-16, 26, -2), hip=(-10, 12, 0))
    a.k(0.66, "out", pel=(0.0, 0.02, -0.14), r=(-16, 0.10, 0.44), aim=(-10, -150), on=(1, 0.30), che=(-12, -26, -2), hip=(-8, -12, 0), look=(0, 10))
    a.k(0.74, pel=(0.0, 0.03, -0.16), r=(-16, 0.08, 0.45), aim=(-10, -158), on=(1, 0.30), che=(-12, -28, -2), hip=(-8, -13, 0), look=(0, 10))
    a.k(0.86, "in", pel=(0.0, -0.36, 0.24), r=(-4, 0.56, -0.40), aim=(0, 30), on=(1, 0.30), che=(4, 46, 0), hip=(2, 22, 0), look=(0, 6))
    a.k(0.94, "out", pel=(0.0, -0.43, 0.24), r=(-4, 0.52, -0.46), aim=(0, 36), on=(1, 0.30), che=(4, 50, 0), hip=(2, 24, 0), look=(0, 6))
    a.k(1.26, pel=(0.0, -0.36, 0.18), r=(-6, 0.50, -0.45), aim=(0, 32), on=(1, 0.30), che=(2, 42, 0), hip=(1, 20, 0), look=(0, 4))
    a.k(1.50, pel=(0.0, -0.22, 0.06), r=(-24, 0.44, -0.40), aim=(-6, 24), on=(0.6, 0.30), che=(-8, 26, 0), hip=(-6, 13, 0), **low)
    a.k(1.90, pose=S)
    a.front = [(0.0, "="), (0.62, "R"), (1.46, "=")]
    a.stand = [(0.0, 0.50, 0.42), (0.62, 0.66, 0.52), (1.48, 0.50, 0.38)]
    a.hit(0.86)
    A.append(a)

    a = Move("guard", 0.6, st)                      # behind the door: it comes up at once and holds
    G = dict(pel=(0, -0.17, -0.02), hip=(2, 9, 0), che=(2, 23, 0), look=(0, 0), r=(-78, 0.40, -0.34), aim=(-20, 26), **guard)
    a.k(0.0, **G).k(0.6, **G)
    a.soft = False
    a.extra += [("pel", jolt((0, -0.05, -0.08), 0.0, 0.06, 0.4)), ("che", jolt((-4, -8, 0), 0.0, 0.06, 0.4)), ("upperarm_L", jolt((12, 0, 0), 0.0, 0.05, 0.35)), ("look", jolt((0, -6, 0), 0.0, 0.06, 0.35))]
    A.append(a)

    rush = dict(hips=(10, 12, 0), spine=(28, -4, 0), chest=(8, -6, 0), neck=(-16, 0, 0), head=(-12, -10, 0), upperarm_L=(-68, 0, 14), forearm_L=(0, 0, -100), upperarm_R=(10, 0, -24),
                forearm_R=(-50, 0, 0), **{"weapon@aim": (-30, 40, 0)})
    A.append(run(S, 0.56, 10.0, name="charge", amp=54, knee=100, bob=0.08, twist=7, duty=0.2, lean=6, **rush))

    a = Move("throw", 1.1, st, tail=0.35)           # scoops up a slag ingot with both hands and hurls it from below
    a.travel = push(0.62)
    club = dict(r=(-30, 0.42, -0.62), aim=(-150, 30))
    a.k(0.24, pel=(0, -0.40, 0.04), hip=(0, 26, 0), che=(0, 58, 0), look=(0, 24), **{**club, "r": (-16, 0.40, -0.62)}, **fk((-34, -24, 8), (-30, 0, 0)))
    a.k(0.44, pel=(0, -0.36, -0.12), hip=(-14, 24, -2), che=(-26, 50, -4), look=(0, 4), **{**club, "r": (-62, 0.40, -0.60)}, **fk((-6, -34, 0), (-24, 0, 0)))
    a.k(0.62, "in", pel=(0, -0.06, 0.16), hip=(4, -6, 0), che=(6, -14, 0), look=(0, -6), **{**club, "r": (-10, 0.60, 0.06), "aim": (-30, -40)}, **fk((-104, -20, 6), (-14, 0, 0)))
    a.k(0.74, "out", pel=(0, -0.04, 0.17), hip=(6, -8, 0), che=(10, -18, 0), look=(0, -8), **{**club, "r": (-6, 0.50, 0.28), "aim": (-20, -70)}, **fk((-138, -16, 8), (-14, 0, 0)))
    a.k(1.02, pel=(0, -0.10, 0.08), hip=(0, 2, 0), che=(0, 2, 0), look=(0, 0), r=(-36, 0.42, -0.20), aim=(-24, 10), **fk((-70, -4, 18), (0, 0, -60)))
    a.k(1.45, pose=S)
    a.stand = [(0.0, 0.40, 0.48), (0.5, 0.62, 0.44), (1.1, 0.50, 0.38)]
    a.show("ingot", (0.0, False), (0.26, True), (0.625, False))
    a.hit(0.62)
    A.append(a)

    a = Move("roar", 1.6, st)                       # beats the club against the door, twice, then roars
    up = dict(pel=(0, -0.08, 0), che=(-20, 2, -4), hip=(-8, 3, 0), look=(0, -4), r=(-34, 0.26, 0.34), aim=(30, -76), **guard)
    dn = dict(pel=(0, -0.14, 0.02), che=(12, 18, 2), hip=(4, 8, 0), look=(0, 4), r=(6, 0.44, -0.08), aim=(70, 0), **guard)
    a.k(0.14, "out", **up).k(0.26, "in", **dn).k(0.38, "out", **up).k(0.50, "in", **dn)
    wide = dict(pel=(0, -0.18, 0), che=(0, -24, 0), hip=(0, -8, 0), look=(0, -30), r=(-92, 0.56, 0.02), aim=(-80, -46), **fk((-48, 0, 66), (0, 0, -52)))
    a.k(0.76, "out", **wide).k(1.26, **wide)
    a.k(1.60, pose=S)
    a.soft = False
    a.stand = [(0.0, 0.40, 0.52)]
    quake = lambda t: smooth(t, 0.70, 0.82) * smooth(1.40 - t, 0.0, 0.16)
    a.extra += [("che", lambda t: (1.6 * math.sin(t * 61) * quake(t), 1.2 * math.sin(t * 53) * quake(t), 2.0 * math.sin(t * 57) * quake(t))), ("look", lambda t: (3.0 * math.sin(t * 9) * quake(t), 1.5 * math.sin(t * 60) * quake(t), 0.0))]
    A.append(a)
    return A + beaten(S, st)


# ---------------------------------------------------------------------------
# Marr: tall, cold, the steel-capped baton in both hands; pistol, gas grenade and whistle for the left one
# ---------------------------------------------------------------------------

def warden(S):
    st = Style(S, hold=0.52, follow=(0.60, 0.38), weight=0.6, tip=0.8)
    A = []
    a = basics.idle(st, 4.8, breath=0.9, look=0.9, sway=0.8, grip=0.4)        # she taps the baton into her palm
    for t in (0.9, 1.9, 3.7):
        a.extra += [("aim", jolt((0.0, -13.0, 0.0), t - 0.16, t, t + 0.13)), ("r", jolt((0.0, 0.0, -0.012), t - 0.16, t, t + 0.13))]
    A.append(a)
    A.append(run(S, 0.64, 5.0, arm=34, amp=50, knee=96, twist=9, duty=0.28, spine=(12, 0, 0), upperarm_R=(0, 0, -14), forearm_R=(-50, 0, 0), upperarm_L=(-6, 0, 12), forearm_L=(-44, 0, 0),
                 **{"weapon@aim": (0, 24, 0), "ikL": (0, 0.5, 0)}))
    A += gaits(st, S, speed=1.8, T=0.66, stand=(0.30, 0.26))

    a = Move("attack", 1.1, st, tail=0.35)          # forehand down across, and back up the same way
    a.travel = push(0.34)
    a.k(0.19, "out", pel=(-0.03, -0.07, -0.10), r=(-62, 0.28, 0.32), aim=(-130, -56), on=(0, 0.5), l=(38, 0.46, -0.18), che=(-54, -7, -8), hip=(-34, -2, -3))
    a.k(0.34, "in", pel=(0.0, -0.18, 0.16), r=(-2, 0.62, -0.12), aim=(-4, 10), l=(100, 0.42, -0.28), che=(14, 20, 3), hip=(14, 9, 2))
    a.k(0.41, "lin", pel=(0.04, -0.20, 0.20), r=(44, 0.54, -0.38), aim=(66, 42), l=(112, 0.40, -0.34), che=(44, 23, 9), hip=(30, 10, 4))
    a.k(0.52, "out", pel=(0.05, -0.18, 0.12), r=(66, 0.46, -0.30), aim=(112, 30), l=(104, 0.40, -0.34), che=(52, 16, 9), hip=(34, 7, 4))
    a.k(0.66, "in", pel=(0.0, -0.17, 0.22), r=(4, 0.64, -0.06), aim=(6, -4), l=(70, 0.42, -0.30), che=(2, 14, 0), hip=(2, 6, 0))
    a.k(0.73, "lin", pel=(-0.04, -0.13, 0.24), r=(-50, 0.62, 0.14), aim=(-78, -26), l=(100, 0.46, -0.22), che=(-38, 6, -7), hip=(-22, 3, -3))
    a.k(0.88, "out", pel=(-0.04, -0.10, 0.18), r=(-68, 0.52, 0.20), aim=(-112, -38), on=(0, 0.5), l=(104, 0.44, -0.26), che=(-46, 1, -8), hip=(-28, 1, -3))
    a.k(1.45, pose=S)
    a.front = [(0.0, "="), (0.16, "R"), (0.50, "L")]
    a.stand = [(0.0, 0.34, 0.26), (0.16, 0.66, 0.28), (0.96, 0.34, 0.26)]
    a.hit(0.34, 0.66)
    A.append(a)

    a = Move("attack2", 1.1, st, tail=0.35)         # straight down on the skull
    a.travel = push(0.56)
    a.k(0.38, "out", pel=(0.0, 0.0, -0.10), r=(-20, 0.14, 0.46), aim=(-10, -142), on=(1, 0.30), che=(-16, -20, -2), hip=(-10, -8, 0), look=(0, 8))
    a.k(0.56, "in", pel=(0.0, -0.22, 0.24), r=(-2, 0.62, -0.14), aim=(0, 18), on=(1, 0.30), che=(4, 34, 0), hip=(2, 15, 0), look=(0, 4))
    a.k(0.65, "out", pel=(0.0, -0.26, 0.26), r=(-2, 0.56, -0.34), aim=(0, 40), on=(1, 0.30), che=(6, 38, 0), hip=(4, 17, 0), look=(0, 4))
    a.k(0.88, pel=(0.0, -0.20, 0.18), r=(-6, 0.52, -0.36), aim=(2, 34), on=(1, 0.34), che=(2, 28, 0), hip=(0, 12, 0), look=(0, 2))
    a.k(1.45, pose=S)
    a.front = [(0.0, "="), (0.36, "R"), (0.96, "=")]
    a.stand = [(0.0, 0.34, 0.28), (0.36, 0.80, 0.30), (0.98, 0.34, 0.26)]
    a.hit(0.56)
    A.append(a)

    a = Move("attack3", 1.2, st, tail=0.35)         # turns away and round, the baton comes out of the turn
    a.travel = push(0.62)
    a.k(0.24, "out", pel=(0.03, -0.12, -0.04), r=(64, 0.40, -0.10), aim=(120, 0), on=(0, 0.5), l=(30, 0.36, -0.24), che=(50, 8, 7), hip=(34, 4, 3), turn=0)
    a.k(0.48, "in", pel=(0.0, -0.14, 0.04), r=(34, 0.58, -0.10), aim=(66, 0), l=(96, 0.50, -0.12), che=(24, 10, 0), hip=(18, 5, 0), turn=-150)
    a.k(0.62, "lin", pel=(0.0, -0.16, 0.10), r=(-4, 0.66, -0.08), aim=(-8, 2), l=(104, 0.54, -0.08), che=(-6, 11, -5), hip=(-2, 6, -2), turn=-330)
    a.k(0.74, "out", pel=(-0.03, -0.16, 0.10), r=(-48, 0.62, -0.10), aim=(-84, 4), l=(110, 0.50, -0.14), che=(-40, 9, -8), hip=(-26, 5, -3), turn=-360)
    a.k(1.0, pel=(-0.03, -0.12, 0.05), r=(-60, 0.54, -0.12), aim=(-104, 6), on=(0, 0.5), l=(100, 0.42, -0.26), che=(-44, 7, -7), hip=(-28, 4, -3), turn=-360)
    a.k(1.55, pose=S)
    a.stand = [(0.0, 0.34, 0.28), (0.7, 0.44, 0.40), (1.1, 0.34, 0.26)]
    a.hit(0.62)
    A.append(a)

    a = Move("shoot", 1.3, st)                      # the pistol from the hip holster, three rounds, unhurried
    a.travel = push(0.54)
    low = dict(r=(-70, 0.34, -0.56), aim=(-16, 52))
    a.k(0.19, pel=(0.0, -0.04, 0.0), on=(0, 0.5), l=(84, 0.26, -0.56), che=(-10, 2, 4), hip=(-12, 0, 0), look=(4, 6), openL=0.3, **low)
    aim = dict(pel=(0.0, -0.09, 0.02), l=(12, 0.62, 0.02), che=(-50, 3, 0), hip=(-36, 2, 0), look=(0, -1), openL=0.0, elL=(0.4, -1.0, 0.1), **low)
    a.k(0.42, "out", **aim)
    kick = {**aim, "l": (12, 0.56, 0.085), "che": (-55, -3, 1), "look": (0, -4), "pel": (0.0, -0.09, -0.02)}
    for t in (0.50, 0.68, 0.86):
        a.k(t, **aim)
        a.k(t + 0.045, "out", **kick)
    a.k(1.02, **aim)
    a.k(1.15, pel=(0.0, -0.05, 0.0), l=(84, 0.26, -0.56), che=(-12, 2, 4), hip=(-12, 0, 0), look=(2, 3), openL=0.3, **low)
    a.k(1.30, pose=S)
    a.soft = False
    a.stand = [(0.0, 0.34, 0.26), (0.36, 0.50, 0.26), (1.1, 0.34, 0.26)]
    a.show("pistol", (0.0, False), (0.215, True), (1.155, False))
    a.hit(0.54, 0.72, 0.9)
    A.append(a)

    a = Move("throw", 0.9, st, tail=0.35)           # a gas grenade from the belt, overhand
    a.travel = push(0.5)
    low = dict(r=(-66, 0.36, -0.46), aim=(-20, 40), on=(0, 0.5))
    a.k(0.15, pel=(0.0, -0.05, 0.0), l=(76, 0.28, -0.52), che=(8, 6, 3), hip=(4, 2, 0), look=(10, 8), openL=0.2, **low)
    a.k(0.37, "out", pel=(-0.03, -0.10, -0.12), l=(126, 0.36, 0.30), elL=(1, 0.2, 0.2), che=(50, -8, 8), hip=(30, -2, 3), look=(0, -4), openL=0.0, **low)
    a.k(0.50, "in", pel=(0.0, -0.14, 0.14), l=(10, 0.58, 0.34), che=(-20, 20, -4), hip=(-14, 8, 0), openL=0.6, **low)
    a.k(0.60, "out", pel=(0.0, -0.15, 0.16), l=(-14, 0.52, -0.18), che=(-34, 24, -5), hip=(-22, 9, 0), openL=0.9, **low)
    a.k(0.88, pel=(0.0, -0.08, 0.06), l=(16, 0.42, -0.30), che=(-20, 10, -2), hip=(-14, 4, 0), openL=0.5, **low)
    a.k(1.25, pose=S)
    a.front = [(0.0, "="), (0.32, "L")]
    a.stand = [(0.0, 0.34, 0.26), (0.32, 0.64, 0.28), (0.95, 0.34, 0.26)]
    a.show("grenade", (0.0, False), (0.17, True), (0.505, False))
    a.hit(0.5)
    A.append(a)

    a = Move("roar", 1.5, st)                       # the baton goes up, the whistle shrills
    blow = dict(pel=(0.0, -0.06, 0.0), hip=(0, -2, 0), che=(6, -10, 2), look=(0, -8), r=(-20, 0.18, 0.60), aim=(-6, -84), on=(0, 0.5), l=(-6, 0.20, 0.07), elL=(1, -0.3, 0.3), openL=0.0)
    a.k(0.20, "out", **blow).k(0.52, **{**blow, "che": (6, -14, 2), "pel": (0.0, -0.02, 0.0)}).k(1.08, **blow)
    a.k(1.21, pel=(0, -0.04, 0), l=(20, 0.34, -0.16), r=(-40, 0.34, 0.10), aim=(20, -50), che=(0, -3, 0), hip=(-4, 0, 0), look=(0, -4))
    a.k(1.50, pose=S)
    a.soft = False
    a.show("whistle", (0.0, True), (0.21, False), (1.215, True))
    a.show("whistle_h", (0.0, False), (0.21, True), (1.215, False))
    q = lambda t: smooth(t, 0.25, 0.35) * smooth(1.12 - t, 0.0, 0.1)
    a.extra += [("aim", lambda t: (5.0 * math.sin(t * 44) * q(t), 3.0 * math.sin(t * 52) * q(t), 0.0)), ("che", lambda t: (0.0, 1.4 * math.sin(t * 40) * q(t), 0.0))]
    A.append(a)
    return A + beaten(S, st, hit=0.42, death="death_spin", drop=0.25, death_len=2.0)


# ---------------------------------------------------------------------------
# Kreutz: en garde, right foot forward, the left hand on the hip
# ---------------------------------------------------------------------------

def kreutz(S):
    st = Style(S, follow=(0.50, 0.30), weight=0.15, edge=1, tip=0.95)
    A = []
    a = Move("idle", 3.2, st, loop=True)            # light on his feet, the point draws small circles
    a.k(0.0, pose=S)
    a.soft = False
    w = TAU / 0.8
    a.extra += [("pel", lambda t: (0.0, 0.010 * math.sin(w * t), 0.022 * math.sin(TAU * t / 3.2))), ("che", lambda t: (0.0, 1.0 * math.sin(w * t - 0.5) + 0.48, 0.0)),
                ("aim", lambda t: (3.6 * math.sin(TAU * t / 1.6), 3.0 * math.cos(TAU * t / 1.6) - 3.0, 0.0)), ("r", lambda t: (0.0, 0.012 * math.sin(TAU * t / 3.2), 0.006 * math.sin(w * t - 0.6) + 0.0034))]
    A.append(a)
    A.append(run(S, 0.58, 6.0, amp=56, knee=106, bob=0.06, twist=9, lean=5, duty=0.25, spine=(13, 0, 0), chest=(0, 0, 0), upperarm_R=(14, 0, -14), forearm_R=(-24, 0, 0), **{"weapon@aim": (-14, 150, 0)}))
    A += gaits(st, S, speed=2.1, T=0.50, stand=(-0.52, 0.16))

    point = dict(l=(116, 0.22, -0.46))
    a = Move("attack", 0.95, st, tail=0.32)         # cut, cut, thrust
    a.travel = push(0.16, a=0.16)
    a.k(0.075, "out", pel=(0, -0.10, -0.04), r=(-50, 0.32, 0.26), aim=(-110, -50), che=(-10, -5, -6), hip=(14, -1, -2), **point)
    a.k(0.16, "in", pel=(0, -0.19, 0.16), r=(6, 0.64, -0.06), aim=(6, 6), l=(136, 0.40, -0.16), che=(34, 15, 3), hip=(34, 7, 1))
    a.k(0.205, "lin", pel=(0, -0.20, 0.18), r=(44, 0.58, -0.24), aim=(72, 28), l=(140, 0.42, -0.14), che=(48, 16, 6), hip=(40, 8, 2))
    a.k(0.26, "out", pel=(0, -0.18, 0.12), r=(58, 0.50, -0.14), aim=(108, 8), l=(136, 0.40, -0.18), che=(52, 11, 6), hip=(42, 5, 2))
    a.k(0.34, "in", pel=(0, -0.18, 0.18), r=(4, 0.66, 0.0), aim=(4, -4), l=(132, 0.40, -0.16), che=(24, 10, 0), hip=(30, 5, 0))
    a.k(0.385, "lin", pel=(0, -0.17, 0.18), r=(-34, 0.64, 0.08), aim=(-58, -18), l=(134, 0.42, -0.14), che=(-2, 6, -5), hip=(18, 3, -1))
    a.k(0.47, "out", pel=(0, -0.14, -0.10), r=(-60, 0.30, -0.10), aim=(4, -4), l=(124, 0.36, -0.20), che=(-22, 1, -3), hip=(8, 1, 0))
    a.k(0.58, "in", pel=(0, -0.34, 0.40), r=(0, 0.68, -0.04), aim=(0, 0), l=(158, 0.56, -0.04), che=(24, 19, 0), hip=(30, 9, 0))
    a.k(0.72, "out", pel=(0, -0.33, 0.40), r=(0, 0.67, -0.05), aim=(0, 1), l=(158, 0.55, -0.06), che=(24, 18, 0), hip=(30, 9, 0))
    a.k(0.95, pel=(0, -0.20, 0.16), r=(-6, 0.60, -0.08), aim=(2, -2), l=(140, 0.40, -0.24), che=(28, 9, 0), hip=(32, 5, 0))
    a.k(1.27, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.52, 0.16), (0.06, 0.72, 0.16), (0.46, 1.12, 0.16), (0.98, 0.52, 0.16)]
    a.hit(0.16, 0.34, 0.58)
    A.append(a)

    a = Move("attack2", 0.9, st, tail=0.32)         # the long lunge: he flies along the blade (the game carries him to his man)
    a.k(0.17, "out", pel=(0, -0.24, -0.16), r=(-58, 0.28, -0.12), aim=(4, -4), l=(110, 0.26, -0.44), che=(-20, 4, -3), hip=(10, 3, 0))
    a.k(0.30, "smooth", pel=(0, -0.24, 0.24), r=(-14, 0.56, -0.04), aim=(0, 0), l=(150, 0.52, -0.02), che=(14, 26, 0), hip=(22, 16, 0),
        legs={"thigh_R": (-84, -20, 0), "shin_R": (40, 0, 0), "foot_R": (-4, 0, 0), "thigh_L": (34, 6, 10), "shin_L": (22, 0, 0), "foot_L": (34, 0, 0)})
    a.k(0.42, "in", pel=(0, -0.38, 0.56), r=(0, 0.69, -0.04), aim=(0, 1), l=(160, 0.58, 0.02), che=(24, 24, 0), hip=(30, 12, 0))
    a.k(0.60, "out", pel=(0, -0.38, 0.58), r=(0, 0.69, -0.05), aim=(0, 1), l=(160, 0.57, 0.0), che=(24, 23, 0), hip=(30, 12, 0))
    a.k(0.90, pel=(0, -0.24, 0.26), r=(-6, 0.62, -0.08), aim=(2, -2), l=(142, 0.42, -0.22), che=(28, 11, 0), hip=(32, 6, 0))
    a.k(1.22, pose=S)
    a.front = [(0.0, "R")]
    a.stand = [(0.0, 0.52, 0.16), (0.2, 1.20, 0.16), (0.94, 0.52, 0.16)]
    a.free = [(0.18, 0.39)]
    a.hit(0.42)
    A.append(a)

    a = Move("attack3", 1.1, st, tail=0.32)         # a full turn to the right, the cape flies, the cut comes out of it
    a.travel = push(0.6)
    a.k(0.24, "out", pel=(0.02, -0.16, -0.04), r=(66, 0.38, -0.08), aim=(120, 0), l=(104, 0.24, -0.44), che=(62, 9, 6), hip=(48, 5, 2), turn=0)
    a.k(0.46, "in", pel=(0.0, -0.15, 0.04), r=(36, 0.58, -0.08), aim=(68, 0), l=(130, 0.44, -0.10), che=(30, 9, 0), hip=(26, 5, 0), turn=-140)
    a.k(0.60, "lin", pel=(0.0, -0.17, 0.10), r=(-2, 0.67, -0.06), aim=(-4, 2), l=(140, 0.52, -0.04), che=(4, 11, -5), hip=(14, 6, -2), turn=-324)
    a.k(0.71, "out", pel=(-0.02, -0.19, 0.12), r=(-46, 0.64, -0.08), aim=(-82, 4), l=(146, 0.52, -0.06), che=(-26, 10, -8), hip=(0, 5, -3), turn=-360)
    a.k(0.94, pel=(-0.02, -0.15, 0.06), r=(-56, 0.56, -0.10), aim=(-100, 4), l=(138, 0.42, -0.18), che=(-28, 7, -6), hip=(2, 4, -2), turn=-360)
    a.k(1.42, pose=S)
    a.stand = [(0.0, 0.52, 0.16), (0.7, 0.70, 0.24), (1.0, 0.52, 0.16)]
    a.front = [(0.0, "="), (0.68, "R")]
    a.hit(0.6)
    A.append(a)

    a = Move("dash", 0.4, st)                       # out of the way in one flat bound (either side: the feet leave the ground together)
    a.k(0.10, "out", pel=(0, -0.20, 0.0), r=(-8, 0.52, -0.06), aim=(2, -8), l=(130, 0.42, -0.10), che=(28, 14, 0), hip=(34, 8, 0), legs={"thigh_R": (-52, -30, -6), "shin_R": (58, 0, 0), "foot_R": (12, 0, 0), "thigh_L": (-6, 6, 14), "shin_L": (66, 0, 0), "foot_L": (24, 0, 0)})
    a.k(0.24, pel=(0, -0.16, 0.0), r=(-8, 0.54, -0.04), aim=(2, -8), l=(136, 0.44, -0.08), che=(28, 12, 0), hip=(34, 7, 0), legs={"thigh_R": (-46, -30, -6), "shin_R": (44, 0, 0), "foot_R": (4, 0, 0), "thigh_L": (4, 6, 14), "shin_L": (50, 0, 0), "foot_L": (10, 0, 0)})
    a.k(0.40, pose=S)
    a.free = [(0.02, 0.27)]
    A.append(a)

    a = Move("guard", 0.5, st)                      # the high parry, the blade slants across above his head
    G = dict(pel=(0, -0.13, -0.05), hip=(26, 1, 0), che=(20, -3, 0), look=(0, 0), r=(-14, 0.42, 0.26), aim=(58, 16), l=(118, 0.24, -0.44))
    a.k(0.0, **G).k(0.5, **G)
    a.soft = False
    a.extra += [("pel", jolt((0, -0.04, -0.06), 0.0, 0.05, 0.3)), ("che", jolt((-3, -6, 0), 0.0, 0.05, 0.3)), ("r", jolt((0, -0.06, -0.06), 0.0, 0.04, 0.28)), ("aim", jolt((-6, 8, 0), 0.0, 0.04, 0.3))]
    A.append(a)

    a = Move("roar", 1.6, st)                       # the salute of the fencing floor: hilt before the face, then the blade cuts down to the side
    up = dict(pel=(0, -0.01, 0), hip=(4, -1, 0), che=(2, -5, 0), look=(0, -7), r=(-10, 0.27, -0.10), aim=(0, -89), l=(116, 0.22, -0.46), elR=(-0.8, -1, 0.1))
    a.k(0.34, **up).k(0.80, **up)
    dn = dict(pel=(0, -0.02, 0), hip=(-6, -1, 0), che=(-12, -4, -2), look=(0, -9), r=(-62, 0.48, -0.44), aim=(-42, 52), l=(116, 0.22, -0.46))
    a.k(0.98, "out", **dn).k(1.30, **dn)
    a.k(1.60, pose=S)
    a.stand = [(0.0, 0.10, 0.16), (1.34, 0.52, 0.16)]
    A.append(a)
    return A + beaten(S, st, hit=0.42, death="death_spin", drop=0.3, death_len=2.0)


# ---------------------------------------------------------------------------
# Vorn: the gear mace, taller than a man, in both hands
# ---------------------------------------------------------------------------

def vorn(S):
    st = Style(S, hold=0.50, follow=(0.62, 0.42), weight=1.5, tip=1.5)
    A = [basics.idle(st, 6.0, breath=1.5, look=0.7, sway=1.2, grip=1.3)]
    A.append(run(S, 0.72, 4.8, amp=50, knee=94, twist=9, duty=0.3, **{"weapon@aim": (40, -50, 0)}))
    A += gaits(st, S, speed=1.9, T=0.74)

    a = Move("attack", 1.3, st, tail=0.40)          # the great sweep: he lets himself fall into it
    a.travel = push(0.72)
    a.k(0.34, pel=(-0.06, -0.12, -0.10), r=(-66, 0.42, -0.26), aim=(-104, 8), on=(1, 0.44), che=(-50, 9, -8), hip=(-34, 6, -3))
    a.k(0.58, pel=(-0.10, -0.18, -0.18), r=(-86, 0.44, -0.20), aim=(-148, 2), on=(1, 0.40), che=(-68, 6, -12), hip=(-46, 4, -5))
    a.k(0.72, "in", pel=(0.0, -0.26, 0.12), r=(-10, 0.60, -0.22), aim=(-22, 4), on=(1, 0.42), che=(6, 20, 4), hip=(14, 10, 3))
    a.k(0.80, "lin", pel=(0.09, -0.24, 0.18), r=(50, 0.58, -0.20), aim=(78, 4), on=(1, 0.40), che=(54, 17, 12), hip=(38, 9, 5))
    a.k(0.98, "out", pel=(0.12, -0.18, 0.16), r=(78, 0.48, -0.18), aim=(134, 2), on=(1, 0.36), che=(70, 11, 13), hip=(46, 6, 6))
    a.k(1.22, pel=(0.09, -0.16, 0.10), r=(74, 0.46, -0.22), aim=(130, 8), on=(1, 0.36), che=(62, 11, 10), hip=(42, 6, 4))
    a.k(1.70, pose=S)
    a.front = [(0.0, "="), (0.50, "R"), (1.2, "=")]
    a.stand = [(0.0, 0.52, 0.40), (0.50, 0.68, 0.44), (1.24, 0.54, 0.36)]
    a.hit(0.72)
    A.append(a)

    a = Move("attack2", 1.5, st, tail=0.42)         # he leaps with the mace over his head and comes down like a wall (the game carries him)
    a.k(0.20, "out", pel=(0.0, -0.36, -0.04), r=(-44, 0.42, -0.42), aim=(-16, 28), on=(1, 0.48), che=(-24, 34, -3), hip=(-14, 18, 0), look=(0, -4))
    a.k(0.42, "out", pel=(0.0, 0.42, 0.06), r=(-20, 0.18, 0.36), aim=(-8, -118), on=(1, 0.46), che=(-12, -12, 0), hip=(-8, -4, 0), look=(0, 14),
        legs={"thigh_L": (-74, 0, 12), "shin_L": (96, 0, 0), "foot_L": (24, 0, 0), "thigh_R": (-24, 0, -10), "shin_R": (84, 0, 0), "foot_R": (28, 0, 0)})
    a.k(0.64, "smooth", pel=(0.0, 0.62, 0.12), r=(-18, 0.02, 0.44), aim=(-6, -172), on=(1, 0.44), che=(-8, -30, 0), hip=(-6, -16, 0), look=(0, 26),
        legs={"thigh_L": (-20, 0, 12), "shin_L": (92, 0, 0), "foot_L": (30, 0, 0), "thigh_R": (22, 0, -10), "shin_R": (90, 0, 0), "foot_R": (34, 0, 0)})
    a.k(0.855, "in", pel=(0.0, -0.40, 0.32), r=(-4, 0.56, -0.40), aim=(0, 34), on=(1, 0.42), che=(4, 48, 0), hip=(2, 23, 0), look=(0, 6),
        legs={"thigh_L": (-74, 0, 12), "shin_L": (88, 0, 0), "foot_L": (-10, 0, 0), "thigh_R": (-16, 0, -14), "shin_R": (80, 0, 0), "foot_R": (-30, 0, 0)})
    a.k(0.94, "out", pel=(0.0, -0.48, 0.32), r=(-4, 0.52, -0.46), aim=(0, 40), on=(1, 0.42), che=(4, 52, 0), hip=(2, 25, 0))
    a.k(1.26, pel=(0.0, -0.42, 0.26), r=(-6, 0.51, -0.45), aim=(0, 36), on=(1, 0.44), che=(2, 45, 0), hip=(1, 21, 0), look=(0, 4))
    a.k(1.50, pel=(0.0, -0.28, 0.12), r=(-26, 0.44, -0.38), aim=(-6, 14), on=(1, 0.48), che=(-10, 28, 0), hip=(-8, 14, 0), look=(0, 0))
    a.k(1.92, pose=S)
    a.front = [(0.0, "="), (0.6, "R"), (1.5, "=")]
    a.stand = [(0.0, 0.52, 0.40), (0.7, 0.74, 0.52), (1.5, 0.54, 0.36)]
    a.hit(0.86)
    A.append(a)

    a = Move("attack3", 1.6, st, tail=0.42)         # two turns with the mace flying out: he hangs back against it like a hammer thrower
    a.travel = push(0.62)
    a.k(0.40, "out", pel=(-0.08, -0.20, -0.06), r=(-74, 0.46, -0.26), aim=(-132, 6), on=(1, 0.40), che=(-62, 9, -10), hip=(-44, 5, -4), turn=0)
    a.k(0.62, "in", pel=(0.0, -0.20, -0.08), r=(-10, 0.64, -0.20), aim=(-22, 2), on=(1, 0.40), che=(-4, 2, 6), hip=(0, 0, 3), turn=70)
    a.k(0.90, "lin", pel=(0.0, -0.18, -0.09), r=(-6, 0.66, -0.12), aim=(-16, -4), on=(1, 0.40), che=(0, -5, 8), hip=(2, -4, 4), turn=350)
    a.k(1.20, "lin", pel=(0.0, -0.22, -0.07), r=(-6, 0.65, -0.20), aim=(-14, 4), on=(1, 0.40), che=(2, -1, 7), hip=(4, -2, 4), turn=670)
    a.k(1.34, "out", pel=(0.06, -0.28, 0.04), r=(46, 0.56, -0.26), aim=(74, 8), on=(1, 0.38), che=(44, 14, 11), hip=(30, 7, 5), turn=720)
    a.k(1.60, pel=(0.07, -0.22, 0.04), r=(62, 0.48, -0.26), aim=(106, 12), on=(1, 0.38), che=(52, 14, 9), hip=(34, 7, 4), turn=720)
    a.k(2.02, pose=S)
    a.stand = [(0.0, 0.52, 0.42), (1.3, 0.46, 0.58), (1.64, 0.54, 0.36)]
    a.hit(0.62, 0.82, 1.02, 1.2)
    A.append(a)

    a = Move("roar", 1.6, st)                       # the mace set down with a blow, the chest thrown open
    a.k(0.16, "out", pel=(0, -0.04, 0), r=(-54, 0.34, 0.06), aim=(-4, -84), on=(0, 0.5), l=(60, 0.42, -0.20), che=(-20, -4, -2), hip=(-12, 0, 0), look=(0, -4))
    wide = dict(pel=(0, -0.13, 0), hip=(-4, -6, 0), che=(-6, -20, 0), look=(0, -28), r=(-66, 0.50, -0.12), aim=(-4, -88), on=(0, 0.5), l=(72, 0.62, -0.04), openL=0.3)
    a.k(0.34, "in", **{**wide, "pel": (0, -0.17, 0), "r": (-66, 0.50, -0.20)}).k(0.56, **wide).k(1.20, **wide)
    a.k(1.60, pose=S)
    a.soft = False
    a.stand = [(0.0, 0.34, 0.54)]
    quake = lambda t: smooth(t, 0.34, 0.50) * smooth(1.36 - t, 0.0, 0.18)
    a.extra += [("che", lambda t: (1.4 * math.sin(t * 61) * quake(t), 1.2 * math.sin(t * 53) * quake(t), 1.8 * math.sin(t * 57) * quake(t))), ("look", lambda t: (2.6 * math.sin(t * 9) * quake(t), 1.4 * math.sin(t * 60) * quake(t), 0.0)),
                ("l", lambda t: (2.0 * math.sin(t * 58) * quake(t), 0.0, 0.0))]
    A.append(a)
    return A + beaten(S, st)
