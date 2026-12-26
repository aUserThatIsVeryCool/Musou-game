"""The finishers: what a fighter does to a beaten boss, officer, duelist or rider.

    python3 tools/gen_finishers.py              # every file
    python3 tools/gen_finishers.py hero brask   # only these

Each take is one choreography for two (tools/finisher_rig.py), solved for the bodies that play it: a boss is a head
taller than another, so every pair gets clips of its own in which the blade arrives where the shoulder is. The first four
fighters are in this file, each of the others has a module: tools/fin_<fighter>.py (see OWN).

Outputs:
    assets/models/fin_<fighter>.glb   only animations; the game adds them to the fighter's own (scripts/world/finisher.gd)
    scripts/data/finisher_meta.gd     lengths, the moments of the blows and the ground a take needs
"""
import importlib
import math
import os
import pickle
import re
import sys
from types import SimpleNamespace

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import finisher_rig as R  # noqa: E402
from finisher_rig import Act, Duo, look_matrix, rad, sstep  # noqa: E402
from glb import normalize, rot_x, rot_y, v3  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "assets", "models")

# which side of the weapon cuts (0: no edge), and whether half a turn of it is as good (a hammer has two faces)
EDGES = {"hero": (1, 360.0), "tomas": (1, 180.0), "vesna": (-1, 360.0), "ivo": (-1, 360.0), "kreutz": (-1, 360.0), "officer": (-1, 360.0),
         "duelist": (-1, 360.0), "august": (-1, 360.0)}
_RIGS = {}


def rig(name):
    """The skeleton and body of a fighter, from the character's own builder (RIG_CACHE: a folder that keeps them)."""
    if name not in _RIGS:
        import build_assets
        build, anims = build_assets.characters()[name]
        cache = os.environ.get("RIG_CACHE")
        f = os.path.join(cache, f"{name}.pkl") if cache else None
        if f and os.path.exists(f):
            sk, solid = pickle.load(open(f, "rb"))
        else:
            import clearance
            import people
            sk, geo = build()
            people.settle(geo, sk)
            solid = clearance.Body(sk, geo)
            if f:
                pickle.dump((sk, solid), open(f, "wb"))
        stance = next(a for a in anims() if a.name == "idle").base
        _RIGS[name] = R.Rig(name, sk, solid, stance, *EDGES.get(name, (0, 360.0)))
    return _RIGS[name]


# ---------------------------------------------------------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------------------------------------------------------

THIGH, SHIN, KNEE = 0.425, 0.43, 0.064      # of an adult of 1.85 m; how high the bone is while one kneels


def fr(t):
    """Contacts happen on a frame."""
    return round(t * R.FPS) / R.FPS


def fwd(yaw):
    return v3(math.sin(rad(yaw)), 0, math.cos(rad(yaw)))


def left(yaw):
    return v3(math.cos(rad(yaw)), 0, -math.sin(rad(yaw)))


def knee_foot(a, x, z, yaw, pitch=80.0):
    """Channels of a foot whose knee rests on the ground at (x, z), the shin behind it."""
    k = a.rig.k
    ah = a.rig.sk.gpos["foot_L"][1]
    b = v3(0, 0, 0.135 * k)
    d = b + rot_x(rad(pitch)) @ (v3(0, ah, 0) - b)
    run = math.sqrt(max(0.01, (SHIN * k) ** 2 - (d[1] - KNEE * k) ** 2))
    p = v3(x, 0, z) - fwd(yaw) * (run + d[2])
    return (p[0], p[2], yaw), (0, pitch, 0)


def kneel(a, t, x, z, yaw, down="R", h=0.525, e="smooth", front=0.40, wide=0.13, lean=0.0, front_yaw=None, **ch):
    """On one knee: (x, z) the spot under the pelvis. down: the side whose knee is on the ground."""
    k = a.rig.k
    s = -1 if down == "R" else 1
    o = "L" if down == "R" else "R"
    c = v3(x, 0, z)
    q = math.sqrt(max(0.0, THIGH ** 2 - (h - 0.04 - KNEE) ** 2)) * k
    kn = c + left(yaw) * (s * wide * 0.8 * k) + fwd(yaw) * (q if lean <= 0 else -q)
    f, l = knee_foot(a, kn[0], kn[2], yaw)
    g = c - left(yaw) * (s * wide * k) + fwd(yaw) * (front * k)
    keys = {"pel": (x, h, z), "yaw": yaw, f"f{down}": f, f"lift{down}": l, f"f{o}": (g[0], g[2], yaw + (8 if o == "L" else -8) if front_yaw is None else front_yaw),
            f"lift{o}": (0, 0, 0), "legL": 0, "legR": 0}
    keys.update(ch)
    return a.key(t, e, **keys)


def knees(a, t, kx, kz, yaw, h=0.52, e="smooth", wide=0.12, back=True, **ch):
    """On both knees, which rest left and right of (kx, kz); the pelvis at height h behind them (or ahead: back=False)."""
    k = a.rig.k
    q = math.sqrt(max(0.0, THIGH ** 2 - (h - 0.04 - KNEE) ** 2)) * k
    c = v3(kx, 0, kz) - fwd(yaw) * (q if back else -q)
    keys = {"pel": (c[0], h, c[2]), "yaw": yaw, "legL": 0, "legR": 0}
    for s, sg in (("L", 1), ("R", -1)):
        p = v3(kx, 0, kz) + left(yaw) * (sg * wide * k)
        keys[f"f{s}"], keys[f"lift{s}"] = knee_foot(a, p[0], p[2], yaw)
    keys.update(ch)
    return a.key(t, e, **keys)


def stand(a, t, x, z, yaw, h=0.95, e="smooth", wide=0.13, front=None, gap=0.0, turn=18, **ch):
    """Both feet planted under the pelvis; front: which foot is ahead, by gap metres (of a 1.85 m body)."""
    k = a.rig.k
    keys = {"pel": (x, h, z), "yaw": yaw}
    for s, sg in (("L", 1), ("R", -1)):
        g = 0.0 if front is None else (gap / 2 if front == s else -gap / 2)
        p = v3(x, 0, z) + left(yaw) * (sg * wide * k) + fwd(yaw) * (g * k)
        keys[f"f{s}"] = (p[0], p[2], yaw + sg * turn * (1.0 if front != s else 0.4))
        keys[f"lift{s}"] = (0, 0, 0)
    keys.update(ch)
    return a.key(t, e, **keys)


def lying(b, p1, G1, bone="weapon"):
    """How a thing that has left his hand comes to rest: as asked, but an anchor lies on its arms and one end of its stock."""
    p1, G1 = v3(p1), np.asarray(G1)
    if b.rig.name == "strahl" and bone == "weapon":            # (far more of it behind the hand than of the others: its foot lies where theirs does)
        p1 = p1 + G1[:, 2] * 0.60
    if b.rig.name != "commodore" or bone != "weapon":
        return p1, G1
    import anchor_anim
    pitch, roll, h = anchor_anim.LIES
    G = anchor_anim.frame_of(math.degrees(math.atan2(G1[0, 2], G1[2, 2])), pitch, roll)
    return v3(p1[0], (h - G[1, 2] * anchor_anim.CROWN) * b.rig.k, p1[2]), G


def grounded(b, t0, t1, reach, thick, a=0.06, out=0.26, tilt=0.0):
    """Whatever his arm does, the far end of his weapon stays on the ground (reach: from the fist to there, thick: half of it,
    tilt: -1..1, how far an anchor leans over sideways, as a share of what its lower arm allows)."""
    def axes(t):
        P, H, _ = b._pelvis(t)
        g = P + H @ (b.at("RH", t) * b.rig.k)
        p = math.asin(min(0.95, max(0.0, (g[1] - thick) / reach)))
        d = H @ v3(math.sin(rad(b.at("W", t)[0])) * math.cos(p), -math.sin(p), math.cos(rad(b.at("W", t)[0])) * math.cos(p))
        lean = math.degrees(math.asin(min(0.8, 0.817 * math.tan(p)))) * tilt
        return None, look_matrix(d) @ R._rot(v3(0, 0, 1), rad(lean))
    b.pin_weapon(t0, t1, axes, a=a, b=out)


REACH = {"brask": 1.10, "warden": 0.69, "kreutz": 1.24, "general": 1.95, "commodore": 1.34, "strahl": 2.04}              # from the fist to where the weapon meets the ground
THICK = {"brask": 0.13, "warden": 0.04, "kreutz": 0.08, "general": 0.20, "commodore": 0.09, "strahl": 0.03}
LONG = ("general", "strahl")                     # both hands on a long shaft


def drop_weapon(b, t0, p1, G1, t1=None, spin=0.0, bounce=0.05, length=None, up=0.0, bone="weapon", late=1.0):
    """The weapon slips from the hand at t0 and comes to rest at p1 with the axes G1 (late: above 1 it turns towards the end)."""
    from glb import mat_to_quat, quat_to_mat, slerp
    fall = t1 - t0 if t1 else 0.42
    p1, G1 = lying(b, p1, G1, bone)
    last = (math.ceil(t0 / b.dt - 1e-6) - 1) * b.dt        # the last frame in which it was in the hand

    def fly(t):
        p0, G0 = b.pt(bone, (0, 0, 0), last), b.mat(bone, last)
        u = (t - t0) / fall
        if u >= 1.0:
            w = t - t0 - fall
            hop = bounce * abs(math.sin(min(1.0, w / 0.16) * math.pi)) * (1 if w < 0.16 else 0)
            return p1 + v3(0, hop, 0), G1
        p = p0 * (1 - u) + p1 * u
        p[1] = p0[1] + (p1[1] - p0[1]) * u * u + up * 4 * u * (1 - u)
        G = quat_to_mat(slerp(mat_to_quat(G0), mat_to_quat(G1), u ** late))
        if spin:                                          # (whole turns: it leaves the hand the way it lay in it)
            G = R._rot(G1[:, 0], rad(360.0 * round(spin / 360.0)) * (1 - u)) @ G
        return p, G
    b.free_weapon(t0, b.length, fly, bone)


# ---------------------------------------------------------------------------------------------------------------------------
# The bosses: how each of them kneels beaten and what their last blow looks like
# ---------------------------------------------------------------------------------------------------------------------------

# reach: how far ahead of the pelvis the fist is when the last blow is stopped (1.85 m body), u: where along the weapon it is stopped (m),
# prop: how the weapon props them up while they kneel, two: where the left hand holds it (0: not at all),
# roll: how far it is turned round its shaft for that blow (an anchor strikes with a fluke, and passes a neck edge on),
# grip: where he holds it then (an anchor by its ring, so that the stock is in front of his fist like the guard of a sword
# and not in his chest), side: how it goes up beside him, choke: how far up the shaft his hand is while it props him up and when he strikes,
# drags: so long that its far end would be in the ground wherever he lowers it: it lies on it instead
BOSS = {
    "brask": dict(u=0.86, fist=(-0.04, 0.42, 0.50), wind=((-0.30, 0.86, -0.12), (-30, -118, 0)), hit=(-36, 6, 0),
                  prop=((-0.34, 0.26, 0.34), (-24, 38, 0)), two=0.0),
    "general": dict(u=1.30, fist=(-0.02, 0.40, 0.44), wind=((-0.06, 0.76, 0.14), (-24, -118, 0)), hit=(-38, 8, 0),
                    prop=((-0.26, 0.42, 0.42), (-10, 33, 0)), two=0.29),
    "warden": dict(u=0.52, fist=(-0.06, 0.44, 0.56), wind=((-0.30, 0.80, -0.05), (-30, -112, 0)), hit=(-34, 4, 0),
                   prop=((-0.36, 0.10, 0.30), (-20, 62, 0)), two=0.0),
    "kreutz": dict(u=0.74, fist=(-0.06, 0.44, 0.56), wind=((-0.34, 0.80, -0.02), (-34, -110, 0)), hit=(-36, 6, 0),
                   prop=((-0.36, 0.34, 0.30), (-14, 48, 0)), two=0.0),
    "commodore": dict(u=0.24, fist=(-0.06, 0.41, 0.55), wind=((-0.30, 0.86, -0.12), (-30, -118, 0)), hit=(-38, 8, 0),
                      prop=((-0.42, 0.36, 0.34), (-14, 50, 30)), two=0.0, grip=-0.30, side=((-0.44, 0.42, 0.40), (-78, 0, 20)), roll=90),
    "strahl": dict(u=0.88, fist=(-0.01, 0.41, 0.50), wind=((-0.06, 0.76, 0.14), (-24, -118, 0)), hit=(-41, 8, 0),
                   prop=((-0.24, 0.48, 0.40), (0, -86, 0)), two=0.15, choke=(0.12, -0.40), drags=True),
    "officer": dict(u=0.55, fist=(-0.06, 0.42, 0.54), wind=((-0.34, 0.78, -0.02), (-34, -110, 0)), hit=(-34, 6, 0),
                    prop=((-0.36, 0.16, 0.32), (-14, 42, 0)), two=0.0),
    "duelist": dict(u=0.55, fist=(-0.06, 0.42, 0.54), wind=((-0.34, 0.78, -0.02), (-34, -110, 0)), hit=(-34, 6, 0),
                    prop=((-0.36, 0.18, 0.32), (-14, 43, 0)), two=0.0),
    "riot_police": dict(u=0.45, fist=(-0.06, 0.42, 0.54), wind=((-0.34, 0.78, -0.02), (-34, -110, 0)), hit=(-34, 6, 0),
                        prop=((-0.36, 0.02, 0.32), (-14, 40, 0)), two=0.0),
}


def beaten(b, t, x=0.0, z=0.0, yaw=180.0):
    """The pose a beaten boss waits in: down on the right knee, propped on the weapon, the left hand on the wound."""
    q = BOSS[b.rig.name]
    kneel(b, t, x, z, yaw, "R", h=0.53, hips=(10, -6, 0), spine=(20, 4, 3), chest=(12, 4, 0), neck=(10, 0, 0), head=(14, -4, 0),
          RH=q["prop"][0], W=q["prop"][1], armR=0, armL=0, LH=(0.10, 0.12, 0.24), LP=(1.0, -0.5, -0.1), haL=(0, 0, 0),
          shaft=(q["two"] and 1.0, q["two"]), RP=(-0.7, -1.0, -0.2))
    if "openL" in b.keys or getattr(b.rig.sk, "open", None):
        b.key(t, openL=0.4)
    if "grip" in q or "choke" in q:
        b.key(t, choke=q["grip"] if "grip" in q else q["choke"][0])
    return b


def last_blow(b, t, x=0.0, z=0.0, turned=0.9, back=0.36, more=0.0, stay=0.40):
    """From the knee up and one more swing from high right, stopped at t (the fist and the weapon stay where the hero stops
    them; turned: for how long after that it keeps its roll, back: how long it takes to turn back, more: degrees on top of
    that roll). Returns where along the weapon it is stopped. stay: how long the long shaft of a lineman's lance is before his chest after
    that (its foot is as far behind his fist as his other shoulder: he must not bow over it)."""
    q, k = BOSS[b.rig.name], b.rig.k
    if q.get("roll") and turned:
        b.turn = lambda s: (q["roll"] + more) * R.window(s, t - 0.34, t - 0.08, t + turned, t + turned + back)
    beaten(b, 0.0, x, z)
    b.look_at(0.1, t + 0.6, lambda s: b.other.pt("head", (0, 0.06, 0), s), a=0.15)
    w = t - 0.24
    kneel(b, 0.14 * t / 0.6, x, z + 0.03 * k, 180, "R", h=0.50, hips=(16, -10, 0), spine=(24, -4, 0), chest=(10, -8, 0))
    # up, the weapon back over the right shoulder
    b.key(w, "smooth", pel=(x + 0.04 * k, 0.86, z - 0.22 * k), yaw=180, hips=(4, -26, 0), spine=(-8, -14, -4), chest=(-10, -16, -4),
          RH=q["wind"][0], W=q["wind"][1], RP=(-1.0, -0.2, -0.2), LH=(0.34, 0.42, 0.40), LP=(0.8, -1.0, 0.0), shaft=(1.0 if q["two"] else 0.0, q["two"] or 0.3),
          openL=0.7)
    b.step(0.10 * t / 0.6, w + 0.02, "R", x + 0.20 * k, z + 0.12 * k, 160, h=0.05)
    b.step(w - 0.10, t - 0.02, "L", x - 0.14 * k, z - 0.62 * k, 186, h=0.10)
    b.key(t, "in", pel=(x + 0.02 * k, 0.83, z - 0.40 * k), hips=(12, 14, 2), spine=(14, 12, 3), chest=(8, 14, 3), RH=q["fist"], W=q["hit"], RP=(-0.8, -1.0, -0.2),
          LH=(0.36, 0.20, 0.02) if not q["two"] else (0.1, 0.3, 0.5))
    # he gets up without sliding on his knee, and his free hand comes up well in front of him
    for s in (0.10 * t / 0.6, 0.14 * t / 0.6):
        b.key(s, **{c: b.at(c, 0.0) for c in ("pel", "fL", "liftL", "fR", "liftR")})
    b.key(t - 0.34, fL=b.at("fL", 0.0))
    b.key(0.14 * t / 0.6, LH=(0.24, 0.06, 0.44))
    b.key(w, LH=(0.46, 0.44, 0.56))
    if "side" in q:                                  # (an anchor needs room: it goes up beside him)
        b.key(0.42 * w, W=q["side"][1], RH=q["side"][0])
        b.key(t - 0.11, RH=(-0.33, 0.78, 0.36))      # ... and comes down past his head
    if "choke" in q:                                 # (his right hand slides back to the end of the shaft; it goes up beside his head)
        b.key(0.45 * w, RH=(-0.32, 0.62, 0.36), W=(-6, -90, 0))
        b.key(t - 0.085, "in", RH=(-0.10, 0.64, 0.48), W=(-62, -42, 0))      # (and comes down past his other shoulder)
        b.upright = (t - 0.05, t + stay, {"hips": (5.0, 4.0), "spine": (5.0, 4.0), "chest": (4.0, 4.0)})
        b.key(t, **{c: b.at(c, t) for c in ("hips", "spine", "chest")})
        b.hold(0.35 * w, "choke")
        b.key(t - 0.06, choke=q["choke"][1])
    return q["u"]


# Where a last blow goes. A blade goes for the throat and a hammer or a bullet for the face: with "Blood and gore" at Full that costs
# them their head (scripts/world/finisher.gd, COSTS).
AIMS = {"throat": ("neck", (0.0, 0.035, 0.050)), "face": ("head", (0.0, 0.070, 0.105)), "chest": ("chest", (0.02, 0.05, 0.13))}


def aim(b, where):
    """The spot on the body of `b`, as a function of time."""
    bone, off = AIMS[where]
    return lambda t: b.pt(bone, off, t)


def flat_hand(s, yaw):
    """The axes of a hand that lies on the ground, palm down, fingers along the heading."""
    f, u = fwd(yaw), v3(0, 1, 0)
    x = u if s == "L" else -u
    return np.column_stack([x, -f, np.cross(x, -f)])


def on_hands(b, t0, t1, s, x, z, yaw, a=0.15, out=0.2, turn=0.0):
    """The palm rests on the ground at (x, z)."""
    p, m = v3(x, 0.045 * b.rig.k, z), flat_hand(s, yaw + turn)
    b.pin_hand(s, t0, t1, lambda t: (p, m), a, out)


def fall_prone(b, t, x, z, yaw, dur=0.62, turn=50, side=0.0, arms=((0.34, 0.10, 0.62), (-0.36, 0.08, 0.40)), knee=None):
    """From the knees flat on the face: starts at t, (x, z) where the pelvis comes to lie."""
    b.hold(t, "pel", "hips", "spine", "chest", "neck", "head", "LH", "RH", "fL", "fR", "liftL", "liftR", "legL", "legR", "armL", "armR", "LP", "RP")
    p0 = b.at("pel", t)
    m = t + dur * 0.55
    e = t + dur
    k = b.rig.k
    c = v3(x, 0, z)
    b.key(m, "in", pel=((p0[0] + x) / 2, 0.40, (p0[2] + z) / 2), hips=(44, side * 0.4, side * 0.3), spine=(16, 0, 0), chest=(10, 0, 0), neck=(8, 0, 0), head=(6, 0, 0))
    b.key(e, "in", pel=(x, 0.125, z), hips=(87, side, 0), spine=(-3, 0, 0), chest=(-2, 0, 0), neck=(-6, 0, 0), head=(-10, turn * 0.8, 0))
    b.key(e + 0.09, "out", pel=(x, 0.150, z), hips=(84, side, 0), head=(-14, turn, 4))
    b.key(e + 0.20, "in", pel=(x, 0.122, z), hips=(88, side, 0), head=(-8, turn, 4))
    # the legs follow lying: the knees stay where they were, the shins come down flat
    b.key(e - 0.05, legL=1, legR=1, thL=(4, 4, 7), shL=(14, 0, 0), foL=(48, 0, 0), thR=(-3, -6, -6), shR=(26, 0, 0), foR=(46, 0, 0))
    b.key(e + 0.16, "in", shL=(3, 0, 0), shR=(6, 0, 0))
    b.key(e, "in", armL=0, armR=0, LH=(arms[0][0], -0.06, arms[0][2]), RH=(arms[1][0], -0.06, arms[1][2]), LP=(1.0, 0.0, -0.6), RP=(-1.0, 0.0, -0.6))
    del c
    return e


LIE = 0.125          # height of the pelvis of someone who lies


def lie_back(b, t, x, z, yaw, e="in", head=18, **ch):
    """Flat on the back, the feet towards the heading, the head away from it; (x, z) under the pelvis."""
    keys = dict(pel=(x, LIE, z), yaw=yaw, hips=(-88, 0, 0), spine=(2, 0, 0), chest=(2, 0, 0), neck=(4, 0, 0), head=(-2, head, 0),
                legL=1, legR=1, thL=(-13, 6, 9), shL=(27, 0, 0), foL=(16, 0, 0), thR=(-3, -6, -8), shR=(8, 0, 0), foR=(22, 0, 0),
                armL=0, armR=0, shaft=(0, 0.3), LH=(0.50, -0.05, -0.28), RH=(-0.44, -0.05, -0.56), LP=(1.0, -0.2, -0.7), RP=(-1.0, -0.2, -0.7))
    keys.update(ch)
    return b.key(t, e, **keys)


def fall_back(b, t, x, z, yaw, dur=0.70, head=18, hands=((0.44, 0.30, 0.34), (-0.46, 0.24, 0.30))):
    """From standing over backwards, like a felled tree; lands at t + dur with the pelvis at (x, z)."""
    b.hold(t)
    p0 = b.at("pel", t)
    m, e = t + dur * 0.52, t + dur
    b.key(m, "in", pel=(p0[0] * 0.55 + x * 0.45, 0.60, p0[2] * 0.55 + z * 0.45), yaw=yaw, hips=(-40, 0, 0), spine=(6, 0, 0), chest=(8, 0, 0), neck=(16, 0, 0),
          head=(18, 0, 0), LH=hands[0], RH=hands[1], armL=0, armR=0, LP=(1.0, -0.6, 0.0), RP=(-1.0, -0.6, 0.0), legL=0.2, legR=0.2,
          thL=(-58, 0, 8), shL=(72, 0, 0), thR=(-40, 0, -8), shR=(58, 0, 0))
    lie_back(b, e, x, z, yaw, head=0, pel=(x, 0.120, z), thL=(-34, 4, 9), shL=(44, 0, 0), thR=(-22, -4, -8), shR=(26, 0, 0))
    b.key(e + 0.09, "out", pel=(x, 0.155, z), hips=(-85, 0, 0), neck=(-6, 0, 0), head=(-12, head * 0.4, 0), thL=(-40, 4, 9), thR=(-26, -4, -8))
    lie_back(b, e + 0.26, x, z, yaw, head=head)
    return e


def arc(p0, p1, top):
    """A thrown thing: from p0 to p1, `top` metres above the straight line in the middle."""
    p0, p1 = v3(p0), v3(p1)
    return lambda u: p0 * (1 - u) + p1 * u + v3(0, 4 * top * u * (1 - u), 0)


def throw_weapon(b, t0, t1, p1, G1, top=1.0, turns=2.0, axis=(1, 0, 0), bounce=0.05, bone="weapon"):
    """The weapon flies out of the hand at t0, tumbling, and comes to rest at p1 with the axes G1 at t1 (turns: whole ones, so that it
    leaves the hand the way it lay in it)."""
    (p1, G1), ax = lying(b, p1, G1, bone), normalize(v3(axis))
    if b.rig.name == "commodore" and bone == "weapon":            # three hundredweight of iron do not flutter
        top, turns, bounce = top * 0.6, math.copysign(1.0, turns), bounce * 0.6
    last = (math.ceil(t0 / b.dt - 1e-6) - 1) * b.dt

    def fly(t):
        from glb import mat_to_quat, quat_to_mat, slerp
        p0, G0 = b.pt(bone, (0, 0, 0), last), b.mat(bone, last)
        u = (t - t0) / (t1 - t0)
        if u >= 1.0:
            w = (t - t1) / 0.18
            return p1 + v3(0, bounce * abs(math.sin(math.pi * min(1.0, w))) if w < 1 else 0.0, 0), G1
        G = quat_to_mat(slerp(mat_to_quat(G0), mat_to_quat(G1), sstep(u)))
        return arc(p0, p1, top)(u), R._rot(ax, rad(360.0 * round(turns) * (1 - u))) @ G
    b.free_weapon(t0, b.length, fly, bone)


def walk(a, t, z, yaw, s, x=0.0, stride=0.60, beat=0.50, sway=1.0, arms=True):
    """Walks off along the heading (0 or a multiple of 180) until the end of the take; (x, z): where the front foot stands."""
    k = a.rig.k
    d = 1.0 if math.cos(rad(yaw)) > 0 else -1.0
    e = "L" if s == "R" else "R"
    a.key(t, pel=(x + (0.03 if e == "L" else -0.03) * d, 0.955, z - 0.26 * stride * d), yaw=yaw)
    rh, lh = a.at("RH", t + 0.3), a.at("LH", t + 0.3)
    while t < a.length - 0.05:
        z += stride * k * d
        o = 0.085 * k * d * (1 if s == "L" else -1)
        a.step(t, t + beat * 0.86, s, x + o, z, yaw + (6 if s == "L" else -8), h=0.07)     # (the last ones end after the take)
        g = -1 if s == "L" else 1
        a.key(t + beat * 0.45, pel=(x - o * 0.25, 0.968, z - stride * k * d * 0.95), hips=(1, 0, 0), chest=(0, 0, 0))
        t += beat
        a.key(t, pel=(x, 0.945, z - stride * k * d * 0.45), hips=(2, 6 * g, 0), chest=(0, -8 * g, 0))
        if arms:
            a.key(t - beat * 0.08, RH=tuple(rh + v3(0, 0, 0.06 * g * sway)), LH=tuple(lh + v3(0, 0.02, -0.17 * g * sway)))
        s = "L" if s == "R" else "R"


# ---------------------------------------------------------------------------------------------------------------------------
# Mara: over the boss on the planted glaive, and down through the back
# ---------------------------------------------------------------------------------------------------------------------------

def mara_boss(victim):
    T = 6.3
    a, b = Act(rig("hero"), T), Act(rig(victim), T, breath=2.2)
    k = b.rig.k
    q = BOSS[victim]
    tp = fr(0.77)                                   # the parry
    td, ts = fr(tp + 0.42), fr(tp + 0.72)           # the weapon is led down, the leg is swept
    t4, tv = ts + 0.38, fr(ts + 0.36)               # he is on all fours, the glaive is planted
    tl = fr(tv + 0.52)                              # she lands behind him
    tu, ti = tl + 0.30, fr(tl + 0.54)               # he is up on his knees, the blade arrives
    tx = fr(ti + 0.80)                              # and is pulled out
    tc = fr(tx + 0.60)                              # and once more, from the side: his head
    last_blow(b, tp, turned=0.35, back=0.14, stay=0.75)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tp + 0.10, "out", W=(q["hit"][0], q["hit"][1] - 3, 0))
    b.key(tp + 0.26, pel=(0.02 * k, 0.80, -0.46 * k), hips=(18, 14, 2), spine=(16, 12, 3), W=(q["hit"][0] + 4, q["hit"][1] + 2, 0))
    way = [(-0.10, -0.03, 0.54), (-40, 23 if victim in LONG else 30 + 6 / k, 0), (-0.30, 0.02, 0.48), (-76, 24, 0), (-0.22, -0.38, 0.66), (26, 2, 0)]
    if victim == "commodore":                       # (the arms and the stock of an anchor need more room, and it stays at his side)
        way = [(-0.36, 0.00, 0.36), (-62, 32, 0), (-0.44, 0.04, 0.26), (-96, 24, 0), (-0.42, -0.10, 0.50), (-58, 15, 0)]
    if victim == "strahl":                          # (its long end stays before him, he falls behind it)
        way = [(-0.12, 0.00, 0.52), (-54, 22, 0), (-0.28, 0.02, 0.50), (-76, 22, 0), (-0.24, -0.38, 0.66), (-72, 2, 0)]
    b.key(td, "in", pel=(-0.02 * k, 0.76, -0.54 * k), hips=(30, 10, 0), spine=(24, 4, 0), chest=(14, 2, 0), RH=way[0], W=way[1],
          LH=(0.40, 0.16, -0.06), neck=(-10, -4, 0), head=(-16, -4, 0))
    b.hold(ts - 0.02, "pel", "fL", "liftL", "hips", "spine", "chest", "RH", "W", "LH")
    off = {"general": 0.12, "strahl": 0.34}.get(victim, 0.0)       # (his arm is too short to follow that far)
    b.key(td - 0.10 - off, shaft=b.at("shaft", td - 0.10 - off))
    b.key(td + 0.04 - off, shaft=(0, 0.3))
    b.key(ts + 0.12, "out", fL=(-0.62 * k, -0.40 * k, 150), liftL=(0.34 * k, 30, 0), hips=(40, 10, -14), LH=(0.42, 0.30, 0.42), RH=way[2], W=way[3])
    knees(b, t4, 0.0, -0.36 * k, 180, h=0.47, e="in", hips=(66, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(-16, 0, 0), head=(-10, 0, 0),
          RH=way[4], W=way[5], RP=(-1.0, 0.0, 0.2), LP=(1.0, 0.0, 0.2), LH=(0.22, -0.40, 0.60), shaft=(0, 0.3), armL=0)
    b.key(t4 + 0.08, "out", pel=(0, 0.455, -0.36 * k), spine=(12, 0, 0))
    on_hands(b, t4 + 0.05, tl - 0.04, "L", -0.22 * k, -0.88 * k, 180, a=0.2, out=0.22, turn=14)
    b.look_at(tv + 0.25, tl, lambda t: a.pt("hips", (0, 0, 0), t), 0.8)
    b.hold(tl - 0.08, "pel", "hips", "spine", "chest", "RH", "W", "LH", "neck", "head")
    knees(b, tu, 0.0, -0.36 * k, 180, h=0.52, hips=(4, 0, 0), spine=(4, 14, 0), chest=(0, 18, 0), neck=(0, 14, 0), head=(2, 26, 0),
          RH=(-0.32, -0.10, 0.30), W=(-10, 42, 0), LH=(0.30, 0.05, 0.22), RP=(-0.7, -1, -0.2), LP=(0.7, -1, -0.2))
    b.hold(ti + b.lead, "pel", "hips", "spine", "chest", "neck", "head", "RH", "W", "LH")
    b.key(ti + 0.12, "snap", hips=(20, 0, 0), spine=(-10, 2, 0), chest=(-20, 2, 0), neck=(-20, 0, 0), head=(-34, 0, 0), pel=(0, 0.50, -0.45 * k),
          LH=(0.52, 0.34, 0.26), RH=(-0.52, 0.26, 0.20), W=(-30, 30, 0), LP=(0.8, -0.6, -0.6), RP=(-0.8, -0.6, -0.6), openL=1.0)
    b.key(ti + 0.48, hips=(12, 0, 0), spine=(-6, 0, 0), chest=(-12, 0, 0), neck=(-10, 0, 0), head=(-22, 4, 0), LH=(0.42, 0.10, 0.26), RH=(-0.46, 0.02, 0.18))
    tw = ti + 0.30                                  # the weapon falls
    iron = "grip" in q                              # (beside him: an anchor does not lie flat)
    if iron or "drags" in q:
        grounded(b, td + 0.04, tw, REACH[victim], THICK[victim], a=0.16, out=0.02)
    drop_weapon(b, tw, ((0.46 if not iron else 0.74) * k, 0.05 * k, -0.52 * k) if victim != "strahl" else (0.95, 0.05 * k, -0.90), look_matrix((0.35, 0.0, -1.0) if victim != "strahl" else (0.9, 0.0, -0.45)), tw + 0.34)
    if victim == "strahl":
        b.key(tu, RH=(-0.26, -0.06, 0.47), W=(-70, 20, 0))
        b.key(ti + 0.12, "snap", RH=(-0.50, 0.24, 0.40), W=(-82, 30, 0))
        b.key(ti + b.lead, RH=(-0.26, -0.06, 0.47), W=(-70, 20, 0))
    b.key(tx, hips=(12, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), neck=(8, 0, 0), head=(12, 4, 0), LH=(0.28, -0.10, 0.24), RH=(-0.30, -0.14, 0.14), pel=(0, 0.50, -0.38 * k))
    b.key(tx + 0.12, "out", spine=(-6, 0, 0), chest=(-10, 0, 0), head=(-14, 0, 0), neck=(-6, 0, 0))
    b.key(tx + 0.42, pel=(0.01, 0.49, -0.34 * k), hips=(8, 0, 2), spine=(10, 0, 2), chest=(8, 0, 2), neck=(12, 0, 0), head=(10, 0, 4), LH=(0.26, -0.18, 0.16), RH=(-0.28, -0.20, 0.10))
    b.hold(tc + b.lead)
    b.key(tc + 0.09, "out", hips=(6, 5, 7), spine=(8, 8, 7), chest=(4, 8, 6), neck=(4, 6, 6), head=(4, 10, 12), LH=(0.34, -0.10, 0.18), RH=(-0.34, -0.10, 0.08))
    b.key(tc + 0.38, pel=(0.0, 0.47, -0.31 * k), hips=(9, 0, 4), spine=(16, 0, 4), chest=(12, 0, 3), neck=(12, 0, 2), head=(12, 0, 6), LH=(0.22, -0.24, 0.12), RH=(-0.24, -0.26, 0.08))
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    te = fall_prone(b, tc + 0.44, 0.02, -0.72 * k, 180, 0.62, turn=-52)
    b.other = a
    b.solve()                                       # where he really is decides where she stands
    wound = lambda t: b.pt("chest", (0.03, 0.09, -0.125) if victim != "strahl" else (0.0, 0.265, -0.065), t)       # (over the coils on his back, at the nape)
    pc = b.wpt(q["u"], tp)
    xh, zh = pc[0] - 0.30, pc[2] - 0.40
    # -- Mara -------------------------------------------------------------------------------------------------------------
    a.pose(0.0, {}, at=(xh, zh - 0.10), yaw=0)
    # the shaft goes up across his way (the point over his head, which is coming up)
    a.hold(tp - 0.46, "pel", "hips", "RH", "shaft")
    a.key(tp - 0.50, W=(12, -50, 0))
    a.key(tp - 0.36, W=(24, -46, 0))
    a.key(tp - 0.24, pel=(xh, 0.90, zh - 0.12), hips=(0, -14, 0), RH=(-0.22, 0.16, 0.30), W=(40, -10, 0), shaft=(1, 0.62))
    a.key(tp, "in", pel=(xh - 0.02, 0.84, zh), hips=(-4, 6, 0), spine=(-6, 0, 0), chest=(-4, 8, 0), RH=(-0.24, pc[1] - 1.03, 0.36), W=(72, -34, 0), shaft=(1, 0.62), RP=(-1.0, -0.6, 0))
    a.touch(tp, 0.32 if victim != "commodore" else 0.35, lambda t: b.wpt(q["u"], t), before=0.2, after=0.14, hard=0.24, name="parry")
    if victim in ("commodore", "strahl"):           # (the left hand keeps clear of that thick shank)
        for s in (tp - 0.08, tp, tp + 0.28):
            a.key(s, shaft=(1, 0.13))
    a.step(tp + 0.02, tp + 0.16, "R", xh - 0.22, zh - 0.46, -28, h=0.02)
    a.key(tp + 0.14, "out", pel=(xh - 0.02, 0.78, zh - 0.10), hips=(-6, 8, 0), spine=(-8, 0, 0))
    a.key(tp + 0.26, pel=(xh - 0.06, 0.80, zh - 0.06), W=(66, -30, 0), RH=(-0.22, pc[1] - 1.05, 0.36))
    # it is led down beside her, she turns away from it
    a.key(td, "in", pel=(xh * 0.5, 0.78, zh + 0.04), yaw=0, hips=(8, -16, 0), spine=(12, -10, 0), chest=(6, -10, 0), RH=(-0.10, 0.26, 0.40), W=(-24, 38, 0))
    # round once, low, and the shaft takes his front leg away
    y0, y1 = 0.0, -360.0
    a.key(td + 0.02, yaw=y0)
    a.key(ts, "in", yaw=y1 + 6)
    a.key(ts + 0.18, "out", yaw=y1 - 40)
    a.key(ts + 0.40, yaw=y1 - 8)
    a.key(td + 0.13, "smooth", pel=(0.08, 0.60, zh + 0.10), hips=(16, -20, 0), spine=(16, -10, 0), chest=(6, -8, 0), W=(-10, 20, 0), RH=(-0.14, 0.12, 0.40), shaft=(1, 0.50))
    a.key(ts, "lin", pel=(0.10, 0.52, zh + 0.16), hips=(18, 8, 0), spine=(18, 6, 0), chest=(6, 6, 0), W=(6, 13, 0), RH=(-0.08, 0.10, 0.44))
    a.key(ts + 0.18, "out", pel=(0.08, 0.60, zh + 0.18), hips=(12, 0, 0), spine=(12, -4, 0), W=(-30, 4, 0), RH=(-0.20, 0.18, 0.38))
    a.touch(ts, 1.10 if k < 1.25 else 1.25, lambda t: b.pt("shin_L", (0.0, -0.22, 0.05), t), before=0.14, after=0.12, name="sweep", tol=0.08)
    c0 = v3(0.06, 0, zh + 0.12)
    for s, o in (("L", v3(0.18, 0, 0.16)), ("R", v3(-0.20, 0, -0.20))):
        a.path(td + 0.03, ts + 0.14, lambda u, o=o, s=s: (lambda y: tuple((c0 + rot_y(rad(y)) @ o)[[0, 2]]) + (y + (12 if s == "L" else -25),))(
            y0 + (y1 - 30 - y0) * sstep(u * 0.94 + 0.03)), c=f"f{s}")
        a.path(td + 0.03, ts + 0.14, lambda u: (0.03 * math.sin(math.pi * u), 26 * math.sin(math.pi * u), 0), c=f"lift{s}")
    # where the thrust will come from: the grip high enough to come down at him, no higher than her arms go
    pit, hi = 40.0, 1.80
    d = normalize(v3(0, -math.sin(rad(pit)), -math.cos(rad(pit))))
    _, yb, zb = wound(ti - 0.02)
    c2 = max(0.35, 2.04 - (hi - yb) / math.sin(rad(pit)))
    gz = zb + (2.04 - c2) * math.cos(rad(pit))
    zl = gz + 0.80                                        # where she comes down
    # the butt of the glaive goes into the ground beside him, and over him she goes
    P = v3(-0.50 * k, 0, -0.52 * k)
    ch = 0.62
    reach = 0.945 + ch
    a.key(ts + 0.10, choke=0.0)
    a.key(tv - 0.04, choke=ch)
    a.key(ts + 0.18, shaft=(1, 0.40))
    far = 0.13 if victim == "strahl" else 0.0       # (he is higher with the coils on his back: she takes off further away)
    a.step(ts + 0.16, tv - 0.06, "R", -0.10, zh + 0.62 - far, y1 - 6, h=0.08)
    a.step(ts + 0.02, ts + 0.20, "L", 0.12, zh + 0.30, y1 + 6, h=0.05)
    a.key(tv, "smooth", pel=(0.0, 0.86, zh + 0.66 - far), hips=(6, -8, 0), spine=(4, -8, 0), chest=(0, -6, 0), RP=(-0.8, -0.8, -0.3))
    p0, top = (0.0, 0.88, zh + 0.70 - far), 0.98 * k + 0.56 + (0.13 if victim == "strahl" else 0.0)      # (over the coils on his back, too)

    def flight(u):
        z = p0[2] + (zl - p0[2]) * u
        h = p0[1] + (0.74 - p0[1]) * u
        return (-0.02 + 0.06 * math.sin(math.pi * u), h + (top - 0.80) * (1 - (2 * u - 1) ** 2), z)

    def pole(t):
        """The shaft stands on its butt and leans the way her hand goes."""
        n = normalize(v3(*flight(min(1.0, max(0.0, (t - tv) / (tl - tv))))) + v3(-0.32, 0.16, -0.05) - P)
        return P + n * reach, look_matrix(n, (0, 0, -1))
    a.pin_weapon(tv - 0.02, tv + 0.29, pole, a=0.16, b=0.14)
    a.path(tv, tl, flight)
    a.key(tv, "smooth", yaw=y1, legL=0, legR=0)
    a.key(tl, "smooth", yaw=y1 - 180)
    a.key(tv - 0.08, shaft=(1, -0.36), armL=0, LH=(0.30, 0.30, 0.30))
    a.key(tv + 0.02, shaft=(0, -0.36), LH=(0.52, 0.42, 0.10))
    if far:
        a.key(tv - 0.17, shaft=(1, -0.36))
        a.key(tv - 0.08, shaft=(0, -0.36), LH=(0.42, 0.40, 0.24))
    a.key(tl - 0.04, shaft=(0, -0.42), LH=(0.40, 0.30, 0.20))
    a.key(tl + 0.16, shaft=(1, -0.42))
    a.key(tv + 0.10, legL=1, legR=1, thL=(-70, 0, 10), shL=(90, 0, 0), foL=(20, 0, 0), thR=(10, 0, -8), shR=(50, 0, 0), foR=(30, 0, 0))
    if victim == "strahl":
        a.key(tv + 0.06, legL=1, legR=1, thL=(-98, 0, 16), shL=(112, 0, 0), foL=(30, 0, 0), thR=(-30, 0, -8), shR=(96, 0, 0), foR=(30, 0, 0))
        a.key(tv + 0.14, thL=(-104, 0, 16), shL=(118, 0, 0), thR=(-60, 0, -6), shR=(112, 0, 0))
    a.key((tv + tl) / 2, hips=(38, 0, 26), spine=(14, 0, 0), chest=(6, 0, 0), thL=(-86, 0, 16), shL=(104, 0, 0), thR=(-60, 0, -4), shR=(96, 0, 0), foR=(30, 0, 0), RP=(-1, 0.2, -0.2))
    a.key(tl - 0.10, thL=(-52, 0, 12), shL=(40, 0, 0), foL=(4, 0, 0), thR=(-14, 0, -12), shR=(34, 0, 0), foR=(16, 0, 0), legL=1, legR=1)
    yl = y1 - 180
    a.key(tl - 0.06, fL=(-0.16, zl - 0.18, yl + 10), fR=(0.18, zl + 0.26, yl - 24), liftL=(0, 0, 0), liftR=(0, 12, 0))
    a.key(tl, legL=0, legR=0, hips=(16, 0, 0), spine=(18, 0, 0), chest=(6, 0, 0))
    a.key(tl + 0.09, "out", pel=(0.0, 0.62, zl), hips=(18, 0, 0), spine=(22, 0, 0), liftR=(0, 34, 0))
    # -- high over her head, and down
    a.key(tl + 0.02, choke=ch)
    a.key(ti - 0.10, choke=c2, shaft=(1, -0.42))
    a.key(tl + 0.06, "smooth", W=(-20, -40, 0), RH=(-0.30, 0.20, 0.10), RP=(-1.0, -0.3, -0.2))
    a.key(ti - 0.16, "smooth", pel=(0.0, 0.97, zl - 0.02), hips=(-8, -10, 0), spine=(-12, -6, 0), chest=(-8, -6, 0), W=(0, 8, 0), RH=(-0.12, 0.94, 0.10), RP=(-1.0, -0.3, 0.1))
    a.step(ti - 0.34, ti - 0.02, "L", -0.12, gz + 0.06, yl + 6, h=0.16)
    a.key(ti - 0.12, liftR=(0, 10, 0))
    a.step(ti - 0.24, ti - 0.04, "R", 0.16, gz + 0.72, yl - 26, h=0.03)
    a.key(ti, "in", pel=(0.0, 0.94, gz + 0.24), hips=(12, 6, 0), spine=(10, 0, 0), chest=(4, 0, 0), W=(0, pit, 0), RH=(-0.08, 0.78, 0.36))
    a.touch(ti, 2.04, wound, before=0.10, after=0.2, name="blade in the back", tol=0.04)
    a.key(ti + 0.045, pel=(0.0, 0.92, gz + 0.21))
    a.key(ti + 0.13, "out", pel=(0.0, 0.78, gz + 0.10), hips=(18, 8, 0), spine=(18, 0, 0), chest=(8, 0, 0))
    a.key(tx - 0.12, pel=(0.0, 0.79, gz + 0.10), hips=(14, 8, 0), spine=(14, 0, 0), chest=(6, 0, 0))
    deep = 0.42

    def stuck(t):
        s = min(1.0, (t - ti) / 0.09)
        o = sstep((t - tx) / 0.17)
        dep = deep * (1 - (1 - s) ** 3) * (1 - o) - 0.10 * o
        tip = wound(min(t, tx)) + d * dep
        return tip - d * (2.04 - a.at("choke", t)[0]), look_matrix(d)
    a.pin_weapon(ti, tx + 0.17, stuck, a=0.02, b=0.12)
    a.key(tx - 0.03, pel=(0.0, 0.80, gz + 0.12))
    a.key(tx + 0.15, "smooth", pel=(0.0, 0.93, gz + 0.24), hips=(4, 0, 0), spine=(2, 0, 0), chest=(0, 0, 0))
    # a step back, the blade goes far out to her right, and round through his neck with all of her behind it
    nape = lambda t: b.pt("neck", (0.0, 0.05, -0.01), t)
    zn, gr, uc = nape(tc)[2], 0.42, 1.80            # gr: how far up the shaft she holds it, uc: the middle of the edge
    zc = zn + (uc - gr) + 0.36
    a.step(tx - 0.02, tx + 0.18, "R", 0.22, zc + 0.34, yl - 44, h=0.05)
    a.step(tx + 0.16, tx + 0.36, "L", -0.15, zc - 0.30, yl + 4, h=0.05)
    a.key(tx + 0.04, shaft=(1, -0.42))              # (the left hand lets go while the blade comes out, and takes hold further up)
    a.key(tx + 0.16, shaft=(0, -0.42))
    a.key(tx + 0.24, shaft=(0, 0.42))
    a.key(tx + 0.38, shaft=(1, 0.42))
    for t, h in ((-0.02, (0.12, 0.80, 0.36)), (0.12, (0.30, 0.50, 0.42))):
        a.key(tx + t, LH=h)
    a.key(tx + 0.19, choke=c2, armL=0)
    a.key(tx + 0.42, choke=gr)
    a.key(tx + 0.18, yaw=yl)
    a.key(tx + 0.28, "smooth", W=(-74, 4, 0), RH=(-0.34, 0.24, 0.22), RP=(-1.0, -0.4, -0.3), pel=(0.03, 0.90, zc - 0.10), hips=(4, -22, 0), spine=(2, -12, 0), chest=(0, -10, 0))
    a.key(tc - 0.14, "smooth", yaw=yl - 14, W=(-128, 3, 0), RH=(-0.36, 0.34, 0.02), pel=(0.05, 0.84, zc + 0.05), hips=(8, -44, 0), spine=(6, -18, 0), chest=(0, -14, 0), neck=(0, 30, 0), head=(0, 26, 0))
    a.key(tc - 0.05, "in", W=(-58, 1, 0), RH=(-0.30, 0.36, 0.28), hips=(6, -10, 0), spine=(4, -4, 0), chest=(0, -4, 0))
    a.key(tc, "lin", yaw=yl + 2, W=(-8, 0, 0), RH=(-0.08, 0.36, 0.44), pel=(0.02, 0.86, zc), hips=(4, 12, 0), spine=(4, 6, 0), chest=(0, 6, 0), neck=(0, 0, 0), head=(0, 0, 0))
    a.touch(tc, uc, nape, before=0.08, after=0.07, name="his head", tol=0.05)
    a.key(tc + 0.09, "lin", yaw=yl + 28, W=(62, -6, 0), RH=(0.10, 0.40, 0.34), hips=(2, 34, 0), spine=(2, 14, 0), chest=(0, 10, 0), pel=(0.0, 0.88, zc + 0.02))
    # it carries her round: she is on her way already
    y3 = yl + 180
    a.key(tc + 0.26, "smooth", yaw=yl + 92, W=(74, 8, 0), RH=(0.02, 0.26, 0.38), hips=(2, 18, 0), spine=(2, 6, 0), chest=(0, 4, 0), pel=(-0.02, 0.91, zc + 0.16), shaft=(1, 0.42))
    a.key(tc + 0.38, shaft=(0, 0.42), LH=(0.34, 0.16, 0.30))
    a.key(tc + 0.54, "smooth", yaw=y3, W=(-60, 14, 0), RH=(-0.30, 0.12, 0.24), hips=(0, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0), RP=(-0.8, -0.8, -0.4))
    a.key(tc + 0.86, choke=0.0)
    a.key(tc + 0.84, W=(-171, 13, 0), RH=(-0.37, -0.05, 0.05), RP=(-0.7, -1.0, -0.4), LH=(0.26, -0.10, 0.10), hips=(0, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(2, 0, 0))
    a.step(tc + 0.08, tc + 0.28, "L", 0.08, zc + 0.20, yl + 128, h=0.06)
    a.step(tc + 0.26, tc + 0.46, "R", -0.12, zc + 0.46, y3 - 8, h=0.06)
    walk(a, tc + 0.48, zc + 0.46, y3, "L", x=0.0, sway=1.0)
    a.look_at(0.0, tv - 0.05, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.15)
    a.look_at(tl, tc + 0.04, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.15, b=0.20)
    return a, b, dict(parry=tp, sweep=ts, down=t4, vault=tv, land=tl, blow=ti, drop=tw + 0.34, pull=tx, cut=tc, thud=te)


# ---------------------------------------------------------------------------------------------------------------------------
# Tomas: catches the arm, headbutt, a hammer from below, and one from above
# ---------------------------------------------------------------------------------------------------------------------------

def tomas_boss(victim):
    T = 6.2
    a, b = Act(rig("tomas"), T), Act(rig(victim), T, breath=2.0)
    k, ka = b.rig.k, a.rig.k
    tc = fr(0.77)                                   # his left hand closes round the wrist
    th = fr(tc + 0.66)                              # the headbutt
    tu = fr(th + 0.84)                              # the hammer from below
    tg = fr(tu + 0.74)                              # the boss lands on his back
    ts = fr(tg + 0.94)                              # the slam
    iron = victim == "commodore"                    # (three hundredweight: they fall out of a wrenched hand)
    last_blow(b, tc, more=45)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tc - 0.10, shaft=(0, 0.3))
    b.key(tc, RH=(-0.08, 0.50, 0.54), W=(-40, -58, 0))              # caught with the weapon still up, clear of his shoulder
    for i, dz in enumerate((-0.44, -0.40, -0.45, -0.41)):          # he pushes, the arm does not move
        b.key(tc + 0.12 + 0.12 * i, pel=(0.02 * k, 0.81, dz * k), hips=(15 + 2 * (i % 2), 12, 2), spine=(15, 11, 3))
    b.key(tc + 0.34, LH=(0.16, 0.40, 0.44), LP=(1.0, -0.4, 0.0))
    b.hold(th - 0.12, "pel", "hips", "spine", "chest", "neck", "head", "LH")
    # the arm is wrenched aside and he is pulled down by it, right into it
    b.hold(th - 0.34, "RH", "W")
    b.key(th - 0.10, RH=(-0.32, 0.42, 0.46), W=(-98, -38, 0))
    big = k - 1.0
    b.key(th, "in", pel=(0.02 * k, 0.79 - 0.36 * big, -0.52 * k), hips=(24 + 40 * big, 8, 0), spine=(22 + 20 * big, 6, 0), chest=(8 + 10 * big, 4, 0), neck=(-18, 0, 0),
          head=(-14, 0, 0), RH=(-0.38, 0.34, 0.42), W=(-120, -36, 0))
    b.key(th + 0.16, RH=(-0.42, 0.24, 0.28), W=(-96, -10, 0))
    b.key(th + 0.09, "snap", hips=(-8, 6, 0), spine=(-14, 4, 0), chest=(-16, 4, 0), neck=(-20, 0, 0), head=(-30, 6, 0), LH=(0.40, 0.34, 0.20))
    b.step(th + 0.06, th + 0.26, "L", -0.16 * k, 0.30 * k, 176, h=0.05)
    b.step(th + 0.24, th + 0.46, "R", 0.20 * k, 0.66 * k, 158, h=0.05)
    b.key(th + 0.44, "out", pel=(0.02 * k, 0.83, 0.42 * k), hips=(10, 4, 0), spine=(18, 0, 0), chest=(10, 0, 0), neck=(6, 0, 0), head=(12, 0, 0),
          LH=(0.06, 0.52, 0.20), RH=(-0.40, 0.00, 0.10), W=(-34, 46 if victim not in LONG else 34 if victim == "general" else 25, 0), RP=(-0.8, -1.0, -0.4))
    # he shakes it off and lifts the weapon once more
    b.key(tu - 0.12, pel=(0.02 * k, 0.86, 0.34 * k), hips=(4, -12, 0), spine=(4, -8, 0), chest=(0, -10, 0), neck=(0, 0, 0), head=(0, 0, 0),
          RH=(-0.42, 0.52, 0.14), W=(-20, -70, 0), LH=(0.34, 0.24, 0.34))
    b.hold(tu + b.lead)
    chin = lambda t: b.pt("head", (0.0, -0.01, 0.09), t)
    x1, z1 = 0.02 * k, 0.36 * k + 1.75
    # from the chin up into the air, over backwards and down
    up = 0.62 + 0.22 * k
    b.path(tu + b.lead, tg, lambda u: (x1, 0.86 + (LIE - 0.86) * u + 4 * up / k * u * (1 - u) * (1.0 - 0.25 * u), 0.34 * k + (z1 - 0.34 * k) * (1 - (1 - u) ** 1.25)))
    b.key(tu + 0.13, "out", hips=(-22, 0, 0), spine=(-16, 0, 0), chest=(-20, 0, 0), neck=(-24, 0, 0), head=(-36, 0, 0), armL=1, armR=1, legL=1, legR=1,
          uaL=(-58, 0, 38), faL=(-24, 0, 0), uaR=(-64, 0, -40), faR=(-20, 0, 0), thL=(8, 0, 8), shL=(26, 0, 0), foL=(36, 0, 0), thR=(18, 0, -8), shR=(40, 0, 0), foR=(40, 0, 0))
    b.key(tu + 0.36, hips=(-64, 4, 0), spine=(-10, 0, 0), chest=(-10, 0, 0), neck=(-8, 0, 0), head=(-12, 0, 0), uaL=(-84, 0, 30), uaR=(-92, 0, -34), faL=(-34, 0, 0), faR=(-30, 0, 0),
          thL=(-34, 0, 12), shL=(48, 0, 0), thR=(-12, 0, -12), shR=(58, 0, 0))
    b.key(tg - 0.04, "smooth", hips=(-96, 0, 0), spine=(6, 0, 0), chest=(8, 0, 0), neck=(20, 0, 0), head=(20, 0, 0), uaL=(-60, 0, 46), uaR=(-70, 0, -50), thL=(-44, 0, 10), shL=(40, 0, 0),
          thR=(-30, 0, -10), shR=(44, 0, 0))
    lie_back(b, tg, x1, z1, 180, "lin", head=0, thL=(-52, 0, 10), shL=(34, 0, 0), thR=(-40, 0, -10), shR=(36, 0, 0), armL=1, armR=1, uaL=(-20, 0, 58), uaR=(-24, 0, -60))
    b.key(tg + 0.10, "out", pel=(x1, 0.22, z1 + 0.10), hips=(-80, 0, 0), thL=(-60, 0, 10), thR=(-50, 0, -10), neck=(-10, 0, 0), head=(-16, 0, 0))
    z2 = z1 + 0.18
    lie_back(b, tg + 0.26, x1, z2, 180, head=10, armL=0.0, armR=0.0)
    # he sees it coming: the head up, a hand out
    b.key(ts - 0.42, neck=(22, 0, 0), head=(26, 0, 0), chest=(10, 0, 0), LH=(0.30, 0.22, -0.30), RH=(-0.42, -0.02, -0.40), thL=(-30, 0, 8), shL=(58, 0, 0), foL=(-20, 0, 0))
    b.key(ts - 0.06, LH=(0.14, 0.52, -0.22), openL=1.0, neck=(26, 0, 0), head=(20, -8, 0))
    b.hold(ts)
    b.key(ts + 0.07, "snap", pel=(x1, 0.108, z2), hips=(-84, 0, 0), spine=(14, 0, 0), chest=(18, 0, 0), neck=(20, 0, 0), head=(24, 0, 0), LH=(0.42, 0.42, -0.10), RH=(-0.48, 0.34, -0.20),
          thL=(-62, 0, 14), shL=(48, 0, 0), foL=(10, 0, 0), thR=(-48, 0, -12), shR=(36, 0, 0), foR=(10, 0, 0))
    lie_back(b, ts + 0.42, x1, z2, 180, head=34)
    b.key(0, breath=1.0)
    b.key(ts, breath=1.0)
    b.key(ts + 0.1, breath=0.0)
    td = fr(th + 0.54)
    if victim == "strahl":                          # (upright between the two of them, then along his right side)
        b.key(th - 0.10, W=(-52, -68, 0))
        for t in (th, th + b.lead):                 # (his head is still there when the other one arrives)
            b.key(t, "in", RH=(-0.38, 0.36, 0.42), W=(-60, -76, 0), pel=(0.02 * k, 0.75, -0.50 * k), hips=(15, 8, 0), spine=(13, 6, 0), chest=(8, 4, 0))
        b.key(th + 0.13, "snap", hips=(-8, 6, 0), spine=(-14, 4, 0), chest=(-16, 4, 0), neck=(-20, 0, 0), head=(-30, 6, 0))
        b.key(th + 0.16, RH=(-0.46, 0.26, 0.26), W=(-16, -16, 0))
        b.key(th + 0.44, "out", RH=(-0.42, 0.00, 0.12), W=(-8, 24, 0))
        throw_weapon(b, tu + 0.07, tg + 0.12, (1.62, 0.05 * k, 0.36 * k + 1.1), look_matrix((-0.2, 0.0, 1.0)), top=1.3, turns=1.0, axis=(0.15, 1.0, 0.2))
    elif iron:
        drop_weapon(b, fr(th - 0.24), (1.75, 0.0, -1.95), look_matrix((0.75, 0.0, -0.65)), t1=td, up=0.55, bounce=0.04, late=2.2)
    else:
        throw_weapon(b, tu + 0.07, tg + 0.12, (0.62 * k + 0.7, 0.05 * k, 0.36 * k + 1.5), look_matrix((-0.75, 0.0, 0.65)), top=1.5 + 0.2 * k, turns=2.0, axis=(0.4, 0.1, 0.9))
    b.other = a
    b.solve()
    # -- Tomas ------------------------------------------------------------------------------------------------------------
    grab = (0, -0.17 if victim != "commodore" else -0.09, 0)     # (behind the stock of an anchor)
    pc = b.pt("forearm_R", grab, tc)
    xh, zh = pc[0] - (0.42 if victim == "general" else 0.24), pc[2] - 0.50
    a.pose(0.0, {}, at=(xh, zh - 0.34), yaw=0)
    low = (-164, 32, 0)                              # the hammer trails behind his right leg, the head on the ground
    a.key(0.0, RH=(-0.30, 0.02, 0.06), W=low, armL=0, LH=(0.26, 0.02, 0.18), shaft=(0, -0.34), RP=(-0.6, -1.0, -0.6))
    a.hold(tc - 0.40)
    a.step(tc - 0.40, tc - 0.04, "L", xh + 0.13, zh + 0.30, -4, h=0.06)
    a.key(tc, "in", pel=(xh, 0.86, zh), hips=(4, -26, 0), spine=(4, -8, 0), chest=(0, -10, 0), LH=(0.22, 0.52, 0.46), LP=(1.0, -0.5, 0.2), openL=0.0)
    a.key(tc - 0.10, openL=1.0)
    a.pin_hand("L", tc, th + 0.05, lambda t: (b.pt("forearm_R", grab, t), b.ax("forearm_R", (0, 1, 0), t)), a=0.22, b=0.16, name="the wrist")
    a.step(tc + 0.02, tc + 0.18, "R", xh - 0.24, zh - 0.52, -34, h=0.03)
    for i, dz in enumerate((-0.05, -0.01, -0.05, -0.02)):
        a.key(tc + 0.12 + 0.12 * i, pel=(xh, 0.83, zh + dz), hips=(8, -22, 0), spine=(8, -6, 0))
    # the headbutt
    face = (0.0, 0.08 - 0.30 * big, 0.125)          # a very tall one takes it on the chin
    zb = b.pt("head", face, th)[2] - 0.40
    a.key(th - 0.20, "smooth", pel=(xh, 0.90, (zh + zb) / 2 - 0.14), hips=(-6, -14, 0), spine=(-10, -4, 0), chest=(-12, -4, 0), neck=(-14, 0, 0), head=(-22, 0, 0))
    a.step(th - 0.30, th - 0.06, "L", xh + 0.15, zb + 0.12, -4, h=0.04)
    a.step(th - 0.20, th + 0.02, "R", xh - 0.18, zb - 0.24, -34, h=0.04)
    a.key(th, "in", pel=(xh, 0.94, zb), hips=(8, -4, 0), spine=(10, 0, 0), chest=(8, 0, 0), neck=(14, 0, 0), head=(24, 0, 0))
    a.meet(th, "head", (0.0, 0.14, 0.105), lambda t: b.pt("head", face, t), before=0.16, after=0.22, name="headbutt", tol=0.06)
    a.key(th + 0.10, "out", neck=(8, 0, 0), head=(8, 0, 0), spine=(8, 0, 0))
    # the hammer from below: back, low, and up through his chin
    grip = -0.40
    yt = 0.97                                       # the height of his hands then
    pit = math.asin((chin(tu)[1] - 0.10 - yt) / 1.375)
    zt = chin(tu)[2] - 0.04 - 1.375 * math.cos(pit) - 0.42
    a.key(th + 0.24, shaft=(0, grip), LH=(0.16, 0.20, 0.30), LP=(0.8, -1.0, 0.0))
    a.key(th + 0.42, shaft=(1, grip))
    a.key(th + 0.30, pel=(xh, 0.86, (zb + zt) / 2 - 0.08))
    a.step(th + 0.12, th + 0.34, "R", xh - 0.24, zt - 0.40, -58, h=0.05)
    a.step(th + 0.34, th + 0.52, "L", xh + 0.12, zt + 0.10, -16, h=0.05)
    a.key(tu - 0.28, "smooth", W=(-176, 24, 0), RH=(-0.30, 0.02, -0.08), pel=(xh - 0.04, 0.74, zt - 0.14), hips=(14, -44, 0), spine=(14, -16, 0), chest=(6, -14, 0), neck=(-6, 16, 0),
          head=(-10, 30, 0), RP=(-0.8, -0.8, -0.8))
    a.key(tu - 0.12, "in", W=(-78, 25, 0), RH=(-0.28, -0.13, 0.20), pel=(xh, 0.73, zt - 0.06), hips=(12, -14, 0), spine=(12, -6, 0))
    a.step(tu - 0.20, tu - 0.02, "L", xh + 0.16, zt + 0.26, -6, h=0.05)
    a.key(tu, "lin", W=(2, -math.degrees(pit), 0), RH=(-0.06, yt / ka - 0.88, 0.38), pel=(xh + 0.02, 0.88, zt), hips=(0, 10, 0), spine=(0, 8, 0), chest=(-4, 8, 0), neck=(-6, 0, 0), head=(-10, 0, 0))
    a.touch(tu, (0, 0.0, 1.375), lambda t: chin(t) + v3(0, -0.10, -0.04), before=0.10, after=0.14, name="uppercut", tol=0.06)
    a.key(tu + 0.17, "out", W=(-8, -116, 0), RH=(-0.04, 0.76, 0.24), pel=(xh + 0.02, 1.00, zt + 0.14), hips=(-12, 16, 0), spine=(-12, 8, 0), chest=(-12, 8, 0), RP=(-1.0, -0.3, 0.0))
    a.step(tu + 0.02, tu + 0.24, "R", xh - 0.16, zt + 0.16, -26, h=0.06)
    a.key(tu + 0.40, W=(-6, -140, 0), RH=(-0.10, 0.66, 0.10), pel=(xh, 0.96, zt + 0.22), hips=(-4, 4, 0), spine=(-6, 0, 0), chest=(-6, 0, 0))
    zt += 0.14
    # after him: two steps, a leap, and the hammer comes down
    brow = aim(b, "face")
    chest = lambda t: brow(t) + v3(0, 0.105, 0)
    zs = chest(ts)[2] - 1.375 - 0.36
    t1 = ts - 0.50                                  # takes off
    z0 = zs - 1.05
    gap = z0 - (zt + 0.02)
    a.step(tu + 0.42, tu + 0.66, "L", 0.14, zt + 0.02 + gap * 0.45, 0, h=0.08)
    a.step(tu + 0.66, tu + 0.90, "R", -0.14, zt + 0.02 + gap * 0.8, -10, h=0.08)
    a.step(tu + 0.88, t1 - 0.06, "L", 0.10, z0 + 0.10, 0, h=0.08)
    a.key(tu + 0.74, pel=(0.0, 0.95, zt + 0.02 + gap * 0.35), yaw=0, RH=(-0.12, 0.40, 0.14), W=(8, -152, 0))
    a.key(t1 - 0.10, pel=(0.0, 0.80, z0 - 0.10), hips=(14, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), RH=(-0.14, 0.30, 0.10), W=(8, -160, 0))
    a.key(t1, "in", pel=(0.0, 0.98, z0 + 0.06))
    y0, y1, top = 0.98, 0.80, 0.62
    a.path(t1, ts, lambda u: (0.0, y0 + (y1 - y0) * u + 4 * top * u * (1 - u), z0 + 0.06 + (zs - z0 - 0.06) * u))
    a.key(t1, legL=0, legR=0)
    a.key(t1 + 0.10, legL=1, legR=1, thL=(20, 0, 6), shL=(50, 0, 0), foL=(40, 0, 0), thR=(-60, 0, -8), shR=(80, 0, 0), foR=(20, 0, 0))
    a.key(t1 + 0.26, "smooth", hips=(-16, 0, 0), spine=(-18, 0, 0), chest=(-18, 0, 0), neck=(6, 0, 0), head=(8, 0, 0), W=(2, -138, 0), RH=(-0.08, 0.84, 0.02), RP=(-1.0, -0.2, 0.2),
          thL=(-10, 0, 10), shL=(96, 0, 0), thR=(-26, 0, -10), shR=(98, 0, 0))
    a.key(ts - 0.10, "in", hips=(2, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), W=(0, -84, 0), RH=(-0.06, 0.84, 0.28), thL=(-46, 0, 14), shL=(48, 0, 0), foL=(0, 0, 0), thR=(-30, 0, -14), shR=(50, 0, 0), foR=(0, 0, 0))
    a.key(ts, "lin", hips=(26, 0, 0), spine=(24, 0, 0), chest=(10, 0, 0), neck=(-10, 0, 0), head=(-14, 0, 0), W=(0, 14, 0), RH=(-0.04, 0.02, 0.54), RP=(-0.8, -0.8, -0.3), legL=0, legR=0,
          fL=(0.26 * k ** 0.5, zs + 0.20, 10), fR=(-0.26 * k ** 0.5, zs - 0.16, -16), liftL=(0, 0, 0), liftR=(0, 0, 0))
    a.touch(ts, (0, 0.0, 1.375), chest, before=0.09, after=0.3, hard=0.5, name="slam", tol=0.05)
    a.key(ts + 0.10, "out", pel=(0.0, 0.66, zs - 0.04), hips=(30, 0, 0), spine=(26, 0, 0), liftR=(0, 22, 0))
    a.key(ts + 0.55, pel=(0.0, 0.70, zs - 0.04), hips=(26, 0, 0), spine=(24, 0, 0), chest=(10, 0, 0), neck=(-6, 0, 0), head=(-8, 0, 0), W=(0, 14, 0), RH=(-0.04, 0.02, 0.54), shaft=(1, grip))
    # up, the hammer over the shoulder, and away
    t2 = ts + 1.06
    a.key(ts + 0.80, pel=(0.0, 0.86, zs - 0.12), hips=(8, -14, 0), spine=(8, -8, 0), chest=(0, -8, 0), W=(-6, -60, 0), RH=(-0.16, 0.30, 0.34), shaft=(1, grip))
    a.key(t2, pel=(0.0, 0.95, zs - 0.16), hips=(0, 0, 0), spine=(2, 0, 0), chest=(-4, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), W=(8, -156, 0), RH=(-0.17, 0.22, 0.24), shaft=(0, grip),
          LH=(0.28, -0.08, 0.10), LP=(0.6, -1.0, -0.4), RP=(-0.8, -1.0, -0.2))
    a.key(ts + 0.60, liftR=(0, 14, 0))
    a.step(ts + 0.66, ts + 0.90, "R", -0.20, zs - 0.34, -40, h=0.05)
    a.key(t2 - 0.08, yaw=0)
    a.key(t2 + 0.52, "smooth", yaw=-180)
    a.step(ts + 0.96, ts + 1.20, "L", 0.02, zs - 0.44, -110, h=0.06)
    a.step(ts + 1.18, ts + 1.40, "R", 0.12, zs - 0.62, -176, h=0.06)
    a.step(ts + 1.36, ts + 1.58, "L", -0.12, zs - 0.98, -186, h=0.07)
    a.key(t2 + 0.52, pel=(0.0, 0.955, zs - 0.70))
    walk(a, ts + 1.58, zs - 0.98, -180, "R", x=0.0, sway=0.6)
    a.look_at(0.0, th - 0.2, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.12)
    a.look_at(th + 0.3, ts + 0.5, lambda t: b.pt("chest", (0, 0.1, 0), t), a=0.15, b=0.25)
    b.look_at(th + 0.5, tu - 0.02, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.05)
    b.look_at(tg + 0.5, ts, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.2, b=0.05)
    return a, b, dict(catch=tc, butt=th, blow=tu, thud=tg, slam=ts, **(dict(drop=td) if iron else {}))


# ---------------------------------------------------------------------------------------------------------------------------
# Vesna: under the blow, through both legs, up the back and over the shoulders
# ---------------------------------------------------------------------------------------------------------------------------

def vesna_boss(victim):
    T = 5.6
    a, b = Act(rig("vesna"), T), Act(rig(victim), T, breath=2.0)
    k = b.rig.k
    q = BOSS[victim]
    tp = fr(0.80)                                   # the blow goes over her
    t1, t2 = fr(tp + 0.14), fr(tp + 0.44)           # one leg, the other leg
    tk = t2 + 0.26                                  # he is on both knees
    r1, r2 = fr(tk + 0.62), fr(tk + 0.84)           # her feet on his back
    tc = fr(r2 + 0.26)                              # the blades close at the neck
    tl = fr(tc + 0.52)                              # she lands before him
    tf = fr(tl + 0.72)                              # the blades are flicked clean
    last_blow(b, tp)
    # -- the boss: a blow into nothing -----------------------------------------------------------------------------------------
    b.hold(tp - 0.14, "shaft")
    b.key(tp - 0.04, shaft=(0, 0.3))
    b.key(tp + 0.16, "out", RH=(0.34, 0.06, 0.30), W=(66, 28, 0), hips=(14, 34, 4), spine=(16, 18, 4), chest=(8, 16, 2), LH=(0.42, 0.10, -0.16), shaft=(0, 0.3))
    b.key(t1 + 0.10, pel=(0.04 * k, 0.78, -0.42 * k))
    # the rear leg goes: down on the right knee
    f, l = knee_foot(b, 0.20 * k, -0.20 * k, 172)
    b.key(t1, fR=b.at("fR", t1), liftR=b.at("liftR", t1))
    b.key(t1 + 0.22, "in", fR=f, liftR=l, pel=(0.06 * k, 0.56, -0.30 * k), hips=(6, 16, -6), spine=(-4, 8, -4), chest=(-10, 6, 0), neck=(-14, 0, 0), head=(-20, -10, 0),
          RH=(0.0, 0.00, 0.38), W=(30, 40 if victim not in LONG else 26 if victim == "general" else 17, 0), LH=(0.50, 0.26, 0.10), LP=(0.8, -0.6, -0.6))
    b.hold(t2, "pel", "hips", "spine", "chest", "fL", "liftL", "RH", "W", "LH", "neck", "head")
    zk = -0.34 * k
    knees(b, tk, 0.03 * k, zk, 180, h=0.52, e="in", hips=(8, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(-6, 0, 0), head=(-10, 0, 0), RH=(-0.34, -0.02, 0.30), W=(-14, 46, 0),
          LH=(0.34, -0.14, 0.24), RP=(-0.8, -1.0, -0.2), LP=(0.8, -1.0, -0.2), armR=0)
    b.key(tk + 0.10, "out", pel=(0.03 * k, 0.49, b.at("pel", tk)[2]), spine=(16, 0, 0), chest=(8, 0, 0), head=(6, 0, 0))
    b.key(tk + 0.46, pel=(0.03 * k, 0.52, b.at("pel", tk)[2]), hips=(4, 0, 0), spine=(8, 10, 0), chest=(2, 12, 0), neck=(-4, 12, 0), head=(-6, 26, 0))
    b.key(r1 + 0.06, "out", hips=(12, 0, 0), spine=(14, 0, 0), chest=(8, 0, 0), neck=(-6, 4, 0), head=(-8, 8, 0), pel=(0.03 * k, 0.50, b.at("pel", tk)[2] - 0.03 * k))
    b.key(r2 + 0.08, hips=(10, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(-10, 0, 0), head=(-14, 0, 0))
    b.hold(tc + b.lead, "pel", "hips", "spine", "chest", "neck", "head", "RH", "W", "LH")
    b.key(tc + 0.13, "snap", hips=(4, 0, 0), spine=(-6, 0, 0), chest=(-10, 0, 0), neck=(-12, 0, 0), head=(-20, 0, 0), LH=(0.46, 0.06, 0.20), RH=(-0.46, 0.04, 0.16), W=(-20, 40, 0), openL=1.0)
    b.key(tc + 0.70, hips=(4, 0, 0), spine=(2, 0, 0), chest=(0, 0, 0), neck=(4, 0, 0), head=(4, 4, 0), LH=(0.32, -0.16, 0.10), RH=(-0.32, -0.12, 0.12))
    tw = tl + 0.10
    iron = "grip" in q                              # (beside him: an anchor does not lie flat)
    if iron or "drags" in q:
        grounded(b, tp + 0.18, tw, REACH[victim], THICK[victim], a=0.12, out=0.02)
    drop_weapon(b, tw, ((0.40 if not iron else 0.74) * k, 0.05 * k, zk - 0.30 * k) if victim != "strahl" else (0.92, 0.05 * k, zk - 0.44), look_matrix((0.5, 0.0, -1.0) if victim != "strahl" else (0.9, 0.0, -0.5)), tw + 0.30)
    if victim == "strahl":                          # (its long end stays before him all the time)
        b.key(tp + 0.16, "out", RH=(0.10, 0.12, 0.52), W=(-14, 22, 0), hips=(10, 24, 2), spine=(8, 12, 2), chest=(4, 10, 0))
        for t in (t1 + 0.22, t2):                   # (bowed, so that the coils are over her)
            b.key(t, "in", RH=(-0.12, 0.05, 0.54), W=(-60, 17, 0), hips=(15, 16, -6), spine=(12, 8, -4), chest=(5, 6, 0))
        b.key(tk, "in", RH=(-0.22, 0.00, 0.47), W=(-69, 18, 0))
        b.key(tc + b.lead, RH=(-0.22, 0.00, 0.47), W=(-69, 18, 0))
        b.key(tc + 0.13, "snap", RH=(-0.46, 0.04, 0.32), W=(-80, 30, 0))
        for t in (tc + 0.70, tw):
            b.key(t, RH=(-0.42, -0.04, 0.32))
    b.key(tf, hips=(6, 0, 2), spine=(6, 0, 2), chest=(4, 0, 2), neck=(12, 0, 0), head=(14, 4, 4), LH=(0.24, -0.24, 0.08), RH=(-0.24, -0.24, 0.08), pel=(0.03 * k, 0.50, b.at("pel", tk)[2]))
    b.key(0, breath=1.0)
    b.key(tc, breath=1.0)
    b.key(tc + 0.1, breath=0.0)
    te = fall_prone(b, tf + 0.16, 0.05 * k, zk - 0.30 * k, 180, 0.66, turn=-54)
    b.other = a
    b.solve()
    # -- Vesna ------------------------------------------------------------------------------------------------------------
    xs = 0.60 * k                                   # she passes on the side of his weapon arm
    z0 = -2.30 - 0.3 * k - (0.50 if victim == "general" else 0.0)   # (clear of the mace when he lifts it)
    calm = dict(RH=(-0.40, 0.02, 0.10), W=(-28, 24, 0), LH=(0.40, 0.02, 0.10), WL=(28, 24, 0), armL=0, armR=0, RP=(-0.8, -0.8, -0.8), LP=(0.8, -0.8, -0.8))
    a.pose(0.0, {}, at=(xs, z0), yaw=0)
    a.key(0.0, pel=(xs, 0.86, z0), hips=(18, 0, 0), spine=(10, 0, 0), chest=(4, 0, 0), neck=(-8, 0, 0), head=(-10, 0, 0), fL=(xs + 0.08, z0 + 0.22, 0), fR=(xs - 0.08, z0 - 0.42, 0), **calm)
    # two steps into the slide
    ta = tp - 0.36
    zr = -1.15 * k - 0.55
    a.step(0.02, 0.22, "R", xs - 0.08, (z0 + zr) / 2 + 0.05, 0, h=0.14)
    a.step(0.20, ta, "L", xs + 0.08, zr + 0.20, 0, h=0.14)
    a.key(0.20, pel=(xs, 0.84, z0 + 0.42))
    a.key(ta, pel=(xs, 0.70, zr - 0.05), hips=(4, 0, 0), spine=(4, 0, 0))
    zend = 0.52 * k + 0.10
    for t, z in ((tp - 0.14, -1.05 * k), (t1, 0.02 * k), (t2 - 0.12, zend - 0.10)):
        knees(a, t, xs, z + 0.18, 0, h=0.40, e="lin" if t < t2 - 0.2 else "out", wide=0.15, hips=(-34, 0, 0), spine=(-16, 0, 0), chest=(-8, 0, 0), neck=(20, 0, 0), head=(16, 0, 0))
    a.key(tp - 0.14, RH=(-0.52, 0.10, 0.02), W=(-70, 8, 0), LH=(0.52, 0.16, 0.0), WL=(80, 6, 0))
    a.key(t1 - 0.10, hips=(-24, 12, 0), RH=(-0.38, 0.08, 0.24), W=(-40, 4, 0))
    a.key(t1, "lin", hips=(-14, -14, 0), spine=(-6, -8, 0), RH=(-0.52, 0.04, 0.12), W=(-92, 4, 0))
    a.touch(t1, 0.44, lambda t: b.pt("shin_R", (0.0, -0.03, -0.06), t), before=0.10, after=0.10, name="first leg", tol=0.05)
    a.key(t1 + 0.10, "out", hips=(-6, -30, 0), spine=(4, -14, 0), chest=(0, -10, 0), RH=(-0.38, 0.04, -0.14), W=(-150, 6, 0))
    # she brakes, turned round, one foot out, and takes the other leg
    zv = b.pt("shin_L", (0, 0, 0), t2)
    xe, ze = 0.40 * k + (0.09 if victim == "strahl" else 0.0), zv[2] + 0.98      # (clear of his coils)
    a.key(t1 + 0.12, yaw=0)
    a.key(t2 - 0.03, "smooth", yaw=-168)
    a.step(t1 + 0.12, t2 - 0.10, "L", xe - 0.36, ze - 0.12, -150, h=0.06)
    a.step(t1 + 0.16, t2 - 0.08, "R", xe + 0.34, ze + 0.34, -208, h=0.06)
    a.key(t2 - 0.12, "smooth", pel=(xe, 0.56, ze + 0.12), hips=(20, 24, 0), spine=(18, 12, 0), chest=(6, 10, 0), neck=(-14, 0, 0), head=(-16, 0, 0), LH=(0.54, 0.02, 0.10), WL=(100, 4, 0),
          RH=(-0.42, 0.16, -0.12), W=(-120, 0, 0), kneeL=(0, 0, 0), kneeR=(0, 0, 0))
    a.key(t2, "lin", pel=(xe - 0.03, 0.54, ze), hips=(26, -10, 0), spine=(22, -6, 0), chest=(10, -6, 0), LH=(0.20, 0.00, 0.60), WL=(18, 6, 0))
    a.touch(t2, 0.44, lambda t: b.pt("shin_L", (0.0, -0.03, -0.06), t), before=0.12, after=0.12, bone="weapon_L", name="second leg", tol=0.06)
    a.key(t2 + 0.12, "out", hips=(22, -34, 0), spine=(16, -18, 0), chest=(6, -12, 0), LH=(-0.12, 0.14, 0.42), WL=(-62, 0, 0), pel=(xe - 0.04, 0.60, ze + 0.02))
    # back a little, and up his back
    back = b.pt("hips", (0, 0, 0), r1)
    pack = 0.24 if victim == "strahl" else 0.0      # (how far his coils stand out behind him: she goes up over them)
    zr0 = back[2] + 1.28 + pack
    a.step(t2 + 0.22, t2 + 0.42, "R", 0.16 + 0.08, zr0 + 0.30, -190, h=0.05)
    a.step(t2 + 0.36, t2 + 0.56, "L", 0.03 * k - 0.10, zr0 - 0.02, -176, h=0.05)
    a.key(t2 + 0.50, pel=(0.05 * k, 0.72, zr0 + 0.16), yaw=-180, hips=(22, 0, 0), spine=(16, 0, 0), chest=(4, 0, 0), neck=(-14, 0, 0), head=(-14, 0, 0), **{c: v for c, v in calm.items() if c != "armL"})
    a.step(r1 - 0.42, r1 - 0.24, "R", 0.03 * k + 0.09, zr0 - 0.46, -180, h=0.10)
    a.step(r1 - 0.26, r1 - 0.10, "L", 0.03 * k - 0.09, back[2] + 0.62 + pack * 0.8, -180, h=0.10)
    a.key(r1 - 0.12, pel=(0.03 * k, 0.86, back[2] + 0.66 + pack), hips=(16, 0, 0), spine=(12, 0, 0))
    sac = lambda t: b.pt("hips", (-0.03, 0.05, -0.17), t) if not pack else b.pt("chest", (-0.03, -0.17, -0.415), t)
    sho = lambda t: b.pt("chest", (0.10, 0.18, -0.16) if not pack else (0.125, 0.225, -0.035), t)
    a.pin_foot("R", r1, r1 + 0.22, lambda t: (sac(t), -180, -38), a=0.14, b=0.10)
    a.pin_foot("L", r2, r2 + 0.16, lambda t: (sho(t), -180, -14), a=0.18, b=0.12)
    ys, yh = sac(r1)[1], sho(r2)[1]
    a.key(r1, "lin", pel=(0.03 * k, (ys + 0.56 - 0.5 * pack) / 0.94, back[2] + 0.42 + 1.1 * pack), hips=(14, 0, 0), spine=(10, 0, 0))
    if pack:                                        # (up first, then over)
        a.key(r1 - 0.12, hips=(4, 0, 0), spine=(4, 0, 0))
        a.key(r1, "lin", pel=(0.03 * k, (ys + 0.50) / 0.94, back[2] + 0.45 + 1.2 * pack), hips=(2, 0, 0), spine=(2, 0, 0))
        a.key(r1 + 0.11, "lin", pel=(0.03 * k, (yh + 0.43) / 0.94, back[2] + 0.38 + 0.9 * pack), hips=(4, 0, 0), spine=(4, 0, 0))
    a.key(r2, "lin", pel=(0.03 * k, (yh + 0.52) / 0.94, back[2] + 0.18), hips=(18, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), RH=(-0.62, 0.34, 0.06), W=(-64, -10, 0), LH=(0.62, 0.34, 0.06), WL=(64, -10, 0),
          RP=(-1.0, -0.2, -0.4), LP=(1.0, -0.2, -0.4))
    # over his head, folded together, the blades meet at his neck
    p0 = v3(0.03 * k, (yh + 0.52) / 0.94, back[2] + 0.18)
    neck = lambda t: b.pt("neck", (0, 0.03, 0), t)
    nk = neck(tc)
    top = v3(0.03 * k, (nk[1] + 0.98) / 0.94, nk[2] - 0.02)
    zl = zk - 1.05 * k - 0.55
    w1 = tc - r2

    def fly(u):
        t = r2 + (tl - r2) * u
        if t <= tc:
            v = (t - r2) / w1
            p = p0 * (1 - v) + top * v
            p[1] = p0[1] + (top[1] - p0[1]) * math.sin(v * math.pi / 2)
        else:
            v = (t - tc) / (tl - tc)
            p = top * (1 - v) + v3(0.03 * k, 0.72, zl) * v
            p[1] = top[1] + 0.35 * v * (1 - v) * 4 * 0.5 + (0.72 - top[1]) * v * v
        return tuple(p)
    a.path(r2, tl, fly)
    a.key(r2 + 0.12, legL=0, legR=0)
    a.key(tc - 0.02, legL=1, legR=1, thL=(-30, 0, 12), shL=(60, 0, 0), foL=(40, 0, 0), thR=(10, 0, -10), shR=(70, 0, 0), foR=(40, 0, 0))
    a.key(r2 + 0.10, hips=(44, 0, 0))
    a.key(tc, "lin", hips=(118, 0, 0), spine=(16, 0, 0), chest=(8, 0, 0), neck=(-10, 0, 0), head=(-20, 0, 0), RH=(-0.20, -0.62, 0.36), W=(24, 70, 0), LH=(0.20, -0.62, 0.36), WL=(-24, 70, 0),
          RP=(-1.0, 0.0, 0.2), LP=(1.0, 0.0, 0.2))
    a.touch(tc, 0.34, lambda t: b.pt("neck", (-0.075, 0.03, 0.0), t), before=0.09, after=0.10, name="right blade", tol=0.05)
    a.touch(tc, 0.34, lambda t: b.pt("neck", (0.075, 0.03, 0.0), t), before=0.09, after=0.10, bone="weapon_L", name="left blade", tol=0.05)
    a.key(tc + 0.14, "out", RH=(-0.04, -0.46, 0.0), W=(70, 40, 0), LH=(0.04, -0.46, 0.04), WL=(-70, 40, 0), hips=(200, 0, 0), thL=(-70, 0, 12), shL=(100, 0, 0), thR=(-60, 0, -10), shR=(104, 0, 0))
    a.key(tc + 0.28, "lin", hips=(312, 0, 0), spine=(34, 0, 0), chest=(16, 0, 0), RH=(-0.34, 0.12, 0.06), W=(-10, 20, 0), LH=(0.34, 0.12, 0.06), WL=(10, 20, 0), thL=(-84, 0, 14), thR=(-70, 0, -12))
    a.key(tl - 0.05, hips=(366, 0, 0), spine=(16, 0, 0), chest=(4, 0, 0), thL=(-50, 0, 14), shL=(56, 0, 0), foL=(0, 0, 0), thR=(-22, 0, -14), shR=(50, 0, 0), foR=(10, 0, 0))
    a.key(tl - 0.05, fL=(0.03 * k - 0.17, zl - 0.16, -172), fR=(0.03 * k + 0.17, zl + 0.24, -196), liftL=(0, 0, 0), liftR=(0, 20, 0))
    a.key(tl, "lin", legL=0, legR=0, hips=(376, 0, 0))
    a.key(tl + 0.10, "out", pel=(0.03 * k, 0.50, zl), hips=(388, 0, 0), spine=(26, 0, 0), chest=(8, 0, 0), neck=(-16, 0, 0), head=(-22, 0, 0), liftR=(0, 44, 0), RH=(-0.53, 0.20, -0.10),
          W=(-122, -4, 0), LH=(0.53, 0.20, -0.10), WL=(122, -4, 0), RP=(-1.0, -0.4, -0.6), LP=(1.0, -0.4, -0.6))
    a.hold(tl + 0.40, "pel", "hips", "spine", "chest", "neck", "head", "RH", "W", "LH", "WL", "liftR")
    # up; the blades are flicked clean; she does not look back
    a.key(tf - 0.12, pel=(0.03 * k, 0.88, zl), hips=(362, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(2, 0, 0), liftR=(0, 8, 0), RH=(-0.18, 0.34, 0.26), W=(50, -30, 0),
          LH=(0.18, 0.30, 0.30), WL=(-50, -26, 0), RP=(-1.0, -0.8, 0.0), LP=(1.0, -0.8, 0.0))
    a.key(tf + 0.04, "in", RH=(-0.44, -0.04, 0.06), W=(-62, 40, 0), LH=(0.44, -0.04, 0.06), WL=(62, 40, 0), pel=(0.03 * k, 0.94, zl), spine=(2, 0, 0))
    a.key(tf + 0.30, "out", RH=(-0.36, -0.06, 0.08), W=(-22, 52, 0), LH=(0.36, -0.06, 0.08), WL=(22, 52, 0), hips=(360, 0, 0))
    a.hold(tf + 0.44, "pel", "hips")
    walk(a, tf + 0.46, zl - 0.16, -180, "R", x=0.03 * k, sway=0.8)
    a.keys["hips"] = R.Track([(t, (v[0] + 360.0, v[1], v[2]) if t > tf + 0.45 else v, e) for t, v, e in a.keys["hips"]])     # (a full turn further since the flip)
    a.look_at(0.0, t2, lambda t: b.pt("chest", (0, 0.05, 0), t), b=0.15)
    a.look_at(t2 + 0.3, r2, lambda t: b.pt("neck", (0, 0.05, 0), t), a=0.15, b=0.10)
    b.look_at(tk + 0.10, tk + 0.4, lambda t: a.pt("head", (0, 0.05, 0), t), 0.7, a=0.2, b=0.2)
    return a, b, dict(swing=tp, leg1=t1, leg2=t2, down=tk, step1=r1, step2=r2, blow=tc, land=tl, flick=tf, thud=te)


# ---------------------------------------------------------------------------------------------------------------------------
# Ivo: takes the weapon away, the knee, the thrust - and the last shot over the shoulder
# ---------------------------------------------------------------------------------------------------------------------------

def ivo_boss(victim):
    T = 6.2
    a, b = Act(rig("ivo"), T), Act(rig(victim), T, breath=2.0)
    k = b.rig.k
    q = BOSS[victim]
    u = {"kreutz": 0.55, "warden": 0.40, "brask": 0.55, "general": 0.80, "commodore": 0.20, "strahl": 0.36}[victim]        # where the blades meet
    tp = fr(0.77)                                   # sabre on weapon
    to = fr(tp + 0.42)                              # out of the hand
    t1 = fr(to + 0.52)                              # the shot in the knee
    tk = t1 + 0.32                                  # down on it
    tl = fr(tk + 0.78)                              # the last leap at him
    ts = fr(tl + 0.24)                              # into the blade
    tx = fr(ts + 0.86)                              # pulled out
    t2 = fr(tx + 1.04)                              # the shot over the shoulder
    last_blow(b, tp)
    # -- the boss ---------------------------------------------------------------------------------------------------------
    b.key(tp, shaft=(0, 0.3))
    b.key(tp + 0.14, W=(q["hit"][0] - 16, 24, 0), RH=(-0.10, 0.34, 0.56), pel=(0.02 * k, 0.82, -0.44 * k))
    b.key(tp + 0.28, W=(-70, 30, 0), RH=(-0.26, 0.30, 0.50))
    b.key(to, "in", W=(-96, -40, 0), RH=(-0.44, 0.44, 0.30), hips=(8, -16, 0), spine=(8, -8, 0), chest=(2, -8, 0), RP=(-0.9, -0.8, -0.2))
    b.key(to + 0.14, "out", RH=(-0.58, 0.66, 0.02), LH=(0.42, 0.10, 0.16), hips=(-6, -26, 0), spine=(-8, -10, 0), chest=(-10, -8, 0), neck=(-4, -10, 0), head=(-8, -20, 0), pel=(0.05 * k, 0.88, -0.26 * k),
          openR=1.0)
    side = 1.0                                      # it flies to his right
    pl = (1.9 * side + 0.2, 0, 0.40)
    blade = victim == "kreutz"
    if blade:
        p1, G1 = (pl[0], 1.02, pl[2]), look_matrix((-0.16, -1.0, 0.10), (0, 0, 1))
    else:
        p1, G1 = (pl[0], 0.05 * k, pl[2]), look_matrix((0.8, 0.0, 0.6))
    throw_weapon(b, to + 0.02, to + 0.76, p1, G1, top=1.55, turns=2.0, axis=(0.3, 0.0, 1.0), bounce=0.0 if blade else 0.10)
    b.key(t1 - 0.02, LH=(0.36, 0.22, 0.34), RH=(-0.40, 0.24, 0.30), hips=(6, -8, 0), spine=(8, -4, 0), chest=(4, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), pel=(0.03 * k, 0.86, -0.30 * k),
          RP=(-0.8, -1.0, -0.2))
    b.hold(t1 + b.lead)
    zk = -0.60 * k
    kneel(b, tk, 0.0, zk + 0.16 * k, 180, "L", h=0.52, e="in", front=0.42, hips=(28, 8, 0), spine=(24, 4, 0), chest=(12, 4, 0), neck=(4, 0, 0), head=(16, 0, 0), LH=(0.14, -0.30, 0.36),
          RH=(-0.34, 0.06, 0.40), openL=0.6)
    b.key(tk + 0.10, "out", spine=(30, 4, 0), pel=(0.0, 0.50, zk + 0.16 * k))
    # the weapon: too far away
    b.key(tk + 0.42, hips=(22, -26, -8), spine=(20, -12, -8), chest=(8, -12, -4), neck=(-6, -20, 0), head=(-8, -34, 0), RH=(-0.72, 0.02, 0.10), RP=(-0.6, -1.0, -0.6), openR=1.0,
          LH=(0.18, -0.30, 0.34))
    b.hold(tk + 0.52, "pel", "hips", "spine", "chest", "neck", "head", "RH", "LH", "fR", "liftR")
    # then he comes up with his bare hands
    b.key(tl, "in", pel=(-0.02 * k, 0.70, zk - 0.02 * k), hips=(26, 0, 0), spine=(20, 0, 0), chest=(6, 0, 0), neck=(-14, 0, 0), head=(-16, 0, 0), LH=(0.40, 0.28, 0.22), RH=(-0.44, 0.40, 0.16))
    b.step(tk + 0.52, tl + 0.02, "L", -0.18 * k, zk - 0.44 * k, 186, h=0.06)
    b.key(ts, "lin", pel=(-0.02 * k, 0.84, zk - 0.30 * k), hips=(18, 4, 0), spine=(14, 4, 0), chest=(4, 4, 0), LH=(0.30, 0.52, 0.42), RH=(-0.36, 0.56, 0.42))
    b.hold(ts + b.lead)
    b.key(ts + 0.13, "snap", pel=(-0.02 * k, 0.84, zk - 0.30 * k), hips=(22, 0, 0), spine=(26, 0, 0), chest=(18, 0, 0), neck=(-8, 0, 0), head=(-20, 0, 0), LH=(0.26, 0.42, 0.52), RH=(-0.40, 0.30, 0.44))
    b.key(ts + 0.45, pel=(-0.02 * k, 0.80, zk - 0.26 * k), hips=(16, 0, 0), spine=(18, 0, 0), chest=(12, 0, 0), neck=(2, 0, 0), head=(6, 0, 0), RH=(-0.34, 0.06, 0.30), LH=(0.06, 0.20, 0.42))
    b.pin_hand("L", ts + 0.36, tx - 0.02, lambda t: (a.pt("forearm_R", (0, -0.13, 0), t), a.ax("forearm_R", (0, 1, 0), t)), a=0.22, b=0.14)
    b.hold(tx, "pel", "hips", "spine", "chest", "neck", "head", "RH", "LH")
    b.key(tx + 0.14, "out", hips=(24, 0, 0), spine=(28, 0, 0), chest=(18, 0, 0), neck=(6, 0, 0), head=(14, 0, 0), LH=(0.08, 0.10, 0.24), RH=(-0.10, 0.06, 0.24), pel=(-0.02 * k, 0.78, zk - 0.20 * k))
    # he will not fall. One hand goes out for the back that is turned to him
    b.key(tx + 0.62, pel=(-0.02 * k, 0.88, zk - 0.18 * k), hips=(8, 0, 0), spine=(12, 0, 0), chest=(8, 0, 0), neck=(-4, 0, 0), head=(-4, 0, 0))
    b.key(t2 - 0.10, pel=(-0.02 * k, 0.92, zk - 0.22 * k), hips=(4, -8, 0), spine=(6, -6, 0), chest=(2, -6, 0), neck=(-8, 0, 0), head=(-6, 6, 0), RH=(-0.22, 0.54, 0.48), LH=(0.16, 0.10, 0.22), openR=1.0)
    b.hold(t2 + b.lead)
    b.key(t2 + 0.12, "snap", hips=(-10, 0, 0), spine=(-14, 8, 0), chest=(-16, 8, 0), neck=(-18, 0, 0), head=(-28, 0, 0), RH=(-0.50, 0.50, 0.26), LH=(0.44, 0.34, 0.26), pel=(-0.02 * k, 0.90, zk - 0.14 * k))
    b.step(t2 + 0.06, t2 + 0.28, "R", 0.14 * k, zk + 0.52 * k, 160, h=0.03)
    te = fall_back(b, t2 + 0.22, 0.0, zk + 0.92 * k, 180, 0.72, head=-24)
    b.key(0, breath=1.0)
    b.key(t2, breath=1.0)
    b.key(t2 + 0.1, breath=0.0)
    b.other = a
    b.solve()
    # -- Ivo --------------------------------------------------------------------------------------------------------------
    pc = b.wpt(u, tp)
    xh, zh = pc[0] - 0.12, pc[2] - 0.86
    a.pose(0.0, {}, at=(xh, zh - 0.12), yaw=0)
    a.key(0.0, armL=0, LH=(0.24, -0.10, 0.14), WL=(6, 74, 0), LP=(0.7, -1.0, -0.4))
    a.hold(tp - 0.36)
    a.key(tp, "in", pel=(xh, 0.86, zh), hips=(6, -18, 0), spine=(6, -6, 0), chest=(0, -6, 0), RH=(-0.10, 0.40, 0.42), W=(26, -34, 0), RP=(-0.8, -1.0, -0.2))
    a.touch(tp, 0.52, lambda t: b.wpt(u, t), before=0.18, after=0.14, hard=0.10, name="sabre on weapon", tol=0.05)
    # round the weapon and out with it
    a.key(tp + 0.14, W=(6, -6, 0), RH=(-0.12, 0.34, 0.44))
    a.key(tp + 0.28, W=(-34, 6, 0), RH=(-0.20, 0.32, 0.42), pel=(xh, 0.83, zh + 0.06))
    a.key(to, "in", W=(-58, -40, 0), RH=(-0.34, 0.44, 0.36), hips=(0, -26, 0))
    a.key(to + 0.14, "out", W=(-70, -74, 0), RH=(-0.46, 0.60, 0.24), hips=(-4, -34, 0), spine=(-2, -10, 0), pel=(xh, 0.90, zh))
    a.step(tp - 0.20, tp, "L", xh + 0.14, zh + 0.20, -14, h=0.04)
    # the revolver from the hip
    knee = lambda t: b.pt("shin_L", (0.0, 0.02, 0.07), t)
    a.key(t1 - 0.24, LH=(0.22, 0.02, 0.24), LP=(0.8, -1.0, -0.4))
    a.key(t1, LH=(0.16, 0.20, 0.46), W=(-60, -20, 0), RH=(-0.46, 0.26, 0.10), hips=(2, -30, 0), spine=(2, -8, 0), chest=(0, -6, 0))
    kick = lambda t, t0: 0.34 * math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
    a.aim_left(t1 - 0.16, t1 + 0.30, lambda t: knee(min(t, t1)) + v3(0, kick(t, t1) * 1.6, 0), a=0.14, b=0.30)
    a.key(t1 + 0.07, "out", LH=(0.17, 0.26, 0.40))
    a.key(t1 + 0.30, LH=(0.16, 0.20, 0.42))
    a.key(t1 + 0.64, LH=(0.24, -0.08, 0.16), W=(-30, 34, 0), RH=(-0.42, 0.02, 0.18), hips=(0, -16, 0), pel=(xh, 0.93, zh))
    # he waits for him, sabre low, then one step and all of the blade
    hit = lambda t: b.pt("chest", (0.02, 0.02, 0.135), t)
    zs = hit(ts)[2] - 1.02 - 0.50
    a.step(tk + 0.10, tk + 0.40, "R", xh - 0.10, zs - 0.44, -30, h=0.06)
    a.step(tk + 0.36, tk + 0.62, "L", xh + 0.10, zs - 0.02, -10, h=0.06)
    a.key(tk + 0.60, pel=(xh, 0.92, zs - 0.20), W=(-14, 30, 0), RH=(-0.36, 0.04, 0.16))
    a.key(tl + 0.02, "smooth", pel=(xh, 0.86, zs - 0.20), hips=(4, -34, 0), spine=(6, -10, 0), chest=(2, -8, 0), W=(6, 4, 0), RH=(-0.34, 0.20, -0.02), RP=(-0.8, -0.8, -0.8), LH=(0.30, 0.00, 0.10))
    a.step(tl + 0.02, ts + 0.04, "L", xh + 0.08, zs + 0.66, -6, h=0.05)
    dirn = normalize(v3(0.06, 0.10, 1.0))
    a.key(ts, "in", pel=(xh, 0.80, zs), hips=(10, 6, 0), spine=(10, 6, 0), chest=(4, 6, 0), W=(3.4, -5.7, 0), RH=(-0.06, 0.38, 0.50), LH=(0.34, 0.06, -0.12), LP=(0.8, -0.6, -0.8))
    a.touch(ts, 1.02, hit, before=0.09, after=0.2, name="the thrust", tol=0.04)
    deep = 0.52

    def stuck(t):
        s = min(1.0, (t - ts) / 0.10)
        o = sstep((t - tx) / 0.27)
        return hit(min(t, tx)) + dirn * (deep * (1 - (1 - s) ** 3) * (1 - o) - 0.12 * o - 1.02), look_matrix(dirn)
    a.pin_weapon(ts, tx + 0.27, stuck, a=0.02, b=0.16)
    near = lambda t: (xh, 0.83, hit(t)[2] - 0.98)
    a.key(ts + 0.13, "out", pel=near(ts + 0.13))
    a.key(ts + 0.45, pel=near(ts + 0.45), hips=(6, 0, 0), spine=(6, 0, 0), chest=(2, 0, 0), RH=(-0.10, 0.36, 0.44))
    a.step(ts + 0.08, ts + 0.34, "R", xh - 0.16, zs + 0.16, -34, h=0.03)
    a.key(tx + 0.07, pel=near(tx), hips=(6, 0, 0), spine=(6, 0, 0))
    a.key(tx + 0.31, "smooth", pel=(xh, 0.92, zs - 0.02), hips=(0, -14, 0), spine=(0, -6, 0), chest=(0, -4, 0), W=(-10, 6, 0), RH=(-0.34, 0.26, 0.24), LH=(0.30, -0.06, 0.10))
    a.step(tx + 0.03, tx + 0.28, "L", xh + 0.10, zs + 0.12, -10, h=0.05)
    # he turns his back on him and stands
    a.key(tx + 0.32, yaw=0)
    a.key(tx + 0.76, "smooth", yaw=180)
    ze = b.pt("hips", (0, 0, 0), t2 - 0.1)[2] - 1.22
    a.step(tx + 0.29, tx + 0.47, "R", xh + 0.04, ze - 0.02, 70, h=0.06)
    a.step(tx + 0.44, tx + 0.66, "L", xh - 0.12, ze - 0.12, 172, h=0.06)
    a.step(tx + 0.64, tx + 0.86, "R", xh + 0.13, ze + 0.06, 200, h=0.06)
    a.key(tx + 0.86, pel=(xh, 0.965, ze), hips=(0, 6, 0), spine=(2, 0, 0), chest=(-2, 0, 0), W=(-30, 48, 0), RH=(-0.38, -0.06, 0.10), RP=(-0.7, -1.0, -0.4), neck=(0, 0, 0), head=(4, 0, 0))
    a.key(tx + 0.78, LH=(0.30, -0.02, 0.10), LP=(0.7, -1.0, -0.2))
    # over the left shoulder, without a look
    a.key(t2 - 0.12, "smooth", LH=(0.24, 0.52, 0.04), LP=(0.7, 0.2, 1.0))
    a.key(t2, LH=(0.23, 0.55, 0.02))
    a.aim_left(t2 - 0.14, t2 + 0.34, lambda t: b.pt("chest", (0.0, 0.10, 0.12), min(t, t2)) + v3(0, kick(t, t2) * 1.8, 0), a=0.18, b=0.26)
    a.key(t2 + 0.06, "out", LH=(0.24, 0.58, 0.10))
    a.key(t2 + 0.36, LH=(0.25, 0.50, 0.12))
    # the smoke hangs, he puts it away
    a.key(t2 + 0.74, LH=(0.25, -0.02, 0.10), WL=(4, 80, 0), LP=(0.7, -1.0, -0.5))
    a.item(t2 + 0.86, "weapon_L", False)
    a.key(t2 + 1.02, LH=(0.24, -0.10, 0.04))
    a.hold(t2 + 0.62, "pel", "hips")
    walk(a, t2 + 0.66, ze - 0.12, 180, "R", x=xh, sway=0.7)
    a.look_at(0.0, ts, lambda t: b.pt("head", (0, 0.05, 0), t), b=0.2)
    a.look_at(ts + 0.2, tx + 0.1, lambda t: b.pt("head", (0, 0.05, 0), t), a=0.2, b=0.25)
    b.look_at(ts + 0.3, tx - 0.1, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.2, b=0.2)
    return a, b, dict(parry=tp, disarm=to, stick=to + 0.76, shot1=t1, down=tk, blow=ts, pull=tx, shot2=t2, thud=te)


# ---------------------------------------------------------------------------------------------------------------------------
# Officers and duelists: over in a breath
# ---------------------------------------------------------------------------------------------------------------------------

def _mini(hero, victim, T, tp=0.47, swing=True):
    a, b = Act(rig(hero), T), Act(rig(victim), T, breath=1.8)
    b.other = a
    if swing:
        last_blow(b, tp)
    return a, b, b.rig.k


def mara_mini1(victim):
    """The butt in the stomach, then the blade from below in passing."""
    tp = fr(0.47)
    a, b, k = _mini("hero", victim, 2.7, tp)
    tb, tc = fr(tp + 0.26), fr(tp + 0.70)
    b.key(tp + 0.10, W=(-60, 0, 0), RH=(-0.18, 0.44, 0.46))
    b.key(tb, pel=(0.02, 0.86, -0.36 * k), W=(-96, 0, 0), RH=(-0.40, 0.40, 0.30), hips=(4, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0))
    b.hold(tb + b.lead)
    b.key(tb + 0.13, "snap", pel=(0.02, 0.84, -0.20 * k), hips=(34, 0, 0), spine=(34, 0, 0), chest=(18, 0, 0), neck=(-4, 0, 0), head=(-10, 0, 0), LH=(0.10, 0.10, 0.36), W=(-70, 40, 0), RH=(-0.40, 0.02, 0.36))
    b.step(tb + 0.06, tb + 0.24, "L", -0.16, -0.20 * k, 180, h=0.03)
    b.key(tc - 0.08, pel=(0.02, 0.88, -0.14 * k), hips=(18, 0, 0), spine=(22, 0, 0), chest=(10, 0, 0), head=(-4, 0, 0), RH=(-0.38, 0.02, 0.24))
    b.hold(tc + b.lead)
    b.key(tc + 0.13, "snap", hips=(-12, 26, 0), spine=(-16, 22, 0), chest=(-16, 20, 0), neck=(-16, 0, 0), head=(-26, 20, 0), LH=(0.50, 0.40, 0.10), RH=(-0.46, 0.50, 0.10), yaw=196, pel=(0.04, 0.92, -0.08 * k))
    b.step(tc + 0.06, tc + 0.24, "R", 0.18, 0.34, 230, h=0.05)
    b.key(tc + 0.36, yaw=262, hips=(-6, 0, 0), spine=(4, 0, 0), chest=(6, 0, 0), neck=(6, 0, 0), head=(6, 0, 0), pel=(0.06, 0.86, 0.02))
    b.step(tc + 0.22, tc + 0.40, "L", 0.10, -0.24, 262, h=0.05)
    drop_weapon(b, tc + 0.20, (0.80, 0.04, 0.10), look_matrix((0.9, 0.0, 0.5)), tc + 0.56, up=0.4, spin=200)
    te = fall_back(b, tc + 0.40, 0.62, 0.12, 262, 0.58, head=-20)
    b.solve()
    pc, belly = b.wpt(0.5, tp), lambda t: b.pt("spine", (0.0, 0.05, 0.135), t)
    cut = lambda t: b.pt("chest", (0.02, 0.02, 0.13), t)
    xh, zh = pc[0] - 0.26, pc[2] - 0.44
    a.pose(0.0, {}, at=(xh, zh - 0.10), yaw=0)
    a.key(tp - 0.30, W=(16, -52, 0))
    a.key(tp - 0.18, W=(30, -50, 0))
    a.key(tp, "in", pel=(xh, 0.88, zh), hips=(-2, 4, 0), spine=(-4, 0, 0), chest=(-4, 6, 0), RH=(-0.24, 0.24, 0.34), W=(66, -36, 0), shaft=(1, 0.60), RP=(-1.0, -0.6, 0))
    a.touch(tp, 0.30, lambda t: b.wpt(0.5, t), before=0.16, after=0.10, name="parry")
    a.step(tp - 0.24, tp - 0.02, "L", xh + 0.12, zh + 0.22, -10, h=0.04)
    # round goes the shaft: the butt comes forward
    a.key(tb, "in", pel=(xh + 0.02, 0.84, belly(tb)[2] - 0.86), hips=(8, 26, 0), spine=(8, 12, 0), chest=(4, 8, 0), RH=(-0.10, 0.12, 0.10), W=(166, -8, 0), shaft=(1, 0.52), RP=(-1.0, -0.4, -0.4))
    a.touch(tb, -0.92, belly, before=0.12, after=0.10, name="butt in the stomach", tol=0.05)
    a.step(tp + 0.04, tb, "R", xh - 0.10, belly(tb)[2] - 0.62, 20, h=0.05)
    # a step back, the blade drops behind her and comes up through him
    zc = cut(tc)[2] - 1.66
    a.key(tb + 0.16, W=(212, 26, 0), RH=(-0.28, 0.06, 0.04), hips=(8, -20, 0), spine=(8, -10, 0), shaft=(1, 0.50), pel=(xh * 0.5 - 0.10, 0.86, (belly(tb)[2] - 0.86 + zc) / 2))
    a.key(tc - 0.12, W=(284, 36, 0), RH=(-0.32, -0.04, 0.14), hips=(14, -24, 0), spine=(12, -10, 0), chest=(4, -6, 0), pel=(-0.14, 0.76, zc - 0.44), shaft=(1, 0.44))
    a.step(tb + 0.05, tb + 0.24, "R", -0.24, zc - 0.84, -34, h=0.05)
    a.step(tb + 0.20, tb + 0.36, "L", 0.02, zc - 0.10, -8, h=0.05)
    a.key(tc, "lin", W=(366, 2, 0), RH=(-0.06, 0.18, 0.42), hips=(4, 6, 0), spine=(4, 6, 0), chest=(0, 6, 0), pel=(-0.10, 0.88, zc - 0.38))
    a.touch(tc, 1.70, cut, before=0.09, after=0.09, name="the cut", tol=0.05)
    a.key(tc + 0.13, "out", W=(428, -50, 0), RH=(0.06, 0.56, 0.30), hips=(-6, 30, 0), spine=(-6, 14, 0), chest=(-6, 10, 0), pel=(-0.06, 0.96, zc - 0.22))
    a.step(tc - 0.02, tc + 0.20, "R", -0.20, zc + 0.12, -20, h=0.06)
    a.key(tc + 0.44, W=(452, -36, 0), RH=(0.00, 0.44, 0.34), hips=(4, 14, 0), spine=(4, 6, 0), pel=(-0.08, 0.84, zc - 0.10))
    a.hold(tc + 0.86)
    a.key(2.7, pel=(-0.08, 0.94, zc - 0.10), W=(364, -22, 0), RH=(-0.36, 0.09, 0.10), hips=(0, -16, 0), spine=(6, -6, 0), chest=(0, -6, 0), shaft=(1, 0.58))
    a.look_at(0.0, tc, lambda t: b.pt("chest", (0, 0.1, 0), t), b=0.12)
    return a, b, dict(parry=tp, gut=tb, blow=tc, thud=te)


def mara_mini2(victim):
    """Hooks the leg from under him and pins him to the ground."""
    T = 2.8
    a, b, k = _mini("hero", victim, T, 0.47)
    th = fr(0.56)
    tg, ti = fr(th + 0.44), fr(th + 0.96)
    tx = fr(ti + 0.48)
    b.key(0.50, W=(-10, 34, 0), RH=(0.10, 0.20, 0.52), hips=(20, 16, 0), spine=(18, 12, 0), pel=(0.02, 0.80, -0.42))
    b.hold(th + b.lead)
    b.key(th + 0.12, "out", fL=(-0.10, -1.02, 176), liftL=(0.50, -30, 0), hips=(-20, 6, 0), spine=(-4, 4, 0), chest=(4, 0, 0), neck=(10, 0, 0), head=(6, 0, 0), pel=(0.02, 0.84, -0.30), LH=(0.52, 0.42, 0.20), RH=(-0.50, 0.50, 0.24), W=(-60, -40, 0))
    z1 = 0.26
    b.key(tg - 0.10, "in", pel=(0.02, 0.46, z1 - 0.10), hips=(-66, 0, 0), legL=1, legR=1, thL=(-70, 0, 8), shL=(40, 0, 0), foL=(10, 0, 0), thR=(-46, 0, -8), shR=(64, 0, 0), foR=(20, 0, 0),
          spine=(10, 0, 0), chest=(10, 0, 0), neck=(18, 0, 0), head=(16, 0, 0))
    lie_back(b, tg, 0.02, z1, 180, head=0, thL=(-64, 0, 9), shL=(40, 0, 0), thR=(-44, 0, -8), shR=(44, 0, 0), RH=(-0.60, 0.02, -0.40), W=(-70, -2, 0))
    b.key(tg + 0.09, "out", pel=(0.02, 0.18, z1 + 0.04), hips=(-82, 0, 0), neck=(-4, 0, 0), head=(-10, 0, 0))
    lie_back(b, tg + 0.24, 0.02, z1 + 0.04, 180, head=0, RH=(-0.60, -0.05, -0.40), W=(-70, 0, 0), thL=(-30, 0, 9), shL=(56, 0, 0))
    b.key(ti - 0.10, neck=(24, 0, 0), head=(22, 0, 0), LH=(0.18, 0.50, -0.26), chest=(8, 0, 0))
    b.hold(ti + 0.01)
    b.key(ti + 0.10, "snap", spine=(10, 0, 0), chest=(14, 0, 0), neck=(16, 0, 0), head=(18, 0, 0), LH=(0.30, 0.40, -0.20), thL=(-52, 0, 9), shL=(60, 0, 0), thR=(-30, 0, -8), shR=(40, 0, 0))
    lie_back(b, ti + 0.42, 0.02, z1 + 0.04, 180, head=30, RH=(-0.60, -0.05, -0.40), W=(-70, 0, 0))
    b.solve()
    leg = lambda t: b.pt("shin_L", (0.0, -0.08, -0.05), t)
    q = leg(th)
    xh, zh = 0.22, q[2] - 1.62
    a.pose(0.0, {}, at=(xh, zh - 0.20), yaw=0)
    a.key(th - 0.22, pel=(xh, 0.86, zh - 0.10), hips=(6, -30, 0), W=(-56, 16, 0), RH=(-0.34, 0.06, 0.12), shaft=(1, 0.5))
    a.key(th, "in", pel=(xh, 0.76, zh), hips=(16, 2, 0), spine=(16, 4, 0), chest=(4, 4, 0), W=(-12, 20, 0), RH=(-0.10, 0.06, 0.40), shaft=(1, 0.38))
    a.touch(th, 1.36, leg, before=0.12, after=0.10, name="hook", tol=0.05)
    a.step(th - 0.24, th - 0.04, "L", xh + 0.12, zh + 0.36, -8, h=0.05)
    a.key(th + 0.12, "out", pel=(xh, 0.86, zh - 0.18), W=(30, -10, 0), RH=(-0.16, 0.24, 0.22), hips=(-6, 24, 0), spine=(-2, 10, 0))
    # once round over her head, and down
    chest = aim(b, "throat")
    c = chest(ti)
    pit, ch = 62.0, 0.86
    d = normalize(v3(0, -math.sin(rad(pit)), math.cos(rad(pit))))
    g = c - d * (2.04 - ch)
    a.key(th + 0.16, choke=0.0)
    a.key(ti - 0.14, choke=ch, shaft=(1, -0.42))
    a.key(th + 0.30, shaft=(1, 0.42))
    a.key(th + 0.36, W=(150, -30, 0), RH=(-0.10, 0.62, 0.12), pel=(xh * 0.6, 0.94, g[2] - 0.90), RP=(-1.0, -0.2, 0.0))
    a.key(ti - 0.20, W=(330, -26, 0), RH=(-0.14, 0.78, 0.10), hips=(-6, -8, 0), spine=(-10, 0, 0), chest=(-8, 0, 0), pel=(0.02, 0.98, g[2] - 0.52))
    a.step(th + 0.14, th + 0.36, "R", 0.0, g[2] - 0.76, -14, h=0.06)
    a.step(th + 0.38, th + 0.60, "L", 0.16, g[2] - 0.30, 0, h=0.08)
    a.step(ti - 0.30, ti - 0.06, "R", -0.24, g[2] - 0.44, -24, h=0.06)
    a.key(ti, "in", W=(360, pit, 0), RH=(-0.04, 0.26, 0.44), hips=(12, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), pel=(0.02, 0.84, g[2] - 0.42))
    a.touch(ti, 2.04, chest, before=0.09, after=0.1, name="pinned", tol=0.04)
    deep = 0.30

    def stuck(t):
        o = sstep((t - tx) / 0.18)
        x = deep * (1 - (1 - min(1.0, (t - ti) / 0.07)) ** 3) * (1 - o) - 0.12 * o
        return chest(min(t, tx)) + d * (x - 2.04 + a.at("choke", t)[0]), look_matrix(d)
    a.pin_weapon(ti, tx + 0.18, stuck, a=0.02, b=0.16)
    a.key(ti + 0.09, "out", pel=(0.02, 0.70, g[2] - 0.34), hips=(20, 0, 0), spine=(22, 0, 0))
    a.key(tx - 0.03, pel=(0.02, 0.74, g[2] - 0.34))
    a.key(tx + 0.18, "smooth", pel=(0.0, 0.92, g[2] - 0.46), hips=(2, -8, 0), spine=(4, 0, 0), chest=(0, 0, 0))
    a.key(tx + 0.22, choke=ch, shaft=(1, -0.42))
    a.key(T, W=(364, -20, 0), RH=(-0.36, 0.08, 0.10), hips=(0, -16, 0), spine=(6, -6, 0), pel=(0.0, 0.94, g[2] - 0.46), shaft=(1, 0.56), choke=0.0, RP=(-0.55, -1.0, -0.45))
    a.look_at(0.0, tx, lambda t: b.pt("chest", (0, 0.1, 0), t), b=0.3)
    return a, b, dict(sweep=th, thud=tg, blow=ti, pull=tx)


def tomas_mini1(victim):
    """The haft across the chest, then the hammer like a bat: he flies."""
    T = 2.8
    tp = fr(0.47)
    a, b, k = _mini("tomas", victim, T, tp)
    ka = a.rig.k
    tb, tc = fr(tp + 0.20), fr(tp + 0.76)
    tg = fr(tc + 0.70)
    b.key(tp, W=(-42, -26, 0), RH=(-0.10, 0.48, 0.52))
    b.key(tp + 0.10, W=(-66, -48, 0), RH=(-0.22, 0.54, 0.40))
    b.key(tb, RH=(-0.34, 0.50, 0.34), W=(-78, -50, 0), pel=(0.02, 0.88, -0.34), hips=(6, 0, 0), spine=(6, 0, 0), chest=(2, 0, 0), LH=(0.32, 0.30, 0.30))
    b.hold(tb + b.lead)
    b.key(tb + 0.13, "snap", hips=(-8, 0, 0), spine=(-14, 0, 0), chest=(-14, 0, 0), neck=(6, 0, 0), head=(4, 0, 0), pel=(0.02, 0.88, -0.10), LH=(0.48, 0.30, 0.24), RH=(-0.50, 0.40, 0.16))
    b.step(tb + 0.05, tb + 0.22, "L", -0.16, 0.06, 176, h=0.04)
    b.step(tb + 0.20, tb + 0.38, "R", 0.18, 0.34, 160, h=0.04)
    b.key(tc - 0.10, pel=(0.02, 0.90, 0.10), hips=(6, 0, 0), spine=(10, 0, 0), chest=(6, 0, 0), neck=(0, 0, 0), head=(-4, 0, 0), LH=(0.34, 0.20, 0.30), RH=(-0.38, 0.20, 0.24), W=(-40, 10, 0))
    b.hold(tc + b.lead)
    x1, z1 = 1.55, 2.55                             # flung to the left and away
    b.path(tc + b.lead, tg, lambda u: (0.02 + (x1 - 0.02) * u, 0.90 + (0.17 - 0.90) * u + 4 * 0.62 * u * (1 - u), 0.10 + (z1 - 0.10) * u))
    b.key(tc + 0.12, "out", hips=(-10, 0, -34), spine=(4, -14, -22), chest=(4, -14, -18), neck=(0, 0, 20), head=(-8, 0, 24), armL=1, armR=1, legL=1, legR=1, uaL=(-30, 0, 70), faL=(-30, 0, 0),
          uaR=(-60, 0, -20), faR=(-40, 0, 0), thL=(-10, 0, 24), shL=(30, 0, 0), foL=(30, 0, 0), thR=(-26, 0, 6), shR=(40, 0, 0), foR=(30, 0, 0))
    b.key(tc + 0.40, yaw=300, hips=(-62, 0, -14), spine=(0, -6, -6), chest=(0, 0, 0), uaL=(-70, 0, 60), uaR=(-80, 0, -50), thL=(-40, 0, 16), shL=(50, 0, 0), thR=(-16, 0, -12), shR=(60, 0, 0))
    b.key(tc, yaw=180)
    lie_back(b, tg, x1, z1, 372, "lin", head=0, armL=1, armR=1, uaL=(-30, 0, 70), uaR=(-30, 0, -70), thL=(-48, 0, 10), shL=(40, 0, 0), thR=(-30, 0, -10), shR=(50, 0, 0))
    b.key(tg + 0.10, "out", pel=(x1 + 0.10, 0.22, z1 + 0.20), hips=(-78, 0, 8))
    lie_back(b, tg + 0.30, x1 + 0.22, z1 + 0.42, 384, head=26, armL=0.0, armR=0.0)
    throw_weapon(b, tc + 0.05, tc + 0.86, (-0.9, 0.04, 1.6), look_matrix((-0.8, 0.0, 0.6)), top=1.3, turns=2.0, axis=(1.0, 0.0, 0.4))
    b.solve()
    pc = b.wpt(0.5, tp)
    breast = lambda t: b.pt("chest", (0.0, 0.06, 0.15), t)
    ribs = lambda t: b.pt("chest", (-0.13, -0.02, 0.03), t)
    xh, zh = 0.04, breast(tb)[2] - 0.78
    a.pose(0.0, {}, at=(xh, zh - 0.36), yaw=0)
    a.key(0.0, RH=(-0.34, 0.06, 0.20), W=(60, -10, 0), armL=0, LH=(0.3, 0.1, 0.3), shaft=(1, 0.62), RP=(-0.8, -1.0, -0.3))
    a.hold(tp - 0.30)
    a.key(tp, "in", pel=(xh, 0.88, zh - 0.10), hips=(-2, -8, 0), spine=(-2, -4, 0), chest=(-2, -4, 0), RH=(-0.32, 0.46, 0.34), W=(80, -16, 0), shaft=(1, 0.64), RP=(-1.0, -0.4, 0.0), LP=(1.0, -0.4, 0.0))
    a.touch(tp, 0.34, lambda t: b.wpt(0.5, t), before=0.16, after=0.08, name="haft against the blade", tol=0.05)
    a.key(tb, "in", pel=(xh, 0.88, zh + 0.10), hips=(10, 0, 0), spine=(8, 0, 0), chest=(4, 0, 0), RH=(-0.32, 0.34, 0.48), W=(88, -6, 0))
    a.touch(tb, 0.32, breast, before=0.09, after=0.08, name="haft on the chest", tol=0.06)
    a.step(tp - 0.02, tb + 0.01, "L", xh + 0.16, zh + 0.36, -10, h=0.05)
    # like a bat
    c = ribs(tc)
    zs = c[2] - 1.60
    a.key(tb + 0.12, shaft=(1, 0.60))
    a.key(tb + 0.20, shaft=(0, -0.36))
    a.key(tb + 0.30, shaft=(1, -0.36))
    a.key(tc - 0.24, "smooth", W=(-168, -34, 0), RH=(-0.34, 0.44, -0.02), pel=(xh - 0.10, 0.86, zs - 0.10), hips=(2, -54, 0), spine=(2, -20, 0), chest=(0, -16, 0), RP=(-1.0, -0.4, -0.4), LP=(0.6, -1.0, 0.2))
    a.step(tb + 0.10, tb + 0.28, "R", xh - 0.16, zs - 0.40, -70, h=0.04)
    a.step(tc - 0.26, tc - 0.08, "L", xh + 0.04, zs + 0.36, -20, h=0.05)
    a.key(tc - 0.09, "in", W=(-94, -4, 0), RH=(-0.36, 0.30, 0.22), hips=(6, -14, 0), spine=(4, -8, 0), chest=(0, -8, 0), pel=(xh, 0.84, zs))
    a.key(tc, "lin", W=(-8, -4, 0), RH=(-0.02, 0.26, 0.46), hips=(6, 14, 0), spine=(4, 6, 0), chest=(0, 6, 0), pel=(xh, 0.86, zs + 0.06))
    a.touch(tc, 1.375, lambda t: ribs(t) + v3(-0.06, 0, -0.08), before=0.08, after=0.10, name="home run", tol=0.05)
    a.key(tc + 0.14, "out", W=(110, -24, 0), RH=(0.20, 0.42, 0.24), hips=(0, 52, 0), spine=(0, 18, 0), chest=(0, 14, 0), pel=(xh + 0.02, 0.90, zs + 0.10))
    a.step(tc + 0.04, tc + 0.26, "R", xh - 0.20, zs - 0.14, 12, h=0.05)
    a.key(tc + 0.40, W=(150, -44, 0), RH=(0.18, 0.50, 0.12))
    a.hold(tc + 0.90)
    a.key(T, "smooth", W=(8, -152, 0), RH=(-0.17, 0.24, 0.22), hips=(0, 0, 0), spine=(4, 0, 0), chest=(-2, 0, 0), pel=(xh, 0.94, zs + 0.06), shaft=(0, -0.36), LH=(0.30, -0.06, 0.12), LP=(0.6, -1.0, -0.4), RP=(-0.8, -1.0, -0.2))
    a.look_at(0.0, T, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    return a, b, dict(parry=tp, gut=tb, blow=tc, thud=tg)


def tomas_mini2(victim):
    """By the collar, up, down on the ground, and the hammer after him."""
    T = 2.8
    a, b, k = _mini("tomas", victim, T, 0.47)
    ka = a.rig.k
    tg = fr(0.52)                                   # the hand on the collar
    tu, td = fr(tg + 0.42), fr(tg + 0.70)           # up, and down on the back
    ts = fr(td + 0.52)
    zf = -0.36
    b.key(0.47, W=(-88, -20, 0), RH=(-0.36, 0.40, 0.34), pel=(0.02, 0.86, -0.38), LH=(0.34, 0.20, 0.20))      # (the blow goes wide)
    b.key(tg + 0.08, "out", hips=(-4, 0, 0), spine=(-6, 0, 0), chest=(-6, 0, 0), neck=(12, 0, 0), head=(12, 0, 0), pel=(0.02, 0.88, -0.32))
    b.key(tg + 0.12, legL=0, legR=0)
    b.key(tu, "smooth", pel=(0.0, 1.10, zf), hips=(-6, 0, 0), spine=(-2, 0, 0), chest=(-4, 0, 0), neck=(8, 0, 0), head=(6, 0, 0), legL=1, legR=1, thL=(-24, 0, 10), shL=(44, 0, 0), foL=(34, 0, 0),
          thR=(8, 0, -10), shR=(30, 0, 0), foR=(38, 0, 0), RH=(-0.46, 0.30, 0.10), W=(-80, 10, 0))
    b.pin_hand("L", tg + 0.20, tu + 0.10, lambda t: (a.pt("forearm_L", (0, -0.16, 0), t), a.ax("forearm_L", (0, 1, 0), t)), a=0.14, b=0.12)
    z1 = zf + 0.62
    b.key(td - 0.08, "in", pel=(0.02, 0.60, z1 - 0.12), hips=(-70, 0, 0), spine=(6, 0, 0), chest=(6, 0, 0), neck=(20, 0, 0), head=(18, 0, 0), thL=(-66, 0, 10), shL=(50, 0, 0), thR=(-40, 0, -10), shR=(60, 0, 0),
          RH=(-0.54, 0.24, 0.0), LH=(0.40, 0.30, 0.0))
    lie_back(b, td, 0.02, z1, 180, "lin", head=0, thL=(-66, 0, 10), shL=(46, 0, 0), thR=(-48, 0, -8), shR=(50, 0, 0))
    b.key(td + 0.09, "out", pel=(0.02, 0.20, z1 + 0.04), hips=(-82, 0, 0), neck=(-8, 0, 0), head=(-14, 0, 0))
    lie_back(b, td + 0.24, 0.02, z1 + 0.04, 180, head=0, thL=(-30, 0, 9), shL=(56, 0, 0))
    b.key(ts - 0.08, neck=(24, 0, 0), head=(20, 0, 0), chest=(8, 0, 0), LH=(0.16, 0.50, -0.24))
    b.hold(ts + 0.01)
    b.key(ts + 0.08, "snap", pel=(0.02, 0.105, z1 + 0.04), spine=(14, 0, 0), chest=(18, 0, 0), neck=(18, 0, 0), head=(22, 0, 0), LH=(0.40, 0.40, -0.12), RH=(-0.48, 0.30, -0.30), thL=(-62, 0, 12), shL=(50, 0, 0),
          thR=(-46, 0, -10), shR=(36, 0, 0))
    lie_back(b, ts + 0.42, 0.02, z1 + 0.04, 180, head=32)
    throw_weapon(b, td - 0.10, td + 0.34, (0.85, 0.04, 0.5), look_matrix((0.7, 0.0, 0.7)), top=0.35, turns=1.0, axis=(0.6, 0, 1.0))
    b.solve()
    collar = lambda t: b.pt("chest", (0.03, 0.15, 0.17), t)
    xh = -0.10
    zh = collar(tg)[2] - 0.62
    a.pose(0.0, {}, at=(xh, zh - 0.34), yaw=0)
    low = (-164, 32, 0)
    a.key(0.0, RH=(-0.30, 0.02, 0.06), W=low, armL=0, LH=(0.26, 0.04, 0.20), shaft=(0, -0.34), RP=(-0.6, -1.0, -0.6))
    a.hold(tg - 0.30)
    a.step(tg - 0.32, tg - 0.02, "L", xh + 0.14, zh + 0.26, -6, h=0.06)
    a.key(tg, "in", pel=(xh, 0.88, zh), hips=(8, -24, 0), spine=(8, -10, 0), chest=(2, -10, 0), LH=(0.18, 0.40, 0.52), LP=(1.0, -0.7, 0.2), openL=0.2)
    ax = lambda t: b.ax("chest", (0.9, 0.35, 0), t)
    a.pin_hand("L", tg, td - 0.24, lambda t: (collar(t), ax(t)), a=0.16, b=0.16, name="the collar", tol=0.05)
    a.step(tg + 0.06, tg + 0.28, "R", xh - 0.22, zh - 0.22, -30, h=0.04)
    a.key(tu, "smooth", pel=(xh, 0.97, zf - 0.56), hips=(-8, -8, 0), spine=(-8, -4, 0), chest=(-6, -4, 0), LP=(1.0, -0.6, 0.0))
    a.key(td, "in", pel=(xh, 0.66, z1 - 0.62), hips=(34, 14, 0), spine=(30, 8, 0), chest=(12, 6, 0), neck=(-14, 0, 0), head=(-14, 0, 0))
    a.step(tu - 0.02, td - 0.04, "L", xh + 0.22, z1 - 0.44, -6, h=0.05)
    a.step(tu + 0.06, td + 0.10, "R", xh - 0.20, z1 - 0.96, -36, h=0.04)
    # the hammer comes round on one arm and falls on his face
    face = aim(b, "face")
    chest = lambda t: face(t) + v3(0, 0.105, 0)
    ch = 0.24
    a.key(td - 0.10, choke=0.0, RH=(-0.32, 0.06, -0.04), W=low)
    a.key(ts - 0.22, choke=ch)
    a.key(td + 0.14, LH=(0.36, 0.10, 0.26), pel=(xh, 0.80, z1 - 0.62), hips=(10, -20, 0), spine=(12, -12, 0), chest=(2, -8, 0), W=(-180, 20, 0), RH=(-0.40, 0.10, -0.04))
    a.key(ts - 0.18, "smooth", W=(-188, -52, 0), RH=(-0.34, 0.72, -0.06), pel=(xh, 0.96, z1 - 0.60), hips=(-6, -22, 0), spine=(-10, -10, 0), chest=(-8, -8, 0), RP=(-1.0, 0.0, 0.0), LH=(0.42, 0.24, 0.30))
    a.key(ts - 0.07, "in", W=(-184, -110, 0), RH=(-0.26, 0.74, 0.26))
    a.key(ts, "lin", W=(-180, -192, 0), RH=(-0.06, 0.02, 0.56), pel=(xh, 0.72, z1 - 0.50), hips=(30, 4, 0), spine=(26, 4, 0), chest=(12, 4, 0), LH=(0.44, 0.06, -0.02), RP=(-0.8, -0.8, -0.2))
    a.touch(ts, 1.375, chest, before=0.07, after=0.3, hard=0.34, name="the hammer falls", tol=0.05)
    a.key(ts + 0.09, "out", pel=(xh, 0.64, z1 - 0.50))
    a.key(ts + 0.40, pel=(xh, 0.70, z1 - 0.52), W=(-180, -192, 0), RH=(-0.06, 0.02, 0.56), choke=ch)
    a.key(ts + 0.70, W=(-184, -110, 0), RH=(-0.24, 0.40, 0.36), pel=(xh, 0.88, z1 - 0.60), hips=(4, -8, 0), spine=(6, -6, 0), chest=(0, -6, 0), choke=ch * 0.6)
    a.key(T, W=(-176, -28, 0), RH=(-0.20, 0.34, 0.24), choke=0.1, hips=(0, -8, 0), spine=(6, -4, 0), chest=(0, -4, 0), pel=(xh, 0.94, z1 - 0.64), LH=(0.32, -0.06, 0.14), LP=(0.6, -1.0, -0.4), RP=(-0.8, -1.0, -0.2))
    a.look_at(0.0, T, lambda t: b.pt("head", (0, 0.0, 0), t), w=0.9)
    return a, b, dict(catch=tg, thud=td, blow=ts)


def vesna_mini1(victim):
    """One blade stops his, the other opens him in passing, both cross on his back."""
    T = 2.7
    tp = fr(0.47)
    a, b, k = _mini("vesna", victim, T, tp)
    t1, t2 = fr(tp + 0.23), fr(tp + 0.66)
    b.key(tp, W=(-34, -30, 0), RH=(-0.08, 0.46, 0.52))
    b.key(tp + 0.12, W=(-46, -34, 0), RH=(-0.16, 0.50, 0.46))
    b.hold(t1 + b.lead, "pel", "hips", "spine", "chest")
    b.key(t1 + 0.12, "snap", hips=(30, -8, 0), spine=(30, -4, 0), chest=(14, 0, 0), neck=(-6, 0, 0), head=(-6, 0, 0), pel=(0.0, 0.84, -0.30), LH=(-0.02, 0.10, 0.28), LP=(1.0, -0.6, 0.2),
          RH=(-0.42, 0.16, 0.34), W=(-50, 30, 0))
    b.step(t1 + 0.10, t1 + 0.30, "L", -0.14, -0.34, 182, h=0.03)
    b.key(t2 - 0.08, pel=(0.0, 0.88, -0.20), hips=(16, 0, 0), spine=(18, 0, 0), chest=(8, 0, 0))
    b.hold(t2 + b.lead)
    b.key(t2 + 0.13, "snap", hips=(6, 0, 0), spine=(-16, 0, 0), chest=(-20, 0, 0), neck=(-18, 0, 0), head=(-28, 0, 0), LH=(0.46, 0.24, 0.02), RH=(-0.48, 0.24, 0.0), W=(-60, 20, 0), LP=(0.8, -0.6, -0.8), RP=(-0.8, -0.6, -0.8),
          pel=(0.0, 0.86, -0.30))
    drop_weapon(b, t2 + 0.20, (0.60, 0.04, -0.70), look_matrix((0.5, 0.0, -1.0)), t2 + 0.56, spin=120)
    zk = -0.46
    knees(b, t2 + 0.46, 0.0, zk, 180, h=0.53, e="in", hips=(8, 0, 0), spine=(2, 0, 0), chest=(-4, 0, 0), neck=(-4, 0, 0), head=(-8, 0, 0), LH=(0.36, -0.10, 0.16), RH=(-0.36, -0.08, 0.14))
    b.key(t2 + 0.54, "out", pel=(0.0, 0.49, b.at("pel", t2 + 0.46)[2]), spine=(12, 0, 0), chest=(8, 0, 0), head=(10, 0, 0))
    te = fall_prone(b, t2 + 0.70, 0.02, zk - 0.36, 180, 0.52, turn=48)
    b.solve()
    belly = lambda t: b.pt("spine", (-0.06, 0.05, 0.12), t)
    pc = b.wpt(0.5, tp)
    xs = 0.44
    a.pose(0.0, {}, at=(pc[0] + 0.10, pc[2] - 1.10), yaw=0)
    a.key(0.0, armL=0, armR=0)
    a.key(tp - 0.24, RH=(-0.44, 0.10, 0.06), W=(-60, 20, 0), LH=(0.34, 0.26, 0.24), WL=(-10, -50, 0))
    a.key(tp, "in", pel=(pc[0] + 0.12, 0.86, pc[2] - 0.52), hips=(8, -22, 0), spine=(8, -8, 0), chest=(0, -8, 0), LH=(0.18, 0.54, 0.34), WL=(-70, -14, 0), LP=(1.0, -0.4, 0.2))
    a.touch(tp, 0.34, lambda t: b.wpt(0.5, t), before=0.16, after=0.16, bone="weapon_L", name="block", tol=0.05)
    a.step(tp - 0.26, tp - 0.03, "L", pc[0] + 0.24, pc[2] - 0.30, -6, h=0.07)
    # past his side, the right blade through the middle of him
    a.key(t1 - 0.09, W=(-30, 6, 0), RH=(-0.34, 0.12, 0.30), pel=(xs, 0.76, belly(t1)[2] - 0.60), hips=(14, 0, 0), spine=(12, 4, 0))
    a.key(t1, "lin", W=(-74, 2, 0), RH=(-0.36, 0.20, 0.22), pel=(xs, 0.76, belly(t1)[2] - 0.26), hips=(14, -16, 0), spine=(12, -8, 0))
    a.touch(t1, 0.40, belly, before=0.09, after=0.09, name="belly cut", tol=0.05)
    a.key(t1 + 0.12, "out", W=(-140, 0, 0), RH=(-0.36, 0.18, -0.10), pel=(xs, 0.76, 0.22), hips=(8, -40, 0), spine=(6, -16, 0), LH=(0.36, 0.20, 0.30), WL=(20, -20, 0))
    a.step(tp + 0.02, t1 - 0.02, "R", xs - 0.08, belly(t1)[2] - 0.10, -14, h=0.06)
    a.step(t1 - 0.02, t1 + 0.18, "L", xs + 0.02, 0.42, -60, h=0.06)
    # round behind him: both at once
    z2 = b.pt("chest", (0, 0, 0), t2)[2]
    a.key(t1 + 0.10, yaw=0)
    a.key(t2 - 0.06, "smooth", yaw=-180)
    a.step(t1 + 0.16, t1 + 0.34, "R", 0.20, z2 + 0.92, -196, h=0.06)
    a.step(t1 + 0.32, t2 - 0.02, "L", -0.14, z2 + 0.44, -176, h=0.06)
    a.key(t2 - 0.14, "smooth", pel=(0.04, 0.96, z2 + 0.86), hips=(-6, 0, 0), spine=(-8, 0, 0), chest=(-6, 0, 0), RH=(-0.46, 0.78, 0.0), W=(-150, -60, 0), LH=(0.46, 0.78, 0.0), WL=(150, -60, 0), RP=(-1.0, 0.0, -0.2), LP=(1.0, 0.0, -0.2))
    a.key(t2, "lin", pel=(0.02, 0.84, z2 + 0.70), hips=(14, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), RH=(-0.10, 0.36, 0.40), W=(14, 10, 0), LH=(0.10, 0.36, 0.40), WL=(-14, 10, 0))
    a.touch(t2, 0.44, lambda t: b.pt("chest", (0.05, 0.06, -0.12), t), before=0.09, after=0.09, name="right across the back", tol=0.05)
    a.touch(t2, 0.44, lambda t: b.pt("chest", (-0.05, 0.06, -0.12), t), before=0.09, after=0.09, bone="weapon_L", name="left across the back", tol=0.05)
    a.key(t2 + 0.13, "out", RH=(0.24, 0.02, 0.26), W=(70, 50, 0), LH=(-0.24, -0.02, 0.32), WL=(-70, 50, 0), pel=(0.02, 0.76, z2 + 0.62), hips=(24, 0, 0), spine=(22, 0, 0))
    a.hold(t2 + 0.42)
    a.key(t2 + 0.86, pel=(0.02, 0.92, z2 + 0.74), hips=(2, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), RH=(-0.40, -0.02, 0.10), W=(-34, 50, 0), LH=(0.40, -0.02, 0.10), WL=(34, 50, 0), RP=(-0.8, -0.8, -0.8), LP=(0.8, -0.8, -0.8))
    a.step(t2 + 0.50, t2 + 0.80, "L", -0.12, z2 + 0.70, -170, h=0.05)
    a.look_at(0.0, t2 + 0.5, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    return a, b, dict(parry=tp, gut=t1, blow=t2, thud=te)


def vesna_mini2(victim):
    """A run, a leap, both blades, and he goes down under her."""
    T = 2.8
    a, b, k = _mini("vesna", victim, T, 0.0, swing=False)
    tb = fr(0.72)
    beaten(b, 0.0)
    b.key(0.12, hips=(10, -6, 0), spine=(18, 0, 0))
    # he gets to his feet, the sabre comes up - too late
    b.key(0.52, "smooth", pel=(0.0, 0.92, -0.02), hips=(0, -10, 0), spine=(0, -6, 0), chest=(-4, -6, 0), neck=(0, 0, 0), head=(-6, 0, 0), RH=(-0.40, 0.46, 0.10), W=(-40, -70, 0), LH=(0.36, 0.30, 0.34), RP=(-0.8, -0.8, -0.2))
    b.step(0.10, 0.42, "R", 0.18, 0.20, 160, h=0.04)
    b.step(0.24, 0.50, "L", -0.18, -0.24, 184, h=0.04)
    b.look_at(0.1, tb, lambda s: a.pt("head", (0, 0.06, 0), s), a=0.12, b=0.05)
    b.hold(tb + b.lead)
    b.key(tb + 0.10, "snap", hips=(-12, 0, 0), spine=(-8, 0, 0), chest=(-8, 0, 0), neck=(4, 0, 0), head=(6, 0, 0), pel=(0.0, 0.90, 0.10), LH=(0.50, 0.30, 0.20), RH=(-0.52, 0.34, 0.10))
    b.step(tb + 0.04, tb + 0.18, "L", -0.16, 0.12, 180, h=0.03)
    te = fall_back(b, tb + 0.12, 0.0, 0.74, 180, 0.52, head=-22, hands=((0.52, 0.30, 0.10), (-0.54, 0.30, 0.10)))
    throw_weapon(b, tb + 0.08, tb + 0.66, (0.95, 0.04, 0.9), look_matrix((0.9, 0.0, 0.4)), top=0.5, turns=1.0, axis=(0.4, 0, 1.0))
    b.key(0, breath=1.0)
    b.key(te, breath=1.0)
    b.key(te + 0.1, breath=0.0)
    tx = fr(te + 0.46)
    b.key(tx - 0.02, chest=b.at("chest", tx - 0.02), neck=b.at("neck", tx - 0.02))
    b.key(tx + 0.08, "out", chest=(10, 0, 0), neck=(12, 0, 0))
    b.key(tx + 0.40, chest=(2, 0, 0), neck=(4, 0, 0))
    b.solve()
    right, lefts = (lambda t: b.pt("chest", (-0.11, 0.17, 0.075), t)), (lambda t: b.pt("chest", (0.11, 0.17, 0.075), t))
    c0 = b.pt("chest", (0, 0, 0), tb)
    z0 = c0[2] - 2.75
    a.pose(0.0, {}, at=(0.0, z0), yaw=0)
    a.key(0.0, pel=(0.0, 0.84, z0), hips=(20, 0, 0), spine=(12, 0, 0), chest=(4, 0, 0), neck=(-10, 0, 0), head=(-10, 0, 0), fL=(0.09, z0 + 0.30, 0), fR=(-0.09, z0 - 0.40, 0), armL=0, armR=0,
          RH=(-0.42, 0.02, -0.06), W=(-140, 20, 0), LH=(0.42, 0.02, -0.06), WL=(140, 20, 0))
    a.step(0.0, 0.20, "R", -0.08, z0 + 0.92, 0, h=0.14)
    a.step(0.18, 0.36, "L", 0.08, z0 + 1.45, 0, h=0.14)
    a.key(0.34, "lin", pel=(0.0, 0.84, z0 + 1.38))
    # off the ground
    p0 = v3(0.0, 0.84, z0 + 1.38)

    def knee_ride(t):
        """Her pelvis rides ahead of his chest, whichever way that points."""
        f = b.ax("chest", (0, 0, 1), t)
        u = b.ax("chest", (0, 1, 0), t)
        c = b.pt("chest", (0, 0, 0), t)
        return c + f * 0.37 + u * (-0.10) + v3(0, 0.16, 0) * max(0.0, 1 - f[1])
    q = knee_ride(tb)
    a.path(0.34, tb, lambda u: (0.0, p0[1] + (q[1] / 0.94 - p0[1]) * u + 4 * 0.22 * u * (1 - u), p0[2] + (q[2] - p0[2]) * u))
    a.path(tb, te + 0.10, lambda u: (lambda w: (w[0], max(w[1], 0.30) / 0.94, w[2]))(knee_ride(tb + (te + 0.10 - tb) * u)))
    a.key(0.36, legL=0, legR=0)
    a.key(0.48, legL=1, legR=1, thL=(20, 0, 8), shL=(40, 0, 0), foL=(40, 0, 0), thR=(-70, 0, -8), shR=(90, 0, 0), foR=(20, 0, 0), hips=(-10, 0, 0), spine=(-12, 0, 0), chest=(-12, 0, 0),
          RH=(-0.34, 0.84, 0.06), W=(-20, -80, 0), LH=(0.34, 0.84, 0.06), WL=(20, -80, 0), RP=(-1.0, 0.0, 0.0), LP=(1.0, 0.0, 0.0))
    a.key(tb, "in", thL=(-88, 0, 16), shL=(112, 0, 0), foL=(20, 0, 0), thR=(-88, 0, -16), shR=(112, 0, 0), foR=(20, 0, 0), hips=(14, 0, 0), spine=(14, 0, 0), chest=(8, 0, 0),
          RH=(-0.14, 0.56, 0.28), W=(-4, 66, 0), LH=(0.14, 0.56, 0.28), WL=(4, 66, 0))
    a.touch(tb, 0.58, right, before=0.09, after=0.1, name="right blade", tol=0.05)
    a.touch(tb, 0.58, lefts, before=0.09, after=0.1, bone="weapon_L", name="left blade", tol=0.05)
    deep = 0.24

    def stuck(target, sg):
        def fn(t):
            ff, uu = b.ax("chest", (0, 0, 1), t), b.ax("chest", (0, 1, 0), t)
            d = normalize(-uu * 0.55 - ff * 0.80 + b.ax("chest", (1, 0, 0), t) * 0.05 * sg)
            o = sstep((t - tx) / 0.16)
            x = deep * min(1.0, (t - tb) / 0.07) * (1 - o) - 0.10 * o
            return target(min(t, tx)) + d * (x - 0.58), look_matrix(d, uu)
        return fn
    a.pin_weapon(tb, tx + 0.16, stuck(right, -1), a=0.03, b=0.18)
    a.pin_weapon(tb, tx + 0.16, stuck(lefts, 1), a=0.03, b=0.18, bone="weapon_L")
    a.key(te - 0.16, hips=(34, 0, 0), spine=(20, 0, 0), chest=(8, 0, 0), thL=(-88, 0, 26), shL=(118, 0, 0), thR=(-88, 0, -26), shR=(118, 0, 0))
    a.key(te + 0.10, "out", hips=(40, 0, 0), spine=(26, 0, 0), chest=(10, 0, 0), neck=(-16, 0, 0), head=(-18, 0, 0), thL=(-92, 0, 34), shL=(128, 0, 0), foL=(30, 0, 0), thR=(-92, 0, -34), shR=(128, 0, 0), foR=(30, 0, 0))
    zz = a.at("pel", te + 0.10)[2]
    # off him: one foot to the front, up and over
    a.key(te + 0.30, legL=1, legR=1)
    a.key(te + 0.30, fL=(0.32, zz + 0.12, 6), fR=(-0.34, zz - 0.10, -10), liftL=(0, 0, 0), liftR=(0, 34, 0))
    a.key(te + 0.42, legL=0, legR=0, pel=(0.0, 0.46, zz))
    a.key(tx, pel=(0.0, 0.52, zz), hips=(36, 0, 0), spine=(24, 0, 0))
    a.key(tx + 0.18, "smooth", pel=(0.0, 0.72, zz), hips=(12, 0, 0), spine=(10, 0, 0), chest=(0, 0, 0), RH=(-0.40, 0.18, 0.10), W=(-50, 0, 0), LH=(0.40, 0.18, 0.10), WL=(50, 0, 0), RP=(-0.9, -0.7, -0.5), LP=(0.9, -0.7, -0.5),
          neck=(0, 0, 0), head=(0, 0, 0))
    a.step(tx + 0.14, tx + 0.44, "R", -0.26, zz + 0.66, -8, h=0.20)
    a.key(tx + 0.48, pel=(0.0, 0.92, zz + 0.44), hips=(4, 0, 0), spine=(4, 0, 0), RH=(-0.38, -0.04, 0.06), W=(-30, 50, 0), LH=(0.38, -0.04, 0.06), WL=(30, 50, 0))
    a.step(tx + 0.42, tx + 0.72, "L", 0.18, zz + 1.06, 6, h=0.16)
    a.key(tx + 0.78, pel=(0.0, 0.93, zz + 0.88))
    a.look_at(0.0, tx, lambda t: b.pt("head", (0, 0.0, 0), t), w=0.9)
    return a, b, dict(blow=tb, thud=te, pull=tx)


def ivo_mini1(victim):
    """Blade on blade, the revolver in the stomach, the sabre across the back of the neck."""
    T = 2.6
    tp = fr(0.47)
    a, b, k = _mini("ivo", victim, T, tp)
    t1, t2 = fr(tp + 0.33), fr(tp + 0.80)
    b.key(tp + 0.14, W=(-84, -14, 0), RH=(-0.20, 0.46, 0.46), pel=(0.02, 0.83, -0.42))
    b.hold(t1 + b.lead)
    b.key(t1 + 0.13, "snap", hips=(38, 0, 0), spine=(36, 0, 0), chest=(20, 0, 0), neck=(-4, 0, 0), head=(-10, 0, 0), pel=(0.02, 0.86, -0.16), LH=(0.06, 0.06, 0.30), RH=(-0.44, 0.10, 0.34), W=(-50, 30, 0))
    b.step(t1 + 0.05, t1 + 0.22, "L", -0.16, -0.06, 180, h=0.03)
    b.key(t2 - 0.06, pel=(0.02, 0.80, -0.14), hips=(44, 0, 0), spine=(36, 0, 0), chest=(18, 0, 0))
    b.hold(t2 + b.lead)
    b.key(t2 + 0.10, "snap", hips=(52, 0, 0), spine=(26, 0, 0), chest=(4, 0, 0), neck=(-20, 0, 0), head=(-26, 0, 0), pel=(0.02, 0.72, -0.14), LH=(0.36, -0.10, 0.40), RH=(-0.44, 0.0, 0.36))
    drop_weapon(b, t2 + 0.10, (0.70, 0.04, -0.50), look_matrix((0.4, 0.0, -1.0)), t2 + 0.38, spin=100)
    zk = -0.34
    knees(b, t2 + 0.30, 0.0, zk, 180, h=0.52, e="in", hips=(40, 0, 0), spine=(24, 0, 0), chest=(8, 0, 0), neck=(-6, 0, 0), head=(-4, 0, 0), LH=(0.30, -0.30, 0.40), RH=(-0.36, -0.26, 0.34))
    te = fall_prone(b, t2 + 0.34, 0.02, zk - 0.40, 180, 0.40, turn=-50)
    b.solve()
    pc = b.wpt(0.5, tp)
    xh, zh = pc[0] - 0.10, pc[2] - 0.80
    belly = lambda t: b.pt("spine", (0.0, 0.06, 0.13), t)
    a.pose(0.0, {}, at=(xh, zh - 0.12), yaw=0)
    a.key(0.0, armL=0, LH=(0.24, -0.08, 0.14), WL=(6, 60, 0), LP=(0.7, -1.0, -0.4))
    a.key(tp, "in", pel=(xh, 0.88, zh), hips=(4, -18, 0), spine=(4, -6, 0), chest=(0, -6, 0), RH=(-0.10, 0.42, 0.42), W=(30, -34, 0), RP=(-0.8, -1.0, -0.2))
    a.touch(tp, 0.50, lambda t: b.wpt(0.5, t), before=0.16, after=0.14, hard=0.06, name="blade on blade", tol=0.05)
    a.step(tp - 0.24, tp - 0.02, "L", xh + 0.12, zh + 0.28, -8, h=0.05)
    zs = belly(t1)[2] - 0.86
    a.step(tp + 0.06, t1 - 0.03, "R", xh - 0.18, zs - 0.10, -30, h=0.05)
    a.key(t1 - 0.02, pel=(xh, 0.86, zs), hips=(4, 18, 0), spine=(4, 8, 0), RH=(-0.26, 0.56, 0.34), W=(40, -40, 0))
    a.key(t1, LH=(0.02, 0.18, 0.46), LP=(1.0, -0.8, -0.2))
    kick = lambda t, t0: 0.34 * math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
    a.aim_left(t1 - 0.14, t1 + 0.16, lambda t: belly(min(t, t1)) + v3(0, kick(t, t1), 0), a=0.12, b=0.2)
    a.key(t1 + 0.08, "out", LH=(0.08, 0.20, 0.34))
    # up and across
    back = lambda t: b.pt("neck", (0.0, 0.045, -0.045), t)
    zc = back(t2)[2] - 0.98
    a.key(t2 - 0.14, "smooth", W=(-30, -118, 0), RH=(-0.30, 0.72, 0.04), pel=(xh, 0.95, zc - 0.10), hips=(-4, -26, 0), spine=(-6, -10, 0), chest=(-4, -8, 0), RP=(-1.0, -0.3, -0.1), LH=(0.34, 0.02, 0.14), WL=(20, 60, 0))
    a.step(t1 + 0.08, t1 + 0.28, "L", xh + 0.10, zc + 0.12, -10, h=0.05)
    a.key(t2, "lin", W=(-4, 14, 0), RH=(-0.14, 0.24, 0.48), pel=(xh, 0.84, zc + 0.12), hips=(12, 4, 0), spine=(12, 2, 0), chest=(4, 2, 0))
    a.touch(t2, 0.80, back, before=0.09, after=0.08, name="across the neck", tol=0.05)
    a.key(t2 + 0.13, "out", W=(64, 44, 0), RH=(0.16, 0.0, 0.34), hips=(14, 22, 0), spine=(12, 10, 0), pel=(xh, 0.80, zc + 0.16))
    a.hold(t2 + 0.40)
    a.key(T, W=(-4, 34, 0), RH=(-0.50, 0.06, 0.12), pel=(xh, 0.93, zc + 0.06), hips=(0, -18, 0), spine=(2, -4, 0), chest=(-2, -4, 0), LH=(0.24, -0.08, 0.14), WL=(6, 60, 0), RP=(-0.6, -1.0, -0.4))
    a.look_at(0.0, T, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    return a, b, dict(parry=tp, shot1=t1, blow=t2, thud=te)


def ivo_mini2(victim):
    """The wrist, the thigh, the heart. He has already turned away when the other one falls."""
    T = 3.0
    a, b, k = _mini("ivo", victim, T, 0.52)
    t1, t2, t3 = fr(0.50), fr(0.77), fr(1.10)
    tx = fr(t3 + 0.22)
    # the arm is open to him before the blow falls
    for t in (t1, 0.52):                            # (and it never gets as far as last_blow has it)
        b.key(t, RH=(-0.30, 0.66, 0.24), W=(-34, -84, 0), pel=(0.03, 0.88, -0.30))
    b.hold(t1 + b.lead)
    b.key(t1 + 0.12, "smooth", W=(-80, -20, 0))
    b.key(t1 + 0.12, "snap", RH=(-0.46, 0.46, 0.10), hips=(0, -22, 0), spine=(-4, -10, 0), chest=(-4, -8, 0), LH=(0.10, 0.36, 0.36))
    drop_weapon(b, t1 + 0.10, (0.72, 0.04, -0.10), look_matrix((0.6, 0.0, -0.8)), t1 + 0.52, spin=260, up=0.25)
    b.key(t2 - 0.03, RH=(-0.36, 0.30, 0.24), pel=(0.02, 0.88, -0.24), hips=(6, -8, 0), spine=(6, -4, 0), chest=(2, 0, 0), LH=(-0.10, 0.30, 0.34))
    b.hold(t2 + b.lead)
    b.key(t2 + 0.12, "snap", pel=(0.02, 0.78, -0.22), hips=(22, 6, 6), spine=(14, 4, 4), LH=(0.20, -0.06, 0.30), RH=(-0.40, 0.26, 0.20))
    b.key(t3 - 0.08, pel=(0.02, 0.84, -0.22), hips=(8, 0, 0), spine=(6, 0, 0), chest=(0, 0, 0), neck=(-4, 0, 0), head=(-6, 0, 0))
    b.hold(t3 + b.lead)
    b.key(t3 + 0.12, "snap", hips=(10, 0, 0), spine=(18, 0, 0), chest=(16, 0, 0), neck=(-8, 0, 0), head=(-16, 0, 0), LH=(0.34, 0.30, 0.34), RH=(-0.36, 0.28, 0.34))
    b.hold(tx, "pel", "hips", "spine", "chest", "neck", "head", "LH", "RH")
    b.key(tx + 0.30, hips=(-2, 0, 0), spine=(2, 0, 0), chest=(2, 0, 0), neck=(-2, 0, 0), head=(-4, 0, 0), LH=(0.10, 0.22, 0.20), RH=(-0.30, -0.02, 0.14), pel=(0.02, 0.90, -0.16))
    b.key(tx + 0.52, hips=(-6, 4, 0), pel=(0.02, 0.91, -0.12), neck=(-8, 0, 0), head=(-12, 0, 0))
    te = fall_back(b, tx + 0.56, 0.0, 0.56, 180, 0.62, head=24)
    b.solve()
    wrist = lambda t: b.pt("hand_R", (0.0, 0.04, 0.0), t)
    thigh = lambda t: b.pt("thigh_L", (0.0, -0.20, 0.085), t)
    heart = lambda t: b.pt("chest", (0.035, 0.03, 0.135), t)
    xh = 0.18
    z1 = wrist(t1)[2] - 1.36
    a.pose(0.0, {}, at=(xh, z1 - 0.20), yaw=0)
    a.key(0.0, armL=0, LH=(0.30, 0.06, -0.10), WL=(20, 60, 0), LP=(0.8, -0.8, -0.8))
    a.key(t1 - 0.14, RH=(-0.28, 0.40, 0.22), W=(0, -30, 0), pel=(xh, 0.92, z1 - 0.10), hips=(0, -30, 0), spine=(0, -8, 0), chest=(0, -6, 0))
    a.key(t1, "in", RH=(-0.14, 0.62, 0.42), W=(9, -14, 0), pel=(xh, 0.92, z1), hips=(4, -10, 0), spine=(2, -4, 0))
    a.touch(t1, 0.94, wrist, before=0.12, after=0.08, name="the wrist", tol=0.05)
    a.step(t1 - 0.20, t1 - 0.02, "L", xh + 0.10, z1 + 0.34, -8, h=0.05)
    z2 = thigh(t2)[2] - 1.02 - 0.50
    a.key(t2 - 0.12, RH=(-0.32, 0.26, 0.14), W=(4, 16, 0), pel=(xh, 0.88, z2 - 0.16), hips=(4, -28, 0), spine=(6, -8, 0))
    a.key(t2, "in", RH=(-0.10, 0.10, 0.50), W=(-4, 18, 0), pel=(xh, 0.78, z2), hips=(12, -4, 0), spine=(12, 0, 0), chest=(4, 0, 0))
    a.touch(t2, 1.02, thigh, before=0.09, after=0.08, name="the thigh", tol=0.05)
    a.step(t1 + 0.08, t2 - 0.03, "L", xh + 0.08, z2 + 0.42, -6, h=0.04)
    a.key(t2 + 0.09, "out", RH=(-0.22, 0.12, 0.26), pel=(xh, 0.82, z2 - 0.08))
    z3 = heart(t3)[2] - 1.02 - 0.52
    a.key(t3 - 0.12, RH=(-0.34, 0.28, 0.04), W=(4, -2, 0), pel=(xh, 0.88, z3 - 0.18), hips=(2, -34, 0), spine=(4, -10, 0), chest=(0, -8, 0))
    a.key(t3, "in", RH=(-0.06, 0.40, 0.52), W=(-2, -8, 0), pel=(xh, 0.82, z3), hips=(8, 6, 0), spine=(8, 4, 0), chest=(4, 4, 0), LH=(0.40, 0.10, -0.26))
    a.touch(t3, 1.02, heart, before=0.09, after=0.1, name="the heart", tol=0.04)
    a.step(t2 + 0.10, t3 - 0.02, "L", xh + 0.08, z3 + 0.50, -6, h=0.05)
    d = normalize(v3(-0.06, 0.13, 1.0))

    def stuck(t):
        o = sstep((t - tx) / 0.20)
        x = 0.36 * (1 - (1 - min(1.0, (t - t3) / 0.08)) ** 3) * (1 - o) - 0.12 * o
        return heart(min(t, tx)) + d * (x - 1.02), look_matrix(d)
    a.pin_weapon(t3, tx + 0.20, stuck, a=0.02, b=0.14)
    a.key(t3 + 0.10, "out", pel=(xh, 0.82, z3 + 0.34))
    a.key(tx + 0.06, pel=(xh, 0.83, z3 + 0.34))
    a.key(tx + 0.26, "smooth", pel=(xh, 0.94, z3 - 0.02), hips=(0, -12, 0), spine=(0, 0, 0), chest=(0, 0, 0), RH=(-0.34, 0.24, 0.20), W=(-10, -10, 0))
    # round, the sabre before his face, down
    a.key(tx + 0.22, yaw=0)
    a.key(tx + 0.62, "smooth", yaw=180)
    a.step(tx + 0.00, tx + 0.20, "L", xh + 0.08, z3 + 0.06, -20, h=0.05)
    a.step(tx + 0.18, tx + 0.38, "R", xh + 0.10, z3 - 0.20, 130, h=0.05)
    a.step(tx + 0.38, tx + 0.60, "L", xh - 0.12, z3 - 0.22, 174, h=0.05)
    a.key(tx + 0.66, pel=(xh, 0.965, z3 - 0.18), RH=(-0.06, 0.42, 0.24), W=(0, -88, 0), hips=(0, 0, 0), RP=(-0.9, -0.8, 0.0), LH=(0.28, -0.08, 0.06), LP=(0.7, -1.0, -0.4), neck=(0, 0, 0), head=(4, 0, 0))
    a.hold(tx + 0.92, "RH", "W")
    a.key(tx + 1.12, "in", RH=(-0.42, 0.00, 0.12), W=(-24, 40, 0))
    a.look_at(0.0, tx + 0.1, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9, b=0.2)
    return a, b, dict(wrist=t1, thigh=t2, blow=t3, pull=tx, thud=te)


# ---------------------------------------------------------------------------------------------------------------------------
# Riders: out of the saddle (the horse stands across, looking along +X, and bolts at "bolt")
# ---------------------------------------------------------------------------------------------------------------------------

SEAT_Y, SEAT_Z = 1.785, 0.02        # the rider's hips in the saddle of tools/gen_cavalry.py


def thrown(hero, zg=-1.42, T=3.0, at="throat"):
    """The rider's part: he is pulled off to the left of the horse and lies there on his back. Returns the acts, the marks
    (hook, thud, blow: when he is caught, on the ground, finished) and where the end of it goes (AIMS)."""
    a, b = Act(rig(hero), T), Act(rig("riot_police"), T, breath=1.6)
    b.other = a
    th = fr(0.60)                                   # got him
    tg = fr(1.20)                                   # on the ground
    ti = fr(1.87)                                   # the end of it
    seat = dict(legL=1, legR=1, thL=(-46, 0, 33), shL=(62, 0, -19), foL=(-16, 0, 4), thR=(-46, 0, -33), shR=(62, 0, 19), foR=(-16, 0, -4))
    b.key(0.0, pel=(0.0, SEAT_Y, SEAT_Z), yaw=90, hips=(10, 0, 0), spine=(18, 0, 4), chest=(10, 0, 2), neck=(8, 0, 0), head=(12, 0, 0), armL=0, armR=0, shaft=(0, 0.3),
          LH=(0.14, 0.12, 0.34), RH=(-0.34, 0.10, 0.26), W=(-20, 30, 0), LP=(0.8, -1.0, -0.3), RP=(-0.8, -1.0, -0.3), **seat)
    # he sees it coming and lifts the sabre over the horse's neck
    b.key(th - 0.10, hips=(2, 10, 0), spine=(4, 14, 0), chest=(0, 12, 0), neck=(0, 20, 0), head=(0, 20, 0), RH=(-0.34, 0.66, 0.16), W=(30, -80, 0), RP=(-0.8, -0.6, 0.0))
    b.hold(th + b.lead)
    b.key(th + 0.16, "out", pel=(0.0, SEAT_Y + 0.02, -0.12), hips=(4, 6, -34), spine=(8, 0, -20), chest=(4, 0, -12), neck=(0, 0, 14), head=(0, 0, 14), LH=(0.40, 0.10, 0.20), RH=(-0.30, 0.52, 0.30), W=(-30, -40, 0),
          thR=(-60, 0, -40), shR=(70, 0, 10))
    b.key(th + 0.36, "lin", pel=(-0.10, 1.38, -0.82), hips=(-26, 0, -52), spine=(6, 0, -12), chest=(4, 0, -6), LH=(0.46, 0.20, 0.10), RH=(-0.48, 0.44, 0.10), W=(-60, -10, 0),
          thL=(-30, 0, 14), shL=(56, 0, 0), foL=(20, 0, 0), thR=(-70, 0, -30), shR=(60, 0, 0), foR=(20, 0, 0))
    lie_back(b, tg, -0.22, zg, 90, "in", head=0, pel=(-0.22, 0.13, zg), hips=(-88, 0, -8), thL=(-40, 0, 10), shL=(44, 0, 0), thR=(-60, 0, -8), shR=(40, 0, 0))
    b.key(tg + 0.09, "out", pel=(-0.24, 0.20, zg - 0.04), hips=(-82, 0, 0), neck=(-6, 0, 0), head=(-12, 0, 0))
    lie_back(b, tg + 0.26, -0.26, zg - 0.06, 90, head=0, thL=(-34, 0, 9), shL=(60, 0, 0))
    b.key(ti - 0.12, neck=(24, 0, 0), head=(18, 24, 0), chest=(8, 0, 0), LH=(0.34, 0.44, -0.20))
    b.hold(ti + 0.01)
    b.key(ti + 0.10, "snap", spine=(12, 0, 0), chest=(16, 0, 0), neck=(16, 0, 0), head=(20, 10, 0), LH=(0.46, 0.30, -0.10), thL=(-56, 0, 10), shL=(56, 0, 0), thR=(-34, 0, -8), shR=(40, 0, 0))
    lie_back(b, ti + 0.44, -0.26, zg - 0.06, 90, head=28)
    throw_weapon(b, th + 0.12, th + 0.74, (0.55, 0.04, zg - 0.55), look_matrix((0.8, 0.0, -0.5)), top=0.4, turns=1.0, axis=(0, 0, 1.0))
    b.key(0, breath=1.0)
    b.key(ti, breath=1.0)
    b.key(ti + 0.1, breath=0.0)
    b.solve()
    b.look_at(0.05, th, lambda t: a.pt("head", (0, 0.05, 0), t), a=0.15, b=0.08)
    return a, b, dict(hook=th, bolt=th + 0.20, thud=tg, blow=ti), aim(b, at)


def rider(hero):
    """Pulled off to the left of the horse and finished on the ground."""
    zg = -1.08 if hero == "tomas" else -1.42        # (Tomas stands closer: he hauls him down by the belt)
    a, b, ev, chest = thrown(hero, zg, at="face" if hero == "tomas" else "throat")
    th, tg, ti, T = ev["hook"], ev["thud"], ev["blow"], a.length
    side = lambda t: b.pt("chest", (0.12, 0.02, 0.06), t)
    c = chest(ti)
    if hero == "hero":                              # the blade round his neck, and down with him
        nk = lambda t: b.pt("neck", (0.0, 0.06, -0.09), t)
        x0, z0 = nk(th)[0] - 0.1, -1.50
        a.pose(0.0, {}, at=(x0, z0 - 0.45), yaw=0)
        a.step(0.10, 0.34, "R", x0 - 0.08, z0 - 0.42, -20, h=0.07)
        a.step(0.30, 0.52, "L", x0 + 0.14, z0 + 0.22, -6, h=0.07)
        a.key(th - 0.16, "smooth", W=(-14, -46, 0), RH=(-0.20, 0.30, 0.24), pel=(x0, 0.92, z0 - 0.16), hips=(-4, -20, 0), shaft=(1, 0.50))
        a.key(th, "in", W=(4, -33, 0), RH=(-0.08, 0.50, 0.32), pel=(x0, 0.94, z0), hips=(0, -4, 0), spine=(-2, 0, 0), chest=(-4, 0, 0), shaft=(1, 0.48))
        a.touch(th, 1.42, nk, before=0.12, after=0.16, hard=0.04, name="hook", tol=0.05)
        a.key(th + 0.10, "smooth", W=(8, -30, 0), RH=(-0.12, 0.42, 0.16))
        a.key(th + 0.22, "smooth", W=(10, -8, 0), RH=(-0.16, 0.26, 0.10), pel=(x0, 0.84, z0 - 0.38), hips=(-10, 16, 0), spine=(-8, 6, 0))
        a.step(th + 0.06, th + 0.26, "R", x0 - 0.24, z0 - 0.96, -30, h=0.04)
        zb = c[2] - 1.02
        a.step(th + 0.30, th + 0.52, "L", x0 + 0.02, zb + 0.02, -6, h=0.05)
        pit, ch = 58.0, 0.86
        d = normalize(v3(0, -math.sin(rad(pit)), math.cos(rad(pit))))
        g = c - d * (2.04 - ch)
        a.key(th + 0.24, choke=0.0, shaft=(1, 0.46))
        a.key(th + 0.40, shaft=(1, 0.40))
        a.key(ti - 0.16, choke=ch, shaft=(1, -0.42))
        a.key(tg - 0.04, W=(120, -30, 0), RH=(-0.10, 0.58, 0.14), pel=(c[0] * 0.5, 0.94, g[2] - 0.62), hips=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), RP=(-1.0, -0.2, 0.0))
        a.key(ti - 0.20, "smooth", W=(340, -30, 0), RH=(-0.12, 0.80, 0.08), pel=(c[0], 0.98, g[2] - 0.50), hips=(-6, -6, 0), spine=(-10, 0, 0), chest=(-8, 0, 0))
        a.step(tg - 0.10, tg + 0.12, "R", c[0] - 0.20, g[2] - 0.72, -24, h=0.05)
        a.step(ti - 0.34, ti - 0.08, "L", c[0] + 0.16, g[2] - 0.06, -4, h=0.07)
        a.key(ti, "in", W=(360, pit, 0), RH=(-0.04, 0.26, 0.42), hips=(12, 0, 0), spine=(14, 0, 0), chest=(6, 0, 0), pel=(c[0], 0.86, g[2] - 0.38))
        a.touch(ti, 2.04, chest, before=0.09, after=0.1, name="pinned", tol=0.04)
        tx = fr(ti + 0.42)

        def stuck(t):
            o = sstep((t - tx) / 0.18)
            x = 0.28 * (1 - (1 - min(1.0, (t - ti) / 0.07)) ** 3) * (1 - o) - 0.12 * o
            return chest(min(t, tx)) + d * (x - 2.04 + a.at("choke", t)[0]), look_matrix(d)
        a.pin_weapon(ti, tx + 0.18, stuck, a=0.02, b=0.16)
        a.key(ti + 0.09, "out", pel=(c[0], 0.72, g[2] - 0.32), hips=(20, 0, 0), spine=(20, 0, 0))
        a.key(tx + 0.02, pel=(c[0], 0.76, g[2] - 0.32), choke=ch)
        a.key(tx + 0.22, "smooth", pel=(c[0], 0.92, g[2] - 0.42), hips=(2, -8, 0), spine=(4, 0, 0), chest=(0, 0, 0), shaft=(1, -0.42), choke=ch)
        a.key(T, W=(364, -20, 0), RH=(-0.36, 0.08, 0.10), hips=(0, -16, 0), spine=(6, -6, 0), pel=(c[0], 0.94, g[2] - 0.42), shaft=(1, 0.40), choke=0.1, RP=(-0.55, -1.0, -0.45))
    elif hero == "tomas":                           # by the belt, over and down, and the hammer
        belt = lambda t: b.pt("spine", (0.12, 0.02, 0.10), t)
        x0, z0 = belt(th)[0] - 0.14, belt(th)[2] - 0.62
        a.pose(0.0, {}, at=(x0, z0 - 0.40), yaw=0)
        low = (-164, 32, 0)
        a.key(0.0, RH=(-0.30, 0.02, 0.06), W=low, armL=0, LH=(0.26, 0.04, 0.20), shaft=(0, -0.34), RP=(-0.6, -1.0, -0.6))
        a.step(0.12, 0.34, "R", x0 - 0.16, z0 - 0.40, -24, h=0.07)
        a.step(0.30, 0.52, "L", x0 + 0.14, z0 + 0.24, -6, h=0.07)
        a.key(th, "in", pel=(x0, 1.0, z0), hips=(-4, -18, 0), spine=(-6, -6, 0), chest=(-8, -8, 0), LH=(0.12, 0.72, 0.40), LP=(1.0, -0.6, 0.0), neck=(-10, 0, 0), head=(-12, 0, 0), openL=0.2)
        a.pin_hand("L", th, th + 0.16, lambda t: (belt(t), b.ax("spine", (0.3, 1.0, 0), t)), a=0.20, b=0.16, name="the belt", tol=0.06)
        a.key(th + 0.26, "smooth", pel=(x0 - 0.10, 0.86, z0 - 0.42), hips=(8, 20, 0), spine=(8, 10, 0), chest=(4, 8, 0), LH=(0.30, 0.30, 0.34))
        a.step(th + 0.02, th + 0.20, "R", x0 - 0.30, z0 - 0.70, -30, h=0.05)
        a.step(th + 0.16, th + 0.34, "L", x0 - 0.04, z0 - 0.52, -4, h=0.05)
        a.step(th + 0.32, th + 0.48, "R", x0 - 0.30, z0 - 1.24, -30, h=0.05)
        top = lambda t: chest(t) + v3(0, 0.125, 0)
        ch = 0.24
        zb = top(ti)[2] - 1.375 + ch - 0.55
        a.step(tg - 0.12, tg + 0.12, "L", c[0] + 0.24, zb + 0.22, -4, h=0.05)
        a.step(tg + 0.10, tg + 0.32, "R", c[0] - 0.24, zb - 0.30, -30, h=0.05)
        a.key(tg - 0.06, choke=0.0, RH=(-0.34, 0.06, -0.06), W=low, pel=(x0 - 0.10, 0.90, z0 - 1.00), hips=(4, -14, 0), spine=(8, -8, 0), chest=(0, -6, 0), LH=(0.34, 0.10, 0.24))
        a.key(ti - 0.22, choke=ch)
        a.key(ti - 0.20, "smooth", W=(-188, -52, 0), RH=(-0.34, 0.72, -0.06), pel=(c[0], 0.97, zb - 0.06), hips=(-6, -22, 0), spine=(-10, -10, 0), chest=(-8, -8, 0), RP=(-1.0, 0.0, 0.0), LH=(0.42, 0.24, 0.30), neck=(4, 0, 0), head=(4, 0, 0))
        a.key(ti - 0.08, "in", W=(-184, -110, 0), RH=(-0.26, 0.74, 0.26))
        a.key(ti, "lin", W=(-180, -192, 0), RH=(-0.06, 0.02, 0.54), pel=(c[0], 0.72, zb), hips=(30, 4, 0), spine=(26, 4, 0), chest=(12, 4, 0), LH=(0.44, 0.06, -0.02), RP=(-0.8, -0.8, -0.2))
        a.touch(ti, 1.375, top, before=0.07, after=0.2, hard=0.24, name="the hammer falls", tol=0.05)
        a.key(ti + 0.09, "out", pel=(c[0], 0.64, zb))
        a.key(ti + 0.34, pel=(c[0], 0.66, zb), W=(-180, -192, 0), RH=(-0.06, 0.02, 0.54), choke=ch)
        a.key(ti + 0.70, W=(-184, -110, 0), RH=(-0.24, 0.40, 0.36), pel=(c[0], 0.88, zb - 0.08), hips=(4, -8, 0), spine=(6, -6, 0), chest=(0, -6, 0), choke=ch * 0.6)
        a.key(T, W=(-176, -28, 0), RH=(-0.20, 0.34, 0.24), choke=0.1, hips=(0, -8, 0), spine=(6, -4, 0), chest=(0, -4, 0), pel=(c[0], 0.94, zb - 0.10), LH=(0.32, -0.06, 0.14), LP=(0.6, -1.0, -0.4))
    elif hero == "vesna":                           # up at him, both blades in his side, down with him
        x0 = side(th)[0]
        s1, s2 = (lambda t: b.pt("chest", (0.13, 0.10, 0.05), t)), (lambda t: b.pt("chest", (0.13, -0.04, 0.05), t))
        zt = s1(th)[2] - 0.62
        a.pose(0.0, {}, at=(x0, zt - 1.75), yaw=0)
        a.key(0.0, pel=(x0, 0.84, zt - 1.75), hips=(20, 0, 0), spine=(12, 0, 0), chest=(4, 0, 0), neck=(-14, 0, 0), head=(-14, 0, 0), fL=(x0 + 0.09, zt - 1.45, 0), fR=(x0 - 0.09, zt - 2.15, 0), armL=0, armR=0,
              RH=(-0.42, 0.02, -0.06), W=(-140, 20, 0), LH=(0.42, 0.02, -0.06), WL=(140, 20, 0))
        a.step(0.0, 0.16, "R", x0 - 0.08, zt - 0.98, 0, h=0.12)
        a.step(0.14, 0.30, "L", x0 + 0.08, zt - 0.62, 0, h=0.10)
        a.key(0.26, "lin", pel=(x0, 0.80, zt - 0.72))
        y1 = (s1(th)[1] - 0.38) / 0.94
        a.path(0.26, th, lambda u: (x0, 0.80 + (y1 - 0.80) * math.sin(u * math.pi / 2), zt - 0.72 + 0.72 * u))
        a.key(0.28, legL=0, legR=0)
        a.key(0.40, legL=1, legR=1, thL=(26, 0, 8), shL=(50, 0, 0), foL=(40, 0, 0), thR=(-70, 0, -8), shR=(90, 0, 0), foR=(20, 0, 0), hips=(-6, 0, 0), spine=(-10, 0, 0), chest=(-10, 0, 0),
              RH=(-0.34, 0.72, 0.0), W=(-20, -60, 0), LH=(0.34, 0.72, 0.0), WL=(20, -60, 0), RP=(-1.0, 0.0, 0.0), LP=(1.0, 0.0, 0.0))
        a.key(th, "in", RH=(-0.12, 0.44, 0.36), W=(6, -4, 0), LH=(0.12, 0.34, 0.36), WL=(-6, -4, 0), hips=(6, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0), thL=(-40, 0, 12), shL=(80, 0, 0), thR=(-60, 0, -12), shR=(90, 0, 0))
        a.touch(th, 0.58, s1, before=0.10, after=0.06, hard=0.06, name="right blade", tol=0.05)
        a.touch(th, 0.58, s2, before=0.10, after=0.06, hard=0.06, bone="weapon_L", name="left blade", tol=0.05)
        # down before him, back a step, and once more
        zb = c[2] - 0.92
        tl = th + 0.44
        a.path(th + 0.06, tl, lambda u: (x0, y1 + (0.66 - y1) * u * u, zt + (zb - 0.10 - zt) * u))
        a.key(th + 0.24, RH=(-0.44, 0.24, 0.02), W=(-60, -10, 0), LH=(0.44, 0.24, 0.02), WL=(60, -10, 0), thL=(-30, 0, 14), shL=(50, 0, 0), foL=(10, 0, 0), thR=(-10, 0, -14), shR=(40, 0, 0), foR=(20, 0, 0))
        a.key(tl - 0.05, fL=(x0 + 0.18, zb + 0.10, 6), fR=(x0 - 0.18, zb - 0.38, -20), liftL=(0, 0, 0), liftR=(0, 14, 0))
        a.key(tl, legL=0, legR=0, hips=(14, 0, 0), spine=(14, 0, 0))
        a.key(tl + 0.10, "out", pel=(x0, 0.58, zb - 0.12), hips=(22, 0, 0), spine=(20, 0, 0), chest=(6, 0, 0), neck=(-14, 0, 0), head=(-12, 0, 0))
        xb = c[0]
        a.key(ti - 0.18, "smooth", pel=(xb, 0.92, zb - 0.06), hips=(-6, 0, 0), spine=(-10, 0, 0), chest=(-10, 0, 0), neck=(6, 0, 0), head=(8, 0, 0), RH=(-0.30, 0.86, 0.10), W=(-10, -70, 0), LH=(0.30, 0.86, 0.10), WL=(10, -70, 0),
              RP=(-1.0, 0.0, 0.0), LP=(1.0, 0.0, 0.0))
        a.step(tg + 0.10, tg + 0.32, "R", xb - 0.20, zb - 0.30, -24, h=0.05)
        a.step(tg + 0.28, ti - 0.10, "L", xb + 0.18, zb + 0.20, 6, h=0.06)
        r1, r2 = (lambda t: b.pt("neck", (-0.05, 0.035, 0.040), t)), (lambda t: b.pt("neck", (0.05, 0.035, 0.040), t))
        a.key(ti, "in", pel=(xb, 0.56, zb + 0.20), hips=(40, 0, 0), spine=(32, 0, 0), chest=(14, 0, 0), RH=(-0.12, 0.10, 0.52), W=(4, 68, 0), LH=(0.12, 0.10, 0.52), WL=(-4, 68, 0), RP=(-1.0, -0.4, 0.0), LP=(1.0, -0.4, 0.0))
        a.touch(ti, 0.58, r1, before=0.09, after=0.1, name="right blade down", tol=0.05)
        a.touch(ti, 0.58, r2, before=0.09, after=0.1, bone="weapon_L", name="left blade down", tol=0.05)
        tx = fr(ti + 0.40)

        def stuck(target):
            d = normalize(v3(0.0, -0.93, 0.37))

            def fn(t):
                o = sstep((t - tx) / 0.16)
                return target(min(t, tx)) + d * (0.20 * min(1.0, (t - ti) / 0.07) * (1 - o) - 0.10 * o - 0.58), look_matrix(d)
            return fn
        a.pin_weapon(ti, tx + 0.16, stuck(r1), a=0.02, b=0.18)
        a.pin_weapon(ti, tx + 0.16, stuck(r2), a=0.02, b=0.18, bone="weapon_L")
        a.key(tx, pel=(xb, 0.54, zb + 0.18), hips=(38, 0, 0), spine=(32, 0, 0))
        a.key(tx + 0.36, "smooth", pel=(xb, 0.90, zb + 0.04), hips=(4, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(4, 0, 0), RH=(-0.40, -0.02, 0.08), W=(-34, 50, 0), LH=(0.40, -0.02, 0.08), WL=(34, 50, 0),
              RP=(-0.8, -0.8, -0.8), LP=(0.8, -0.8, -0.8))
    else:                                           # a shot from below, the hand, and the sabre
        arm = lambda t: b.pt("chest", (0.02, 0.06, 0.12), t)
        x0, z0 = 0.10, -1.86
        a.pose(0.0, {}, at=(x0, z0 - 0.30), yaw=0)
        a.key(0.0, armL=0, LH=(0.24, 0.10, 0.30), WL=(6, 10, 0), LP=(0.8, -1.0, -0.3))
        a.step(0.10, 0.34, "R", x0 - 0.12, z0 - 0.38, -34, h=0.06)
        a.step(0.26, 0.48, "L", x0 + 0.12, z0 + 0.20, -8, h=0.06)
        a.key(th, pel=(x0, 0.93, z0), LH=(0.12, 0.58, 0.44), hips=(-2, -24, 0), spine=(-2, -8, 0), chest=(-2, -6, 0))
        kick = lambda t, t0: 0.34 * math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
        a.aim_left(th - 0.22, th + 0.24, lambda t: arm(min(t, th)) + v3(0, kick(t, th) * 1.6, 0), a=0.18, b=0.26)
        a.key(th + 0.07, "out", LH=(0.14, 0.62, 0.36))
        zb = c[2] - 1.02 - 0.12
        a.key(th + 0.50, LH=(0.26, 0.02, 0.18), pel=(x0, 0.92, z0 - 0.10), W=(-20, 10, 0), RH=(-0.40, 0.14, 0.18))
        a.step(tg - 0.06, tg + 0.16, "R", c[0] - 0.10, zb - 0.42, -30, h=0.05)
        a.step(tg + 0.12, tg + 0.36, "L", c[0] + 0.14, zb + 0.06, -6, h=0.05)
        a.key(ti - 0.20, "smooth", pel=(c[0], 0.95, zb - 0.14), RH=(-0.32, 0.56, 0.02), W=(0, 10, 0), hips=(-2, -26, 0), spine=(-2, -10, 0), chest=(0, -8, 0), RP=(-1.0, -0.2, -0.2), LH=(0.34, 0.04, 0.06), WL=(20, 60, 0))
        pit = 50.0
        d = normalize(v3(0, -math.sin(rad(pit)), math.cos(rad(pit))))
        a.key(ti, "in", pel=(c[0], 0.82, zb + 0.10), RH=(-0.10, 0.28, 0.50), W=(0, pit, 0), hips=(16, 0, 0), spine=(16, 0, 0), chest=(6, 0, 0))
        a.touch(ti, 1.02, chest, before=0.09, after=0.1, name="the thrust", tol=0.04)
        tx = fr(ti + 0.36)

        def stuck(t):
            o = sstep((t - tx) / 0.18)
            x = 0.24 * (1 - (1 - min(1.0, (t - ti) / 0.07)) ** 3) * (1 - o) - 0.12 * o
            return chest(min(t, tx)) + d * (x - 1.02), look_matrix(d)
        a.pin_weapon(ti, tx + 0.18, stuck, a=0.02, b=0.16)
        a.key(ti + 0.09, "out", pel=(c[0], 0.74, zb + 0.20), hips=(22, 0, 0), spine=(20, 0, 0))
        a.key(tx + 0.04, pel=(c[0], 0.76, zb + 0.20))
        a.key(tx + 0.26, "smooth", pel=(c[0], 0.92, zb - 0.02), hips=(0, -16, 0), spine=(2, -6, 0), chest=(0, -4, 0), RH=(-0.40, 0.14, 0.18), W=(-20, 0, 0), LH=(0.28, -0.06, 0.10))
        a.key(tx + 0.56, W=(-16, 40, 0), RH=(-0.46, 0.04, 0.12))
        ev["shot1"] = th
    a.look_at(0.0, ti + 0.3, lambda t: b.pt("chest", (0, 0.1, 0), t), w=0.9)
    return a, b, ev


# ---------------------------------------------------------------------------------------------------------------------------
# The armoured car: up over the tail, the hatch, a charge, and off (the car's own frame: it looks along +Z)
# ---------------------------------------------------------------------------------------------------------------------------

DECK, CAN = 2.32, 1.69                  # the roof, the jerry cans on the tail (tools/gen_props.py: apc)
HATCH = (-0.50, 2.38, -1.40)
# the right foot in the leap, from behind him and under him on top of the cans: how far on its way, z, height, heel
LEAP = ((0.22, -4.42, 0.48, 40), (0.42, -3.90, 1.02, 30), (0.62, -3.48, 1.52, 14), (0.86, -3.14, CAN + 0.10, 4), (1.0, -3.06, CAN, 6))


def level(a, t0, t1, s, end=0.0):
    """A step up on the car: the foot comes down on the roof and not a hand's breadth under it."""
    for u, lift in ((0.0, 0.0), (0.86, end + 0.012), (1.0, end)):
        a.key(t0 + (t1 - t0) * u, "smooth", **{f"lift{s}": (DECK + lift, 0, 0)})


def _over_the_tail(a, hero, own, calm, x, h0, z1, tt):
    """Off the car over its tail; behind the back it goes up. Returns when they leap, land, and when it does."""
    tj, tl = tt + 0.62, tt + 1.16
    zl = -5.75
    a.key(tt + 0.12, yaw=0)
    a.key(tt + 0.40, "smooth", yaw=180)
    a.key(tt + 0.34, LH=(0.34, 0.10, 0.10), LP=(0.8, -0.8, -0.6), openL=0.3, pel=(x, h0 - 0.05, z1 - 0.10), hips=(8, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0))
    # turned about, the left foot is on the left, up here as well as down there; the last step is on top of the rolled tarpaulin,
    # and the other foot stands until then
    a.step(tt + 0.10, tt + 0.28, "L", x - 0.12, -2.34, 110, h=DECK + 0.06)
    a.step(tt + 0.26, tt + 0.42, "R", x + 0.10, -2.16, 180, h=DECK + 0.10)
    level(a, tt + 0.10, tt + 0.28, "L")
    level(a, tt + 0.26, tt + 0.42, "R")
    roll = (x - 0.08, -2.46, 182)
    a.step(tt + 0.42, tj - 0.04, "L", *roll, h=DECK + 0.36)
    level(a, tt + 0.42, tj - 0.04, "L", 0.24)
    a.key(tj - 0.08, legR=0, fR=a.at("fR", tt + 0.42), liftR=(DECK, 0, 0))
    a.key(tj - 0.04, pel=(x, h0 - 0.02, -2.42), hips=(20, 0, 0), spine=(10, 0, 0))
    a.key(tj, fL=roll, liftL=(DECK + 0.24, 0, 0))
    a.key(tj + 0.06, legL=0, fL=roll, liftL=(DECK + 0.25, 24, 0))
    a.path(tj, tl, lambda u: (x, h0 + (0.60 - h0) * u + 4 * 0.50 * u * (1 - u), -2.42 + (zl + 2.42) * u))
    a.key(tj + 0.02, legR=0.7)
    a.key(tj + 0.12, legL=1, legR=1, thL=(26, 0, 10), shL=(40, 0, 0), foL=(40, 0, 0), thR=(-74, 0, -8), shR=(70, 0, 0), foR=(10, 0, 0), hips=(16, 0, 0), RH=(-0.56, 0.36, 0.0), W=(-110, -10, 0), LH=(0.56, 0.40, 0.06))
    a.key(tl - 0.16, thL=(-20, 0, 14), shL=(60, 0, 0), foL=(20, 0, 0), thR=(-60, 0, -12), shR=(50, 0, 0), foR=(0, 0, 0))
    a.key(tl - 0.085, liftR=(0.07, 0, 0), liftL=(0.10, 26, 0))
    a.key(tl - 0.05, fR=(x + 0.10, zl - 0.22, 184), fL=(x - 0.10, zl + 0.46, 180), liftR=(0, 0, 0), liftL=(0, 26, 0))
    a.key(tl, legL=0, legR=0, hips=(24, 0, 0), spine=(18, 0, 0))
    a.key(tl + 0.10, "out", pel=(x, 0.50, zl - 0.02), hips=(34, 0, 0), spine=(30, 0, 0), chest=(10, 0, 0), neck=(-14, 0, 0), head=(-14, 0, 0), liftL=(0, 80, 0), RH=(-0.44, 0.10, 0.02), W=(-130, 16, 0) if hero != "tomas" else (-164, 10, 0), LH=(0.22, -0.26, 0.32))
    # behind the back it goes up: the wave goes through, then up and away
    te = fr(tl + 0.26)
    a.key(te, pel=(x, 0.50, zl - 0.02))
    a.key(te + 0.12, "out", pel=(x, 0.49, zl - 0.04), hips=(44, 0, 0), spine=(36, 0, 0), neck=(4, 0, 0), head=(10, 0, 0), liftL=(0, 80, 0))
    a.key(te + 0.96, fR=a.at("fR", tl))
    a.key(te + 0.66, "smooth", pel=(x, 0.90, zl - 0.20), hips=(8, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0), LH=(0.30, -0.04, 0.10), liftL=(0, 20, 0),
          RH=(-0.37, -0.05, 0.05) if hero == "hero" else (-0.36, 0.04, 0.06), W=(-171, 13, 0) if hero == "hero" else calm["W"])
    a.step(te + 0.62, te + 0.96, "L", x - 0.10, zl - 0.72, 186, h=0.08)
    walk(a, te + 0.96, zl - 0.72, 180, "R", x=x, sway=0.7)
    if own and hasattr(own, "away"):
        own.away(a, SimpleNamespace(x=x, k=a.rig.k, zl=zl, tt=tt, tj=tj, tl=tl, te=te))
    return tj, tl, te


def car(hero):
    """The run-up, the way off and the blast are the same for all; what a fighter of a module of its own does to the hatch is
    hatch() there, how they carry their weapon CALM, throw() how the charge gets in, if not from the left hand, and leave() the
    way off, if it is another."""
    T = 5.9
    own = module(hero) if hero in OWN else None
    a = Act(rig(hero), T)
    k = a.rig.k
    b = None
    hat = v3(HATCH)
    calm = {}
    x = -0.52
    a.pose(0.0, {}, at=(x, -5.9), yaw=0)
    if hero == "hero":
        calm = dict(RH=(-0.36, 0.02, 0.10), W=(8, 6, 0), shaft=(0, 0.5), armL=0, LH=(0.30, 0.06, 0.16))
    elif hero == "tomas":
        calm = dict(RH=(-0.34, 0.02, 0.06), W=(-168, 14, 0), shaft=(0, -0.34), armL=0, LH=(0.30, 0.06, 0.18))
    elif hero == "vesna":
        calm = dict(RH=(-0.40, 0.02, 0.02), W=(-140, 14, 0), LH=(0.40, 0.02, 0.02), WL=(140, 14, 0), armL=0)
    elif own:
        calm = dict(own.CALM)
    else:
        calm = dict(RH=(-0.40, 0.02, 0.06), W=(-150, 10, 0), LH=(0.30, 0.02, 0.16), WL=(10, 50, 0), armL=0)
    calm.update(RP=(-0.8, -0.8, -0.6), LP=(0.8, -0.8, -0.6))
    a.key(0.0, pel=(x, 0.88, -5.9), hips=(18, 0, 0), spine=(8, 0, 0), chest=(2, 0, 0), neck=(-8, 0, 0), head=(-10, 0, 0), fL=(x + 0.09, -5.6, 0), fR=(x - 0.09, -6.35, 0), **calm)
    # two long steps, off the left foot
    a.step(0.0, 0.24, "R", x - 0.08, -4.85, 0, h=0.14)
    a.step(0.22, 0.46, "L", x + 0.08, -3.95, 0, h=0.14)
    a.key(0.24, "lin", pel=(x, 0.90, -5.05))
    a.key(0.46, "lin", pel=(x, 0.86, -4.20), hips=(8, 0, 0))
    t1, t2 = 0.80, 1.12                             # a foot on the cans, a foot on the roof
    a.path(0.46, t1, lambda u: (x, (0.86 * k + (CAN + 0.62 - 0.86 * k) * math.sin(u * math.pi / 2)) / k, -4.20 + (4.20 - 3.20) * u))
    for t, h, heel in ((0.40, 0.0, 0), (0.4264, 0.0, 6), (0.46, 0.0, 34), (0.50, 0.12, 50)):
        a.key(t, "lin", fL=(x + 0.08, -3.95, 0), liftL=(h, heel, 0))
    a.key(0.46, legL=0)
    a.key(0.50, legL=0, legR=0)
    a.key(0.62, legL=1, legR=0, thL=(12, 0, 6), shL=(40, 0, 0), foL=(40, 0, 0))
    for u, z, h, heel in LEAP:
        a.key(0.46 + (t1 - 0.02 - 0.46) * u, "lin", fR=(x - 0.04, z, 0), liftR=(h, heel, 0))
    a.key(t1, liftR=(CAN, 6, 0))
    a.key(t1 + 0.24, liftR=(CAN, 34, 0))
    zt = -2.02
    a.key(t1 + 0.16, "lin", pel=(x, (CAN + 0.98) / k, -2.88), hips=(20, 0, 0), spine=(14, 0, 0), chest=(4, 0, 0))
    a.key(t1 + 0.06, legL=1, thL=(-60, 0, 8), shL=(96, 0, 0), foL=(0, 0, 0))
    a.key(t2 - 0.06, fL=(x + 0.18, zt + 0.12, 8), liftL=(DECK + 0.10, 0, 0))
    a.key(t2, legL=0, liftL=(DECK, 0, 0))
    a.key(t2 + 0.06, "smooth", pel=(x, (DECK + 0.78 * k) / k, zt - 0.10), hips=(22, 0, 0), spine=(18, 0, 0))
    a.key(t1 + 0.28, fR=(x - 0.04, LEAP[-1][1], 0))
    a.key(t2 + 0.10, fR=(x - 0.20, -2.52, -16), liftR=(DECK + 0.42, 30, 0))
    a.key(t2 + 0.26, fR=(x - 0.20, zt - 0.10, -24), liftR=(DECK, 0, 0))
    h0 = (DECK + 0.93 * k) / k
    zb = zt - 0.02
    tb = fr(1.72)                                   # the hatch gives
    foot = lambda s, dx, dz, yw: {f"f{s}": (x + dx, zt + dz, yw), f"lift{s}": (DECK, 0, 0)}
    top = lambda t: hat
    if hero == "hero":                              # the blade under the lid, and up
        a.key(t2 + 0.30, pel=(x, h0, zb - 0.06), hips=(4, -10, 0), spine=(4, -4, 0), chest=(0, 0, 0), RH=(-0.20, 0.44, 0.24), W=(4, -20, 0), shaft=(1, -0.42), choke=0.0)
        a.key(t2 + 0.10, choke=0.0, shaft=(0, -0.42))
        a.key(tb - 0.16, choke=0.80)
        a.key(tb - 0.14, "smooth", pel=(x, h0 + 0.03, zb - 0.10), hips=(-4, -8, 0), spine=(-6, 0, 0), chest=(-4, 0, 0), RH=(-0.10, 0.76, 0.10), W=(0, 20, 0), RP=(-1.0, -0.2, 0.0))
        a.key(tb, "in", pel=(x, (DECK + 0.74 * k) / k, zb - 0.02), hips=(16, 0, 0), spine=(20, 0, 0), chest=(8, 0, 0), RH=(-0.04, 0.30, 0.34), W=(0, 62, 0))
        a.touch(tb, 1.98, lambda t: hat + v3(0, 0.0, -0.27), before=0.09, after=0.06, hard=0.28, name="under the lid", tol=0.05)
        a.key(tb + 0.28, "smooth", W=(0, 40, 0), RH=(-0.04, 0.14, 0.46), pel=(x, (DECK + 0.70 * k) / k, zb - 0.06))
        a.key(tb + 0.42, "out", W=(-10, -20, 0), RH=(-0.10, 0.40, 0.42), pel=(x, h0 - 0.03, zb - 0.10), hips=(-4, 0, 0), spine=(-4, 0, 0), chest=(0, 0, 0))
        a.key(tb + 0.44, shaft=(1, -0.42), choke=0.80)
        a.key(tb + 0.58, shaft=(0, -0.42))
        a.key(tb + 0.80, choke=0.0, W=(-20, 10, 0), RH=(-0.40, 0.10, 0.08), RP=(-0.8, -0.8, -0.6))
        topen = tb + 0.36
    elif hero == "tomas":                           # one blow is enough
        ch = 0.62
        a.key(t2 + 0.30, pel=(x, h0, zb - 0.22), hips=(4, -20, 0), spine=(4, -8, 0), chest=(0, -4, 0), RH=(-0.34, 0.30, 0.02), W=(-168, -20, 0), shaft=(0, -0.40), choke=0.0)
        a.key(tb - 0.34, shaft=(1, -0.40))
        a.key(tb - 0.18, choke=ch)
        a.key(tb - 0.22, "smooth", pel=(x, h0 + 0.03, zb - 0.26), hips=(-12, -10, 0), spine=(-12, -4, 0), chest=(-12, 0, 0), W=(-178, -30, 0), RH=(-0.14, 0.82, -0.02), RP=(-1.0, -0.2, 0.1))
        a.key(tb - 0.08, "in", W=(-180, -120, 0), RH=(-0.08, 0.80, 0.30))
        a.key(tb, "lin", W=(-180, -230, 0), RH=(-0.04, 0.10, 0.48), pel=(x, (DECK + 0.70 * k) / k, zb - 0.32), hips=(26, 0, 0), spine=(24, 0, 0), chest=(10, 0, 0), RP=(-0.8, -0.8, -0.2))
        a.touch(tb, 1.375, lambda t: hat + v3(0, 0.13, 0), before=0.08, after=0.16, hard=0.12, name="the lid", tol=0.05)
        a.key(tb + 0.30, W=(-180, -224, 0), RH=(-0.06, 0.14, 0.46), pel=(x, (DECK + 0.74 * k) / k, zb - 0.32), choke=ch)
        a.key(tb + 0.34, shaft=(1, -0.40))
        a.key(tb + 0.56, shaft=(0, -0.40), W=(-182, -110, 0), RH=(-0.22, 0.44, 0.34), choke=ch * 0.5)
        a.key(tb + 0.84, W=(-172, -20, 0), RH=(-0.36, 0.20, 0.06), hips=(4, -10, 0), spine=(8, 0, 0), chest=(0, 0, 0), pel=(x, h0 - 0.03, zb - 0.16), RP=(-0.8, -0.8, -0.6), choke=0.0)
        topen = tb + 0.02
    elif hero == "vesna":                           # both blades in the gap, and over with it
        a.key(t2 + 0.30, pel=(x, h0 - 0.10, zb), hips=(10, 0, 0), spine=(10, 0, 0), RH=(-0.36, 0.36, 0.20), W=(-10, -30, 0), LH=(0.36, 0.36, 0.20), WL=(10, -30, 0))
        a.key(tb - 0.14, "smooth", pel=(x, h0 - 0.02, zb - 0.10), hips=(-2, 0, 0), spine=(-6, 0, 0), chest=(-6, 0, 0), RH=(-0.26, 0.80, 0.14), W=(4, -40, 0), LH=(0.26, 0.80, 0.14), WL=(-4, -40, 0), RP=(-1.0, -0.2, 0.0), LP=(1.0, -0.2, 0.0))
        a.key(tb, "in", pel=(x, (DECK + 0.52 * k) / k, zb - 0.24), hips=(32, 0, 0), spine=(26, 0, 0), chest=(10, 0, 0), RH=(-0.14, 0.10, 0.40), W=(6, 60, 0), LH=(0.14, 0.10, 0.40), WL=(-6, 60, 0), RP=(-1.0, -0.4, 0.0), LP=(1.0, -0.4, 0.0),
              neck=(-10, 0, 0), head=(-8, 0, 0))
        a.touch(tb, 0.56, lambda t: hat + v3(-0.10, 0.0, -0.27), before=0.08, after=0.06, hard=0.26, name="right blade", tol=0.05)
        a.touch(tb, 0.56, lambda t: hat + v3(0.10, 0.0, -0.27), before=0.08, after=0.06, hard=0.26, bone="weapon_L", name="left blade", tol=0.05)
        a.key(tb + 0.26, "smooth", W=(4, 44, 0), WL=(-4, 44, 0), RH=(-0.14, 0.02, 0.42), LH=(0.14, 0.02, 0.42), pel=(x, (DECK + 0.54 * k) / k, zb - 0.26))
        a.key(tb + 0.42, "out", W=(-40, -10, 0), WL=(40, -10, 0), RH=(-0.36, 0.40, 0.26), LH=(0.36, 0.40, 0.26), pel=(x, h0 - 0.08, zb - 0.12), hips=(4, 0, 0), spine=(4, 0, 0), chest=(0, 0, 0))
        a.key(tb + 0.72, RH=(-0.40, 0.06, 0.08), W=(-34, 40, 0), LH=(0.36, 0.06, 0.10), WL=(34, 40, 0), RP=(-0.8, -0.8, -0.6), LP=(0.8, -0.8, -0.6))
        topen = tb + 0.34
    elif own:
        topen = own.hatch(a, SimpleNamespace(x=x, zt=zt, zb=zb, h0=h0, k=k, t2=t2, tb=tb, hat=hat))
    else:                                           # two shots in the lock, and the boot
        a.key(t2 + 0.30, pel=(x, h0, zb - 0.16), hips=(0, -26, 0), spine=(2, -8, 0), chest=(0, -6, 0), LH=(0.14, 0.30, 0.44))
        kick = lambda t, t0: 0.34 * math.exp(-((t - t0) / 0.10)) * sstep((t - t0) / 0.04) if t > t0 else 0.0
        lock = hat + v3(0.0, 0.0, -0.24)
        s1, s2 = tb - 0.24, tb + 0.02
        a.aim_left(s1 - 0.10, s2 + 0.14, lambda t: lock + v3(0, kick(t, s1) + kick(t, s2), 0), a=0.16, b=0.2)
        a.key(s1 + 0.07, "out", LH=(0.14, 0.36, 0.38))
        a.key(s2, LH=(0.14, 0.30, 0.44))
        a.key(s2 + 0.07, "out", LH=(0.14, 0.36, 0.38))
        a.key(s2 + 0.18, pel=(x, h0, zb - 0.20), hips=(-10, 0, 0), spine=(-4, 0, 0), chest=(0, 0, 0), LH=(0.36, 0.20, 0.10))
        a.key(s2 + 0.12, liftR=(DECK, 0, 0), fR=(x - 0.20, zt - 0.10, -24))
        a.key(s2 + 0.26, "smooth", fR=(x - 0.02, zt + 0.10, -4), liftR=(DECK + 0.46, -20, 0))
        a.key(s2 + 0.36, "in", fR=(x + 0.0, hat[2] - 0.22, 0), liftR=(DECK + 0.08, -10, 0), pel=(x, h0 - 0.03, zb - 0.06))
        a.key(s2 + 0.60, "smooth", fR=(x - 0.20, zt - 0.14, -20), liftR=(DECK, 0, 0), pel=(x, h0 - 0.02, zb - 0.12), hips=(0, 0, 0))
        topen = s2 + 0.36
    # a charge from the belt, lit, thrown in
    tt = fr(topen + 0.72)
    z1 = a.at("pel", topen + 0.3)[2]
    if hero != "tomas":
        a.step(topen + 0.16, topen + 0.36, "R", x - 0.18, max(z1 - 0.30, -2.30), -20, h=DECK + 0.05)
        level(a, topen + 0.16, topen + 0.36, "R")
    if hero == "ivo":
        a.item(topen + 0.26, "weapon_L", False)
    if own and hasattr(own, "throw"):
        own.throw(a, SimpleNamespace(x=x, h0=h0, k=k, z1=z1, topen=topen, tt=tt, hat=hat))
    else:
        a.key(topen + 0.28, LH=(0.24, -0.06, 0.06), hips=(4, 0, 0), spine=(8, 0, 0), chest=(0, 0, 0), openL=0.6)
        a.key(tt - 0.22, "smooth", LH=(0.34, 0.44, 0.06), LP=(0.9, -0.4, -0.2), openL=0.0, pel=(x, h0 - 0.02, z1 - 0.04), hips=(-2, 14, 0), spine=(-2, 6, 0), neck=(6, 0, 0), head=(8, 0, 0))
        a.key(tt, "in", LH=(0.16, 0.18, 0.58), pel=(x, h0 - 0.10, z1 + 0.04), hips=(14, -10, 0), spine=(16, -8, 0), chest=(6, -4, 0))
        a.key(tt + 0.08, openL=1.0)
        a.key(tt + 0.14, "out", LH=(0.14, 0.02, 0.52))
    if own and hasattr(own, "leave"):
        tj, tl, te = own.leave(a, SimpleNamespace(x=x, h0=h0, k=k, z1=z1, tt=tt))
    else:
        tj, tl, te = _over_the_tail(a, hero, own, calm, x, h0, z1, tt)
    a.look_at(t2 - 0.1, tt + 0.1, lambda t: hat, w=0.8, a=0.2, b=0.2)
    return a, b, dict(leap=0.46, cans=t1, roof=t2, hatch=tb, open=topen, charge=tt, off=tj, land=tl, boom=te)


# ---------------------------------------------------------------------------------------------------------------------------
# Beaten, but not dead: down on a knee, waiting, and the end nobody saw to
# ---------------------------------------------------------------------------------------------------------------------------

def broken(victim):
    """break: from the fight to one knee; broken: a loop on it; collapse: over he goes. In the fighter's own frame."""
    r = rig(victim)
    k = r.k
    b = Act(r, 1.0, breath=1.4)
    b.pose(0.0, {}, at=(0, -0.10), yaw=0)
    if "grip" in BOSS[victim]:                       # (from the usual place back to the ring, while everything flies about)
        b.key(0.10, choke=0.0)
        b.key(0.30, choke=BOSS[victim]["grip"])
    elif "choke" in BOSS[victim]:
        b.key(0.42, choke=0.0)
    b.key(0.10, "snap", hips=(-10, 6, 0), spine=(-10, 4, 0), chest=(-12, 4, 0), neck=(-10, 0, 0), head=(-20, 0, 0), pel=(0, 0.90, -0.22 * k), armL=0, LH=(0.40, 0.30, 0.20))
    b.step(0.06, 0.28, "L", 0.16 * k, -0.34 * k, 6, h=0.04)
    b.key(0.42, "smooth", hips=(12, -4, 4), spine=(20, 0, 2), chest=(12, 0, 0), neck=(8, 0, 0), head=(12, 0, 0), pel=(0.02, 0.84, -0.06 * k), LH=(0.12, 0.14, 0.26))
    b.step(0.36, 0.60, "L", 0.13 * k, 0.38 * k, 8, h=0.05)
    beaten(b, 0.84, 0.0, 0.0, 0.0)
    b.key(0.93, "out", pel=(0, 0.505, 0), spine=(26, 4, 3), head=(20, -4, 0))
    beaten(b, 1.0, 0.0, 0.0, 0.0)
    w = Act(r, 2.4, breath=0.0)
    beaten(w, 0.0, 0.0, 0.0, 0.0)
    w.extra += [("chest", lambda t: (4.0 * math.sin(2 * math.pi * t / 1.2), 0, 0)), ("spine", lambda t: (2.0 * math.sin(2 * math.pi * t / 1.2), 0, 1.2 * math.sin(2 * math.pi * t / 2.4))),
                ("pel", lambda t: (0.006 * math.sin(2 * math.pi * t / 2.4), 0.007 * math.sin(2 * math.pi * t / 1.2 + 0.6), 0)),
                ("head", lambda t: (-9.0 * max(0.0, math.sin(2 * math.pi * t / 2.4)) ** 2, 5.0 * math.sin(2 * math.pi * t / 2.4), 0)),
                ("LH", lambda t: (0, 0.008 * math.sin(2 * math.pi * t / 1.2), 0))]
    c = Act(r, 1.6, breath=0.0)
    beaten(c, 0.0, 0.0, 0.0, 0.0)
    c.key(0.16, spine=(24, 6, 4), head=(20, 0, 6), W=c.at("W", 0) + np.array([-8.0, 2.0, 0]))
    zk = 0.26 * k
    knees(c, 0.42, 0.0, zk, 0, h=0.50, e="in", hips=(18, 0, 0), spine=(22, 0, 0), chest=(12, 0, 0), neck=(10, 0, 0), head=(14, 0, 0), LH=(0.24, -0.24, 0.14), RH=(-0.30, -0.16, 0.22))
    iron = "grip" in BOSS[victim]                    # (an anchor does not lie flat: well beside him)
    if iron:
        grounded(c, 0.20, 0.30, REACH[victim], THICK[victim], a=0.20, out=0.02)
    drop_weapon(c, 0.30, ((-0.46 if not iron else -0.78) * k - (0.12 if victim == "strahl" else 0.0), 0.05 * k, 0.44 * k), look_matrix((-0.35, 0.0, 1.0)), 0.62)
    fall_prone(c, 0.52, -0.02, zk + 0.36 * k, 0, 0.58, turn=50)
    return b, w, c


# ---------------------------------------------------------------------------------------------------------------------------
# Solving and writing
# ---------------------------------------------------------------------------------------------------------------------------

HEROES = {"hero": "mara", "tomas": "tomas", "vesna": "vesna", "ivo": "ivo"}
# Fighters with a module of their own, tools/fin_<name>.py: boss(victim), mini1(victim), mini2(victim), rider() and what car()
# asks for (CALM, hatch(), perhaps throw(), leave(), away()), and to each its film: film_boss(f, k), film_mini1, film_mini2,
# film_rider, film_car
OWN = tuple(n for n in ("halina", "nobody", "august", "runa", "radek") if os.path.exists(os.path.join(ROOT, "tools", f"fin_{n}.py")))
BOSSES = ("brask", "warden", "kreutz", "general", "commodore", "strahl")
MINIS = ("officer", "duelist")
WAITS = ("break", "broken", "collapse")


def module(hero):
    return importlib.import_module(f"fin_{hero}")


def function(name, film=False):
    """The function behind the first entry of a take (film: the one that films it, in the modules)."""
    if ":" not in name:
        return globals()[name]
    m, f = name.split(":")
    if f == "car" and not film:
        return car
    return getattr(module(m), ("film_" if film else "") + f)


def takes():
    """{take: (function, arguments, (fighter, clip) of the first act, of the second, ...)}"""
    out = {}
    for h in OWN:
        for v in BOSSES:
            out[f"{h}_{v}"] = (f"{h}:boss", (v,), (h, f"f_{v}"), (v, f"f_{h}"))
        for v in MINIS:
            for i in (1, 2):
                out[f"{h}_{v}_{i}"] = (f"{h}:mini{i}", (v,), (h, f"f_{v}_{i}"), (v, f"f_{h}_{i}"))
        out[f"{h}_rider"] = (f"{h}:rider", (), (h, "f_rider"), ("riot_police", f"f_{h}"))
        out[f"{h}_apc"] = (f"{h}:car", (h,), (h, "f_apc"))
    for h, n in HEROES.items():
        for v in BOSSES:
            out[f"{h}_{v}"] = (f"{n}_boss", (v,), (h, f"f_{v}"), (v, f"f_{h}"))
        for v in MINIS:
            for i in (1, 2):
                out[f"{h}_{v}_{i}"] = (f"{n}_mini{i}", (v,), (h, f"f_{v}_{i}"), (v, f"f_{h}_{i}"))
        out[f"{h}_rider"] = ("rider", (h,), (h, "f_rider"), ("riot_police", f"f_{h}"))
        out[f"{h}_apc"] = ("car", (h,), (h, "f_apc"))
    for v in BOSSES + MINIS:
        out[f"wait_{v}"] = ("broken", (v,)) + tuple((v, c) for c in WAITS)
    return out


class Solved(Act):
    """A take that was worked out before: only for asking where things are."""

    def __init__(self, name, d):
        self.rig, self.length, self.n = rig(name), d["length"], len(d["fr"])
        self.dt = self.length / (self.n - 1)
        self.fr, self.items, self.log, self.pet = d["fr"], d["items"], d["log"], d.get("pet")
        self.gp = [self._place(f) for f in self.fr]


def solve(name):
    """Works a take out (or takes it from FINISHER_CACHE) and says what does not fit."""
    fn, args, *who = takes()[name]
    cache = os.environ.get("FINISHER_CACHE")
    f = os.path.join(cache, f"{name}.pkl") if cache else None
    if f and os.path.exists(f):
        return name, pickle.load(open(f, "rb"))
    res = function(fn)(*args)
    if fn == "broken":
        acts, marks, rows = list(res), {}, []
        for a in acts:
            a.solve(0)
            a.solve(1, True)
            rows += a.report(f"{a.rig.name}: ")
    elif res[1] is None:
        acts, marks = [res[0]], res[2]
        acts[0].solve(0)
        acts[0].solve(1, True)
        rows = acts[0].report(f"{acts[0].rig.name}: ")
    else:
        acts, marks = [res[0], res[1]], res[2]
        rows = Duo(*acts).solve(2, True).report()
    d = {"marks": marks, "report": rows,
         "acts": [{"length": a.length, "fr": a.fr, "items": {k: list(v) for k, v in a.items.items()}, "log": a.log,
                   "pet": a.pet.bake(a.length) if a.pet else None} for a in acts]}
    if f:
        os.makedirs(cache, exist_ok=True)
        pickle.dump(d, open(f + ".tmp", "wb"))
        os.replace(f + ".tmp", f)
    return name, d


KEEP = [        # how the game has to read these files: every key as it was written, no meshes to work on
    ("meshes/ensure_tangents", "false"), ("meshes/generate_lods", "false"), ("meshes/create_shadow_meshes", "false"),
    ("animation/remove_immutable_tracks", "false"),
    ("_subresources", '{\n"nodes": {\n"PATH:AnimationPlayer": {\n"optimizer/enabled": false\n}\n}\n}')]


def import_settings(path):
    """The game draws a curve through the keys of these clips. By default the editor throws keys away where nothing moves, and the
    curve would swing far out there (hands by 70 degrees, the links of a chain thirty times their size)."""
    imp = path + ".import"
    if os.path.exists(imp):
        text = open(imp).read()
    else:
        text = (f'[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[deps]\n\n'
                f'source_file="res://assets/models/{os.path.basename(path)}"\n\n[params]\n\n')
    new = text
    for key, value in KEEP:
        line = f"{key}={value}"
        if line in new:
            continue
        new, n = re.subn(rf"^{re.escape(key)}=.*$", lambda m: line, new, flags=re.M)
        if n == 0:
            new = new.rstrip("\n") + f"\n{line}\n"
    if new != text:
        with open(imp, "w") as f:
            f.write(new)


def main():
    import multiprocessing as mp
    only = set(sys.argv[1:])
    names = [n for n, t in takes().items() if not only or n in only or any(w[0] in only for w in t[2:])]
    for n in {w[0] for t in names for w in takes()[t][2:]} | set(HEROES) | set(OWN):
        rig(n)                                                          # built once, shared by the workers
    solved = {}
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as pool:
        for n, d in pool.imap_unordered(solve, names):
            solved[n] = d
            bad = [r for r in d["report"] if not r[3]]
            print(f"  {n}: " + ("fits" if not bad else ", ".join(f"{r[0]} {r[2]:.0f} cm at {r[1]:.2f}" for r in bad)), flush=True)
    files = {}
    for n in takes():
        if n in solved:
            for (who, clip), a in zip(takes()[n][2:], solved[n]["acts"]):
                files.setdefault(who, {})[clip] = (a["length"], a["fr"], {k: R.Track(v) for k, v in a["items"].items()})
    for who, clips in files.items():
        if only and who not in only:
            continue
        path = os.path.join(MODELS, f"fin_{who}.glb")
        R.write_clips(path, rig(who), clips)
        import_settings(path)
        print(f"  fin_{who}.glb: {len(clips)} clips, {os.path.getsize(path) / 1e6:.2f} MB")
    if not only:
        import finisher_shots
        finisher_shots.write(os.path.join(ROOT, "scripts", "data", "finisher_meta.gd"), solved)


if __name__ == "__main__":
    main()
