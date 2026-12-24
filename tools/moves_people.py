"""People without weapons: townsfolk, workers, freed prisoners. They stand about with their weight on one leg and look round, walk with their
arms swinging, run for their lives bent forward, throw stones with the whole body, cheer each in their own way, and cower."""
import math

from gen_characters import LEGS_NEUTRAL, merge, run_overlay
from glb import Anim
from moves import Move, Style, smooth

TAU = 2 * math.pi


def wave(T, n, a, ph=0.0):
    """A quiet sway that closes after T seconds: n times round."""
    return lambda t: a * math.sin(TAU * n * t / T + ph)


def three(x=None, y=None, z=None):
    return lambda t: (x(t) if x else 0.0, y(t) if y else 0.0, z(t) if z else 0.0)


def breathe(m, T, n=2, amt=1.0):
    m.extra += [("che", three(y=wave(T, n, 0.9 * amt))), ("pel", three(y=wave(T, n, 0.004 * amt, 0.5))),
                ("r", three(z=wave(T, n, 0.006 * amt, -0.4))), ("l", three(z=wave(T, n, 0.006 * amt, -0.4)))]


def walk(name, base, T, amp, knee, arm, speed, bob=0.016, sway=0.030, twist=5.0, roll=3.0, lean=0.0):
    """An easy walk: the hips go from leg to leg, the shoulders against them, the arms swing from the shoulder."""
    a = Anim(name, T, base, loop=True)
    a.overlay(run_overlay(T, gait="walk", amp=amp, knee=knee, arm=0, twist=twist, duty=0.60, speed=speed))
    w = TAU / T
    d = 0.30 * T

    def fn(b, t):
        s, u = math.cos(w * (t - d)), math.cos(2 * w * (t - d))         # +1: on the left leg; +1: a foot right under the body
        q = math.sin(w * (t - d) + 0.12)                                # +1: the left leg behind, the left arm ahead
        if b in ("upperarm_L", "upperarm_R"):
            q = q if b[-1] == "L" else -q
            return (-arm * (0.80 * q - 0.10), 0, 0)
        if b in ("forearm_L", "forearm_R"):                             # (it swings after the upper arm)
            q = math.sin(w * (t - d) - 0.35) * (1 if b[-1] == "L" else -1)
            return (-0.55 * arm * (1.0 + q), 0, 0)
        if b == "root":
            return (sway * s, bob * u, 0.0)
        if b == "hips":
            return (0.0, 0.0, roll * s)
        if b == "spine":
            return (lean, 0.0, -0.7 * roll * s)
        if b == "chest":
            return (0.0, 0.0, -0.6 * roll * s)
        if b == "head":
            return (-lean + 1.0 * u, 0.0, 0.3 * roll * s)
        return None
    a.overlay(fn)
    return a


def crying(name, T, st, high=1.0):
    """Both arms up, hopping from joy; the hands go to and fro each in its own time."""
    a = Move(name, T, st, loop=True)
    up = dict(pel=(0, -0.02, 0), che=(0, -9, 0), hip=(0, -2, 0), look=(0, -16), r=(-52, 0.22, 0.50 * high), l=(52, 0.26, 0.48 * high), openL=0.75, openR=0.75, elR=(-1, 0.1, 0.2), elL=(1, 0.1, 0.2))
    a.k(0.0, **up)
    a.soft = False
    hop = lambda t: max(0.0, math.sin(TAU * 2 * t / T)) ** 0.8
    a.extra += [("pel", lambda t: (0.018 * math.sin(TAU * t / T), 0.10 * hop(t) - 0.05 * max(0.0, -math.sin(TAU * 2 * t / T)), 0.0)),
                ("r", three(wave(T, 2, 9), wave(T, 2, 0.05, 0.6), wave(T, 2, 0.07, 0.9))), ("l", three(wave(T, 2, -8, 0.7), wave(T, 2, 0.05, 1.3), wave(T, 2, 0.06, 1.5))),
                ("che", three(wave(T, 1, 5), wave(T, 2, 2.5), wave(T, 1, 3, 0.8))), ("look", three(wave(T, 1, 9, 0.5), wave(T, 2, 2)))]
    a.free = [(0.02 * T, 0.40 * T), (0.52 * T, 0.90 * T)]
    return a


def civilian():
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.012, 0), "hips": (0, -6, 0), "spine": (3, 3, 0), "chest": (1, 2, 0), "head": (3, 2, 0), "upperarm_R": (-4, 0, 8), "forearm_R": (-20, 0, 0),
                             "upperarm_L": (-7, 0, -8), "forearm_L": (-24, 0, 0), "thigh_L": (-5, 4, 4), "shin_L": (7, 0, 0), "foot_L": (-2, -4, 0), "thigh_R": (3, -6, -4), "shin_R": (3, 0, 0),
                             "foot_R": (-6, 6, 0)})
    st = Style(S, follow=(0.45, 0.25), weight=0.7)
    A = []
    T = 5.6
    a = Move("idle", T, st, loop=True)               # weight on one leg, then on the other; a look over the shoulder
    side = dict(l=(58, 0.25, -0.62), r=(-58, 0.25, -0.62), openL=0.55, openR=0.55)
    a.k(0.0, pel=(-0.045, -0.018, 0), hip=(-6, 1, -3.0), che=(-3, 4, 2.0), look=(4, 3), **side)
    a.k(1.6, pel=(-0.050, -0.020, 0), hip=(-7, 1, -3.4), che=(-9, 4, 2.4), look=(-34, 1), **side)
    a.k(2.5, pel=(-0.045, -0.020, 0), hip=(-6, 1, -3.0), che=(-8, 4, 2.0), look=(-30, 4), **side)
    a.k(3.4, pel=(0.040, -0.018, 0), hip=(2, 1, 3.0), che=(5, 4, -2.0), look=(16, 2), **side)
    a.k(4.6, pel=(0.046, -0.022, 0), hip=(3, 1, 3.4), che=(8, 5, -2.4), look=(28, 6), **side)
    a.soft = False
    breathe(a, T)
    a.steps = []
    A.append(a)

    a = Move("idle_b", 4.4, st)                      # arms folded, a shake of the head
    fold = dict(l=(-10, 0.30, -0.28), r=(16, 0.27, -0.24), elL=(1, -1, -0.1), elR=(-1, -1, -0.1), openL=0.3, openR=0.3)
    a.k(0.0, pose=S)
    a.k(0.7, pel=(0.04, -0.02, 0), hip=(2, 0, 3), che=(2, 0, -2), look=(0, 0), **fold)
    a.k(1.5, pel=(0.045, -0.02, 0), hip=(2, 0, 3.3), che=(4, 1, -2), look=(14, 6), **fold).k(1.85, look=(-14, 7)).k(2.2, look=(13, 7)).k(2.55, look=(-8, 5))
    a.k(3.4, pel=(-0.03, -0.02, 0), hip=(-4, 0, -3), che=(-4, 1, 2), look=(-6, 2), **fold)
    a.k(4.4, pose=S)
    breathe(a, 4.4)
    A.append(a)

    a = Anim("run", 0.62, merge(S, LEGS_NEUTRAL, {"hips": (6, 0, 0), "spine": (12, 0, 0), "chest": (4, 0, 0), "head": (-14, 0, 0), "upperarm_R": (-2, 0, 9), "forearm_R": (-62, 0, 0),
                                                  "upperarm_L": (-2, 0, -9), "forearm_L": (-62, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.62, amp=50, knee=96, bob=0.055, arm=46, arms_free=True, twist=11, lean=4, duty=0.30, speed=3.9))
    A.append(a)
    A.append(walk("walk", merge(S, LEGS_NEUTRAL, {"hips": (0, 0, 0), "spine": (4, 0, 0), "chest": (1, 0, 0), "head": (-2, 0, 0), "upperarm_R": (2, 0, 8), "forearm_R": (-8, 0, 0), "upperarm_L": (2, 0, -8), "forearm_L": (-9, 0, 0)}),
                  1.02, 25, 56, 19, 1.35))
    A.append(crying("cheer", 1.1, st))

    a = Move("cheer_b", 1.3, st, loop=True)          # a fist beats the air, the other hand calls the others on
    a.k(0.0, "smooth", pel=(0.02, -0.05, 0.03), hip=(-10, 3, 2), che=(-16, 8, 2), look=(0, -4), r=(-34, 0.30, 0.02), elR=(-1, -0.6, 0.3), openR=0.0, l=(48, 0.36, -0.20), openL=0.6)
    a.k(0.22, "out", pel=(0.0, 0.015, 0.0), hip=(4, -2, 0), che=(14, -8, -2), look=(0, -14), r=(-24, 0.24, 0.44), elR=(-1, 0.1, 0.3), openR=0.0, l=(60, 0.34, -0.26), openL=0.6)
    a.k(0.46, pel=(0.01, -0.03, 0.02), hip=(-2, 2, 1), che=(2, 3, 0), look=(4, -6), r=(-30, 0.28, 0.16), elR=(-1, -0.4, 0.3), openR=0.0, l=(40, 0.40, -0.12), openL=0.7)
    a.k(0.65, pel=(0.02, -0.05, 0.03), hip=(-8, 3, 2), che=(-12, 7, 2), look=(8, -4), r=(-34, 0.30, 0.04), elR=(-1, -0.6, 0.3), openR=0.0, l=(20, 0.42, 0.04), openL=0.7)
    a.k(0.88, "out", pel=(0.0, 0.015, 0.0), hip=(4, -2, 0), che=(12, -8, -2), look=(10, -14), r=(-24, 0.24, 0.44), elR=(-1, 0.1, 0.3), openR=0.0, l=(34, 0.36, -0.10), openL=0.6)
    a.k(1.12, pel=(0.01, -0.03, 0.02), hip=(-2, 2, 1), che=(0, 3, 0), look=(4, -6), r=(-30, 0.28, 0.16), elR=(-1, -0.4, 0.3), openR=0.0, l=(46, 0.36, -0.18), openL=0.6)
    a.soft = False
    a.stand = [(0.0, 0.24, 0.28)]
    A.append(a)

    a = Move("clap", 1.0, st, loop=True)             # clapping over the shoulder
    for i in range(3):
        t = i / 3.0
        a.k(t, "in", pel=(0, -0.02, 0), hip=(2, 0, 0), che=(4, 1, 0), look=(0, -6), r=(4, 0.33, -0.02), l=(12, 0.33, -0.02), openL=1.0, openR=1.0)
        a.k(t + 0.17, "out", pel=(0, -0.03, 0), hip=(2, 1, 0), che=(4, 3, 0), look=(0, -4), r=(-14, 0.34, -0.06), l=(32, 0.34, -0.05), openL=1.0, openR=1.0)
    a.soft = False
    a.extra += [("pel", three(wave(1.0, 1, 0.012))), ("look", three(wave(1.0, 1, 5)))]
    A.append(a)

    a = Move("throw", 0.7, st, tail=0.55)            # a stone, with a step and the whole body behind it
    a.k(0.19, "out", pel=(-0.05, -0.10, -0.12), hip=(-46, 1, -4), che=(-62, -9, -9), look=(0, -2), r=(-134, 0.42, 0.18), elR=(-1, 0.25, -0.3), openR=0.0, l=(4, 0.50, 0.08), elL=(1, 0.2, 0.4), openL=0.8)
    a.k(0.30, "in", pel=(0.02, -0.12, 0.14), hip=(18, 8, 2), che=(20, 16, 4), look=(0, 0), r=(-14, 0.44, 0.34), elR=(-1, 0.6, 0.4), openR=0.5, l=(76, 0.34, -0.22), openL=0.5)
    a.k(0.40, "out", pel=(0.05, -0.17, 0.22), hip=(34, 13, 3), che=(48, 32, 8), look=(0, -4), r=(30, 0.46, -0.24), openR=0.8, l=(116, 0.32, -0.26), openL=0.5)
    a.k(0.66, pel=(0.04, -0.12, 0.17), hip=(26, 9, 2), che=(38, 22, 5), look=(0, -2), r=(28, 0.38, -0.40), openR=0.6, l=(96, 0.28, -0.40), openL=0.5)
    a.k(1.25, pose=S)
    a.front = [(0.0, "="), (0.15, "L"), (0.80, "=")]
    a.stand = [(0.0, 0.10, 0.22), (0.15, 0.62, 0.26), (0.80, 0.10, 0.22)]
    a.hit(0.3)
    A.append(a)

    a = Move("wave", 1.0, st, loop=True)             # one arm up, waving from elbow and wrist
    a.k(0.0, pel=(0.03, -0.01, 0), hip=(-2, 0, 2.5), che=(-6, -4, 3), look=(0, -8), r=(-34, 0.32, 0.36), elR=(-1, -0.3, 0.1), openR=1.0, l=(60, 0.24, -0.61), openL=0.5)
    a.soft = False
    a.extra += [("r", three(wave(1.0, 2, 24), wave(1.0, 2, 0.02, 1.5), wave(1.0, 2, 0.025, 1.0))), ("che", three(None, None, wave(1.0, 2, 1.6, 0.4))), ("pel", three(wave(1.0, 1, 0.010), wave(1.0, 2, 0.006)))]
    A.append(a)

    return A + [cower(S), pull()]


def cower(S):
    """Down on the knees, curled up, arms over the head; shivering, and now and then a look up that is regretted at once."""
    P = merge(S, {"root": (0, -0.49, -0.12), "hips": (22, 0, 0), "spine": (28, 0, 0), "chest": (18, 0, 0), "neck": (6, 0, 0), "head": (16, 0, 0), "upperarm_R": (-100, -10, 30), "forearm_R": (-132, 0, 0),
                  "upperarm_L": (-96, 10, -32), "forearm_L": (-130, 0, 0), "thigh_L": (-68, 0, 10), "shin_L": (132, 0, 0), "foot_L": (40, 0, 0), "thigh_R": (-58, 0, -10), "shin_R": (126, 0, 0), "foot_R": (40, 0, 0)})
    T = 3.6
    a = Anim("cower", T, P, loop=True)
    a.key(1.5, P).key(1.85, {"spine": (18, 0, 0), "chest": (8, 6, 0), "neck": (-8, 8, 0), "head": (-10, 18, 0), "upperarm_L": (-84, 4, -26)}, "smooth")
    a.key(2.15, {"spine": (18, 0, 0), "chest": (8, -4, 0), "neck": (-8, -8, 0), "head": (-10, -16, 0)}, "smooth").key(2.35, P, "out").key(T, P)
    n = lambda k: TAU * k / T
    a.overlay(lambda bone, t: (1.6 * math.sin(n(3) * t), 0.8 * math.sin(n(34) * t), 1.3 * math.sin(n(31) * t)) if bone == "chest" else (0, -2 * math.sin(n(2) * t), 1.8 * math.sin(n(33) * t + 1.0)) if bone == "head"
              else (0.002 * math.sin(n(32) * t), 0.007 * math.sin(n(3) * t), 0) if bone == "root" else (1.2 * math.sin(n(35) * t), 0, 0) if bone in ("forearm_L", "forearm_R") else None)
    a.footwork = False
    return a


def pull():
    """Hauling on a rope: the weight falls back into it, the arms stay long, then hand over hand for the next one."""
    from gen_characters import PULL
    a = Anim("pull", 1.3, PULL, loop=True)
    heave = merge(PULL, {"root": (0, -0.17, -0.16), "hips": (-28, 0, 0), "spine": (-20, 0, 0), "chest": (-12, 0, 0), "neck": (6, 0, 0), "head": (20, 0, 0), "upperarm_R": (-22, 0, 14), "forearm_R": (-40, 0, 0),
                         "upperarm_L": (-19, 0, -14), "forearm_L": (-43, 0, 0), "thigh_L": (-50, 0, 6), "shin_L": (30, 0, 0), "thigh_R": (22, 0, -6), "shin_R": (40, 0, 0)})
    ready = merge(PULL, {"root": (0, -0.10, 0.04), "head": (4, 0, 0)})
    a.key(0.0, PULL).key(0.16, ready, "smooth").key(0.52, heave, "in").key(0.66, merge(heave, {"root": (0, -0.19, -0.19)}), "out").key(0.90, heave).key(1.3, PULL)
    a.overlay(lambda bone, t: (0, 0, 1.4 * math.sin(TAU * t / 1.3 * 8) * smooth(t, 0.30, 0.45) * smooth(0.95 - t, 0.0, 0.15)) if bone == "chest" else None)
    return a


def prisoner():
    """Tired and thin; a hand on the ribs, a limp."""
    S = merge(LEGS_NEUTRAL, {"root": (0, -0.035, 0), "hips": (0, -5, 0), "spine": (13, 0, 0), "chest": (6, 0, 0), "neck": (4, 0, 0), "head": (14, 0, 0), "upperarm_R": (-20, 0, 8), "forearm_R": (-74, 0, 0),
                             "upperarm_L": (-22, 0, -8), "forearm_L": (-75, 0, 0), "thigh_L": (-6, 3, 4), "shin_L": (12, 0, 0), "foot_L": (-6, 0, 0), "thigh_R": (0, -5, -4), "shin_R": (9, 0, 0), "foot_R": (-9, 4, 0)})
    st = Style(S, follow=(0.40, 0.22), weight=0.9)
    A = []
    T = 5.2
    a = Move("idle", T, st, loop=True)
    hug = dict(l=(-6, 0.27, -0.34), r=(12, 0.25, -0.30), openL=0.4, openR=0.4, elL=(1, -1, -0.2), elR=(-1, -1, -0.2))
    a.k(0.0, pel=(-0.035, -0.045, 0), hip=(-4, 5, -2.5), che=(-2, 21, 2), look=(0, 24), **hug)
    a.k(1.7, pel=(-0.040, -0.050, 0), hip=(-4, 5, -3), che=(-4, 23, 2.4), look=(-20, 14), **hug)
    a.k(2.6, pel=(0.030, -0.045, 0), hip=(1, 5, 2.5), che=(2, 21, -2), look=(-6, 26), **hug)
    a.k(4.1, pel=(0.036, -0.050, 0), hip=(2, 5, 3), che=(4, 22, -2.4), look=(18, 12), **hug)
    a.soft = False
    breathe(a, T, 2, 1.5)
    a.extra.append(("r", lambda t: (0.8 * math.sin(TAU * 9 * t), 0.0, 0.0)))
    A.append(a)
    # a weary trot; the left leg does not want to
    a = Anim("run", 0.76, merge(S, LEGS_NEUTRAL, {"hips": (4, 0, 0), "spine": (16, 0, 0), "chest": (6, 0, 0), "neck": (0, 0, 0), "head": (-4, 0, 0), "upperarm_L": (-24, 14, 4), "forearm_L": (-96, 0, 0),
                                                  "upperarm_R": (-6, 0, 8), "forearm_R": (-58, 0, 0)}), loop=True)
    a.overlay(run_overlay(0.76, amp=38, knee=74, bob=0.030, arm=22, twist=7, duty=0.38, speed=2.7))
    w = TAU / 0.76
    a.overlay(lambda bone, t: {"root": (0.028 * math.cos(w * (t - 0.14)), 0.014 * math.cos(w * (t - 0.14)), 0.0), "hips": (0.0, 0.0, 3.4 * math.cos(w * (t - 0.14))), "spine": (2.0, 0.0, -4.0 * math.cos(w * (t - 0.14))),
                               "head": (1.5 * math.cos(2 * w * t), 0.0, 2.0 * math.cos(w * (t - 0.14)))}.get(bone))
    A.append(a)
    A.append(walk("walk", merge(S, LEGS_NEUTRAL, {"upperarm_L": (-24, 14, 4), "forearm_L": (-96, 0, 0), "upperarm_R": (-4, 0, 8), "forearm_R": (-40, 0, 0)}), 1.16, 20, 48, 12, 1.0, bob=0.014, sway=0.040, roll=4.5))
    A.append(crying("cheer", 1.2, st, 0.95))
    import basics
    A.append(basics.flinch(st, "hit", 0.4, 6.0, 1.0, travel=(2.0, 14.0)))
    return A
