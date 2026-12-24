"""How dogs and horses stand about, and how a dog goes down: what gen_characters_extra.dog_anims, gen_radek.nine_anims and gen_cavalry leave
to this file. A dog's poses are joint angles, put on the ground by its Grounder."""
import math

from gen_characters import merge
from glb import Anim

TAU = 2 * math.pi


def smooth(x, a=0.0, b=1.0):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def bump(t, a, b, c, d):
    """0 before a, 1 from b to c, 0 again from d on."""
    return smooth(t, a, b) * (1.0 - smooth(t, c, d))


def dog_idle(S, gr, legs):
    """Never quite still: panting, the weight goes from paw to paw, a look here and there, once the nose goes down to a scent."""
    T = 5.2
    a = Anim("idle", T, S, loop=True)
    G = lambda *poses: gr.pose(merge(S, *poses))
    sniff = G({"root": (0, 0, -0.03), "chest": (5, 0, 0), "neck": (46, 0, 0), "head": (14, 0, 0), "jaw": (0, 0, 0), "tail_1": (24, 0, 0)}, legs(fu=4, fl=-10, fp=6))
    a.key(2.55, S).key(3.05, sniff, "smooth").key(3.75, sniff, "smooth").key(4.2, merge(S, {"neck": (-2, 0, 0), "head": (-12, 0, 0)}), "smooth").key(T, S)
    n = lambda k: TAU * k / T

    def life(b, t):
        nose = bump(t, 2.6, 3.0, 3.8, 4.15)
        pant = 1.0 - bump(t, 2.3, 2.6, 4.0, 4.4)
        if b == "jaw":
            return (8 + (11 + 6 * math.sin(n(16) * t)) * pant - 8, 0, 0)
        if b == "chest":
            return (0.9 * math.sin(n(16) * t) * pant, 1.4 * math.sin(n(1) * t), 1.6 * math.sin(n(1) * t + 0.4))
        if b == "root":
            return (0.012 * math.sin(n(1) * t + 0.4), 0.003 * math.sin(n(16) * t) * pant - 0.003, 0)
        if b in ("front_upper_L", "front_upper_R", "back_upper_L", "back_upper_R"):
            return (0, 0, -1.1 * math.sin(n(1) * t + 0.4))           # (the paws stay where they are)
        if b == "neck":
            y = 22 * bump(t, 0.5, 0.8, 1.35, 1.7) - 26 * bump(t, 1.55, 1.95, 2.3, 2.7)
            return (-6 * bump(t, 0.5, 0.7, 2.2, 2.6), 0.5 * y + 5 * math.sin(n(7) * t) * nose, 0)
        if b == "head":
            y = 26 * bump(t, 0.45, 0.7, 1.35, 1.65) - 30 * bump(t, 1.5, 1.85, 2.3, 2.65)
            return (1.5 * math.sin(n(16) * t + 1.0) * pant, y + 7 * math.sin(n(7) * t + 0.7) * nose, 11 * bump(t, 0.75, 0.95, 1.2, 1.4))
        if b == "tail_1":
            return (0, 15 * math.sin(n(5) * t) * (0.45 + 0.55 * math.sin(n(1) * t) ** 2), 0)
        if b == "tail_2":
            return (0, 20 * math.sin(n(5) * t - 0.9) * (0.45 + 0.55 * math.sin(n(1) * t) ** 2), 0)
        return None
    a.overlay(life)
    return a


def dog_shake(S, gr, legs):
    """Shakes itself from the ears to the tail."""
    a = Anim("idle_b", 1.7, S)
    low = gr.pose(merge(S, {"neck": (22, 0, 0), "head": (4, 0, 0), "jaw": (2, 0, 0), "tail_1": (30, 0, 0)}, legs(fu=-7, fl=-4, fp=9, bu=6, bl=2, bp=-6, fz=0)))
    a.key(0.28, low, "smooth").key(1.15, low).key(1.7, S)
    at = {"head": (0.22, 32), "neck": (0.27, 15), "chest": (0.34, 11), "spine": (0.44, 6), "hips": (0.52, 6), "tail_1": (0.62, 12), "tail_2": (0.66, 20)}

    def fn(b, t):
        if b not in at:
            return None
        t0, amp = at[b]
        q = amp * bump(t, t0, t0 + 0.12, t0 + 0.50, t0 + 0.72) * math.sin(TAU * 7.0 * (t - t0))
        return (0, q, 0) if b.startswith("tail") else (0, 0.25 * q, q)
    a.overlay(fn)
    return a


def dog_down(S, LY, gr, legs):
    """Struck: knocked over, sliding, and lying; up again; and not up again (two ways)."""
    G = lambda *poses, lift=0.0: gr.pose(merge(S, *poses), lift)
    on = lambda p, *more, up=0.0: (lambda q: merge(q, {"root": (q["root"][0], q["root"][1] + up, q["root"][2])}))(gr.pose(merge(p, *more)))
    A = []
    # the blow lifts the hindquarters off the ground and rolls it over in the air
    a = Anim("knockdown", 0.6, S)
    a.key(0.07, G({"root": (0.02, 0, -0.06), "hips": (6, -12, 14), "spine": (0, -8, 4), "chest": (-8, -12, 6), "neck": (-20, -20, 0), "head": (-18, -18, 10), "jaw": (32, 0, 0), "tail_1": (-16, 14, 0)},
                  legs(-26, 2, 8, 20, 4, -8, side="L", fz=-12, bz=-14), legs(-8, -26, 30, -20, 30, -30, side="R", fz=6, bz=6), lift=0.03), "out")
    a.key(0.19, G({"root": (-0.02, 0, -0.12), "hips": (-10, -8, 58), "spine": (6, -6, 6), "chest": (8, -6, 8), "neck": (-6, -26, 0), "head": (-8, -20, 14), "jaw": (34, 0, 0), "tail_1": (50, 24, -20), "tail_2": (20, 20, 0)},
                  legs(-58, -14, 40, 46, 20, -30, side="L", fz=-22, bz=-24), legs(-16, -58, 62, -34, 64, -56, side="R", fz=8, bz=8), lift=0.17), "smooth")
    a.key(0.33, on(LY, {"hips": (4, 0, 100), "spine": (0, 6, 0), "chest": (-4, 8, 4), "neck": (46, -34, 0), "head": (14, -30, 0), "jaw": (30, 0, 0), "tail_1": (76, 0, 10), "tail_2": (30, 0, 14)},
                  legs(-52, -10, 26, -30, 46, -30, side="L", fz=-34, bz=-34), legs(-30, -46, 40, 40, 26, -30, side="R", fz=0, bz=-6)), "in")
    a.key(0.42, on(LY, {"hips": (0, 0, 82), "neck": (4, -20, 0), "head": (-14, -14, 0), "jaw": (18, 0, 0), "tail_1": (30, 0, -20)}, legs(-20, -20, 24, 26, 20, -26, side="L", fz=-28, bz=-24),
                  legs(-34, -20, 22, 14, 30, -26, side="R", fz=4, bz=0), up=0.045), "out")
    a.key(0.52, on(LY, {"neck": (30, -18, 0), "head": (0, -14, 0)}, legs(-20, -10, 14, 18, 14, -18, side="L", fz=-20, bz=-18)), "in").key(0.6, LY)
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    a = Anim("getup", 0.6, LY)                       # rolls onto its chest, forelegs first, then the hindquarters, and a shake of the head
    a.key(0.13, on(LY, {"hips": (0, 0, 60), "spine": (0, 0, -6), "chest": (4, 0, -14), "neck": (-4, -10, 0), "head": (-12, -8, 0), "jaw": (12, 0, 0)}, legs(-46, -66, 70, -40, 96, -60, side="L", fz=-6, bz=-10),
                  legs(-40, -70, 74, -34, 90, -58, side="R", fz=6, bz=6)), "smooth")
    a.key(0.27, G({"root": (0, 0, 0.0), "hips": (-20, 0, 12), "spine": (-4, 0, -4), "chest": (0, 0, -8), "neck": (-6, 4, 0), "head": (-6, 6, 0), "jaw": (12, 0, 0), "tail_1": (40, 0, 0)}, legs(-14, -8, 14, -62, 104, -52)), "smooth")
    a.key(0.42, G({"root": (0, 0, 0.03), "hips": (-3, 0, -4), "chest": (2, 0, 4), "neck": (18, -12, 0), "head": (2, -14, 8), "jaw": (10, 0, 0), "tail_1": (26, 0, 0)}, legs(-4, -8, 8, -24, 34, -18)), "smooth")
    a.key(0.51, {"neck": (12, 10, 0), "head": (-4, 14, -8)}, "smooth").key(0.6, S, "smooth")
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    a = Anim("death", 1.25, S)                       # the forelegs give way, it drops on its chest, topples onto the side and stretches out
    a.key(0.09, G({"root": (0, 0, -0.07), "hips": (-4, 6, 0), "chest": (-6, -8, 4), "neck": (-26, 10, 0), "head": (-22, 14, 8), "jaw": (36, 0, 0), "tail_1": (-14, 0, 0)}, legs(fu=-18, fl=2, fp=4, bu=10, bl=6, bp=-8)), "out")
    a.key(0.36, G({"root": (0.0, 0, 0.05), "hips": (14, 0, 6), "spine": (4, 0, 2), "chest": (8, 0, 4), "neck": (34, -6, 0), "head": (18, -8, 0), "jaw": (22, 0, 0), "tail_1": (16, 0, 0)}, legs(30, -84, 60, -10, 20, -14)), "in")
    a.key(0.50, G({"root": (0.0, 0, 0.06), "hips": (8, 0, 14), "spine": (2, 0, 4), "chest": (4, 0, 8), "neck": (20, -14, 0), "head": (24, -12, 0), "jaw": (16, 0, 0), "tail_1": (24, 0, -6)}, legs(18, -92, 70, -44, 88, -50)), "smooth")
    dead = on(LY, {"neck": (30, -20, 0), "head": (6, -16, 0), "jaw": (14, 0, 0), "tail_1": (46, 0, -18)})
    a.key(0.76, on(LY, {"hips": (0, 0, 98), "neck": (40, -28, 0), "head": (14, -22, 0), "jaw": (26, 0, 0), "tail_1": (70, 0, 6)}, legs(-40, -20, 30, 30, 20, -20, side="L", fz=-30, bz=-28), legs(-30, -30, 30, 10, 40, -30, side="R")), "in")
    a.key(0.86, merge(dead, {"root": (dead["root"][0], dead["root"][1] + 0.022, dead["root"][2]), "hips": (0, 0, 84)}), "out")
    a.key(0.97, dead, "in").key(1.06, merge(dead, legs(-26, -14, 14, 20, 16, -16, side="L", fz=-18, bz=-16)), "smooth").key(1.25, dead, "smooth")
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)

    a = Anim("death2", 1.3, S)                       # thrown over and over
    a.key(0.10, G({"root": (0.02, 0, -0.06), "hips": (-6, -14, 24), "chest": (-10, -14, 10), "neck": (-24, -22, 0), "head": (-20, -18, 10), "jaw": (36, 0, 0), "tail_1": (-10, 16, 0)},
                  legs(-30, 0, 10, 26, 8, -10, side="L", fz=-16, bz=-16), legs(-12, -30, 30, -24, 40, -34, side="R"), lift=0.08), "out")
    a.key(0.28, G({"hips": (-14, -10, 92), "spine": (6, -4, 8), "chest": (10, -4, 8), "neck": (0, -24, 0), "head": (-6, -20, 14), "jaw": (30, 0, 0), "tail_1": (60, 20, -20)},
                  legs(-60, -20, 44, 50, 24, -34, side="L", fz=-26, bz=-26), legs(-24, -60, 62, -30, 66, -56, side="R", fz=8, bz=8), lift=0.24), "smooth")
    a.key(0.50, on(merge(LY, {"hips": (0, 0, 168)}), {"spine": (0, 8, 0), "chest": (-4, 8, 6), "neck": (30, -30, 0), "head": (20, -26, 0), "jaw": (28, 0, 0)},
                  legs(-50, -30, 40, -20, 60, -40, side="L", fz=-10, bz=-10), legs(-20, -60, 50, 30, 40, -40, side="R", fz=10, bz=10)), "in")
    other = {k.replace("_L", "_#").replace("_R", "_L").replace("_#", "_R"): (v[0], -v[1], -v[2]) for k, v in dead.items() if k != "root"}
    other = gr.pose(merge(other, {"root": (0.10, 0, -0.04), "hips": (0, 0, 272)}))
    a.key(0.80, merge(other, {"neck": (44, 26, 0), "jaw": (22, 0, 0)}), "smooth").key(0.92, merge(other, {"hips": (0, 0, 264), "root": (0.10, other["root"][1] + 0.02, -0.04)}), "out").key(1.05, other, "in").key(1.3, other)
    a.overlay(gr.overlay(a, clamp=True))
    A.append(a)
    return A


def horse_idle(T=6.4):
    """Standing: it breathes, shifts its weight, swats at flies with its tail, tosses its head and looks round for its rider."""
    n = lambda k: TAU * k / T

    def f(b, t):
        toss = bump(t, 2.0, 2.15, 2.2, 2.45) + 0.7 * bump(t, 2.42, 2.55, 2.6, 2.9)
        turn = 24 * bump(t, 3.5, 4.2, 5.0, 5.7) - 14 * bump(t, 0.2, 0.9, 1.4, 1.9)
        swish = bump(t, 0.6, 0.75, 1.3, 1.6) + bump(t, 4.4, 4.55, 4.9, 5.2)
        if b == "horse":
            return (0.5 * math.sin(n(3) * t) - 0.8 * toss, 0.8 * math.sin(n(1) * t), 0.7 * math.sin(n(1) * t + 0.5))
        if b == "horse_neck":
            return (2.2 * math.sin(n(3) * t + 0.4) - 11 * toss + 5 * bump(t, 5.3, 5.7, 6.0, 6.4), 0.55 * turn, 0)
        if b == "horse_head":
            return (-2.0 * math.sin(n(3) * t + 1.2) + 13 * toss, 0.75 * turn, 5 * math.sin(TAU * 4.4 * (t - 2.0)) * toss + 0.18 * turn)
        if b == "tail_1":
            return (-6 * swish, 9 * math.sin(n(2) * t) + 30 * swish * math.sin(TAU * 1.6 * t), 0)
        if b == "tail_2":
            return (0, 14 * math.sin(n(2) * t - 1.0) + 44 * swish * math.sin(TAU * 1.6 * t - 1.0), 0)
        return None
    return f
