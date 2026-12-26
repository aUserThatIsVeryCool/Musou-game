"""How the finishers are filmed: cameras, slow motion, faces and the moments that are heard and felt.

Every take of tools/gen_finishers.py gets a Film: its shots (the camera's way through the stage, which the game turns to
the place where the two really stand), the speed the time runs at, and the events - blade on blade, a body on the
ground - with the spot they happen at. gen_finishers.py calls write() at the end; the result is
scripts/data/finisher_meta.gd, read by scripts/world/finisher.gd.

    python3 tools/finisher_shots.py       # only this file again, from the takes in FINISHER_CACHE

Stage space: y up, the hero comes from -Z, the victim stands round the origin. Times are those of the clips; `speed`
says how fast they run. Kinds of events: see scripts/world/finisher.gd (_event).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from finisher_rig import sstep  # noqa: E402
from glb import normalize, v3  # noqa: E402

RATE = 10               # camera keys a second (the game draws a curve through them)
PICTURE = 0.83          # how much of the picture's height the black bars leave (Hud.letterbox)
# how far above the head bone the picture has to go (else 0.225): helmets, hoods and high hair in full, a cap's crown may be cut
CROWN = {"brask": 0.24, "warden": 0.25, "kreutz": 0.25, "general": 0.26, "commodore": 0.25, "strahl": 0.24, "officer": 0.25, "duelist": 0.23, "riot_police": 0.25,
         "august": 0.40, "nobody": 0.32, "runa": 0.31, "radek": 0.31, "halina": 0.285}


def around(yaw, dist, h):
    """An offset: `dist` metres away in the direction yaw (0: +Z, 90: +X), h metres up."""
    r = math.radians(yaw)
    return v3(math.sin(r) * dist, h, math.cos(r) * dist)


class Film:
    def __init__(self, a, b, m):
        self.a, self.b, self.m, self.T = a, b, m, a.length
        self.shots, self.events, self.speeds, self.faces = [], [], [], []

    # -- points that move ---------------------------------------------------------------------------------------------
    def A(self, bone="chest", off=(0, 0, 0), r=0.12):
        return self._soft(lambda t: self.a.pt(bone, off, t), r)

    def B(self, bone="chest", off=(0, 0, 0), r=0.12):
        return self._soft(lambda t: self.b.pt(bone, off, t), r)

    def mix(self, f, g, w=0.5):
        return lambda t: f(t) * (1 - w) + g(t) * w

    def _soft(self, fn, r):
        """A camera does not shake with every step of the one it follows."""
        ks = (-1.0, -0.5, 0.0, 0.5, 1.0)
        ws = np.exp(-2.0 * np.array(ks) ** 2)

        def at(t):                                                    # before the start and after the end it goes on as it went
            e = 0.0 if t < 0.0 else self.T
            return fn(t) if 0.0 <= t <= self.T else 2.0 * fn(e) - fn(2.0 * e - t)
        return lambda t: sum(w * at(t + k * r) for k, w in zip(ks, ws)) / ws.sum()

    # -- what the camera does -----------------------------------------------------------------------------------------
    def shot(self, t0, t1, pos, at, fov=40.0, focus="b", ease=sstep, hand=1.0, blur=0.6, keep=None):
        """pos / at: a point, two of them (from .. to) or a function of time; fov likewise. focus: who is sharp ("a" the
        hero, "b" the victim, "" both); hand: how much the hand that holds the camera is felt; keep: whose heads must not
        leave the picture (focus, unless said otherwise)."""
        def val(q, t):
            u = ease((t - t0) / (t1 - t0))
            if callable(q):
                return np.asarray(q(t), float)
            if isinstance(q, (list, tuple)) and len(q) == 2 and not np.isscalar(q[0]):
                p = [np.asarray(x(t) if callable(x) else x, float) for x in q]
                return p[0] * (1 - u) + p[1] * u
            if isinstance(q, (list, tuple)) and len(q) == 2:
                return q[0] * (1 - u) + q[1] * u
            return np.asarray(q, float)
        n = max(2, int(math.ceil((t1 - t0) * RATE)) + 1)
        keys = []
        for i in range(n):
            t = t0 + (t1 - t0) * i / (n - 1)
            p, l, f = val(pos, t), val(at, t), float(val(fov, t))
            keys.append([t] + [float(x) for x in p] + [float(x) for x in l] + [f])
        self.shots.append(dict(t0=t0, t1=t1, keys=keys, focus=focus, hand=hand, blur=blur, keep=(focus or "ab") if keep is None else keep))
        return self

    def flow(self, base, *hits):
        """The speed the take runs at: `base`, and slower round the moments given as (time, slowest, seconds of the clip it
        takes to get there, stays, and takes to come back)."""
        ts = np.arange(0.0, self.T + 1e-6, 0.01)
        v = np.full(len(ts), float(base))
        for t, slow, into, hold, out in hits:
            v = np.minimum(v, np.interp(ts, [t - into, t - 0.25 * into, t, t + hold, t + hold + out], [base, slow + (base - slow) * 0.25, slow, slow, base]))
        keep = [0]                                                    # as few keys as say the same
        while keep[-1] < len(ts) - 1:
            i = keep[-1]
            j = i + 1
            while j + 1 < len(ts) and np.abs(np.interp(ts[i:j + 2], [ts[i], ts[j + 1]], [v[i], v[j + 1]]) - v[i:j + 2]).max() < 0.02:
                j += 1
            keep.append(j)
        self.speeds = [(float(ts[i]), float(v[i])) for i in keep]
        return self

    def keep_heads(self):
        """Nobody a shot is about loses the head to the edge of the picture or to the black bars: the camera tilts up."""
        for s in self.shots:
            who = [w for w, n in ((self.a, "a"), (self.b, "b")) if w is not None and n in s["keep"]]
            need = []
            for k in s["keys"]:
                cam, look = np.array(k[1:4]), np.array(k[4:7])
                f = normalize(look - cam)
                r = normalize(np.cross(f, (0.0, 1.0, 0.0)))
                u = np.cross(r, f)
                lim = math.atan(PICTURE * 0.93 * math.tan(math.radians(k[7]) / 2))
                n = 0.0
                for w in who:
                    q = w.pt("head", (0, CROWN.get(w.rig.name, 0.225) * w.rig.k, 0), k[0]) - cam
                    if q @ f > 0.3:
                        n = max(n, math.atan2(q @ u, q @ f) - lim)
                need.append(n)
            if max(need) <= 0.0:
                continue
            p = np.pad(np.array(need), 3, mode="edge")
            p = np.array([p[max(0, i - 1):i + 2].max() for i in range(len(p))])
            p = np.convolve(np.pad(p, 2, mode="edge"), np.array([1, 2, 3, 2, 1]) / 9.0, mode="valid")[3:-3]
            for k, n in zip(s["keys"], p):                            # turned about the lens, as far as it takes
                cam, look = np.array(k[1:4]), np.array(k[4:7])
                v = look - cam
                r = normalize(np.cross(v, (0.0, 1.0, 0.0)))
                v = v * math.cos(n) + np.cross(r, v) * math.sin(n)
                k[4:7] = [float(x) for x in cam + v]
        return self

    def eA(self, t):
        return self.a.pt("head", (0, 0.05, 0.05), t)

    def eB(self, t):
        return self.b.pt("head", (0, 0.05, 0.05), t)

    def ev(self, t, kind, pos=None, d=(0, 0, 0), power=1.0, stop=0.0):
        """Something happens: what, where, which way it goes and how hard; stop: seconds the picture stands still."""
        p = pos(t) if callable(pos) else (pos if pos is not None else (0, 0, 0))
        q = d(t) if callable(d) else d
        n = np.linalg.norm(q)
        self.events.append([float(t), kind] + [float(x) for x in p] + [float(x) for x in (np.asarray(q, float) / n if n > 1e-6 else (0, 0, 0))] + [float(power), float(stop)])
        return self

    def face(self, t, who, mood, secs=1.0):
        self.faces.append([float(t), who, mood, float(secs)])
        return self

    def steps(self, t0=0.0, t1=None):
        """The hero's footsteps."""
        for t, s in self.a.log:
            if t0 <= t <= (self.T if t1 is None else t1) and t < self.T - 0.02:
                self.ev(t, "step", self.a.pt(f"foot_{s}", (0, -0.08, 0), t))
        return self

    # -- numbers --------------------------------------------------------------------------------------------------------
    def rate(self, t):
        ks = self.speeds or [(0.0, 1.0)]
        return float(np.interp(t, [k[0] for k in ks], [k[1] for k in ks]))

    def seconds(self, t0=0.0, t1=None):
        """How long the take lasts for the player."""
        ts = np.arange(t0, self.T if t1 is None else t1, 0.005)
        return float(sum(0.005 / self.rate(t) for t in ts)) + sum(e[-1] for e in self.events if t0 <= e[0] < (self.T if t1 is None else t1))

    def ground(self):
        """Where the two of them stand and fall: [x, z, radius] of the ground they need, and where they end up."""
        pts = []
        for act in (self.a, self.b):
            if act is None:
                continue
            k = act.rig.k
            last = None
            for i in range(0, act.n, 3):
                t = i * act.dt
                for bone, r in (("hips", 0.42), ("foot_L", 0.16), ("foot_R", 0.16), ("head", 0.22)):
                    p = act.pt(bone, (0, 0, 0), t)
                    if bone != "hips" and p[1] > 1.2 * k:
                        continue
                    pts.append((p[0], p[2], r * k))
                del last
                last = t
        for x, y, z, yaw in ((self.a.pet["way"] if getattr(self.a, "pet", None) else [])[::3]):
            r = math.radians(yaw)                                     # the dog: her shoulders and her haunches
            pts += [(x + math.sin(r) * q, z + math.cos(r) * q, 0.26) for q in (0.30, -0.35)] if y < 0.6 else []
        # a few discs instead of hundreds
        out = []
        for x, z, r in sorted(pts, key=lambda q: -q[2]):
            if not any(math.hypot(x - a, z - b) + r <= c + 0.12 for a, b, c in out):
                out.append((x, z, r))
        return [[round(q, 2) for q in o] for o in out]


def _faces(f, blow, dead, breath=0.35):
    """The victim fights, feels it and is gone (the eyes close as the body hits the ground); the hero grits the teeth and
    shouts with the blow."""
    if f.m.get("thud", 0.0) > blow:
        dead = max(dead, f.m["thud"] - 0.12)
    if breath:
        f.face(0.0, "b", "pain", breath)
    f.face(breath, "b", "shout", 0.7).face(blow, "b", "pain", dead - blow).face(dead, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", blow - 0.2).face(blow - 0.2, "a", "shout", 0.45).face(blow + 0.25, "a", "angry", 1.2)


# ---------------------------------------------------------------------------------------------------------------------------
# Mara
# ---------------------------------------------------------------------------------------------------------------------------

def mara_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, ts, t4, tv, tl, ti, tx, tc = m["parry"], m["sweep"], m["down"], m["vault"], m["land"], m["blow"], m["pull"], m["cut"]
    wound = lambda t: b.pt("chest", (0.03, 0.09, -0.12), t)
    # over her shoulder: he gets up once more
    g = 4.0 * max(0.0, k - 1.2)                                       # (Vorn's mace needs room)
    f.shot(0.0, tp + 0.17, ((1.15 + 0.5 * g, 1.35 + 0.2 * g, -3.55 - 1.3 * g), (0.98 + 0.6 * g, 1.30 + 0.3 * g, -3.25 - 1.3 * g)), f.mix(f.B("head"), f.A("head"), 0.25), (40, 36), "b")
    # low, from the side: the shaft goes round and takes his leg
    f.shot(tp + 0.17, tv - 0.14, ((-3.0, 0.42, -1.75), (-2.45, 0.34, -1.35)), f.mix(f.A("hips", r=0.3), f.B("hips", r=0.3), 0.55), (46, 42), "")
    # from the ground: over him
    f.shot(tv - 0.14, tl + 0.06, ((2.55, 0.30, -1.75), (2.35, 0.26, -1.10)), f.mix(f.A("hips", r=0.25), f.B("chest", r=0.3), 0.32), (54, 50), "a")
    # his face, and she behind it, coming down
    f.shot(tl + 0.06, tx - 0.20, ((1.70, 0.62, -0.45 * k - 1.45), (1.42, 0.72, -0.45 * k - 1.12)), f.mix(f.B("head"), f.A("head", r=0.3), 0.42), (46, 42), "b")
    # the blade comes out
    f.shot(tx - 0.20, tx + 0.26, ((2.35, 1.05, 0.10), (2.50, 1.02, 0.35)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.45), (40, 40), "a")
    # before him, low: she comes round behind him, and his head goes past the lens
    n = b.pt("neck", (0, 0, 0), tc)
    f.shot(tx + 0.26, tc + 0.46, (v3(1.50, 0.62, n[2] - 2.25), v3(1.22, 0.70, n[2] - 2.05)), f.mix(f.B("neck", r=0.3), f.A("chest", r=0.35), 0.40), (47, 44), "b", keep="ab")
    # she walks; he falls behind her
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tc + 0.46, f.T, (v3(-0.62, 0.62, e[2] + 1.75), v3(-0.72, 0.72, e[2] + 2.35)), f.mix(f.A("chest", (0, 0.05, 0), 0.4), f.B("chest", r=0.4), 0.10), (34, 32), "a", blur=1.0)
    f.flow(1.14, (tp, 0.22, 0.09, 0.03, 0.14), (ts, 0.45, 0.08, 0.03, 0.12), (tv + 0.24, 0.62, 0.10, 0.12, 0.10), (ti, 0.16, 0.14, 0.05, 0.22), (tx + 0.05, 0.85, 0.05, 0.05, 0.1), (tc, 0.13, 0.13, 0.06, 0.24))
    f.ev(tc - 0.15, "swing_a", a.wpt(1.6, tc - 0.1), power=1.0).ev(tc - 0.18, "shout_a", f.eA(tc)).ev(tc, "cut", b.pt("neck", (0, 0.05, 0), tc), (-1.0, 0.25, -0.35), 1.0, 0.11)
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp - 0.12, "effort_a", f.eA(tp))
    f.ev(tp, "clash", b.wpt(0.5 * k, tp) * 0.3 + a.wpt(0.32, tp) * 0.7, (0.3, 0.6, -0.4), 1.0, 0.07)
    f.ev(ts - 0.22, "swing_a", a.wpt(1.0, ts - 0.2), power=0.8)
    f.ev(ts, "bash", b.pt("shin_L", (0, -0.2, 0), ts), (1, 0.1, 0), 0.8, 0.05).ev(ts + 0.05, "pain_b", f.eB(ts))
    f.ev(t4 - 0.02, "kneel", b.pt("hips", (0, -0.45, 0.2), t4)).ev(tv, "plant", a.wpt(-0.9, tv)).ev(tv + 0.06, "effort_a", f.eA(tv))
    f.ev(tl, "land", v3(0, 0.0, a.pt("hips", (0, 0, 0), tl)[2])).ev(ti - 0.12, "swing_a", a.wpt(1.8, ti - 0.1), power=1.0).ev(ti - 0.16, "shout_a", f.eA(ti))
    f.ev(ti, "stab", wound(ti), (0, -0.55, -0.8), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.ev(m["drop"], "clang", b.pt("weapon", (0, 0, 0.3), m["drop"])).ev(tx + 0.04, "pull", wound(tx), (0, 0.5, 0.8), 0.9)
    f.ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    f.steps(tc + 0.5)
    _faces(f, ti, tc - 0.05)


def mara_mini1(f, k):
    a, b, m = f.a, f.b, f.m
    tp, tb, tc = m["parry"], m["gut"], m["blow"]
    cut = lambda t: b.pt("chest", (0.0, 0.02, 0.12), t)
    f.shot(0.0, tb + 0.15, ((1.20, 1.38, -3.15), (0.98, 1.30, -2.75)), f.mix(f.B("head"), f.A("head"), 0.30), (42, 38), "b")
    f.shot(tb + 0.15, tc + 0.42, ((-2.35, 0.40, -1.15), (-2.05, 0.36, -0.75)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.55), (50, 46), "")
    f.shot(tc + 0.42, f.T, ((1.35, 0.32, 1.35), (1.10, 0.42, 1.15)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.22), (38, 35), "a", blur=0.9)
    f.flow(1.12, (tp, 0.30, 0.08, 0.02, 0.10), (tc, 0.16, 0.12, 0.05, 0.20))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "clash", b.wpt(0.5, tp), (0.3, 0.6, -0.4), 0.9, 0.05)
    f.ev(tb, "bash", b.pt("spine", (0, 0.05, 0.12), tb), (0, 0, 1), 0.9, 0.05).ev(tb + 0.03, "pain_b", f.eB(tb))
    f.ev(tc - 0.12, "swing_a", a.wpt(1.6, tc - 0.1), power=1.0).ev(tc - 0.14, "shout_a", f.eA(tc))
    f.ev(tc, "cut", cut(tc), (-0.5, 0.8, 0.3), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    _faces(f, tc, tc + 0.8, 0.2)


def mara_mini2(f, k):
    a, b, m = f.a, f.b, f.m
    ts, tg, ti, tx = m["sweep"], m["thud"], m["blow"], m["pull"]
    f.shot(0.0, tg + 0.10, ((2.95, 0.42, -2.0), (2.45, 0.34, -1.25)), f.mix(f.A("hips", r=0.3), f.B("hips", r=0.3), 0.55), (48, 46), "")
    f.shot(tg + 0.10, ti + 0.42, ((0.62, 0.30, 2.25), (0.50, 0.36, 1.95)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.30), (46, 42), "a")
    f.shot(ti + 0.42, f.T, ((-1.75, 0.85, 1.35), (-1.50, 1.05, 1.45)), f.mix(f.A("chest", (0, 0.1, 0), 0.3), f.B("chest", r=0.3), 0.18), (38, 36), "a", blur=0.8)
    f.flow(1.12, (ts, 0.32, 0.08, 0.03, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(ts - 0.2, "swing_a", a.wpt(1.0, ts - 0.2), power=0.8).ev(ts - 0.05, "swing_b", b.wpt(0.6, ts))
    f.ev(ts, "bash", b.pt("shin_L", (0, -0.2, 0), ts), (1, 0.1, 0), 0.9, 0.06).ev(ts + 0.05, "pain_b", f.eB(ts)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1))
    f.ev(ti - 0.12, "swing_a", a.wpt(1.8, ti - 0.1)).ev(ti - 0.16, "shout_a", f.eA(ti)).ev(ti, "stab", b.pt("neck", (0, 0.035, 0.05), ti), (0, -0.9, 0.4), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti))
    f.ev(tx + 0.03, "pull", b.pt("neck", (0, 0.035, 0.05), tx), (0, 0.9, -0.3), 0.8)
    _faces(f, ti, ti + 0.6, 0.2)


# ---------------------------------------------------------------------------------------------------------------------------
# Tomas
# ---------------------------------------------------------------------------------------------------------------------------

def tomas_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tc, th, tu, tg, ts = m["catch"], m["butt"], m["blow"], m["thud"], m["slam"]
    lie = b.pt("hips", (0, 0, 0), ts)
    # the blow comes down and stops in his hand
    f.shot(0.0, tc + 0.32, ((2.45, 1.05, -2.55), (1.72, 1.32, -2.05)), f.mix(f.A("head"), f.B("head"), 0.48), (44, 38), "")
    # face to face
    g = 4.0 * max(0.0, k - 1.17)                                      # (taller ones need more room)
    f.shot(tc + 0.32, th + 0.30, ((1.55 + 0.7 * g, 1.58, -0.95 - 0.3 * g), (1.28 + 0.7 * g, 1.60, -0.80 - 0.3 * g)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.5), (37, 34), "a", keep="ab")
    # behind him: the hammer comes from far back
    f.shot(th + 0.30, tu - 0.05, ((1.05, 0.55, -3.75), (0.95, 0.42, -3.35)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.55), (44, 40), "b")
    # from the ground: he flies
    f.shot(tu - 0.05, tg + 0.02, ((2.30, 0.20, 0.05), (2.75, 0.22, 0.85)), f.mix(f.B("chest", r=0.25), f.A("chest", r=0.3), 0.24), (60, 54), "b")
    # beside his head: the last thing he sees
    r = max(0.0, k - 1.2)
    f.shot(tg + 0.02, ts - 0.05, (v3(0.62 + 1.6 * r, 0.30 + 0.5 * r, lie[2] + 1.85 + 2.4 * r), v3(0.50 + r, 0.34 + 0.5 * r, lie[2] + 1.60 + 2.4 * r)), f.mix(f.A("chest", r=0.25), f.B("head", r=0.3), 0.30), (50, 48), "a")
    # the slam
    f.shot(ts - 0.05, ts + 0.92, ((3.05, 0.62, lie[2] - 0.35), (3.30, 0.75, lie[2] - 0.55)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.45), (46, 48), "", hand=1.6)
    # the hammer goes back on the shoulder
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(ts + 0.92, f.T, (v3(0.62, 0.50, e[2] - 2.05), v3(0.72, 0.56, e[2] - 2.65)), f.mix(f.A("chest", (0, 0.1, 0), 0.4), f.B("chest", r=0.4), 0.08), (38, 36), "a", blur=1.0)
    f.flow(1.14, (tc, 0.30, 0.08, 0.03, 0.12), (th, 0.35, 0.07, 0.03, 0.12), (tu, 0.15, 0.12, 0.05, 0.10), (tu + 0.25, 0.42, 0.15, 0.10, 0.18), (ts - 0.16, 0.55, 0.12, 0.05, 0.06), (ts, 0.20, 0.05, 0.05, 0.22))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tc - 0.24, "swing_b", b.wpt(0.6, tc - 0.24)).ev(tc, "grab", b.pt("forearm_R", (0, -0.17, 0), tc), (0, 0.3, -1), 1.0, 0.06)
    if "drop" in m:                                                    # (an anchor does not wait to be knocked out of his hand)
        f.ev(m["drop"], "clang", b.pt("weapon", (0, 0, 0.5), m["drop"]))
    f.ev(tc + 0.30, "effort_b", f.eB(tc + 0.3)).ev(th - 0.10, "effort_a", f.eA(th)).ev(th, "butt", f.mix(f.A("head", r=0), f.B("head", r=0))(th), (0, 0.2, 1), 1.0, 0.07).ev(th + 0.05, "pain_b", f.eB(th))
    f.ev(tu - 0.20, "swing_a", a.wpt(1.3, tu - 0.15), power=1.0).ev(tu - 0.14, "shout_a", f.eA(tu))
    f.ev(tu, "smash", b.pt("head", (0, -0.05, 0.08), tu), (0, 1.0, 0.35), 1.0, 0.09).ev(tu + 0.05, "ko_b", f.eB(tu)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.3)
    f.ev(ts - 0.48, "effort_a", f.eA(ts - 0.5)).ev(ts - 0.16, "swing_a", a.wpt(1.3, ts - 0.1), power=1.2)
    f.ev(ts, "slam", b.pt("head", (0, 0.07, 0.08), ts), (0, 1, 0), 1.0, 0.10).ev(min(ts + 0.06, f.T), "clang", b.wpt(0.4, tg + 0.12))
    f.steps(ts + 0.9)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(tc, "b", "angry", th - tc).face(th, "b", "pain", 0.7).face(tu, "b", "pain", ts - tu + 0.12).face(ts + 0.12, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", tu - 0.2).face(tu - 0.18, "a", "shout", 0.5).face(tu + 0.3, "a", "angry", ts - tu - 0.75).face(ts - 0.42, "a", "shout", 0.55).face(ts + 0.15, "a", "angry", 1.0)


def tomas_mini1(f, k):
    a, b, m = f.a, f.b, f.m
    tp, tb, tc, tg = m["parry"], m["gut"], m["blow"], m["thud"]
    e = b.pt("hips", (0, 0, 0), f.T)
    f.shot(0.0, tb + 0.14, ((2.25, 1.15, -2.75), (1.95, 1.20, -2.25)), f.mix(f.B("head"), f.A("head"), 0.45), (44, 40), "b")
    f.shot(tb + 0.14, tg - 0.04, ((-2.15, 0.30, -1.35), (-1.75, 0.26, -0.85)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.55), (56, 52), "b")
    f.shot(tg - 0.04, f.T, (v3(e[0] - 0.15, 0.34, e[2] + 1.55), v3(e[0] - 0.35, 0.42, e[2] + 1.25)), f.mix(f.A("chest", (0, 0.1, 0), 0.3), f.B("chest", r=0.3), 0.16), (32, 29), "a", blur=1.0)
    f.flow(1.12, (tp, 0.30, 0.08, 0.02, 0.10), (tc, 0.16, 0.12, 0.05, 0.12), (tc + 0.22, 0.45, 0.10, 0.08, 0.15))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "clash", b.wpt(0.5, tp), (0.3, 0.6, -0.4), 1.0, 0.05)
    f.ev(tb, "bash", b.pt("spine", (0, 0.05, 0.12), tb), (0, 0, 1), 1.0, 0.05).ev(tb + 0.03, "pain_b", f.eB(tb))
    f.ev(tc - 0.18, "swing_a", a.wpt(1.3, tc - 0.12), power=1.0).ev(tc - 0.14, "shout_a", f.eA(tc))
    f.ev(tc, "smash", a.wpt(1.375, tc), (0.6, 0.4, 0.6), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(tg, "thud", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.2)
    _faces(f, tc, tc + 0.5, 0.2)


def tomas_mini2(f, k):
    a, b, m = f.a, f.b, f.m
    tc, tg, ts = m["catch"], m["thud"], m["blow"]
    f.shot(0.0, tc + 0.30, ((1.95, 1.30, -1.75), (1.55, 1.40, -1.35)), f.mix(f.A("head"), f.B("head"), 0.5), (42, 38), "")
    f.shot(tc + 0.30, tg + 0.12, ((2.55, 0.42, -0.65), (2.30, 0.32, -0.25)), f.mix(f.A("hips", r=0.3), f.B("hips", r=0.3), 0.5), (50, 48), "")
    f.shot(tg + 0.12, f.T, ((0.72, 0.26, 2.45), (0.60, 0.34, 2.10)), f.mix(f.A("chest", r=0.35), f.B("head", r=0.3), 0.25), (46, 43), "a", hand=1.4, blur=0.8)
    f.flow(1.12, (tc, 0.35, 0.08, 0.02, 0.10), (ts - 0.14, 0.55, 0.10, 0.03, 0.05), (ts, 0.18, 0.05, 0.05, 0.20))
    f.ev(tc - 0.2, "swing_b", b.wpt(0.6, tc - 0.2)).ev(tc, "grab", b.pt("chest", (0, 0.1, 0.12), tc), (0, 0.3, -1), 1.0, 0.05).ev(tc + 0.18, "effort_a", f.eA(tc))
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(tg + 0.03, "pain_b", f.eB(tg))
    f.ev(ts - 0.16, "swing_a", a.wpt(1.0, ts - 0.1), power=1.1).ev(ts - 0.18, "shout_a", f.eA(ts)).ev(ts, "slam", b.pt("head", (0, 0.07, 0.08), ts), (0, 1, 0), 0.8, 0.09).ev(ts + 0.03, "ko_b", f.eB(ts))
    _faces(f, ts, ts + 0.12, 0.2)


# ---------------------------------------------------------------------------------------------------------------------------
# Vesna
# ---------------------------------------------------------------------------------------------------------------------------

def vesna_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, t1, t2, tk, r1, r2, tc, tl, tf = (m[n] for n in ("swing", "leg1", "leg2", "down", "step1", "step2", "blow", "land", "flick"))
    zl = a.pt("hips", (0, 0, 0), tl)[2]
    # low behind her: she runs at him
    z0 = min(-4.35, a.pt("hips", (0, 0, 0), 0.0)[2] - 1.70)
    f.shot(0.0, tp - 0.12, ((-0.05, 0.55, z0), (0.02, 0.45, -3.25)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.60), (46, 46), "b")
    # along the ground beside her: under it and through both legs
    f.shot(tp - 0.12, t2 + 0.20, ((2.95, 0.36, -0.75), (2.65, 0.36, 0.35)), f.mix(f.A("hips", r=0.3), f.B("hips", r=0.3), 0.40), (48, 46), "")
    # up his back
    f.shot(t2 + 0.20, r2 - 0.04, ((2.55, 0.50, 1.35), (2.30, 0.38, 0.75)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.45), (48, 46), "a")
    # before him, from below: the blades close
    f.shot(r2 - 0.04, tl + 0.04, ((-1.95, 0.42, -0.40 * k - 1.35), (-2.15, 0.36, -0.40 * k - 1.65)), f.mix(f.A("chest", r=0.25), f.B("neck", r=0.3), 0.45), (48, 52), "a")
    # she lands towards us
    f.shot(tl + 0.04, tf + 0.42, (v3(0.75, 0.46, zl - 2.35), v3(0.55, 0.60, zl - 2.05)), f.mix(f.A("chest", (0, 0.05, 0), 0.35), f.B("chest", r=0.3), 0.14), (40, 37), "a", blur=0.8)
    # and goes. He falls
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tf + 0.42, f.T, (v3(-0.85, 0.40, e[2] - 1.15), v3(-0.95, 0.46, e[2] - 1.75)), f.mix(f.A("chest", r=0.4), f.B("chest", r=0.4), 0.22), (38, 36), "a", blur=1.0)
    f.flow(1.14, (tp + 0.03, 0.40, 0.10, 0.03, 0.05), (t1, 0.26, 0.05, 0.02, 0.10), (t2, 0.30, 0.08, 0.02, 0.12), (tc, 0.15, 0.14, 0.05, 0.22), (tf, 0.6, 0.06, 0.08, 0.15))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp - 0.3, "slide", a.pt("foot_L", (0, 0, 0), tp - 0.1) * v3(1, 0, 1))
    f.ev(t1 - 0.08, "swing_a", a.wpt(0.4, t1)).ev(t1, "cut", b.pt("shin_R", (0, -0.03, -0.06), t1), (-1, 0.1, 0.2), 0.7, 0.05).ev(t1 + 0.04, "pain_b", f.eB(t1))
    f.ev(t2 - 0.08, "swing_a", a.wpt(0.4, t2, "weapon_L")).ev(t2, "cut", b.pt("shin_L", (0, -0.03, -0.06), t2), (1, 0.1, 0.2), 0.8, 0.05).ev(tk, "kneel", b.pt("hips", (0, -0.45, 0.2), tk), power=1.2)
    f.ev(r1, "step", a.pt("foot_R", (0, -0.05, 0), r1)).ev(r1 - 0.02, "effort_a", f.eA(r1)).ev(r2, "step", a.pt("foot_L", (0, -0.05, 0), r2))
    f.ev(tc - 0.10, "swing_a", a.wpt(0.4, tc), power=1.0).ev(tc - 0.12, "shout_a", f.eA(tc))
    f.ev(tc, "scissor", b.pt("neck", (0, 0.03, 0.03), tc), (0, 0.5, -1), 1.0, 0.10).ev(tc + 0.04, "ko_b", f.eB(tc))
    f.ev(tl, "land", v3(0, 0, zl)).ev(tl + 0.40, "clang", b.pt("weapon", (0, 0, 0.3), tl + 0.42)).ev(tf, "flick", a.wpt(0.5, tf + 0.02), (-1, -0.4, 0.2), 0.6).ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    f.steps(tf + 0.4)
    _faces(f, tc, tc + 0.9)
    f.face(tl + 0.3, "a", "calm", 3.0)


def vesna_mini1(f, k):
    a, b, m = f.a, f.b, f.m
    tp, tb, tc = m["parry"], m["gut"], m["blow"]
    f.shot(0.0, tb + 0.13, ((1.95, 0.75, -2.75), (1.95, 0.62, -1.75)), f.mix(f.A("chest"), f.B("chest"), 0.55), (46, 44), "")
    f.shot(tb + 0.13, tc + 0.40, ((-1.75, 0.55, -1.65), (-1.55, 0.50, -1.45)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.55), (46, 42), "b")
    f.shot(tc + 0.40, f.T, ((1.15, 0.34, -3.10), (1.00, 0.42, -2.80)), f.mix(f.A("chest", (0, 0.08, 0), 0.3), f.B("chest", r=0.3), 0.22), (38, 35), "a", blur=0.9)
    f.flow(1.12, (tp, 0.30, 0.08, 0.02, 0.08), (tb, 0.32, 0.06, 0.02, 0.10), (tc, 0.16, 0.12, 0.05, 0.20))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "clash", b.wpt(0.5, tp), (0.3, 0.6, -0.4), 0.9, 0.05)
    f.ev(tb - 0.07, "swing_a", a.wpt(0.4, tb)).ev(tb, "cut", b.pt("spine", (-0.10, 0.03, 0.10), tb), (-1, 0.2, 0.3), 0.8, 0.05).ev(tb + 0.03, "pain_b", f.eB(tb))
    f.ev(tc - 0.10, "swing_a", a.wpt(0.4, tc)).ev(tc - 0.12, "shout_a", f.eA(tc)).ev(tc, "scissor", b.pt("neck", (0, 0.0, -0.05), tc), (0, 0.4, 1), 0.9, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc))
    f.ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    _faces(f, tc, tc + 0.8, 0.2)


def vesna_mini2(f, k):
    a, b, m = f.a, f.b, f.m
    ti, tg, tx = m["blow"], m["thud"], m["pull"]
    f.shot(0.0, ti - 0.14, ((-1.15, 0.62, -4.25), (-1.05, 0.45, -2.95)), f.mix(f.A("chest", r=0.3), f.B("head", r=0.3), 0.55), (46, 46), "b")
    f.shot(ti - 0.14, tg + 0.16, ((2.45, 0.34, 0.10), (2.55, 0.28, 0.85)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.45), (52, 48), "")
    f.shot(tg + 0.16, f.T, ((0.78, 0.34, 3.30), (0.72, 0.52, 3.75)), f.mix(f.A("chest", (0, 0.08, 0), 0.3), f.B("chest", r=0.3), 0.15), (40, 37), "a", blur=0.9)
    f.flow(1.12, (ti, 0.15, 0.14, 0.05, 0.14), (ti + 0.3, 0.55, 0.12, 0.10, 0.15), (tg, 0.5, 0.05, 0.03, 0.10))
    f.ev(ti - 0.42, "effort_a", f.eA(ti - 0.4)).ev(ti - 0.12, "swing_a", a.wpt(0.4, ti)).ev(ti - 0.10, "shout_a", f.eA(ti))
    f.ev(ti, "stab", b.pt("chest", (0, 0.06, 0.12), ti), (0, -0.2, 1), 1.0, 0.09).ev(ti + 0.04, "ko_b", f.eB(ti)).ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1)
    f.ev(tx + 0.03, "pull", b.pt("chest", (0, 0.05, 0.12), tx), (0, 0.9, 0.3), 0.8)
    _faces(f, ti, tg, 0.2)


# ---------------------------------------------------------------------------------------------------------------------------
# Ivo
# ---------------------------------------------------------------------------------------------------------------------------

def ivo_boss(f, k):
    a, b, m = f.a, f.b, f.m
    tp, to, tst, t1, tk, ts, tx, t2 = (m[n] for n in ("parry", "disarm", "stick", "shot1", "down", "blow", "pull", "shot2"))
    wp = b.pt("weapon", (0, 0, 0), tst + 0.3)
    # over his shoulder
    f.shot(0.0, tp + 0.20, ((1.30, 1.45, -3.85), (1.12, 1.42, -3.50)), f.mix(f.B("head"), f.A("head"), 0.28), (40, 36), "b")
    # the weapon goes round, and away
    f.shot(tp + 0.20, t1 - 0.12, ((-2.35, 1.05, -1.95), (-2.15, 0.85, -1.75)), f.mix(f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3)), f.B("weapon", r=0.3), 0.22), (46, 48), "")
    # past the knee into the muzzle
    x = -0.42 * k if b.rig.name in ("warden", "general", "commodore", "strahl") else 0.0   # (round the skirts of a long coat)
    f.shot(t1 - 0.12, tst - 0.06, ((-0.90 + x, 0.42, 0.55), (-0.84 + x, 0.40, 0.45)), f.mix(f.A("chest", (0, -0.1, 0)), f.B("shin_L"), 0.25), (40, 38), "a")
    # it sticks where he cannot reach it
    f.shot(tst - 0.06, ts - 0.42, (v3(wp[0] + 0.75, 0.20, wp[2] + 1.05), v3(wp[0] + 0.62, 0.18, wp[2] + 0.85)), f.mix(f.B("chest", r=0.3), f.A("chest", r=0.3), 0.25), (38, 35), "b", blur=0.7)
    # the thrust
    f.shot(ts - 0.42, tx - 0.12, ((-2.15, 1.05, -1.75), (-1.75, 1.18, -1.72)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.55), (44, 38), "")
    # the back that is turned to him; the shot without a look
    e = a.pt("hips", (0, 0, 0), t2)
    f.shot(tx - 0.12, t2 + 0.42, (v3(-0.72, 1.18, e[2] - 1.95), v3(-0.52, 1.28, e[2] - 1.62)), f.mix(f.A("head", r=0.35), f.B("head", r=0.35), 0.22), (38, 35), "a", blur=0.7)
    # he puts it away
    g = a.pt("hips", (0, 0, 0), f.T)
    f.shot(t2 + 0.42, f.T, (v3(0.95, 0.48, g[2] - 1.55), v3(1.10, 0.52, g[2] - 1.95)), f.mix(f.A("chest", r=0.4), f.B("chest", r=0.4), 0.14), (40, 38), "a", blur=1.0)
    f.flow(1.16, (tp, 0.28, 0.08, 0.03, 0.10), (to, 0.45, 0.08, 0.05, 0.12), (t1, 0.30, 0.05, 0.03, 0.10), (ts, 0.15, 0.12, 0.05, 0.22), (t2, 0.18, 0.05, 0.05, 0.25))
    f.ev(0.10, "gasp_b", f.eB(0.1)).ev(tp - 0.24, "swing_b", b.wpt(0.6, tp - 0.24)).ev(tp - 0.12, "swing_a", a.wpt(0.7, tp)).ev(tp, "clash", a.wpt(0.52, tp), (0.3, 0.6, -0.4), 1.0, 0.06)
    f.ev(to - 0.10, "scrape", a.wpt(0.5, to)).ev(to, "clash", b.wpt(0.3, to), (0.8, 0.8, 0.2), 0.8, 0.04).ev(to + 0.05, "effort_b", f.eB(to))
    f.ev(t1 - 0.22, "cock", a.pt("weapon_L", (0, 0, 0), t1)).ev(t1, "shot", b.pt("shin_L", (0, 0.02, 0.06), t1), (0, 0.1, 1), 0.7, 0.04).ev(t1 + 0.05, "pain_b", f.eB(t1)).ev(tk, "kneel", b.pt("hips", (0, -0.45, 0.2), tk))
    f.ev(tst, "stick", wp * v3(1, 0, 1)).ev(ts - 0.24, "shout_b", f.eB(ts - 0.2)).ev(ts - 0.10, "swing_a", a.wpt(0.7, ts)).ev(ts - 0.05, "effort_a", f.eA(ts))
    f.ev(ts, "stab", b.pt("chest", (0.02, 0.02, 0.13), ts), (0, 0.1, 1), 1.0, 0.10).ev(ts + 0.05, "pain_b", f.eB(ts)).ev(tx + 0.05, "pull", b.pt("chest", (0.02, 0.02, 0.13), tx), (0, 0.2, -1), 0.9)
    f.ev(t2 - 0.30, "cock", a.pt("weapon_L", (0, 0, 0), t2)).ev(t2, "shot", b.pt("chest", (0.0, 0.10, 0.12), t2), (0, 0.2, 1), 1.0, 0.09).ev(t2 + 0.04, "ko_b", f.eB(t2))
    f.ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1), power=1.1)
    f.steps(t2 + 0.6)
    f.face(0.0, "b", "pain", 0.35).face(0.35, "b", "shout", 0.6).face(to, "b", "angry", 0.4).face(t1, "b", "pain", 1.0).face(ts - 0.3, "b", "shout", 0.3).face(ts, "b", "pain", t2 - ts - 0.3)
    f.face(t2 - 0.35, "b", "angry", 0.35).face(t2, "b", "pain", 0.5).face(t2 + 0.5, "b", "dead", 60.0)
    f.face(0.0, "a", "angry", ts + 0.4).face(ts + 0.6, "a", "calm", 4.0)


def ivo_mini1(f, k):
    a, b, m = f.a, f.b, f.m
    tp, t1, tc = m["parry"], m["shot1"], m["blow"]
    f.shot(0.0, t1 + 0.16, ((1.65, 1.25, -2.65), (1.40, 1.25, -2.15)), f.mix(f.A("head"), f.B("head"), 0.55), (44, 40), "")
    f.shot(t1 + 0.16, tc + 0.42, ((-2.05, 0.55, -1.55), (-1.85, 0.48, -1.30)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.5), (48, 45), "")
    f.shot(tc + 0.42, f.T, ((0.95, 0.34, 0.75), (0.80, 0.42, 0.62)), f.mix(f.A("chest", (0, 0.1, 0), 0.3), f.B("chest", r=0.3), 0.18), (42, 38), "a", blur=0.9)
    f.flow(1.12, (tp, 0.30, 0.08, 0.02, 0.08), (t1, 0.30, 0.05, 0.03, 0.10), (tc, 0.16, 0.12, 0.05, 0.20))
    f.ev(tp - 0.2, "swing_b", b.wpt(0.6, tp - 0.2)).ev(tp, "clash", b.wpt(0.5, tp), (0.3, 0.6, -0.4), 0.9, 0.05).ev(t1 - 0.2, "cock", a.pt("weapon_L", (0, 0, 0), t1))
    f.ev(t1, "shot", b.pt("spine", (0, 0.05, 0.12), t1), (0, 0.1, 1), 0.8, 0.05).ev(t1 + 0.04, "pain_b", f.eB(t1)).ev(tc - 0.10, "swing_a", a.wpt(0.7, tc)).ev(tc - 0.12, "shout_a", f.eA(tc))
    f.ev(tc, "cut", b.pt("neck", (0, 0, 0), tc), (-0.8, 0.3, 0.2), 1.0, 0.09).ev(tc + 0.04, "ko_b", f.eB(tc)).ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    _faces(f, tc, tc + 0.6, 0.2)


def ivo_mini2(f, k):
    a, b, m = f.a, f.b, f.m
    t1, t2, t3, tx = m["wrist"], m["thigh"], m["blow"], m["pull"]
    f.shot(0.0, t2 + 0.15, ((-2.05, 1.05, -2.15), (-1.75, 1.02, -1.75)), f.mix(f.A("chest"), f.B("chest"), 0.5), (46, 42), "")
    f.shot(t2 + 0.15, tx + 0.22, ((1.75, 0.70, -1.95), (1.55, 0.80, -1.75)), f.mix(f.A("head", r=0.3), f.B("head", r=0.3), 0.5), (44, 40), "b")
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tx + 0.22, f.T, (v3(-0.62, 0.85, e[2] - 1.95), v3(-0.52, 0.95, e[2] - 1.70)), f.mix(f.A("chest", (0, 0.1, 0), 0.35), f.B("chest", r=0.3), 0.14), (40, 37), "a", blur=1.0)
    f.flow(1.14, (t1, 0.35, 0.06, 0.02, 0.08), (t2, 0.40, 0.05, 0.02, 0.08), (t3, 0.16, 0.10, 0.05, 0.12))
    f.ev(t1 - 0.2, "swing_b", b.wpt(0.6, t1 - 0.2)).ev(t1 - 0.08, "swing_a", a.wpt(0.7, t1)).ev(t1, "cut", b.pt("hand_R", (0, 0.03, 0), t1), (0.6, 0.6, 0.2), 0.6, 0.04).ev(t1 + 0.03, "pain_b", f.eB(t1))
    f.ev(t2 - 0.07, "swing_a", a.wpt(0.7, t2)).ev(t2, "cut", b.pt("thigh_L", (0, -0.2, 0.06), t2), (0.8, 0.1, 0.2), 0.7, 0.04)
    f.ev(t3 - 0.08, "swing_a", a.wpt(0.7, t3)).ev(t3 - 0.10, "shout_a", f.eA(t3)).ev(t3, "stab", b.pt("chest", (0, 0.03, 0.12), t3), (0, 0.1, 1), 1.0, 0.09).ev(t3 + 0.04, "ko_b", f.eB(t3))
    f.ev(tx + 0.03, "pull", b.pt("chest", (0, 0.03, 0.12), tx), (0, 0.2, -1), 0.8).ev(m["thud"], "thud", b.pt("chest", (0, 0, 0), m["thud"]) * v3(1, 0, 1))
    _faces(f, t3, t3 + 0.8, 0.2)
    f.face(tx + 0.4, "a", "calm", 3.0)


# ---------------------------------------------------------------------------------------------------------------------------
# Riders and the armoured car
# ---------------------------------------------------------------------------------------------------------------------------

def rider(f, k):
    a, b, m = f.a, f.b, f.m
    th, tg, ti, who = m["hook"], m["thud"], m["blow"], a.rig.name
    c = b.pt("chest", (0, 0, 0), ti)
    f.shot(0.0, th + 0.24, ((2.75, 1.05, -3.35), (2.45, 1.05, -2.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.3), 0.62), (50, 46), "b")
    f.shot(th + 0.24, tg + 0.22, ((-3.05, 0.45, -3.15), (-2.95, 0.38, -2.95)), f.mix(f.A("chest", r=0.3), f.B("chest", r=0.25), 0.5), (52, 52), "b", keep="ab")
    f.shot(tg + 0.22, f.T, (v3(c[0] - 0.95, 0.36, c[2] + 1.35), v3(c[0] - 0.80, 0.44, c[2] + 1.10)), f.mix(f.A("chest", r=0.35), f.B("chest", r=0.3), 0.25), (48, 43), "a", blur=0.8)
    f.flow(1.14, (th, 0.28, 0.08, 0.03, 0.12), (ti, 0.17, 0.12, 0.05, 0.20))
    f.ev(th - 0.12, "effort_a", f.eA(th)).ev(th - 0.14, "swing_a", a.wpt(1.0 if who in ("hero", "tomas") else 0.4, th))
    spot = {"hero": b.pt("neck", (0, 0.05, -0.05), th), "tomas": b.pt("spine", (0.12, 0, 0.1), th)}.get(who, b.pt("chest", (0.13, 0.03, 0.05), th))
    f.ev(th, {"hero": "bash", "tomas": "grab", "vesna": "stab", "ivo": "shot"}[who], spot, (0, 0.3, 1 if who != "hero" else -1), 0.8, 0.06).ev(th + 0.03, "pain_b", f.eB(th)).ev(m["bolt"], "bolt")
    f.ev(tg, "fall", b.pt("chest", (0, 0, 0), tg) * v3(1, 0, 1), power=1.1).ev(ti - 0.12, "swing_a", a.wpt(1.2 if who in ("hero", "tomas") else 0.4, ti - 0.08)).ev(ti - 0.14, "shout_a", f.eA(ti))
    hit = lambda t: b.pt("head", (0, 0.07, 0.08), t) if who == "tomas" else b.pt("neck", (0, 0.035, 0.05), t)
    f.ev(ti, "slam" if who == "tomas" else "stab", hit(ti), (0, 1, 0) if who == "tomas" else (0, -1, 0.3), 0.7 if who == "tomas" else 1.0, 0.08).ev(ti + 0.04, "ko_b", f.eB(ti))
    if who != "tomas":
        f.ev(ti + 0.45, "pull", hit(ti + 0.4), (0, 1, 0), 0.7)
    _faces(f, ti, ti + 0.3, 0.0)


def car(f, k):
    a, m = f.a, f.m
    tj, t1, t2, tb, topen, tt, toff, tl, te = (m[n] for n in ("leap", "cans", "roof", "hatch", "open", "charge", "off", "land", "boom"))
    who = a.rig.name
    f.shot(0.0, t2 - 0.02, ((-3.15, 0.55, -6.65), (-3.35, 1.05, -5.35)), f.A("chest", r=0.3), (50, 46), "a")
    f.shot(t2 - 0.02, topen + 0.12, ((2.15, 3.30, -3.35), (1.75, 3.05, -2.95)), f.mix(f.A("chest", r=0.3), lambda t: v3(-0.5, 2.4, -1.4), 0.35), (50, 44), "a")
    f.shot(topen + 0.12, tt + 0.20, ((-2.10, 2.62, -0.55), (-1.85, 2.66, -0.70)), f.mix(f.A("head", r=0.3), lambda t: v3(-0.5, 2.4, -1.4), 0.38), (46, 42), "a")
    e = a.pt("hips", (0, 0, 0), f.T)
    f.shot(tt + 0.20, tl + 0.02, ((0.95, 0.42, -8.10), (0.75, 0.40, -8.35)), f.mix(f.A("chest", r=0.3), lambda t: v3(0, 1.4, -2.9), 0.25), (46, 43), "a")
    f.shot(tl + 0.02, f.T, (v3(-0.10, 0.52, e[2] - 1.85), v3(-0.02, 0.62, e[2] - 2.35)), f.mix(f.A("chest", r=0.35), lambda t: v3(0, 1.9, -2.0), 0.22), (46, 44), "a", hand=1.6, blur=0.8)
    f.flow(1.18, (t1 - 0.12, 0.75, 0.1, 0.06, 0.1), (tb, 0.30, 0.08, 0.03, 0.12), (toff + 0.28, 0.50, 0.14, 0.12, 0.12), (te, 0.18, 0.06, 0.12, 0.34))
    f.ev(tj, "effort_a", f.eA(tj)).ev(t1, "roof", a.pt("foot_R", (0, 0, 0), t1), power=0.7).ev(t2, "roof", a.pt("foot_L", (0, 0, 0), t2), power=1.0).ev(tb - 0.14, "shout_a", f.eA(tb))
    if who == "ivo":
        f.ev(tb - 0.24, "shot", (-0.5, 2.38, -1.64), (0, -0.7, 0.7), 0.0, 0.03).ev(tb + 0.02, "shot", (-0.5, 2.38, -1.64), (0, -0.7, 0.7), 0.0, 0.03)
    else:
        f.ev(tb - 0.12, "swing_a", a.wpt(1.2 if who in ("hero", "tomas") else 0.4, tb), power=1.0)
    f.ev(tb if who != "ivo" else topen, "hatch", (-0.5, 2.40, -1.40), (0, 1, 0), 1.0, 0.06).ev(topen, "open", (-0.5, 2.40, -1.40), (0.2, 1, 0.5))
    f.ev(topen + 0.30, "take", a.pt("hand_L", (0, -0.09, 0), topen + 0.3)).ev(tt + 0.08, "throw", a.pt("hand_L", (0, -0.09, 0), tt + 0.08), v3(-0.5, 2.35, -1.4) - a.pt("hand_L", (0, -0.09, 0), tt + 0.08))
    f.ev(toff - 0.02, "roof", a.pt("foot_L", (0, 0, 0), toff), power=0.6).ev(toff, "effort_a", f.eA(toff)).ev(tl, "land", a.pt("hips", (0, 0, 0), tl) * v3(1, 0, 1), power=1.2)
    f.ev(te, "boom", (0, 1.6, 0), (0, 0, -1), 1.0, 0.0)
    f.steps(0.0, tj + 0.02)
    f.steps(te + 0.5)
    f.face(0.0, "a", "angry", tb - 0.2).face(tb - 0.2, "a", "shout", 0.45).face(tb + 0.3, "a", "angry", te - tb - 0.3).face(te, "a", "pain", 0.35).face(te + 0.5, "a", "angry", 1.4)


TAKES = {n: fn for n, fn in list(globals().items()) if n in (
    "mara_boss", "mara_mini1", "mara_mini2", "tomas_boss", "tomas_mini1", "tomas_mini2", "vesna_boss", "vesna_mini1", "vesna_mini2",
    "ivo_boss", "ivo_mini1", "ivo_mini2", "rider", "car")}


def film(acts, marks, fn):
    """The Film of a solved take (acts: finisher_rig.Act or gen_finishers.Solved)."""
    a, b = acts[0], acts[1] if len(acts) > 1 else None
    f = Film(a, b, marks)
    if ":" in fn:
        import gen_finishers
        gen_finishers.function(fn, True)(f, b.rig.k if b else 1.0)
    else:
        TAKES[fn](f, b.rig.k if b else 1.0)
    f.keep_heads()
    f.events.sort(key=lambda e: e[0])
    f.faces.sort(key=lambda e: e[0])
    f.speeds.sort(key=lambda e: e[0])
    return f


# ---------------------------------------------------------------------------------------------------------------------------
# Writing it down for the game
# ---------------------------------------------------------------------------------------------------------------------------

def _num(x):
    q = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if q in ("", "-0") else q


def _gd(v):
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float, np.floating)):
        return _num(v)
    if isinstance(v, dict):
        return "{" + ", ".join(f'"{k}": {_gd(q)}' for k, q in v.items()) + "}"
    return "[" + ", ".join(_gd(q) for q in v) + "]"


def describe(f):
    """The take as the game reads it."""
    def spot(act, t):
        p, z = act.pt("hips", (0, 0, 0), t), act.ax("hips", (0, 0, 1), t)
        return [p[0], p[2], math.degrees(math.atan2(z[0], z[2]))]
    d = {"length": f.T, "seconds": f.seconds(), "speed": [x for k in f.speeds for x in k], "ground": f.ground(),
         "from": spot(f.a, 0.0), "to": spot(f.a, f.T)}
    if f.b is not None:
        d["lies"] = spot(f.b, f.T)[:2]
    pet = getattr(f.a, "pet", None)
    if pet:
        if not isinstance(pet, dict):
            pet = pet.bake(f.T)
        d["dog"] = {"way": [x for p in pet["way"] for x in p], "clips": [x for c in pet["clips"] for x in c]}
    d["marks"] = {k: v for k, v in f.m.items()}
    d["events"] = [[round(e[0], 3)] + e[1:] for e in f.events]
    d["faces"] = f.faces
    d["shots"] = [{"focus": s["focus"], "hand": s["hand"], "blur": s["blur"], "keys": [x for k in s["keys"] for x in k]} for s in f.shots]
    return d


def write(path, solved):
    """solved: {take: what gen_finishers.solve() returned}."""
    import gen_finishers as F
    tk = F.takes()
    out = ["class_name FinisherMeta", "## Written by tools/finisher_shots.py (from tools/gen_finishers.py): do not edit.",
           "## Every finisher's length, the speed it runs at, its events, faces and camera shots, in the space of its stage",
           "## (the hero comes from -Z, the victim stands round the origin). See scripts/world/finisher.gd.", "", "const TAKES := {"]
    for name in tk:
        if name not in solved or tk[name][0] == "broken":
            continue
        fn, _, *who = tk[name]
        acts = [F.Solved(w[0], x) for w, x in zip(who, solved[name]["acts"])]
        d = describe(film(acts, solved[name]["marks"], fn))
        out.append(f'\t"{name}": {_gd(d)},')
    out.append("}")
    out.append("")
    open(path, "w").write("\n".join(out))
    print(f"  {os.path.basename(path)}: {len(out) - 8} takes, {os.path.getsize(path) / 1e3:.0f} kB")


def main():
    import gen_finishers as F
    solved = {n: F.solve(n)[1] for n in F.takes() if F.takes()[n][0] != "broken"}
    write(os.path.join(F.ROOT, "scripts", "data", "finisher_meta.gd"), solved)


if __name__ == "__main__":
    main()
