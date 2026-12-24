"""What every fighter does the same way, each in his own stance: standing, walking, braking, dodging, being hit, stepping about behind a
raised guard. One Style (moves.py) goes in, a set of clips comes out; what somebody does in a way of his own is written in his own file."""
import math

from gen_characters import run_overlay
from glb import Anim
from moves import Fall, Gait, Move, Rise, smooth

TAU = 2 * math.pi
# legs of a long low leap: pushing off, then reaching for the ground
LEAP = {"thigh_L": (-86, 0, 6), "shin_L": (78, 0, 0), "foot_L": (6, 0, 0), "thigh_R": (22, 0, -6), "shin_R": (26, 0, 0), "foot_R": (36, 0, 0)}
REACH = {"thigh_L": (-84, 0, 6), "shin_L": (34, 0, 0), "foot_L": (-6, 0, 0), "thigh_R": (18, 0, -6), "shin_R": (52, 0, 0), "foot_R": (34, 0, 0)}


def live(a, L, breath=1.0, look=1.0, sway=1.0, grip=1.0, breaths=None):
    """Somebody who stands and is alive: breathes, shifts the weight from foot to foot, glances about, the weapon never quite still."""
    w = TAU / L
    n = breaths or max(1, round(L / 2.9))
    b = lambda t: math.sin(w * n * t)
    shift = lambda t: math.sin(w * t + 0.4) + 0.35 * math.sin(2 * w * t + 1.9) - 0.35 * math.sin(1.9) - math.sin(0.4)
    glance = lambda t: smooth(math.sin(w * t - 0.9), 0.55, 0.95) - 0.8 * smooth(math.sin(w * t + 2.1), 0.60, 0.95)
    zero = lambda f: (lambda t, f0=f(0.0): f(t) - f0)
    a.extra += [
        ("pel", lambda t: (0.020 * sway * shift(t), -0.006 * breath * (1 - math.cos(w * n * t)) - 0.006 * sway * abs(shift(t)), 0.010 * sway * math.sin(2 * w * t))),
        ("hip", lambda t: (2.2 * sway * shift(t), 0.0, 1.2 * sway * shift(t))),
        ("che", lambda t: (-1.4 * sway * shift(t), -1.7 * breath * b(t), -1.0 * sway * shift(t))),
        ("look", lambda t: (16.0 * look * zero(glance)(t), -1.5 * breath * b(t), 0.0)),
        ("r", lambda t: (0.8 * sway * shift(t - 0.12), 0.0, 0.007 * breath * b(t - 0.15))),
        ("aim", lambda t: (1.6 * grip * shift(t - 0.25), 1.3 * grip * (math.sin(w * n * (t - 0.3)) - math.sin(-w * n * 0.3)), 0.0)),
        ("l", lambda t: (0.8 * sway * shift(t - 0.12), 0.0, 0.007 * breath * b(t - 0.15))),
        ("aimL", lambda t: (1.4 * grip * shift(t - 0.2), 1.2 * grip * (math.sin(w * n * (t - 0.4)) - math.sin(-w * n * 0.4)), 0.0))]
    return a


def idle(st, L=6.0, name="idle", pose=None, **kw):
    a = Move(name, L, st, loop=True)
    a.k(0.0, pose=pose or {})
    a.soft = False
    return live(a, L, **kw)


def spent(st):
    """Badly hurt: bent over, the weapon sinks, the shoulders heave with every breath, the feet are far apart so as not to fall."""
    a = idle(st, 4.2, "idle_low", breath=2.6, look=0.35, sway=1.5, grip=1.8, breaths=3)
    w = TAU / 4.2
    heave = lambda t: math.sin(3 * w * t - 0.7)
    a.extra += [("pel", lambda t: (0.0, -0.085 - 0.008 * heave(t), -0.03)), ("hip", lambda t: (0.0, 7.0, 0.0)), ("che", lambda t: (2.0, 17.0 - 1.6 * heave(t), 2.5)),
                ("look", lambda t: (3.0 * math.sin(w * t), 15.0 - 3.0 * heave(t) - 13.0 * smooth(math.sin(w * t - 0.6), 0.72, 0.96), 0.0)),
                ("r", lambda t: (0.0, -0.02, -0.055 - 0.010 * heave(t))), ("aim", lambda t: (0.0, 11.0 + 2.0 * heave(t), 0.0)), ("l", lambda t: (0.0, -0.02, -0.055 - 0.010 * heave(t))),
                ("aimL", lambda t: (0.0, 9.0 + 2.0 * heave(t), 0.0))]
    return a


def guarded(st, G, speed=2.6):
    """The guard, held, and steps in all directions behind it."""
    A = []
    a = Move("guard", 2.0, st, loop=True)
    a.k(0.0, pose=G)
    a.soft = False
    A.append(live(a, 2.0, breath=0.8, look=0.0, sway=0.35, grip=0.4))
    for n, way in (("guard_f", (0, 1)), ("guard_b", (0, -1)), ("guard_l", (1, 0)), ("guard_r", (-1, 0))):
        v = speed if way != (0, -1) else speed
        a = Gait(n, st, (way[0] * v, way[1] * v), T=0.46, duty=0.52, stand=(0.44, 0.34), lift=0.055, bob=0.014, twist=3.0, carry=0.5)
        a.k(0.0, pose=G)
        A.append(a)
    a = Move("guard_hit", 0.35, st)                 # a blow lands on it: the arms give, the knees take it
    a.k(0.0, pose=G)
    a.soft = False
    for ch, amp, t1, t2 in (("pel", (0.0, -0.07, -0.13), 0.075, 0.34), ("hip", (-3.0, -4.0, 0.0), 0.07, 0.33), ("che", (-5.0, -11.0, 0.0), 0.06, 0.32),
                            ("look", (0.0, -9.0, 0.0), 0.06, 0.30), ("r", (0.0, -0.10, 0.03), 0.045, 0.30), ("l", (0.0, -0.10, 0.03), 0.045, 0.30),
                            ("aim", (4.0, -9.0, 0.0), 0.05, 0.32), ("aimL", (-4.0, -7.0, 0.0), 0.05, 0.32)):
        a.extra.append((ch, jolt(amp, 0.0, t1, t2)))
    A.append(a)
    return A


def jolt(amp, t0, t1, t2):
    """fn(t): out by t1, back again by t2, a little beyond on the way."""
    def f(t):
        if t <= t0:
            q = 0.0
        elif t < t1:
            q = math.sin(0.5 * math.pi * (t - t0) / (t1 - t0))
        elif t < t2:
            u = (t - t1) / (t2 - t1)
            q = (1.0 - smooth(u)) - 0.16 * math.sin(math.pi * u) * u
        else:
            q = 0.0
        return tuple(x * q for x in amp)
    return f


def runs(base, T, speed, amp=60, knee=110, arm=40, sway=None, arms_free=False, twist=10, bob=0.062, lean=5):
    """The run and a jog in the same carriage: hips and shoulders turn against each other, the weapon swings with the steps."""
    A = []
    for name, T_, v, q in (("run", T, speed, 1.0), ("jog", T * 1.22, speed * 0.56, 0.72)):
        a = Anim(name, T_, base, loop=True)
        a.overlay(run_overlay(T_, amp=amp * (0.6 + 0.4 * q), knee=knee * (0.45 + 0.55 * q), bob=bob * q, arm=arm * q, twist=twist * q, lean=lean * q, duty=0.22 if q == 1.0 else 0.32, speed=v, arms_free=arms_free))
        if sway:
            bone, deg = sway
            w = TAU / T_
            a.overlay(lambda b, t, w=w, deg=deg * q, bone=bone: (deg * math.sin(w * t + 0.5), deg * 0.8 * math.sin(2 * w * t + 0.4), 0) if b == bone else None)
        A.append(a)
    return A


def falls(S, rise=0.8, drop=True, weapon_gone=0.45, death="death_knees", poses=None):
    """Thrown down, thrown up, coming down, getting up again, and the end."""
    import moves_soldiers as R
    A = []
    for n in ("knockdown", "knockdown_f"):
        a = Fall(n, n, S)
        a.tail, a.length = a.length - 0.6, 0.6
        A.append(a)
    A += [Fall("air", "air", S), Fall("land", "land", S, blend=0.0), Fall("land_f", "land_f", S, blend=0.0)]
    for n, clip, up in (("getup", "knockdown", R.SIT_UP), ("getup_land", "land", R.SIT_UP), ("getup_f", "knockdown_f", R.PUSH_UP), ("getup_land_f", "land_f", R.PUSH_UP)):
        A.append(Rise(n, clip, S, [(rise * 0.34, up), (rise * 0.66, R.SQUAT)], rise))       # (from where he lies, whichever way he has come down)
    A.append(Fall("death", death, S, drop=weapon_gone if drop else None))
    return A


def brake(st, v=7.0, T=0.14, L=0.62):
    """Out of a run: a foot is dug in ahead, the body tips back over it, the weapon swings on, then the stance settles."""
    a = Move("stop", 0.05, st, tail=L - 0.05)
    a.k(0.0, pose=st.stance)
    a.soft = False
    a.travel = lambda t: (0.0, v * (min(t, T) - min(t, T) ** 2 / (2 * T)))
    late = lambda amp, t0, t1, t2: jolt(amp, t0, t1, t2)
    start = lambda amp, t1: (lambda t: tuple(x * (1.0 - smooth(t, 0.0, t1)) for x in amp))       # what is left of the run
    a.extra += [("pel", start((0.0, 0.05, 0.10), 0.16)), ("che", start((0.0, 14.0, 0.0), 0.15)), ("hip", start((14.0, 6.0, 0.0), 0.15)),
                ("pel", late((0.0, -0.13, -0.10), 0.02, 0.17, 0.56)), ("hip", late((-4.0, -7.0, 0.0), 0.0, 0.14, 0.50)),
                ("che", late((-6.0, -13.0, 0.0), 0.02, 0.16, 0.54)), ("look", late((0.0, 4.0, 0.0), 0.02, 0.14, 0.5)),
                ("r", late((14.0, 0.05, 0.05), 0.03, 0.19, 0.58)), ("aim", late((16.0, 10.0, 0.0), 0.04, 0.21, 0.60)),
                ("l", late((-10.0, 0.05, 0.10), 0.03, 0.18, 0.56)), ("aimL", late((-10.0, 12.0, 0.0), 0.04, 0.20, 0.58))]
    return a


def flinch(st, name, L, yaw, power=1.0, travel=(3.0, 16.0), low=0.0):
    """Hit from a side (yaw: where the blow comes from, 0 the front): head and chest are thrown away from it, the hands jerk loose, the feet
    catch the body with a step."""
    a = Move(name, L, st)
    a.k(0.0, pose=st.stance)
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    p = power

    def jerk(ch, amp, t0, t1, t2):
        a.extra.append((ch, jolt(amp, t0, t1, t2)))
    top = 0.065 + 0.02 * p
    back = 0.92 * L
    jerk("pel", (-0.10 * s * p, -(0.07 + low) * p, -0.11 * c * p), 0.012, top + 0.03, back)
    jerk("hip", (10.0 * s * p, -7.0 * c * p, 6.0 * s * p), 0.01, top + 0.03, back)
    jerk("che", (24.0 * s * p, -20.0 * c * p, 17.0 * s * p), 0.0, top, back * 0.96)
    jerk("look", (22.0 * s * p, -26.0 * c * p, 0.0), 0.0, top * 0.9, back * 0.85)
    jerk("r", (-10.0 * p, 0.03 * p, 0.10 * p), 0.0, top * 1.1, back)
    jerk("aim", (-16.0 * p, -20.0 * p, 0.0), 0.0, top * 1.3, back)
    jerk("l", (22.0 * p, 0.08 * p, 0.14 * p), 0.0, top * 1.1, back)
    jerk("aimL", (16.0 * p, -20.0 * p, 0.0), 0.0, top * 1.3, back)
    if st.hold is not None:
        jerk("on", (-1.0, 0.0, 0.0), 0.0, 0.05, back * 0.9)
    v0, br = travel
    T = v0 / br
    a.travel = lambda t: (-s * (v0 * min(t, T) - 0.5 * br * min(t, T) ** 2), -c * (v0 * min(t, T) - 0.5 * br * min(t, T) ** 2))
    a.soft = False
    return a


def dodge(st, L, back=False, dist=(17.0, 0.36), kind=Move):
    """A dash close to the ground (the game moves the figure: speed that runs out over dist[1] seconds)."""
    v, T = dist
    a = kind("dodge_back" if back else "dodge", L, st, tail=0.22)
    sg = -1.0 if back else 1.0
    a.travel = lambda t: (0.0, sg * v * (min(t, T) - min(t, T) ** 2 / (2 * T)))
    return a
