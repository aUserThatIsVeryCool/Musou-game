"""Tomas Varga's moves with the sledgehammer (keyed as described in moves.py and haft.py).

The hammer is as long as he is tall and most of it is iron: he gets under it to lift it, hangs back against it when it goes round, and
goes down with it when it falls. Afterwards he heaves it up on his shoulder again."""
import math

import basics
import haft
from gen_characters import HAFT, LEGS_NEUTRAL, TOMAS_STANCE, merge
from haft import Haft, HaftGait, Tool
from moves import Style, smooth

S = TOMAS_STANCE
TOMAS = Style(S, hold=HAFT, follow=(0.70, 0.46), weight=1.25, edge=1, flip=180.0, tip=1.25, lead=(0.060, 0.034))
TOMAS.tool = Tool(1.25, (0.13, 0.325, 0.14), -0.52, 0.045)

H, END = -0.44, -0.18            # where the left hand holds on, and where the right one is when the hammer flies: both near the end of the haft
HANG = {"thigh_L": (-20, 0, 10), "shin_L": (38, 0, 0), "foot_L": (34, 0, 0), "thigh_R": (12, 0, -10), "shin_R": (44, 0, 0), "foot_R": (40, 0, 0)}
TUCK = {"thigh_L": (-80, 0, 12), "shin_L": (102, 0, 0), "foot_L": (20, 0, 0), "thigh_R": (-34, 0, -10), "shin_R": (96, 0, 0), "foot_R": (26, 0, 0)}
ARCH = {"thigh_L": (10, 0, 10), "shin_L": (82, 0, 0), "foot_L": (34, 0, 0), "thigh_R": (26, 0, -10), "shin_R": (90, 0, 0), "foot_R": (36, 0, 0)}
DOWN = {"thigh_L": (-78, 0, 12), "shin_L": (88, 0, 0), "foot_L": (-8, 0, 0), "thigh_R": (-8, 0, -12), "shin_R": (74, 0, 0), "foot_R": (-20, 0, 0)}
# the hammer as it lies on his shoulder, in both ways of writing it: over the shoulder (from in front of him) and round behind him
OVER, ROUND = dict(pose=S, aim=(-24, -150, 90)), dict(pose=S, aim=(-204, -30, -90))
EARTH = dict(earth=(1, 0))


def shoulder(a, t, end, how=OVER):
    """The hammer comes down on his shoulder at t; it is heavy, and he feels it."""
    a.k(t, **how).k(end, **how)
    j = basics.jolt
    a.extra += [("pel", j((0.0, -0.030, 0.0), t - 0.02, t + 0.05, end)), ("che", j((0.0, 4.0, -2.5), t - 0.02, t + 0.05, end)), ("look", j((0.0, 5.0, 0.0), t - 0.01, t + 0.06, end)),
                ("r", j((0.0, 0.0, -0.020), t - 0.02, t + 0.04, end)), ("aim", j((0.0, -6.0, 0.0), t + 0.02, t + 0.07, end))]


def from_left(a, t, end):
    """Up again with it from the ground on his left: he gets under it at t, heaves with the back, and it falls on his shoulder."""
    a.k(t, pel=(0.0, -0.25, -0.02), hip=(2, 11, 0), che=(6, 21, 1), look=(0, 2), r=(12, 0.44, -0.30), aim=(30, -34), on=(1, H), grip=0.34)
    shoulder(a, end - 0.12, end)


def from_front(a, t, end):
    """And from the ground in front of him."""
    a.k(t - 0.11, pel=(-0.01, -0.33, 0.06), hip=(-14, 17, 0), che=(-22, 34, -3), look=(0, 0), r=(-14, 0.60, -0.42), aim=(-40, 26), on=(1, H), grip=0.34, **EARTH)
    a.k(t, pel=(-0.02, -0.24, -0.02), hip=(-18, 10, 0), che=(-28, 18, -4), look=(0, 0), r=(-26, 0.50, -0.16), aim=(-50, -30), on=(1, H), grip=0.40)
    shoulder(a, end - 0.12, end)


def attacks():
    A = []

    # 1  off the shoulder and down across to the left; the hammer pulls him after it until it meets the ground
    a = Haft("atk1", 0.62, TOMAS, tail=0.52)
    a.k(0.0, **ROUND)
    a.k(0.105, pel=(-0.05, -0.17, -0.14), r=(-70, 0.38, 0.04), aim=(-146, -44), on=(1, H), grip=-0.08, che=(-64, -5, -7), hip=(-42, 2, -4))
    a.k(0.212, "in", pel=(0.02, -0.22, 0.12), r=(-8, 0.61, -0.16), aim=(-14, 10), on=(1, H), grip=END, che=(4, 20, 1), hip=(20, 9, 3))
    a.k(0.280, "lin", pel=(0.02, -0.27, 0.16), r=(42, 0.60, -0.34), aim=(74, 24), on=(1, H), che=(46, 16, 3), hip=(38, 8, 3))
    a.k(0.390, "out", pel=(-0.05, -0.28, 0.10), r=(64, 0.57, -0.42), aim=(122, 30), on=(1, H), che=(66, 11, -6), hip=(47, 5, -1))
    a.k(0.490, "in", pel=(0.0, -0.27, 0.10), r=(68, 0.52, -0.46), aim=(130, 34), on=(1, H), che=(62, 19, 2), hip=(44, 9, 2), **EARTH)
    a.k(0.62, pel=(0.0, -0.25, 0.08), r=(66, 0.51, -0.45), aim=(130, 34), on=(1, H), che=(56, 20, 3), hip=(38, 10, 2), **EARTH)
    from_left(a, 0.83, 1.14)
    a.front = [(0.0, "="), (0.04, "R"), (0.74, "=")]
    a.stand = [(0.0, 0.55, 0.34), (0.5, 0.60, 0.42), (0.88, 0.50, 0.30)]
    a.hit(0.22)
    A.append(a)

    # 2  back the way it came, rising, out of the knees; it stands high behind his right shoulder and he hangs against it
    a = Haft("atk2", 0.60, TOMAS, tail=0.48)
    a.k(0.095, pel=(0.06, -0.32, -0.04), r=(74, 0.50, -0.44), aim=(146, 28), on=(1, H), che=(70, 20, 8), hip=(47, 10, 4))
    a.k(0.212, "in", pel=(0.0, -0.22, 0.12), r=(16, 0.61, -0.20), aim=(16, 10), on=(1, H), che=(6, 12, 0), hip=(4, 6, 0))
    a.k(0.280, "lin", pel=(-0.01, -0.17, 0.14), r=(-40, 0.60, 0.02), aim=(-72, -10), on=(1, H), che=(-42, 1, -2), hip=(-28, 2, -2))
    a.k(0.395, "out", pel=(0.06, -0.15, 0.06), r=(-64, 0.55, 0.14), aim=(-122, -30), on=(1, H), che=(-64, -11, 7), hip=(-42, -3, 2))
    a.k(0.60, pel=(0.02, -0.11, 0.03), r=(-68, 0.44, 0.15), aim=(-144, -48), on=(1, H), che=(-56, -8, 2), hip=(-36, -2, 0))
    shoulder(a, 0.95, 1.08, ROUND)
    a.front = [(0.0, "="), (0.03, "L")]
    a.stand = [(0.0, 0.58, 0.38), (0.72, 0.48, 0.30)]
    a.hit(0.22)
    A.append(a)

    # 3  overhead and down: the knees give under it, the iron jumps once
    a = Haft("atk3", 0.75, TOMAS, tail=0.50)
    a.k(0.09, pel=(-0.04, -0.22, -0.06), r=(-46, 0.38, 0.0), aim=(-68, -76), on=(1, H), grip=0.36, che=(-34, 9, -5), hip=(-24, 6, -2))
    a.k(0.235, "out", pel=(0.0, 0.03, -0.11), r=(-18, 0.13, 0.42), aim=(-8, -142), on=(1, H), grip=0.42, che=(-14, -26, -2), hip=(-10, -11, 0), look=(0, 12))
    a.k(0.355, "in", pel=(0.0, -0.34, 0.22), r=(-4, 0.57, -0.40), aim=(0, 16), on=(1, H), grip=END, che=(4, 45, 0), hip=(4, 20, 0), look=(0, 4), **EARTH)
    a.k(0.41, "out", pel=(0.0, -0.44, 0.22), r=(-4, 0.55, -0.38), aim=(0, 12), on=(1, H), che=(5, 51, 0), hip=(4, 24, 0), look=(0, 7), earth=(1, 0.09))
    a.k(0.49, "in", pel=(0.0, -0.42, 0.20), r=(-4, 0.53, -0.40), aim=(0, 16), on=(1, H), che=(4, 48, 0), hip=(3, 23, 0), look=(0, 5), **EARTH)
    a.k(0.75, pel=(0.0, -0.31, 0.13), r=(-6, 0.50, -0.40), aim=(-1, 22), on=(1, H), che=(0, 36, 0), hip=(0, 17, 0), look=(0, 2), **EARTH)
    from_front(a, 0.95, 1.25)
    a.front = [(0.0, "="), (0.14, "R"), (0.86, "=")]
    a.stand = [(0.0, 0.5, 0.34), (0.2, 0.74, 0.42), (0.88, 0.50, 0.30)]
    a.hit(0.36)
    A.append(a)

    # 4  he gets under it, both hands wide on the haft, and tears it out of the ground, up through whoever stands there
    a = Haft("atk4", 0.72, TOMAS, tail=0.42)
    a.k(0.13, pel=(-0.02, -0.40, -0.09), r=(-16, 0.60, -0.46), aim=(-50, 30), on=(1, H), grip=0.36, che=(-34, 38, -5), hip=(-22, 18, -2), look=(0, 0), **EARTH)
    a.k(0.300, "in", pel=(0.0, -0.17, 0.12), r=(0, 0.62, -0.18), aim=(0, -2), on=(1, H), grip=-0.08, che=(2, 7, 1), hip=(4, 2, 0), look=(0, -4))
    a.k(0.362, "lin", pel=(0.01, 0.04, 0.16), r=(6, 0.48, 0.34), aim=(6, -78), on=(1, H), grip=END, che=(10, -14, 3), hip=(8, -8, 1), look=(0, -10))
    a.k(0.465, "out", pel=(0.01, 0.07, 0.11), r=(-10, 0.22, 0.48), aim=(2, -134), on=(1, H), che=(4, -26, 1), hip=(4, -13, 0), look=(0, -15))
    a.k(0.72, pel=(-0.01, -0.09, 0.02), r=(-28, 0.22, 0.34), aim=(-10, -146), on=(1, H), che=(-16, -10, -2), hip=(-12, -4, 0), look=(0, -4))
    shoulder(a, 1.01, 1.14)
    a.front = [(0.0, "="), (0.12, "L")]
    a.stand = [(0.0, 0.66, 0.42), (0.16, 0.60, 0.40), (0.8, 0.50, 0.30)]
    a.hit(0.30)
    A.append(a)

    # 5  twice round like a hammer thrower: he sits down against the pull
    a = Haft("atk5", 0.95, TOMAS, tail=0.52)
    a.k(0.11, pel=(0.03, -0.26, -0.04), r=(-64, 0.52, -0.24), aim=(-116, 6), on=(1, H), che=(-62, 4, 2), hip=(-46, 3, 0), turn=0)
    a.k(0.24, "in", pel=(0.0, -0.24, -0.06), r=(-10, 0.63, -0.18), aim=(-30, 6), on=(1, H), che=(-10, -5, 4), hip=(-2, -5, 2), turn=96)
    a.k(0.62, "lin", pel=(0.0, -0.23, -0.07), r=(0, 0.64, -0.14), aim=(-10, 3), on=(1, H), che=(0, -11, 3), hip=(4, -8, 2), turn=610)
    a.k(0.74, "out", pel=(0.02, -0.29, 0.0), r=(32, 0.61, -0.26), aim=(44, 12), on=(1, H), che=(32, 3, 4), hip=(26, 2, 2), turn=712)
    a.k(0.86, "out", pel=(-0.04, -0.29, 0.03), r=(60, 0.56, -0.38), aim=(108, 26), on=(1, H), che=(58, 9, -4), hip=(43, 4, 0), turn=720)
    a.k(0.95, "in", pel=(0.01, -0.27, 0.05), r=(66, 0.51, -0.44), aim=(120, 32), on=(1, H), che=(58, 18, 4), hip=(42, 8, 3), turn=720, **EARTH)
    from_left(a, 1.17, 1.47)
    a.stand = [(0.0, 0.5, 0.44), (0.7, 0.44, 0.66), (1.06, 0.50, 0.30)]
    a.hit(0.32, 0.58)
    A.append(a)

    # 6  Home Run: he coils up until his back creaks, lets go, the iron skims the ground and takes him all the way round; then he looks
    # where they have got to
    a = Haft("atk6", 1.3, TOMAS, tail=0.52)
    a.k(0.09, pel=(0.02, -0.27, 0.0), r=(12, 0.56, -0.42), aim=(20, 30), on=(1, H), che=(12, 24, 2), hip=(10, 10, 1), turn=0)
    a.k(0.19, "lin", pel=(-0.04, -0.22, -0.06), r=(-50, 0.54, -0.18), aim=(-86, -6), on=(1, H), che=(-46, 6, -4), hip=(-32, 3, -2), turn=0)
    a.k(0.32, "out", pel=(-0.10, -0.13, -0.13), r=(-84, 0.38, 0.22), aim=(-152, -52), on=(1, H), che=(-80, -7, -9), hip=(-52, 0, -5), look=(0, 4), turn=0)
    a.k(0.40, pel=(-0.11, -0.15, -0.15), r=(-90, 0.36, 0.24), aim=(-166, -58), on=(1, H), che=(-88, -8, -10), hip=(-58, 0, -5), look=(0, 5), turn=0)
    a.k(0.492, "in", pel=(-0.02, -0.26, 0.04), r=(-46, 0.56, -0.24), aim=(-84, 8), on=(1, H), che=(-36, 18, -4), hip=(-6, 9, 0), look=(0, 6), turn=0)
    a.k(0.540, "lin", pel=(0.02, -0.29, 0.12), r=(-4, 0.62, -0.44), aim=(-4, 35), on=(1, H), che=(2, 26, 1), hip=(22, 12, 2), look=(0, 6), turn=0)
    a.k(0.605, "lin", pel=(0.03, -0.20, 0.14), r=(38, 0.63, -0.14), aim=(70, 2), on=(1, H), che=(40, 6, 3), hip=(34, 3, 2), turn=22)
    a.k(0.79, "lin", pel=(0.0, -0.18, 0.0), r=(6, 0.64, -0.06), aim=(28, -4), on=(1, H), che=(10, -9, 3), hip=(14, -6, 2), turn=290)
    a.k(0.96, "out", pel=(-0.02, -0.02, 0.05), r=(62, 0.34, 0.34), aim=(140, -56), on=(1, H), che=(56, -10, 4), hip=(48, -4, 2), look=(0, -6), turn=360)
    a.k(1.08, "smooth", pel=(-0.04, -0.06, 0.02), r=(64, 0.31, 0.32), aim=(150, -44), on=(1, H), che=(58, -12, 2), hip=(48, -5, 1), look=(-4, -10), turn=360)
    a.k(1.30, pel=(-0.01, -0.05, 0.03), r=(58, 0.31, 0.32), aim=(140, -56), on=(1, H), che=(48, -9, 3), hip=(40, -3, 2), look=(-6, -12), turn=360)
    a.k(1.52, pel=(0.0, -0.13, -0.01), r=(6, 0.36, 0.10), aim=(40, -96), on=(1, H), grip=0.20, che=(10, 6, 0), hip=(4, 4, 0), look=(0, -2), turn=360)
    shoulder(a, 1.70, 1.82)
    a.front = [(0.0, "="), (0.2, "L"), (0.86, "R"), (1.42, "=")]
    a.stand = [(0.0, 0.5, 0.42), (0.3, 0.62, 0.46), (0.9, 0.50, 0.40), (1.42, 0.50, 0.30)]
    a.hit(0.54, 0.72)
    A.append(a)

    # C1  the hammer drops off his shoulder behind him, scrapes over the ground and goes up with such a will that it lifts him off his feet
    a = Haft("charge1", 0.9, TOMAS, tail=0.48)
    a.k(0.0, **ROUND)
    a.k(0.17, pel=(-0.07, -0.35, -0.13), r=(-74, 0.48, -0.48), aim=(-150, 20), on=(1, H), che=(-66, 28, -10), hip=(-42, 12, -5), look=(0, 0), **EARTH)
    a.k(0.290, "in", pel=(0.0, -0.33, 0.06), r=(-24, 0.61, -0.46), aim=(-46, 26), on=(1, H), che=(-16, 27, -2), hip=(-6, 12, 0), look=(0, -4), **EARTH)
    a.k(0.358, "lin", pel=(0.0, -0.18, 0.16), r=(2, 0.62, -0.18), aim=(2, -8), on=(1, H), che=(8, 5, 2), hip=(12, 1, 0), look=(0, -10))
    a.k(0.425, "lin", pel=(0.02, 0.10, 0.20), r=(10, 0.44, 0.42), aim=(12, -90), on=(1, H), che=(18, -20, 4), hip=(16, -10, 1), look=(0, -16))
    a.k(0.510, "out", pel=(0.02, 0.24, 0.18), r=(8, 0.26, 0.52), aim=(14, -128), on=(1, H), che=(18, -28, 4), hip=(14, -14, 1), look=(0, -18), legs=HANG)
    a.k(0.625, "in", pel=(0.0, 0.02, 0.14), r=(-6, 0.24, 0.48), aim=(8, -140), on=(1, H), che=(6, -20, 1), hip=(6, -8, 0), look=(0, -12))
    a.k(0.710, "out", pel=(0.0, -0.21, 0.10), r=(-14, 0.26, 0.34), aim=(2, -134), on=(1, H), che=(-4, 0, 0), hip=(-2, 2, 0), look=(0, -5))
    a.k(0.90, pel=(-0.01, -0.12, 0.05), r=(-24, 0.24, 0.32), aim=(-8, -144), on=(1, H), che=(-16, -6, -2), hip=(-12, -2, 0), look=(0, -3))
    shoulder(a, 1.24, 1.38)
    a.front = [(0.0, "="), (0.16, "R"), (1.0, "=")]
    a.stand = [(0.0, 0.64, 0.40), (0.25, 0.60, 0.36), (0.6, 0.52, 0.46), (1.0, 0.50, 0.30)]
    a.hit(0.36)
    A.append(a)

    # C2  three blows one after the other, a step with each, as on the anvil: he gets the iron up with his whole back every time
    a = Haft("charge2", 1.25, TOMAS, tail=0.50)
    top = lambda y: dict(r=(y - 14, 0.13, 0.43), aim=(y - 4, -140), on=(1, H), grip=0.42, look=(0, 12))
    low = lambda y, h=0.0: dict(r=(y - 4, 0.57 - 0.2 * h, -0.40), aim=(y, 16), on=(1, H), grip=END, look=(0, 4), earth=(1, h))
    a.k(0.115, pel=(0.0, 0.01, -0.10), che=(-26, -21, -4), hip=(-18, -9, -1), **top(-10))
    hits = []
    for i, y in enumerate((-20, 20, 0)):
        t = 0.25 + 0.32 * i
        last = i == 2
        a.k(t - 0.005, "in", pel=(0.0, -0.33 - 0.06 * last, 0.20 + 0.08 * last), che=(y, 44 + 6 * last, 0.15 * y), hip=(0.7 * y, 20 + 3 * last, 0), **low(y))
        a.k(t + 0.045, "out", pel=(0.0, -0.40 - 0.08 * last, 0.20 + 0.08 * last), che=(y, 49 + 7 * last, 0.15 * y), hip=(0.7 * y, 23 + 4 * last, 0), **low(y, 0.09))
        hits.append(t)
        if not last:
            n = (20, 0)[i]
            big = i == 1
            a.k(t + 0.205, "out", pel=(0.0, 0.02 + 0.10 * big, 0.02 - 0.06 * big), che=(n * 0.8 + 6, -19 - 9 * big, 0), hip=(n * 0.6, -9 - 3 * big, 0), **top(n * 0.7), **({"legs": HANG} if big else {}))
    a.k(1.02, "in", pel=(0.0, -0.45, 0.26), che=(0, 53, 0), hip=(0, 25, 0), **low(0))
    a.k(1.25, pel=(0.0, -0.34, 0.17), che=(-2, 40, 0), hip=(-2, 19, 0), r=(-6, 0.51, -0.40), aim=(-1, 22), on=(1, H), look=(0, 2), **EARTH)
    from_front(a, 1.45, 1.75)
    a.front = [(0.0, "="), (0.10, "R"), (0.36, "L"), (0.68, "R"), (1.36, "=")]
    a.stand = [(0.0, 0.5, 0.34), (0.12, 0.70, 0.40), (0.68, 0.84, 0.42), (1.38, 0.50, 0.30)]
    a.hit(*[round(h, 3) for h in hits])
    A.append(a)

    # C3  Earthquake: he throws himself and the hammer up and comes down with both
    a = Haft("charge3", 1.15, TOMAS, tail=0.50)
    a.k(0.0, **ROUND)
    a.k(0.18, pel=(-0.05, -0.40, -0.07), r=(-64, 0.46, -0.50), aim=(-126, 22), on=(1, H), grip=0.10, che=(-50, 36, -8), hip=(-32, 17, -3), look=(0, -6), **EARTH)
    a.k(0.300, "in", pel=(0.0, 0.07, 0.06), r=(-22, 0.46, 0.08), aim=(-40, -68), on=(1, H), grip=0.30, che=(-20, -2, -2), hip=(-14, 0, 0), look=(0, 0))
    a.k(0.430, "out", pel=(0.0, 0.76, 0.20), r=(-16, 0.10, 0.46), aim=(-6, -158), on=(1, H), grip=0.30, che=(-12, -32, 0), hip=(-8, -17, 0), look=(0, 26), legs=ARCH)
    a.k(0.595, "in", pel=(0.0, -0.40, 0.38), r=(-4, 0.57, -0.40), aim=(0, 15), on=(1, H), grip=END, che=(4, 50, 0), hip=(2, 23, 0), look=(0, 6), legs=DOWN, **EARTH)
    a.k(0.66, "out", pel=(0.0, -0.53, 0.38), r=(-4, 0.54, -0.37), aim=(0, 9), on=(1, H), che=(5, 57, 0), hip=(3, 28, 0), look=(0, 11), earth=(1, 0.10))
    a.k(0.76, "in", pel=(0.0, -0.50, 0.36), r=(-4, 0.53, -0.39), aim=(0, 14), on=(1, H), che=(4, 54, 0), hip=(2, 27, 0), look=(0, 9), **EARTH)
    a.k(1.15, pel=(0.0, -0.36, 0.21), r=(-6, 0.51, -0.40), aim=(-1, 20), on=(1, H), che=(0, 40, 0), hip=(0, 19, 0), look=(0, 2), **EARTH)
    from_front(a, 1.35, 1.65)
    a.front = [(0.0, "="), (0.3, "R"), (1.26, "=")]
    a.stand = [(0.0, 0.62, 0.42), (0.40, 0.80, 0.50), (1.28, 0.50, 0.30)]
    a.hit(0.6)
    A.append(a)

    # C4  Cyclone: three turns with the iron at the end of his arms, and the last of the swing goes into the ground
    a = Haft("charge4", 1.4, TOMAS, tail=0.50)
    a.k(0.0, **ROUND)
    a.k(0.115, pel=(0.02, -0.28, -0.04), r=(-66, 0.52, -0.26), aim=(-124, 4), on=(1, H), che=(-66, 4, 0), hip=(-48, 3, -1), turn=0)
    a.k(0.24, "in", pel=(0.0, -0.25, -0.07), r=(-10, 0.63, -0.18), aim=(-30, 5), on=(1, H), che=(-10, -7, 4), hip=(-2, -6, 2), turn=140)
    a.k(0.84, "lin", pel=(0.0, -0.21, -0.08), r=(0, 0.65, -0.10), aim=(-12, 0), on=(1, H), che=(0, -13, 3), hip=(4, -9, 2), turn=880)
    a.k(0.905, "lin", pel=(0.0, -0.02, 0.0), r=(-10, 0.34, 0.34), aim=(-14, -76), on=(1, H), che=(-8, -17, 1), hip=(-2, -8, 0), look=(0, 6), turn=985)
    a.k(0.967, "in", pel=(0.0, -0.36, 0.22), r=(-4, 0.57, -0.40), aim=(0, 16), on=(1, H), che=(4, 45, 0), hip=(4, 20, 0), look=(0, 4), turn=1080, **EARTH)
    a.k(1.025, "out", pel=(0.0, -0.48, 0.22), r=(-4, 0.54, -0.37), aim=(0, 10), on=(1, H), che=(5, 54, 0), hip=(4, 26, 0), look=(0, 9), turn=1080, earth=(1, 0.10))
    a.k(1.12, "in", pel=(0.0, -0.45, 0.20), r=(-4, 0.53, -0.39), aim=(0, 15), on=(1, H), che=(4, 50, 0), hip=(3, 25, 0), look=(0, 7), turn=1080, **EARTH)
    a.k(1.40, pel=(0.0, -0.33, 0.13), r=(-6, 0.51, -0.40), aim=(-1, 22), on=(1, H), che=(0, 37, 0), hip=(0, 18, 0), look=(0, 2), turn=1080, **EARTH)
    from_front(a, 1.60, 1.90)
    a.stand = [(0.0, 0.5, 0.44), (0.88, 0.70, 0.46), (1.52, 0.50, 0.30)]
    a.front = [(0.0, "="), (0.88, "R"), (1.50, "=")]
    a.hit(*[round(0.22 + 0.15 * i, 3) for i in range(6)])
    A.append(a)

    # C5  Forge Breaker: he lets it fall behind his back, bends like a bow under it, hangs there - and everything he has goes into one blow
    a = Haft("charge5", 1.35, TOMAS, tail=0.52)
    a.k(0.17, pel=(0.0, -0.33, -0.04), r=(-24, 0.24, 0.20), aim=(-10, -200), on=(1, H), grip=0.16, che=(-14, 28, -2), hip=(-10, 13, 0), look=(0, 0))
    a.k(0.40, pel=(0.0, 0.03, -0.10), r=(-16, 0.10, 0.46), aim=(-6, -142), on=(1, H), grip=0.40, che=(-12, -26, 0), hip=(-8, -12, 0), look=(0, 14))
    a.k(0.60, "out", pel=(0.0, 0.05, -0.19), r=(-16, 0.02, 0.48), aim=(-6, -170), on=(1, H), grip=0.30, che=(-12, -38, 0), hip=(-8, -21, 0), look=(0, 24))
    a.k(0.69, pel=(0.0, 0.055, -0.17), r=(-16, 0.01, 0.49), aim=(-6, -174), on=(1, H), grip=0.30, che=(-12, -40, 0), hip=(-8, -22, 0), look=(0, 25))
    a.k(0.796, "in", pel=(0.0, -0.40, 0.32), r=(-4, 0.57, -0.40), aim=(0, 15), on=(1, H), grip=END, che=(4, 50, 0), hip=(3, 23, 0), look=(0, 5), **EARTH)
    a.k(0.865, "out", pel=(0.0, -0.55, 0.33), r=(-4, 0.53, -0.37), aim=(0, 9), on=(1, H), che=(5, 60, 0), hip=(3, 30, 0), look=(0, 14), earth=(1, 0.12))
    a.k(0.97, "in", pel=(0.0, -0.52, 0.31), r=(-4, 0.52, -0.39), aim=(0, 14), on=(1, H), che=(4, 57, 0), hip=(3, 29, 0), look=(0, 12), **EARTH)
    a.k(1.35, pel=(0.0, -0.40, 0.21), r=(-6, 0.51, -0.40), aim=(-1, 20), on=(1, H), che=(0, 44, 0), hip=(0, 21, 0), look=(0, 0), **EARTH)
    from_front(a, 1.57, 1.87)
    a.front = [(0.0, "="), (0.62, "R"), (1.48, "=")]
    a.stand = [(0.0, 0.5, 0.40), (0.66, 0.94, 0.46), (1.50, 0.50, 0.30)]
    a.hit(0.8)
    tremble = lambda t: smooth(t, 0.50, 0.60) * (1.0 - smooth(t, 0.69, 0.73))
    a.extra += [("r", lambda t: (0.0, 0.006 * math.sin(97 * t) * tremble(t), 0.006 * math.sin(83 * t) * tremble(t))), ("che", lambda t: (0.8 * math.sin(71 * t) * tremble(t), 0.7 * math.sin(89 * t) * tremble(t), 0.0))]
    A.append(a)

    # C6  Anvil Drop: he heaves it from behind his back, it pulls him high up into the air, he hangs there - and drives it into the ground;
    # then leans on it with all his weight once more
    a = Haft("charge6", 1.7, TOMAS, tail=0.52)
    a.k(0.26, pel=(0.0, -0.48, -0.07), r=(-34, 0.30, 0.0), aim=(-14, -206), on=(1, H), grip=0.12, che=(-16, 48, -2), hip=(-10, 22, 0), look=(0, 4))
    a.k(0.350, "in", pel=(0.0, 0.06, 0.05), r=(-22, 0.24, 0.32), aim=(-10, -172), on=(1, H), grip=0.16, che=(-14, 0, 0), hip=(-10, 0, 0), look=(0, 6))
    a.k(0.455, "out", pel=(0.0, 0.80, 0.14), r=(-10, 0.30, 0.50), aim=(-6, -104), on=(1, H), grip=-0.06, che=(-8, -12, 0), hip=(-6, -6, 0), look=(0, 6), legs=HANG)
    a.k(0.64, "out", pel=(0.0, 1.42, 0.26), r=(-14, 0.08, 0.48), aim=(-6, -162), on=(1, H), grip=0.24, che=(-10, -36, 0), hip=(-8, -21, 0), look=(0, 30), legs=TUCK)
    a.k(0.775, pel=(0.0, 1.46, 0.32), r=(-14, 0.02, 0.48), aim=(-6, -178), on=(1, H), grip=0.22, che=(-10, -42, 0), hip=(-8, -26, 0), look=(0, 36), legs=ARCH)
    a.k(0.896, "in", pel=(0.0, -0.42, 0.46), r=(-4, 0.57, -0.40), aim=(0, 15), on=(1, H), grip=END, che=(4, 52, 0), hip=(2, 24, 0), look=(0, 6), legs=DOWN, **EARTH)
    a.k(0.955, "out", pel=(0.0, -0.51, 0.45), r=(-4, 0.55, -0.34), aim=(0, 8), on=(1, H), che=(4, 48, 0), hip=(2, 24, 0), look=(0, 6), earth=(1, 0.10))
    a.k(1.035, "in", pel=(0.0, -0.58, 0.48), r=(-4, 0.52, -0.42), aim=(0, 13), on=(1, H), che=(4, 64, 0), hip=(2, 33, 0), look=(0, 18), earth=(1, -0.03))
    a.k(1.24, "out", pel=(0.0, -0.55, 0.46), r=(-4, 0.52, -0.41), aim=(0, 13), on=(1, H), che=(3, 60, 0), hip=(2, 31, 0), look=(0, 14), **EARTH)
    a.k(1.70, pel=(0.0, -0.37, 0.25), r=(-6, 0.51, -0.40), aim=(-1, 20), on=(1, H), che=(0, 42, 0), hip=(0, 20, 0), look=(0, 0), **EARTH)
    from_front(a, 1.92, 2.22)
    a.front = [(0.0, "="), (0.5, "R"), (1.82, "=")]
    a.stand = [(0.0, 0.52, 0.46), (0.50, 0.80, 0.54), (1.84, 0.50, 0.30)]
    a.hit(0.9, 1.04)
    A.append(a)

    # Fury, Iron Tempest: the hammer goes up over his head like a barbell and he bellows; three blows, right, left, before him; round and
    # round; and up, and down
    a = Haft("musou", 2.9, TOMAS, tail=0.55)
    a.k(0.11, pel=(0.0, -0.27, 0.0), r=(-24, 0.42, -0.20), aim=(-78, -8), on=(1, H), grip=0.36, che=(-6, 18, 0), hip=(-4, 8, 0), look=(0, 0))
    a.k(0.27, "out", pel=(0.0, 0.03, -0.04), r=(-46, 0.20, 0.52), aim=(-86, -4), on=(1, H), grip=0.36, che=(-4, -16, 0), hip=(-2, -8, 0), look=(0, -16))
    a.k(0.42, pel=(0.0, 0.0, -0.05), r=(-46, 0.20, 0.54), aim=(-88, 2), on=(1, H), grip=0.36, che=(-2, -20, 0), hip=(0, -9, 0), look=(0, -20))
    for i, (y, t) in enumerate(((-42, 0.69), (42, 1.03), (0, 1.37))):
        n = (42, 0, None)[i]
        if i == 0:
            a.k(0.565, "smooth", pel=(0.0, 0.0, -0.10), che=(-44, -22, -4), hip=(-30, -9, -1), short=1, **top(-34))
        a.k(t - 0.005, "in", pel=(0.0, -0.35, 0.18), che=(y, 45, 0.1 * y), hip=(0.8 * y, 20, 0), **low(y))
        a.k(t + 0.045, "out", pel=(0.0, -0.44, 0.18), che=(y, 51, 0.1 * y), hip=(0.8 * y, 24, 0), **low(y, 0.09))
        if n is not None:
            a.k(t + 0.215, "out", pel=(0.0, 0.03, -0.04), che=(0.8 * n, -22, 0), hip=(0.6 * n, -10, 0), **top(n * 0.8))
    a.k(1.56, pel=(0.02, -0.28, -0.04), r=(-66, 0.52, -0.28), aim=(-122, 10), on=(1, H), grip=END, che=(-66, 5, 0), hip=(-48, 3, -1), look=(0, 0), turn=0)
    a.k(1.68, "in", pel=(0.0, -0.25, -0.07), r=(-10, 0.63, -0.18), aim=(-30, 5), on=(1, H), che=(-10, -7, 4), hip=(-2, -6, 2), turn=130)
    a.k(2.06, "lin", pel=(0.0, -0.22, -0.08), r=(0, 0.65, -0.12), aim=(-12, 2), on=(1, H), che=(0, -12, 3), hip=(4, -9, 2), turn=640)
    a.k(2.15, "out", pel=(0.0, -0.36, 0.02), r=(-30, 0.50, -0.34), aim=(-50, 14), on=(1, H), grip=0.10, che=(-26, 24, -4), hip=(-16, 12, 0), look=(0, 0), turn=720)
    a.k(2.32, "out", pel=(0.0, 1.00, 0.22), r=(-14, 0.06, 0.48), aim=(-6, -168), on=(1, H), grip=0.26, che=(-10, -38, 0), hip=(-8, -23, 0), look=(0, 32), turn=720, legs=ARCH)
    a.k(2.446, "in", pel=(0.0, -0.42, 0.40), r=(-4, 0.57, -0.40), aim=(0, 15), on=(1, H), grip=END, che=(4, 52, 0), hip=(2, 24, 0), look=(0, 6), turn=720, legs=DOWN, **EARTH)
    a.k(2.515, "out", pel=(0.0, -0.58, 0.40), r=(-4, 0.53, -0.37), aim=(0, 9), on=(1, H), che=(4, 62, 0), hip=(2, 31, 0), look=(0, 14), turn=720, earth=(1, 0.12))
    a.k(2.62, "in", pel=(0.0, -0.55, 0.38), r=(-4, 0.52, -0.39), aim=(0, 14), on=(1, H), che=(4, 59, 0), hip=(2, 30, 0), look=(0, 12), turn=720, **EARTH)
    a.k(2.90, pel=(0.0, -0.45, 0.29), r=(-6, 0.51, -0.40), aim=(-1, 18), on=(1, H), che=(1, 48, 0), hip=(1, 23, 0), look=(0, 2), turn=720, **EARTH)
    from_front(a, 3.14, 3.45)
    a.front = [(0.0, "="), (0.56, "R"), (0.86, "L"), (1.20, "R"), (1.5, "="), (2.2, "R"), (3.04, "=")]
    a.stand = [(0.0, 0.30, 0.50), (0.56, 0.66, 0.46), (1.5, 0.5, 0.44), (2.2, 0.80, 0.52), (3.06, 0.50, 0.30)]
    a.hit(0.69, 1.03, 1.37, 1.72, 1.86, 2.0, 2.45)
    A.append(a)
    return A


# the haft across his chest, both hands far apart on it, the iron up over his right shoulder
GUARD = dict(pel=(0, -0.17, -0.02), hip=(-12, 6, 0), che=(-12, 16, 0), look=(0, 2), r=(-34, 0.42, 0.04), aim=(-80, -28), on=(1, H), grip=0.40)


def others():
    A = [basics.idle(TOMAS, 6.0, breath=1.3, look=1.0, sway=1.2, grip=0.6)]
    w = 2 * math.pi / 0.98
    a = HaftGait("walk", TOMAS, (0, 1.75), T=0.98, duty=0.62, stand=(0.0, 0.22), lift=0.080, bob=0.026, sway=0.036, twist=6.0, carry=0.8)
    a.k(0.0, pose=S, pel=(0, -0.045, 0), hip=(0, 3, 0), che=(-4, 7, 0))
    a.extra.append(("l", lambda t: (-30.0 * math.sin(w * (t - 0.304)), 0.02, 0.02)))
    A.append(a)
    A += haft.guarded(TOMAS, GUARD, 2.4)
    A.append(basics.brake(TOMAS, v=6.9, L=0.70))

    # a dash with the shoulder ahead, low, the hammer held close
    a = basics.dodge(TOMAS, 0.50)
    a.__class__ = Haft
    a.k(0.09, "out", pel=(0.0, -0.30, 0.10), r=(-70, 0.40, -0.34), aim=(-150, 2), on=(1, H), grip=0.24, che=(36, 46, 6), hip=(20, 26, 0), look=(0, -10), legs=basics.LEAP)
    a.k(0.23, pel=(0.0, -0.36, 0.12), r=(-74, 0.40, -0.36), aim=(-156, 2), on=(1, H), grip=0.24, che=(40, 44, 6), hip=(22, 24, 0), look=(0, -10), legs=basics.REACH)
    a.k(0.38, "out", pel=(0.0, -0.42, 0.02), r=(-70, 0.42, -0.34), aim=(-142, 4), on=(1, H), grip=0.20, che=(6, 24, 0), hip=(-2, 14, 0), look=(0, 0))
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.30), (0.05, 0.96, 0.32), (0.46, 0.55, 0.32)]
    a.free = [(0.02, 0.25)]
    A.append(a)
    # away from them, the haft before him
    a = basics.dodge(TOMAS, 0.50, back=True)
    a.__class__ = Haft
    a.k(0.09, "out", pel=(0.0, -0.26, -0.06), che=(-22, 26, -2), hip=(-18, 12, 0), look=(0, 0), r=(-36, 0.40, -0.10), aim=(-86, -34), on=(1, H), grip=0.36)
    a.k(0.22, pel=(0.0, -0.12, -0.06), che=(-20, 30, 0), hip=(-18, 14, 0), look=(0, 0), r=(-34, 0.42, -0.06), aim=(-82, -36), on=(1, H), grip=0.36)
    a.k(0.40, "out", pel=(0.0, -0.36, -0.05), che=(-24, 28, -2), hip=(-20, 14, 0), look=(0, 0), r=(-40, 0.40, -0.14), aim=(-88, -40), on=(1, H), grip=0.32)
    a.k(0.72, pose=S)
    a.front = [(0.0, "L")]
    a.stand = [(0.0, 0.55, 0.32), (0.1, 0.60, 0.36), (0.48, 0.55, 0.32)]
    A.append(a)
    for n, yaw in (("hit", 0.0), ("hit_b", 180.0), ("hit_l", 90.0), ("hit_r", -90.0)):
        A.append(basics.flinch(TOMAS, n, 0.4, yaw, 0.9, travel=(2.0, 15.0)))

    # the hammer goes up over his head on both arms, twice, and comes down before him; he leans on it and gets his breath
    a = Haft("victory", 4.0, TOMAS, loop=True)
    rest = dict(pel=(0, -0.05, -0.04), hip=(0, 6, 0), che=(0, 16, 0), look=(0, 0), r=(-10, 0.40, -0.26), aim=(-4, 78), on=(1, H), grip=0.0)
    chest = dict(pel=(0, -0.16, 0.0), hip=(0, 4, 0), che=(0, 6, 0), look=(0, -4), r=(-46, 0.34, 0.02), aim=(-88, 0), on=(1, H), grip=0.40)
    high = dict(pel=(0, 0.02, 0.0), hip=(0, -4, 0), che=(0, -10, 0), look=(0, -12), r=(-52, 0.27, 0.56), aim=(-90, 0), on=(1, H), grip=0.40)
    a.k(0.0, **rest).k(0.5, **rest).k(0.95, **chest).k(1.25, "out", **high).k(1.55, **high).k(1.80, **chest).k(2.08, "out", **high).k(2.60, **high).k(3.10, **chest).k(3.60, **rest).k(4.0, **rest)
    a.soft = False
    a.stand = [(0.0, 0.10, 0.50)]
    A.append(a)

    # overhand with the left hand; the hammer stays on his shoulder
    a = Haft("throw", 0.62, TOMAS, tail=0.36)
    a.k(0.17, "out", pose={}, pel=(-0.06, -0.14, -0.10), l=(124, 0.36, 0.30), elL=(1, 0.2, 0.2), che=(34, -10, 6), hip=(20, -3, 2), look=(0, -4), openL=0.15)
    a.k(0.28, "in", pose={}, pel=(0.0, -0.18, 0.14), l=(12, 0.58, 0.32), che=(-32, 20, -4), hip=(-22, 8, 0), look=(0, 0), openL=0.7)
    a.k(0.38, "out", pose={}, pel=(0.0, -0.19, 0.16), l=(-14, 0.52, -0.22), che=(-44, 24, -5), hip=(-28, 9, 0), openL=1.0)
    a.k(0.62, pose={}, pel=(0.0, -0.13, 0.08), l=(10, 0.42, -0.34), che=(-32, 12, -3), hip=(-22, 5, 0), openL=0.7)
    a.k(0.98, pose=S)
    a.front = [(0.0, "="), (0.12, "L")]
    a.hit(0.28)
    A.append(a)
    return A


def moves():
    A = attacks() + others()
    base = merge(S, LEGS_NEUTRAL, {"root": (0, -0.04, 0), "hips": (2, 0, 0), "spine": (15, 0, 0), "chest": (3, 0, 0), "neck": (0, 0, 0), "head": (-12, 0, 0), "forearm_L": (-34, 0, 0)})
    A += basics.runs(base, 0.56, 6.9, amp=56, knee=104, arm=42, twist=8, bob=0.062, lean=5, sway=("weapon@aim", 3.0))
    F = basics.falls(S, rise=0.75)
    for a in F:
        if a.name.startswith("knockdown"):
            a.length, a.tail = 0.65, a.length + a.tail - 0.65
    return A + F
