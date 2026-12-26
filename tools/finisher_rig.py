"""The rig behind the finishers (tools/gen_finishers.py): two fighters in one choreography.

The other animations of the game are written as joint angles, each fighter on their own. In a finisher two bodies have
to meet: a blade has to arrive where a shoulder is, a hand has to close round a wrist, feet have to stay where they
stand. So an Act is keyed by what an animator thinks in - where the pelvis is and which way it faces, where the feet
stand, where the right hand holds the weapon and where the weapon points, what the head looks at - and the joints are
solved for every frame. On top of the keys lie the contacts: `touch` makes a weapon pass exactly through a point of the
other fighter at one moment, `pin_weapon` / `pin_hand` hold on to it, `free_weapon` lets go of a weapon.

Both fighters are written in one space, the stage: y up, the hero at the start on the -Z side looking along +Z, the
victim round the origin looking along -Z, both scenes put at the same spot by the game. Channels and their units:

    pel      x, height, z of the pelvis (x, z in metres on the stage; the height for a fighter of 1.85 m, 0.995 upright)
    yaw      heading in degrees (0 looks along +Z, 180 along -Z, + turns left)
    hips spine chest neck head   further joint angles (pitch, turn, roll) as in the other generators
    fL fR    where a foot stands: x, z, heading; liftL liftR: height of the sole, pitch (+ heel up), roll
    legL legR   1: the leg follows its joint angles (thL shL foL ..) instead, for legs in the air
    kneeL kneeR which way a knee points (in the heading's frame), nothing: with the foot
    RH       right hand: grip of the weapon from the pelvis (left, up, ahead; for a fighter of 1.85 m), W: the weapon's
             direction (turn, pitch + down, roll) - both in the heading's frame; armR 1: the joint angles instead
    choke    where on the shaft the right hand holds it (metres from its usual place towards the head)
    LH WL    the left hand likewise (WL for what it carries: a second weapon, or a shield, which stands upright with its face
             ahead at 0, 0, 0); armL 1: joint angles; shaft: (weight, distance along the weapon from the right hand) the left
             hand holds the weapon too
    RP LP    which way the elbows point, in the chest's frame
    openL openR fingers 0 closed .. 1 flat (rigs with real fingers)

Whoever carries something big on his back (skel.hump: a bone and the corners of the thing in its frame, for a figure of 1.85 m) comes to
lie on that when he goes over backwards: his trunk hangs over it, hands and feet stay where the take has them.

An anchor (Commodore Skarn's) is the weapon in the right hand, its chain hangs from it by itself (anchor_anim; `slack`, `out`, `way`
.. as there); let go, it lies on the ground as anchors do. A long chain in the right hand (skel.chain) hangs and swings by itself (chain_anim: whip, led, coil as there) or lies along a
line that the take gives (`lay`): round a wrist, taut to a hatch. A third one without hands, a dog, has a path and the names
of the clips it plays (`Pet`); its own file holds those.
"""
import math

import numpy as np

import clearance
import cloth_anim
import footwork
import rope_anim
from glb import (FLOAT, GLTF, Anim, Track, _hand_on, _rot, _set_hand, align, euler_deg, evaluate_pose, mat_to_quat, normalize, quat_to_mat, rot_x, rot_y,
                 rot_z, slerp, v3)

FPS = 30
UP = v3(0, 1, 0)
FK = {"uaR": "upperarm_R", "faR": "forearm_R", "haR": "hand_R", "uaL": "upperarm_L", "faL": "forearm_L", "haL": "hand_L",
      "thL": "thigh_L", "shL": "shin_L", "foL": "foot_L", "thR": "thigh_R", "shR": "shin_R", "foR": "foot_R",
      "spine": "spine", "chest": "chest", "neck": "neck", "head": "head"}


def bulk(act, n):
    """A fighter the way somebody else's chain meets them: capsules (starts, ends, radius, radius), a row for each of n frames."""
    sk, k = act.rig.sk, act.rig.k
    rows = [("hips", (0.05, 0, 0), (-0.05, 0, 0), 0.160, 0.160), ("spine", (0, 0, 0), (0, 0.14, 0), 0.155, 0.155), ("chest", (0.05, -0.06, 0), (0.05, 0.16, 0), 0.150, 0.130),
            ("chest", (-0.05, -0.06, 0), (-0.05, 0.16, 0), 0.150, 0.130), ("head", (0, 0.05, 0.01), (0, 0.15, 0.01), 0.115, 0.115)]
    for s in "LR":
        for b, c, r0, r1 in (("upperarm", "forearm", 0.070, 0.060), ("forearm", "hand", 0.055, 0.045), ("thigh", "shin", 0.100, 0.080), ("shin", "foot", 0.100, 0.080)):
            rows.append((f"{b}_{s}", (0, 0, 0), sk.local(f"{c}_{s}") / k, r0, r1))
        rows.append((f"foot_{s}", (0, -0.03, -0.04), (0, -0.05, 0.14), 0.080, 0.060))
    gp = [act.gp[min(i, len(act.gp) - 1)] for i in range(n)]
    ends = [np.array([[P[r[0]] + G[r[0]] @ (np.asarray(r[j], float) * k) for r in rows] for G, P in gp]) for j in (1, 2)]
    return ends[0], ends[1], np.array([r[3] for r in rows]) * k, np.array([r[4] for r in rows]) * k


TACKLE = ("out", "whip", "way", "fly", "roll", "pin", "stuck", "dig", "fist", "sag", "lag", "damp", "route", "slack", "floor")      # see anchor_anim
SPECIAL = ("weapon@aim", "ikL", "ikL@pole", "weaponL@aim", "shield@at", "shield@aim", "shield@pole")


def rad(a):
    return math.radians(a)


def sstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def window(t, a, b, c, d):
    """0 before a, 1 from b to c, 0 after d, smooth between."""
    if t < b:
        return sstep((t - a) / (b - a)) if b > a else (1.0 if t >= b else 0.0)
    if t > c:
        return sstep((d - t) / (d - c)) if d > c else 0.0
    return 1.0


def euler_of(R, near=(0.0, 0.0, 0.0)):
    """(x, y, z) degrees of R = Ry Rx Rz, the solution closest to `near`."""
    x = math.degrees(math.asin(max(-1.0, min(1.0, -R[1, 2]))))
    y = math.degrees(math.atan2(R[0, 2], R[2, 2]))
    z = math.degrees(math.atan2(R[1, 0], R[1, 1]))
    if abs(R[1, 2]) > 0.99999:
        y, z = math.degrees(math.atan2(-R[2, 0], R[0, 0])), 0.0
    best = None
    for e in ((x, y, z), (180.0 - x, y + 180.0, z + 180.0)):
        q = tuple(a - 360.0 * round((a - n) / 360.0) for a, n in zip(e, near))
        d = sum(abs(a - n) for a, n in zip(q, near))
        if best is None or d < best[0]:
            best = (d, q)
    return best[1]


def look_matrix(z, up=UP):
    """Axes of a thing that points along z, its y as close to `up` as it goes."""
    z = normalize(v3(z))
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross(v3(0, 0, 1), z)
    x = normalize(x)
    return np.column_stack([x, np.cross(z, x), z])


class Rig:
    """A fighter's skeleton with its measured body and the stance its animations start from."""

    def __init__(self, name, sk, solid, stance, edge=0, flip=360.0):
        self.name, self.sk, self.solid, self.stance = name, sk, solid, dict(stance)
        self.k = float(sk.gpos["head"][1]) / 1.57
        self.edge = edge        # which side of the weapon cuts: +1 its +Y, -1 its -Y, 0 no edge
        self.flip = flip        # a hammer has two faces: half a turn is as good
        self.second = next((b for b in ("shield_L", "weapon_L") if b in sk.parent), None)      # what the left hand carries ...
        self.two = self.second is not None
        self.scales = sorted(b for b in self.stance if b.startswith("scale:"))
        self.blades = ["weapon"] + (["weapon_L"] if self.second == "weapon_L" and not self.scales_of("weapon_L") else [])

    def scales_of(self, bone):
        """Whether the thing comes and goes (a grenade, a pistol that is put away)."""
        return f"scale:{bone}" in self.stance

    def fk(self, pose):
        names = list(self.sk.names) + [s for s in SPECIAL if s in pose]
        tr = {b: [(0.0, tuple(float(x) for x in pose.get(b, (0, 0, 0))), "smooth")] for b in names + ["root"]}
        tr["root"] = [(0.0, tuple(float(x) * self.k for x in pose.get("root", (0, 0, 0))), "smooth")]
        local, off = evaluate_pose(self.sk, tr, (), 0.0)
        return clearance._pose(self.sk, local, off)


class Act:
    """One fighter's part in a take."""

    lead = 0.035        # the pelvis moves this much ahead of the hands (s), the torso half of it

    def __init__(self, rig, length, breath=1.0):
        self.rig, self.length = rig, float(length)
        self.n = int(round(length * FPS)) + 1
        self.dt = self.length / (self.n - 1)
        self.other = None
        self.keys = {}
        self.touches, self.pins, self.hands, self.frees, self.looks, self.aims = [], [], [], [], [], []
        self.feet, self.meets = [], []
        self.items = {}
        self.extra = []             # (channel, fn(t) -> 3 values) added to the keys
        self.turn = None            # fn(t): degrees the weapon is turned round its shaft on top of all that (hold() does not take it over)
        self.breath = breath
        self.upright = None         # (t0, t1, {channel: (pitch, turn)}): keys in that time bow and turn him no further than this (a long shaft before his chest)
        self.auto_edge = True
        self.no_edge = []           # (t0, t1): the roll as keyed
        self.log = []
        self.apart = False          # True: the chain of an anchor does not pass through the other one
        self.lay = None             # fn(t, the hand) -> (points along the chain, weight), see chain_anim
        self.pet = None             # a Pet
        self.fr = None              # solved frames: (local, off, {bone: translation})
        self.gp = None
        self._drop = None
        self.floor = 0.0
        self.pose(0.0, rig.stance)

    # -- keys -----------------------------------------------------------------------------------------------------
    def key(self, t, e="smooth", **ch):
        for c, v in ch.items():
            if not isinstance(v, (tuple, list, np.ndarray)):
                v = (v, 0.0, 0.0)
            v = tuple(float(x) for x in v) + (0.0,) * (3 - len(v))
            if self.upright and c in self.upright[2] and self.upright[0] <= t <= self.upright[1]:
                v = tuple(min(x, y) for x, y in zip(v, self.upright[2][c])) + v[2:]
            self.keys.setdefault(c, [])
            k = [q for q in self.keys[c] if abs(q[0] - t) > 1e-5]
            k.append((float(t), v, e))
            k.sort(key=lambda q: q[0])
            self.keys[c] = Track(k)
        return self

    def hold(self, t, *chs):
        """Repeats the present value of the channels at t (they rest until then)."""
        for c in chs or list(self.keys):
            self.key(t, **{c: self.at(c, t)})
        return self

    def at(self, c, t):
        tr = self.keys.get(c)
        v = np.zeros(3) if tr is None else Anim.sample(tr, min(max(t, 0.0), self.length))
        for n, fn in self.extra:
            if n == c:
                v = v + np.array(fn(t))
        return v

    def pose(self, t, p, e="smooth", at=None, yaw=None, y=None, feet=True, arms=True, body=True, only=None):
        """Keys every channel from a pose written as joint angles (the stances and strikes of the other animations)."""
        r, k = self.rig, self.rig.k
        p = {**r.stance, **p}
        G, P = r.fk(p)
        if at is None:
            q = self.at("pel", t) if "pel" in self.keys else np.zeros(3)
            at = (q[0], q[2])
        if yaw is None:
            yaw = self.at("yaw", t)[0] if "yaw" in self.keys else 0.0
        H = rot_y(rad(yaw))
        ro = v3(p.get("root", (0, 0, 0)))
        o = H @ v3(ro[0] * k, 0, ro[2] * k)
        c = {}
        if body:
            c.update(pel=(at[0] + o[0], (0.995 + ro[1]) if y is None else y, at[1] + o[2]), yaw=yaw, hips=p.get("hips", (0, 0, 0)))
            for n in ("spine", "chest", "neck", "head"):
                c[n] = p.get(n, (0, 0, 0))
        if feet:
            for s in "LR":
                b = f"foot_{s}"
                hp, fy, _ = euler_of(G[b])
                gx, gz, h = self._sole(P[b], fy, hp)
                w = H @ v3(gx, 0, gz)
                c[f"f{s}"] = (at[0] + w[0], at[1] + w[2], fy + yaw)
                c[f"lift{s}"] = (max(0.0, h) if h > 0.07 * k else 0.0, hp if hp > 0 or h > 0.07 * k else 0.0, 0)
                c[f"leg{s}"] = 0.0
                for q, n in (("th", "thigh"), ("sh", "shin"), ("fo", "foot")):
                    c[f"{q}{s}"] = p.get(f"{n}_{s}", (0, 0, 0))
        if arms:
            hy = p.get("hips", (0, 0, 0))
            if "weapon" in P:
                a = p.get("weapon@aim", (0, 0, 0))
                x, yy, z = euler_of(G["weapon"], (a[1] + hy[0], a[0] + hy[1], a[2]))
                c["RH"] = (P["weapon"] - P["hips"]) / k
                c["W"] = (yy, x, z)
            if r.second:
                a = p.get("shield@aim" if r.second == "shield_L" else "weaponL@aim", (0, 0, 0))
                x, yy, z = euler_of(G[r.second], (a[1] + hy[0], a[0] + hy[1], a[2]))
                c["WL"] = (yy, x, z)
            g = r.sk.grip
            c["LH"] = (P["hand_L"] - G["hand_L"][:, 1] * g - P["hips"]) / k
            c["armR"] = 0.0
            ik = p.get("ikL", (0, 0, 0))
            c["shaft"] = (min(1.0, ik[0]), ik[1], 0)
            c["armL"] = 0.0 if "weaponL@aim" in p or "shield@at" in p else 1.0
            for q, n in (("ua", "upperarm"), ("fa", "forearm"), ("ha", "hand")):
                for s in "LR":
                    c[f"{q}{s}"] = p.get(f"{n}_{s}", (0, 0, 0))
        if only:
            c = {n: v for n, v in c.items() if n in only}
        for b in r.scales:
            self.items.setdefault(b, Track([(0.0, tuple(float(x) for x in r.stance[b]), "smooth")]))
        return self.key(t, e, **c)

    def item(self, t, name, on):
        """Shows or hides a thing in a hand (bones the characters scale down while they are not in use)."""
        b = f"scale:{name}"
        tr = [q for q in self.items.get(b, []) if abs(q[0] - t) > 1e-5]
        if tr:
            tr.append((t - 0.02, Anim.sample(Track(tr), t - 0.02), "lin"))
        tr.append((float(t), ((1.0 if on else 0.001), 0.0, 0.0), "lin"))
        tr.sort(key=lambda q: q[0])
        self.items[b] = Track(tr)

    def shown(self, bone, t):
        """Whether a thing in a hand is there at t."""
        tr = self.items.get(f"scale:{bone}")
        return not tr or float(Anim.sample(tr, t)[0]) > 0.5

    def step(self, t0, t1, s, x, z, yaw=None, h=0.09, e="smooth", roll=True):
        """The foot goes from where it stands to (x, z)."""
        c = f"f{s}"
        a = self.at(c, t0)
        yaw = a[2] if yaw is None else yaw
        self.key(t0, **{c: a, f"lift{s}": self.at(f"lift{s}", t0)})
        self.key(t0 + (t1 - t0) * 0.42, "smooth", **{f"lift{s}": (h, 28 if roll else 6, 0)})
        self.key(t0 + (t1 - t0) * 0.86, "smooth", **{f"lift{s}": (h * 0.22, -14 if roll else 0, 0)})
        self.key(t1, "smooth", **{f"lift{s}": (0, 0, 0)})
        self.key(t1, e, **{c: (x, z, yaw)})
        self.log.append((float(t1), s))
        return self

    def path(self, t0, t1, fn, c="pel", n=None):
        """Keys a channel along a function of 0 .. 1 (a flight)."""
        n = n or max(2, int(round((t1 - t0) * FPS)))
        for i in range(n + 1):
            u = i / n
            self.key(t0 + (t1 - t0) * u, "lin", **{c: fn(u)})
        return self

    # -- contacts ---------------------------------------------------------------------------------------------------
    def touch(self, t, u, target, before=0.22, after=0.25, bone="weapon", name="", tol=0.05, hard=0.0):
        """The point `u` metres along the weapon passes through target(t) at t. hard: stays exact this long."""
        self.touches.append(dict(t=t, u=v3(0, 0, u) if not hasattr(u, "__len__") else v3(u), fn=target, a=before, b=after, bone=bone, name=name, tol=tol,
                                 hard=hard))
        return self

    def put(self, u, target, pel, yaw=0.0, aim=(0.0, 0.0, 0.0), bone="weapon"):
        """The channels with which the point u (metres along the weapon, or a point of it) is at target: for a pelvis at pel and a
        heading of yaw, the thing turned to aim (yaw, pitch, roll). What touch() then has to correct is next to nothing."""
        H = rot_y(rad(yaw))
        q = v3(target) - H @ euler_deg(aim[1], aim[0], aim[2]) @ (v3(0, 0, u) if not hasattr(u, "__len__") else v3(u))
        o = H.T @ (q - v3(pel[0], pel[1] * self.rig.k, pel[2])) / self.rig.k
        return {"RH" if bone == "weapon" else "LH": tuple(o), "W" if bone == "weapon" else "WL": tuple(aim)}

    def pin_weapon(self, t0, t1, fn, a=0.1, b=0.2, bone="weapon"):
        """fn(t) -> (grip or None, direction matrix or None) holds the weapon from t0 to t1."""
        self.pins.append(dict(t0=t0, t1=t1, fn=fn, a=a, b=b, bone=bone))
        return self

    def pin_hand(self, s, t0, t1, fn, a=0.12, b=0.2, name="", tol=0.05):
        """fn(t) -> (palm, None | axis it closes round | the hand's axes)."""
        self.hands.append(dict(s=s, t0=t0, t1=t1, fn=fn, a=a, b=b, name=name, tol=tol))
        return self

    def free_weapon(self, t0, t1, fn, bone="weapon"):
        """The weapon leaves the hand: fn(t) -> (position, axes)."""
        self.frees.append(dict(t0=t0, t1=t1, fn=fn, bone=bone))
        return self

    def pin_foot(self, s, t0, t1, fn, a=0.1, b=0.12):
        """fn(t) -> (the spot under the ankle, heading, pitch): the foot stands on something that moves."""
        self.feet.append(dict(s=s, t0=t0, t1=t1, fn=fn, a=a, b=b))
        return self

    def meet(self, t, bone, off, fn, before=0.18, after=0.18, hard=0.0, name="", tol=0.05, w=(1.0, 1.0, 1.0)):
        """The whole body is moved so that a point of it is at fn(t): a forehead, a knee, a shoulder."""
        self.meets.append(dict(t=t, bone=bone, off=off, fn=fn, a=before, b=after, hard=hard, name=name, tol=tol, w=v3(w), d=np.zeros(3)))
        return self

    def look_at(self, t0, t1, fn, w=1.0, a=0.18, b=0.3):
        self.looks.append(dict(t0=t0, t1=t1, fn=fn, w=w, a=a, b=b))
        return self

    def aim_left(self, t0, t1, fn, a=0.15, b=0.25, up=UP):
        """The left forearm (and the pistol in the hand) points at fn(t); LH says where the hand is."""
        self.aims.append(dict(t0=t0, t1=t1, fn=fn, a=a, b=b, up=up))
        return self

    def _toward(self, c, t, A, B, w):
        """From the axes A to B by w (0-1), the same way round as in the frame before (c remembers it): where the two are half a
        turn apart, the shorter way is once this one and once the other, and the weapon would jump."""
        if w > 0.999:
            c.pop("way", None)
            return B
        q = mat_to_quat(A.T @ B)
        t0, q0 = c.get("way", (t, q))
        if float(q @ q0) < 0 if 0 < t - t0 < 1.5 * self.dt else q[3] < 0:
            q = -q
        c["way"] = (t, q)
        s = float(np.linalg.norm(q[:3]))
        return A @ _rot(q[:3] / s, 2 * math.atan2(s, q[3]) * w) if s > 1e-9 else A

    # -- asking for places --------------------------------------------------------------------------------------------
    def _gp(self, t):
        x = min(max(t / self.dt, 0.0), self.n - 1.0)
        i = min(int(x), self.n - 2)
        return i, x - i

    def pt(self, bone, off=(0, 0, 0), t=0.0):
        """A point of the solved fighter (offset in the bone's frame, in metres of a 1.85 m body)."""
        if self.gp is None:
            p = v3(self.at("pel", t)) * v3(1, self.rig.k, 1) if "pel" in self.keys else np.zeros(3)
            return p + rot_y(rad(self.at("yaw", t)[0])) @ ((self.rig.sk.gpos[bone] - self.rig.sk.gpos["hips"]) + v3(off) * self.rig.k)
        i, f = self._gp(t)
        o = v3(off) * self.rig.k
        (G0, P0), (G1, P1) = self.gp[i], self.gp[i + 1]
        return (P0[bone] + G0[bone] @ o) * (1 - f) + (P1[bone] + G1[bone] @ o) * f

    def wpt(self, u, t, bone="weapon"):
        """A point of the weapon, u metres along it."""
        return self.pt(bone, v3(0, 0, u) / self.rig.k, t)

    def ax(self, bone, v, t):
        if self.gp is None:
            return v3(v)
        i, f = self._gp(t)
        return normalize((self.gp[i][0][bone] @ v3(v)) * (1 - f) + (self.gp[i + 1][0][bone] @ v3(v)) * f)

    def mat(self, bone, t):
        if self.gp is None:
            return np.eye(3)
        i, f = self._gp(t)
        return quat_to_mat(slerp(mat_to_quat(self.gp[i][0][bone]), mat_to_quat(self.gp[i + 1][0][bone]), f))

    # -- solving -------------------------------------------------------------------------------------------------------
    def _sole(self, ank, fy, p):
        """Where a foot stands whose ankle is at `ank`: x, z of the ankle's spot on the ground, height of the sole."""
        d = self._ankle(0, 0, fy, 0, p)
        return ank[0] - d[0], ank[2] - d[2], ank[1] - d[1]

    def _ankle(self, x, z, fy, h, p):
        k = self.rig.k
        b = v3(0, 0, 0.135 * k) if p > 0 else v3(0, 0, -0.055 * k)
        ah = self.rig.sk.gpos["foot_L"][1]
        return v3(x, h, z) + rot_y(rad(fy)) @ (b + rot_x(rad(p)) @ (v3(0, ah, 0) - b))

    def _globals(self, L, off):
        return clearance._pose(self.rig.sk, L, off)

    def _leg(self, L, G, P, s, t, yaw):
        sk, k = self.rig.sk, self.rig.k
        w = self.at(f"leg{s}", t)[0]
        x, z, fy = self.at(f"f{s}", t)
        h, pit, rol = self.at(f"lift{s}", t)
        held = 0.0
        for c in self.feet:
            q = window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"]) if c["s"] == s else 0.0
            if q > 0:
                p, yw, pi_ = c["fn"](min(max(t, c["t0"]), c["t1"]))
                x, h, z = v3(x, h, z) * (1 - q) + v3(p) * q
                fy += ((yw - fy + 180) % 360 - 180) * q
                pit += (pi_ - pit) * q
                rol *= 1 - q
                w *= 1 - q
                held = max(held, q)
        hip = P[f"thigh_{s}"]
        l1 = float(np.linalg.norm(sk.local(f"shin_{s}")))
        l2 = float(np.linalg.norm(sk.local(f"foot_{s}")))
        lim = (l1 + l2) * 0.994
        ank = self._ankle(x, z, fy, h, pit)
        short = 0.0
        if np.linalg.norm(ank - hip) > lim and h < 0.05 and w < 0.5 and held < 0.5:     # the heel comes up before the foot slips
            for q in range(int(max(pit, 0)) + 2, 66, 2):
                a = self._ankle(x, z, fy, h, q)
                if np.linalg.norm(a - hip) <= lim:
                    break
            pit, ank = q, a
            d = ank - hip
            if np.linalg.norm(d) > lim:
                hor = math.hypot(d[0], d[2])
                short = -d[1] - math.sqrt(max(0.0, lim * lim - hor * hor)) if hor < lim else 0.3
                short = max(0.0, short)
        kn = self.at(f"knee{s}", t)
        if np.any(np.abs(kn) > 1e-3):
            pole = rot_y(rad(yaw)) @ kn
        else:
            dy = (fy - yaw + 180) % 360 - 180
            out = 0.14 if s == "L" else -0.14
            pole = rot_y(rad(yaw + 0.6 * max(-80, min(80, dy)))) @ v3(out, 0.05, 1.0)
        d = ank - hip
        dist = min(max(float(np.linalg.norm(d)), abs(l1 - l2) + 0.02), l1 + l2 - 1e-3)
        n = normalize(d)
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
        hh = math.sqrt(max(0.0, l1 * l1 - a * a))
        side = pole - n * float(pole @ n)
        side = normalize(side) if np.linalg.norm(side) > 1e-3 else normalize(np.cross(n, v3(1, 0, 0)))
        K = hip + n * a + side * hh
        if K[1] < 0.062 * k + self.floor and w < 0.99:                     # no knee in the ground
            best = None
            for g in range(5, 100, 5):
                for sg in ((1, -1) if s == "R" else (-1, 1)):
                    q = _rot(n, rad(g * sg)) @ side
                    if (hip + n * a + q * hh)[1] >= 0.062 * k + self.floor:
                        best = q
                        break
                if best is not None:
                    break
            if best is not None:
                side = best
                K = hip + n * a + side * hh
        A = hip + n * dist
        y1, y2 = -normalize(K - hip), -normalize(A - K)
        fwd = side if hh > 1e-3 else normalize(pole)
        X = normalize(np.cross(y1, fwd - y1 * float(fwd @ y1)))
        G1 = np.column_stack([X, y1, np.cross(X, y1)])
        X2 = normalize(X - y2 * float(X @ y2))
        G2 = np.column_stack([X2, y2, np.cross(X2, y2)])
        Gf = rot_y(rad(fy)) @ rot_x(rad(pit)) @ rot_z(rad(rol))
        want = (G["hips"].T @ G1, G1.T @ G2, G2.T @ Gf)
        for b, m in zip((f"thigh_{s}", f"shin_{s}", f"foot_{s}"), want):
            L[b] = m if w < 1e-3 else (L[b] if w > 0.999 else quat_to_mat(slerp(mat_to_quat(m), mat_to_quat(L[b]), w)))
        return short * (1.0 - w)

    def _arm(self, L, G, P, s, target, how, pole, w=1.0):
        """Solves an arm for a palm at `target`. how: ("shaft", axis, both ways?) | ("hand", axes) | None.
        Returns how far the hand is out of reach."""
        sk = self.rig.sk
        ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
        g = sk.grip
        l1 = float(np.linalg.norm(sk.local(fa)))
        l2 = float(np.linalg.norm(sk.local(hd)))
        ru, rf = normalize(sk.local(fa)), normalize(sk.local(hd))
        S = P[ua]
        Gp = G[sk.parent[ua]]
        pd = Gp @ v3(pole)
        f = normalize(target - S)
        Gfa = align(rf, f)
        R, tw = None, 0.0
        start = getattr(self, "start", {}).get(s)       # (moves.py: which of two possible answers is meant)
        if start is not None:
            f, how = Gp @ start[0], (how[0], how[1] * start[1], False)
        for _ in range(6):
            if how is None:
                W = target - f * g
            elif how[0] == "hand":
                R = how[1]
                W = target + R[:, 1] * g
            else:
                best = None
                for sg in ((1.0, -1.0) if how[2] else (1.0,)):
                    R_, tw_ = _hand_on(f, how[1] * sg, Gfa)
                    if best is None or abs(tw_) < abs(best[1]) - 0.35:
                        best = (R_, tw_)
                R, tw = best
                W = target + R[:, 1] * g
            d_vec = W - S
            far = float(np.linalg.norm(d_vec))
            d = min(max(far, abs(l1 - l2) + 0.02), (l1 + l2) * 0.997)
            n = normalize(d_vec)
            a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            h = math.sqrt(max(0.0, l1 * l1 - a * a))
            q = pd - n * float(pd @ n)
            q = normalize(q) if np.linalg.norm(q) > 1e-3 else normalize(np.cross(n, v3(0, 0, 1)))
            E = S + n * a + q * h
            T = S + n * d
            Gua = align(Gp @ ru, E - S) @ Gp
            Gfa = align(Gua @ rf, T - E) @ Gua
            f = normalize(T - E) if start is None else normalize(f + normalize(T - E))
        L2 = dict(L)
        L2[ua], L2[fa] = Gp.T @ Gua, Gua.T @ Gfa
        G2 = dict(G)
        G2[ua], G2[fa] = Gua, Gfa
        if how is None:
            pass                                  # the hand's own angles stay
        elif how[0] == "hand":
            rel = Gfa.T @ R
            tw = math.atan2(rel[0, 2] - rel[2, 0], rel[0, 0] + rel[2, 2])
            _set_hand(sk, L2, G2, s, R, tw)
        else:
            _set_hand(sk, L2, G2, s, R, tw)
        for b in (ua, fa, hd):
            L[b] = L2[b] if w > 0.999 else quat_to_mat(slerp(mat_to_quat(L[b]), mat_to_quat(L2[b]), w))
        return max(0.0, far - (l1 + l2) * 0.997), normalize(S - W)

    def _over_hump(self, L, off):
        """Keeps what he carries on his back out of the ground: he is lifted, the pelvis hangs lower than the chest, the head falls back,
        the feet stay where they are. Changes L; returns the new offset."""
        sk, k = self.rig.sk, self.rig.k
        bone, pts = sk.hump
        low = lambda G, P: min(float((P[bone] + G[bone] @ (v3(p) * k))[1]) for p in pts) - self.floor
        G0, P0 = self._globals(L, off)
        y = low(G0, P0)
        if y >= 0.0:
            return off
        w = sstep((float(G0["hips"][1, 2]) - 0.30) / 0.45) * min(1.0, -y / (0.16 * k))
        for b, a in (("hips", 30.0), ("spine", -16.0), ("chest", -14.0), ("neck", -15.0), ("head", -12.0)):
            L[b] = L[b] @ rot_x(rad(a * w))
        off = off - v3(0, low(*self._globals(L, off)), 0)
        G, P = self._globals(L, off)
        for s in "LR":
            th, sh, fo = f"thigh_{s}", f"shin_{s}", f"foot_{s}"
            knee = P0[sh] - 0.5 * (P0[th] + P0[fo])
            footwork.bend(sk, L, G, P, s, P0[fo], G0[fo], normalize(knee + G0["hips"][:, 2] * 0.10), 1.0)
        return off

    def _base_weapon(self, t, P0, H, bone="weapon"):
        k = self.rig.k
        c, o = ("W", "RH") if bone == "weapon" else ("WL", "LH")
        y, x, z = self.at(c, t)
        if self.turn and bone == "weapon":
            z += self.turn(t)
        return P0 + H @ (self.at(o, t) * k), H @ euler_deg(x, y, z)

    def _choke(self, t, bone="weapon"):
        return float(self.at("choke", t)[0]) if bone == "weapon" and "choke" in self.keys else 0.0

    def _pelvis(self, t):
        tl = min(t + self.lead, self.length)
        w = sstep(t / 0.12) * sstep((self.length - t) / 0.12)
        tl = t + (tl - t) * w
        p = self.at("pel", tl)
        H = rot_y(rad(self.at("yaw", tl)[0]))
        y = p[1] * self.rig.k
        if self._drop is not None:
            y -= float(np.interp(t, np.arange(self.n) * self.dt, self._drop))
        q = v3(p[0], y, p[2])
        for c in self.meets:
            q = q + c["d"] * window(t, c["t"] - c["a"], c["t"], c["t"] + c["hard"], c["t"] + c["hard"] + c["b"])
        return q, H, tl

    def _weapon(self, t, P0, H, bone="weapon"):
        """The weapon with its contacts: (grip, axes, how firmly it is held in place)."""
        g, Gw = self._base_weapon(t, P0, H, bone)
        firm = 0.0
        for c in self.touches:
            if c["bone"] != bone:
                continue
            w = window(t, c["t"] - c["a"], c["t"], c["t"] + c["hard"], c["t"] + c["hard"] + c["b"])
            if w <= 0:
                continue
            if "_d" not in c or c["_it"] != self._it:
                Pt, Ht, _ = self._pelvis(c["t"])
                gt, Gt = self._base_weapon(c["t"], Pt, Ht, bone)
                gt = gt - Gt[:, 2] * self._choke(c["t"], bone)
                c["_d"] = c["fn"](c["t"]) - (gt + Gt @ c["u"])
                c["_it"] = self._it
            if c["hard"] > 0 and c["t"] <= t <= c["t"] + c["hard"]:
                d = c["fn"](t) - (g - Gw[:, 2] * self._choke(t, bone) + Gw @ c["u"])
            else:
                d = c["_d"]
            g = g + d * w
            firm = max(firm, w)
        for c in self.pins:
            if c["bone"] != bone:
                continue
            w = window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"])
            if w <= 0:
                continue
            p, R = c["fn"](min(max(t, c["t0"]), c["t1"]))
            if R is not None:
                Gw = self._toward(c, t, Gw, R, w)
            if p is not None:
                g = g * (1 - w) + v3(p) * w
            firm = max(firm, w)
        return g, Gw, firm

    def _frame(self, i):
        r, sk, k = self.rig, self.rig.sk, self.rig.k
        t = i * self.dt
        P0, H, tl = self._pelvis(t)
        yaw = self.at("yaw", tl)[0]
        half = t + (tl - t) * 0.5
        L = {b: np.eye(3) for b in sk.names}
        for c, b in FK.items():
            L[b] = euler_deg(*self.at(c, half if c in ("spine", "chest") else t))
        L["hips"] = H @ euler_deg(*self.at("hips", tl))
        br = self.breath * self.at("breath", t)[0] if "breath" in self.keys else self.breath
        if br:
            s = math.sin(2 * math.pi * 0.42 * t * (1.0 + 0.5 * max(0.0, br - 1)))
            L["chest"] = L["chest"] @ euler_deg(-1.1 * br * s, 0, 0)
            L["neck"] = L["neck"] @ euler_deg(0.6 * br * s, 0, 0)
        off = P0 - sk.gpos["hips"]
        G, P = self._globals(L, off)
        for c in self.looks:
            w = c["w"] * window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"])
            if w <= 0:
                continue
            d = G["chest"].T @ normalize(v3(c["fn"](t)) - P["head"] - G["head"] @ v3(0, 0.1 * k, 0))
            ya = max(-78.0, min(78.0, math.degrees(math.atan2(d[0], d[2]))))
            pi_ = max(-46.0, min(48.0, -math.degrees(math.asin(max(-1, min(1, d[1]))))))
            t1, y1 = c.get("last", (t, ya))               # (behind his back it changes sides: the head takes its time for that)
            if 0 < t - t1 < 1.5 * self.dt:
                ya = max(y1 - 24.0, min(y1 + 24.0, ya))
            c["last"] = (t, ya)
            for b, q in (("neck", 0.36), ("head", 0.64)):
                m = euler_deg(pi_ * q, ya * q, 0)
                L[b] = quat_to_mat(slerp(mat_to_quat(L[b]), mat_to_quat(m), w))
        G, P = self._globals(L, off)
        drop = 0.0
        for s in "LR":
            drop = max(drop, self._leg(L, G, P, s, t, yaw))
        if getattr(sk, "hump", None):
            off = self._over_hump(L, off)
            G, P = self._globals(L, off)
        # the right arm carries the weapon
        trans = {}
        free = {c["bone"]: c for c in self.frees if c["t0"] - 1e-6 <= t <= c["t1"] + 1e-6}
        out = {"short": 0.0, "drop": drop}
        aR = self.at("armR", t)[0]
        hR = [(window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"]), c) for c in self.hands if c["s"] == "R"]
        rp = self.at("RP", t)
        rp = rp if np.any(np.abs(rp) > 1e-3) else v3(-0.55, -1.0, -0.45)
        lp = self.at("LP", t)
        lp = lp if np.any(np.abs(lp) > 1e-3) else v3(0.55, -1.0, -0.40)
        g, Gw, firm = self._weapon(t, P0, H)
        armed = "weapon" in sk.parent
        if armed and aR < 0.999 and "weapon" not in free:
            e, back = self._arm(L, G, P, "R", g, ("shaft", Gw[:, 2], False), rp, 1.0 - aR)
            out["short"] = e
            if e > 0:
                g = g + back * e
            G, P = self._globals(L, off)
        elif aR < 0.999:                              # an empty hand
            y = self.at("RH", t) * k
            self._arm(L, G, P, "R", P0 + H @ y, None, rp, 1.0 - aR)
            G, P = self._globals(L, off)
        for w, c in hR:
            if w > 0:
                p, ax = c["fn"](min(max(t, c["t0"]), c["t1"]))
                how = None if ax is None else (("hand", ax) if np.ndim(ax) == 2 else ("shaft", normalize(v3(ax)), True))
                e, _ = self._arm(L, G, P, "R", v3(p), how, rp, w)
                if w > 0.999:
                    out["handR"] = max(out.get("handR", 0.0), e)
                G, P = self._globals(L, off)
        if armed and "weapon" not in free:
            L["weapon"] = G["hand_R"].T @ Gw
            G, P = self._globals(L, off)
        # the left one: its own way, on the shaft, at something
        aL = self.at("armL", t)[0]
        if aL < 0.999:
            if r.two and r.second not in free and self.shown(r.second, t):
                gl, Gl, _ = self._weapon(t, P0, H, r.second)
                ai = [(window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"]), c) for c in self.aims]
                for w, c in ai:
                    if w > 0:
                        d = normalize(v3(c["fn"](t)) - gl)
                        z = c["up"] - d * float(c["up"] @ d)
                        z = normalize(z) if np.linalg.norm(z) > 1e-3 else normalize(np.cross(d, v3(1, 0, 0)))
                        m = np.column_stack([np.cross(-d, z), -d, z])
                        Gl = self._toward(c, t, Gl, m, w)
                aimed = max([w for w, _ in ai] or [0.0])
                how = ("hand", Gl) if self.rig.name == "ivo" and aimed > 0.5 else ("shaft", Gl[:, 1 if r.second == "shield_L" else 2], False)
                e, back = self._arm(L, G, P, "L", gl, how, lp, 1.0 - aL)
                out["shortL"] = e
                G, P = self._globals(L, off)
                L[r.second] = G["hand_L"].T @ Gl
            else:
                self._arm(L, G, P, "L", P0 + H @ (self.at("LH", t) * k), None, lp, 1.0 - aL)
            G, P = self._globals(L, off)
        sh = self.at("shaft", t)
        if sh[0] > 0.01 and armed:
            w = min(1.0, sh[0])
            lo = getattr(sk, "slide", None) or 0.12 * k
            for _ in range(3):
                best = None
                for q in np.linspace(1.0, min(1.0, lo / max(abs(sh[1]), 1e-3)), 7):
                    L3 = dict(L)
                    e, back = self._arm(L3, G, P, "L", P["weapon"] + G["weapon"][:, 2] * sh[1] * q, ("shaft", G["weapon"][:, 2], True), lp, w)
                    if best is None or e < best[0] - 1e-4:
                        best = (e, back, L3)
                    if e <= 1e-4:
                        break
                if best[0] < 0.004 or w < 0.6 or firm > 0.9:
                    break
                g = g + best[1] * best[0] * w       # out of reach: the right hand brings the weapon closer
                self._arm(L, G, P, "R", g, ("shaft", Gw[:, 2], False), rp, 1.0 - aR)
                G, P = self._globals(L, off)
                L["weapon"] = G["hand_R"].T @ Gw
                G, P = self._globals(L, off)
            out["shaft"] = best[0]
            L.update({b: best[2][b] for b in ("upperarm_L", "forearm_L", "hand_L")})
            G, P = self._globals(L, off)
        for c in self.hands:
            if c["s"] != "L":
                continue
            w = window(t, c["t0"] - c["a"], c["t0"], c["t1"], c["t1"] + c["b"])
            if w > 0:
                p, ax = c["fn"](min(max(t, c["t0"]), c["t1"]))
                how = None if ax is None else (("hand", ax) if np.ndim(ax) == 2 else ("shaft", normalize(v3(ax)), True))
                e, _ = self._arm(L, G, P, "L", v3(p), how, lp, w)
                if w > 0.999:
                    out["handL"] = max(out.get("handL", 0.0), e)
                G, P = self._globals(L, off)
        ch = self._choke(t)
        if "choke" in self.keys and armed and "weapon" not in free:
            trans["weapon"] = sk.local("weapon") - L["weapon"][:, 2] * ch
        for b, c in free.items():
            p, R = c["fn"](t)
            h = sk.parent[b]
            L[b] = G[h].T @ R
            trans[b] = G[h].T @ (v3(p) - P[h])
        for S, (a, b, v) in getattr(sk, "open", {}).items():
            c = f"open{S}"
            if c in self.keys:
                o = float(self.at(c, t)[0])
            elif S == "L":
                o = 0.0 if r.second and aL < 0.5 and r.second not in free and self.shown(r.second, t) else 0.62 * (1.0 - min(1.0, sh[0]))
            else:
                o = 0.7 if "weapon" in free else 0.0
            ang = float(np.linalg.norm(v))
            L[f"fingers_{S}"] = rot_z(a * o)
            L[f"fingertips_{S}"] = rot_z(b * min(1.0, o * 0.92))
            L[f"thumb_{S}"] = _rot(v / max(ang, 1e-9), ang * min(1.0, o * 1.15)) if ang > 1e-6 else np.eye(3)
        out["firm"] = firm
        return (L, off, trans), out

    def _place(self, f):
        """Globals of a solved frame, with weapons that left the hand."""
        L, off, tr = f
        G, P = self._globals(L, off)
        for b, v in tr.items():
            h = self.rig.sk.parent[b]
            P[b] = P[h] + G[h] @ v
        return G, P

    def solve(self, it=0, final=False):
        if self.gp is not None:
            for c in self.meets:
                c["d"] = c["d"] + (v3(c["fn"](c["t"])) - self.pt(c["bone"], c["off"], c["t"])) * c["w"]
        self._it = (it, 0)
        self._drop = None
        res = [self._frame(i) for i in range(self.n)]
        d = np.array([o["drop"] for _, o in res])
        if d.max() > 1e-4:
            m = np.array([d[max(0, i - 2):i + 3].max() for i in range(self.n)])
            ker = np.exp(-0.5 * (np.arange(-4, 5) / 1.6) ** 2)
            self._drop = np.convolve(np.pad(m, 4, mode="edge"), ker / ker.sum(), "valid")
            self._it = (it, 1)
            res = [self._frame(i) for i in range(self.n)]
        self.info = [o for _, o in res]
        self.fr = [f for f, _ in res]
        if self.rig.edge and self.auto_edge:
            for b in self.rig.blades:
                self._edges(b)
        if final:
            self._finish()
        self.gp = [self._place(f) for f in self.fr]
        if final:
            steady(self)

    def _edges(self, bone):
        """Turns the blade so that its edge leads: a cut is a cut and no slap."""
        gp = [self._place(f) for f in self.fr]
        n = self.n
        free = [any(c["bone"] == bone and c["t0"] - 1e-6 <= i * self.dt <= c["t1"] + 1e-6 for c in self.frees) for i in range(n)]
        u = {"hero": 1.6, "vesna": 0.38}.get(self.rig.name, 0.65 * self.rig.k)
        tip = np.array([P[bone] + G[bone][:, 2] * u for G, P in gp])
        v = np.gradient(tip, self.dt, axis=0)
        z = np.array([G[bone][:, 2] for G, P in gp])
        v -= z * (v * z).sum(1)[:, None]
        sp = np.linalg.norm(v, axis=1)
        phi, w = np.zeros(n), np.zeros(n)
        last = 0.0
        for i in range(n):
            t = i * self.dt
            w[i] = sstep((sp[i] - 3.0) / 4.0)
            if free[i] or any(a <= t <= b for a, b in self.no_edge) or any(
                    c["bone"] == bone and c["t0"] - 0.05 <= t <= c["t1"] for c in self.pins):
                w[i] = 0.0
            if w[i] <= 0:
                continue
            G = gp[i][0][bone]
            e = v[i] / sp[i] * self.rig.edge
            a = math.degrees(math.atan2(-float(e @ G[:, 0]), float(e @ G[:, 1])))
            a -= self.rig.flip * round((a - last) / self.rig.flip)
            phi[i], last = a, a
        if w.max() <= 0:
            return
        # as asked where the blade is fast, back to the keyed roll in between, smooth all the way
        lam = 6.0
        A = np.zeros((n, n))
        rhs = w * phi
        for i in range(n):
            A[i, i] += w[i] + 0.02 * (1 - w[i]) + (1.0 if i in (0, n - 1) else 0.0)
            if i:
                A[i, i] += lam
                A[i - 1, i - 1] += lam
                A[i, i - 1] -= lam
                A[i - 1, i] -= lam
        x = np.linalg.solve(A, rhs)
        for i in range(n):
            if not free[i]:
                self.fr[i][0][bone] = self.fr[i][0][bone] @ rot_z(rad(x[i]))

    def _finish(self):
        """Weapons and elbows out of the own body, then coats, scarves and hair, a hose or a chain."""
        rig, sk = self.rig, self.rig.sk
        an = Anim("f", self.length, {})
        fr = [(L, off) for L, off, _ in self.fr]
        solid = rig.solid
        shown = {b[6:]: [float(Anim.sample(tr, i * self.dt)[0]) for i in range(self.n)] for b, tr in self.items.items()}
        if solid is not None:
            loose = {c["bone"] for c in self.frees} | ({"weapon"} if "choke" in self.keys else set())
            if loose:
                import copy
                solid = copy.copy(solid)
                solid.held = {b: h for b, h in solid.held.items() if b not in loose}
            keep = fr
            fr = clearance.apply(sk, fr, an, solid, shown)
            if any(o["firm"] > 0 for o in self.info):      # contacts stay what they are
                mix = []
                for (a, off), (b, _), o in zip(keep, fr, self.info):
                    w = o["firm"]
                    mix.append(({n: (a[n] if w > 0.999 else (b[n] if w < 0.001 else quat_to_mat(slerp(mat_to_quat(b[n]), mat_to_quat(a[n]), w))))
                                 for n in a}, off) if w > 0 else (b, off))
                fr = mix
        fr = cloth_anim.apply(sk, fr, an, None)
        an.act = self                                   # (a cable that is tied to a weapon asks where that is, see cable_anim)
        fr = rope_anim.apply(sk, fr, an, shown)
        own = getattr(getattr(sk, "chain", None), "apply", None)        # (an anchor on its chain: below, when it is known where it lies)
        if getattr(sk, "chain", None) and not own:
            import chain_anim
            for n in ("whip", "led", "coil", "lag", "sag", "damp", "lay"):
                if getattr(self, n, None) is not None:
                    setattr(an, n, getattr(self, n))
            fr = chain_anim.apply(sk, fr, an)
        # a weapon in the air keeps its place although the arm moved a little
        out = []
        for i, ((L, off), old) in enumerate(zip(fr, self.fr)):
            tr = dict(old[2])
            tr.update({b: L.pop("at:" + b) for b in getattr(sk, "flat", ()) if "at:" + b in L})
            loose = [c["bone"] for c in self.frees if c["t0"] - 1e-6 <= i * self.dt <= c["t1"] + 1e-6]
            if loose:
                G0, P0 = self._globals(old[0], off)
                G, P = self._globals(L, off)
                for b in loose:
                    h = sk.parent[b]
                    w = P0[h] + G0[h] @ tr[b]
                    tr[b] = G[h].T @ (w - P[h])
                    L[b] = G[h].T @ (G0[h] @ old[0][b])
            out.append((L, off, tr))
        if own:
            for n in TACKLE:
                if getattr(self, n, None) is not None:
                    setattr(an, n, getattr(self, n))
            if self.apart and self.other is not None and self.other.gp is not None:
                an.others = bulk(self.other, len(out))
            fr = own(sk, [(L, off) for L, off, _ in out], an, [tr for _, _, tr in out])
            out = [(L, off, {**tr, **{b: L.pop("at:" + b) for b in sk.flat if "at:" + b in L}}) for (L, off), (_, _, tr) in zip(fr, out)]
        self.fr = out

    # -- checks ---------------------------------------------------------------------------------------------------------
    def report(self, label=""):
        """Distances at the contacts and stretched limbs after everything: [(name, time, centimetres)]."""
        rows = []
        for c in self.touches:
            d = float(np.linalg.norm(self.pt(c["bone"], c["u"] / self.rig.k, c["t"]) - c["fn"](c["t"])))
            rows.append((label + (c["name"] or "touch"), c["t"], d * 100, d <= c["tol"]))
        for c in self.meets:
            d = float(np.linalg.norm((self.pt(c["bone"], c["off"], c["t"]) - c["fn"](c["t"])) * c["w"]))
            rows.append((label + (c["name"] or f"meet {c['bone']}"), c["t"], d * 100, d <= c["tol"]))
        for c in self.hands:
            if not c["name"]:
                continue
            t = (c["t0"] + c["t1"]) / 2
            p = c["fn"](t)[0]
            hd = f"hand_{c['s']}"
            q = self.pt(hd, (0, -self.rig.sk.grip / self.rig.k, 0), t)
            d = float(np.linalg.norm(q - v3(p)))
            rows.append((label + c["name"], t, d * 100, d <= c["tol"]))
        for n in ("short", "shortL", "shaft", "handR", "handL"):
            q = [o.get(n, 0.0) for o in self.info]
            i = 0
            while i < self.n:                                   # every stretch of time in which a hand does not get there
                if q[i] <= 0.03:
                    i += 1
                    continue
                j = i
                while j + 1 < self.n and q[j + 1] > 0.03:
                    j += 1
                m = i + int(np.argmax(q[i:j + 1]))
                rows.append((f"{label}{n} {i * self.dt:.2f}-{j * self.dt:.2f}", m * self.dt, q[m] * 100, q[m] < 0.06))
                i = j + 1
        return rows


# ---------------------------------------------------------------------------------------------------------------------------
# Between the frames
# ---------------------------------------------------------------------------------------------------------------------------

SOFT, SPREAD, SHORT = 2.5, 5, 10                  # frames: how far the smoothing reaches, half a change of grip, too short to be one
UNWIND = 20.0                                     # what it costs to turn the forearm back: some ten frames with a twisted wrist


def steady(act):
    """The solver works out every frame for itself. Where an arm goes over the top, or a hand finds it easier to hold the shaft
    the other way round, a bone turns about itself by up to half a circle from one frame to the next. Each frame is right, but
    the game draws a curve through them, and between two of them the weapon would fly a loop. So when all is solved, the elbows
    and the turns of the bones about themselves get an even course. Shoulders, wrists, ankles and weapons stay where they are."""
    for s in "RL":
        limb(act, f"upperarm_{s}", f"forearm_{s}", f"hand_{s}", s)
        limb(act, f"thigh_{s}", f"shin_{s}", f"foot_{s}")
    put_away(act)


def put_away(act):
    """What is not there (a revolver in its holster) lies in the hand as in the nearest frame in which it is, for the game still
    draws the way from the last of them to the first without."""
    b = act.rig.second
    seen = [i for i in range(act.n) if act.shown(b, i * act.dt)] if b in act.rig.sk.parent else []
    if not 0 < len(seen) < act.n:
        return
    for i in sorted(set(range(act.n)) - set(seen)):
        (L, off, tr), (L1, _, tr1) = act.fr[i], act.fr[min(seen, key=lambda j: abs(j - i))]
        act.fr[i] = (dict(L, **{b: L1[b]}), off, {**{q: v for q, v in tr.items() if q != b}, **({b: tr1[b]} if b in tr1 else {})})
    act.gp = [act._place(f) for f in act.fr]


def even(x, w=1.0):
    """Numbers over time on an even course; w: how much each of them counts."""
    r = int(3 * SOFT) + 1
    bell = np.exp(-0.5 * (np.arange(-r, r + 1) / SOFT) ** 2)
    mean = lambda y: np.convolve(np.pad(y, r, mode="edge"), bell, "valid")
    w = np.broadcast_to(np.asarray(w, float), np.shape(x))
    return mean(np.asarray(x) * w) / mean(w)


def angle(n, a, b):
    return math.atan2(float(n @ np.cross(a, b)), float(a @ b))


def wound(x):
    """How far a hand is turned against the elbow, on and on in one course where it goes past half a turn. Only where it would stay
    beyond that for long, it is unwound by a whole turn, and takes its time for it."""
    x = np.unwrap(x)
    n, turns = len(x), np.arange(-2, 3)
    cost = np.maximum(0.0, (np.abs(np.degrees(x)[:, None] - 360.0 * turns) - 120.0) / 60.0) ** 2
    move = UNWIND * np.abs(turns[:, None] - turns)
    best, back = cost[0], []
    for i in range(1, n):
        q = best[:, None] + move
        back.append(q.argmin(0))
        best = q.min(0) + cost[i]
    k = [int(best.argmin())]
    for b in reversed(back):
        k.append(int(b[k[-1]]))
    k = turns[k[::-1]]
    out = x - 2 * math.pi * k
    for i in [i for i in range(1, n) if k[i] != k[i - 1]]:
        a = 2 * math.pi * (k[i] - k[i - 1])
        for m in range(max(0, i - 8), min(n, i + 8)):
            u = sstep((m - i + 8.5) / 16.0)
            out[m] += a * (-u if m < i else 1 - u)
    return out


def turned(M, rest, way):
    """A bone (its axes M, along `rest` in them) that points the given way and turns about itself evenly."""
    side = normalize(np.cross(rest, (0, 0, 1)))
    T, phi = [], []
    for G, d in zip(M, way):
        U = align(G @ rest, d) @ G
        T.append(align(T[-1] @ rest, d) @ T[-1] if T else U)
        phi.append(angle(d, T[-1] @ side, U @ side))
    return [_rot(d, q) @ G for d, q, G in zip(way, even(np.unwrap(phi)), T)]


def grips(act, s, R, W):
    """The hand's axes R, where it takes the shaft the other way round (W: its wrist): not at all if it goes back at once,
    otherwise it takes its time for it."""
    n, gp = act.n, act.gp
    armed = "weapon" in act.rig.sk.parent
    if s == "L" and armed:
        way = []
        for r, w, (G, P) in zip(R, W, gp):
            z = G["weapon"][:, 2]
            p = w - r[:, 1] * act.rig.sk.grip - P["weapon"]
            u, c = float(p @ z), float(r[:, 2] @ z)
            way.append(int(math.copysign(1, c)) if np.linalg.norm(p - z * u) < 0.03 and 0.15 < u < 0.9 and abs(c) > 0.6 else 0)
        while True:
            cut = [0] + [i for i in range(1, n) if way[i] != way[i - 1]] + [n]
            brief = [(j - i, i, j) for h, i, j in zip(cut, cut[1:], cut[2:]) if j < n and j - i < SHORT and way[i] and way[h] == way[j] == -way[i]]
            if not brief:
                break
            _, i, j = min(brief)
            for m in range(i, j):
                R[m], way[m] = R[m] * np.array([-1.0, 1.0, -1.0]), -way[m]

    def jump(i):
        """How the hand turns in this frame against his chest or the weapon, whichever is less."""
        out = []
        for b in ("chest", "weapon") if armed else ("chest",):
            q = mat_to_quat((gp[i - 1][0][b].T @ R[i - 1]).T @ (gp[i][0][b].T @ R[i]))
            q = q * math.copysign(1, q[3])
            out.append(q[:3] / max(np.linalg.norm(q[:3]), 1e-9) * 2 * math.acos(min(1.0, q[3])))
        return min(out, key=np.linalg.norm)
    for i in [i for i in range(1, n) if np.linalg.norm(jump(i)) > rad(40)]:
        v = jump(i)
        a = float(np.linalg.norm(v))
        for m in range(max(0, i - SPREAD), min(n, i + SPREAD) if a > 1e-6 else 0):
            u = sstep((m - i + SPREAD + 0.5) / (2 * SPREAD))
            R[m] = R[m] @ _rot(v / a, a * (u if m < i else u - 1))
    return R


def limb(act, upper, lower, end, s=None):
    """An even course for an arm (s: which) or a leg."""
    sk, gp = act.rig.sk, act.gp
    ru, rl = normalize(sk.local(lower)), normalize(sk.local(end))
    S, E, W = ([P[b] for _, P in gp] for b in (upper, lower, end))
    R = [G[end].copy() for G, _ in gp]
    # the elbow swings round the line from the shoulder to the wrist, and so does the knee
    way = [normalize(w - q) for q, w in zip(S, W)]
    m = normalize(np.cross(way[0], (0.3, 0.5, 0.8)))
    ref, psi, far = [], [], []
    for i, d in enumerate(way):
        m = align(way[max(i - 1, 0)], d) @ m
        r = E[i] - S[i]
        r = r - d * float(r @ d)
        ref.append(m)
        psi.append(angle(d, m, r))
        far.append(float(np.linalg.norm(r)))
    psi, was = even(np.unwrap(psi), np.minimum(1.0, np.array(far) / 0.06) ** 2 + 1e-3), np.unwrap(psi)
    if not s:                                     # (a knee only where it jumps from one side to the other: it may rest on the ground)
        near = [min([abs(i - j) for j in range(1, len(was)) if abs(was[j] - was[j - 1]) > rad(40) and far[j] > 0.04] or [99]) for i in range(len(was))]
        psi = was + (psi - was) * np.array([sstep((9 - q) / 4.0) for q in near])
    E = [q + d * float((e - q) @ d) + _rot(d, p) @ m * f for q, e, d, p, m, f in zip(S, E, way, psi, ref, far)]
    if s:
        R = grips(act, s, R, W)
    d1, d2 = [normalize(e - q) for q, e in zip(S, E)], [normalize(w - e) for e, w in zip(E, W)]
    U = turned([G[upper] for G, _ in gp], ru, d1)
    if s:                                         # the forearm goes half the way with the hand
        B = [align(u @ rl, d) @ u for u, d in zip(U, d2)]
        rel = [b.T @ align(-r[:, 1], d) @ r for b, r, d in zip(B, R, d2)]
        half = 0.5 * wound([math.atan2(q[0, 2] - q[2, 0], q[0, 0] + q[2, 2]) for q in rel])
        V = turned([b @ _rot(rl, h if rl[1] > 0 else -h) for b, h in zip(B, half)], rl, d2)
    else:
        V = turned([G[lower] for G, _ in gp], rl, d2)
    for i, (L, off, tr) in enumerate(act.fr):
        G, P = gp[i]
        L, tr = dict(L), dict(tr)
        L[upper], L[lower], L[end] = G[sk.parent[upper]].T @ U[i], U[i].T @ V[i], V[i].T @ R[i]
        for b in ("weapon", act.rig.second):
            if sk.parent.get(b) == end:
                L[b], tr[b] = R[i].T @ G[b], R[i].T @ (P[b] - P[end])
        act.fr[i] = (L, off, tr)
    act.gp = [act._place(f) for f in act.fr]


class Pet:
    """A dog in a take: where it is and which of its own clips it plays."""

    def __init__(self):
        self.keys, self.clips, self.pins = [], [], []

    def key(self, t, x, z, yaw, y=0.0, e="smooth"):
        self.keys = Track(sorted([q for q in self.keys if abs(q[0] - t) > 1e-5] + [(float(t), (float(x), float(y), float(z), float(yaw)), e)], key=lambda q: q[0]))
        return self

    def play(self, t, clip, at=0.0, rate=1.0, blend=0.12):
        """From t on it plays the clip from its second `at`."""
        self.clips = sorted([q for q in self.clips if abs(q[0] - t) > 1e-5] + [(float(t), clip, float(at), float(rate), float(blend))])
        return self

    def pin(self, t0, t1, fn, a=0.1, b=0.15):
        """fn(t) -> (x, y, z, yaw): it hangs on to something that moves."""
        self.pins.append((t0, t1, fn, a, b))
        return self

    def at(self, t):
        v = np.array(Anim.sample(self.keys, t), float)
        for t0, t1, fn, a, b in self.pins:
            w = window(t, t0 - a, t0, t1, t1 + b)
            if w > 0:
                q = np.array(fn(min(max(t, t0), t1)), float)
                q[3] = v[3] + ((q[3] - v[3] + 180.0) % 360.0 - 180.0)
                v = v * (1 - w) + q * w
        return v

    def bake(self, length):
        n = int(round(length * FPS)) + 1
        return {"way": [[round(float(x), 3) for x in self.at(i * length / (n - 1))] for i in range(n)], "clips": self.clips}


class Duo:
    """Two acts solved against each other."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        a.other, b.other = b, a

    def solve(self, n=2, final=True):
        if self.a.meets or self.b.meets:
            n = max(n, 3)
        for i in range(n):
            self.b.solve(i, final and i == n - 1)
            self.a.solve(i, final and i == n - 1)
        return self

    def report(self):
        return self.a.report(f"{self.a.rig.name}: ") + self.b.report(f"{self.b.rig.name}: ")


# ---------------------------------------------------------------------------------------------------------------------------
# Export: files that hold nothing but animations
# ---------------------------------------------------------------------------------------------------------------------------

def write_clips(path, rig, clips):
    """clips: {name: (length, frames, scale tracks)}. The file has the character's node names and skeleton and a speck of
    a mesh, so that the game gets the same track paths as in the character's own scene."""
    sk = rig.sk
    g = GLTF()
    root = g.node(rig.name)
    nodes = {}
    for b in sk.names:
        p = sk.parent[b]
        nodes[b] = g.node(b, nodes[p] if p else root, translation=sk.local(b))
    ibms = []
    for b in sk.names:
        m = np.eye(4, dtype=np.float32)
        m[:3, 3] = -sk.gpos[b]
        ibms.append(m.T.reshape(16))
    g.j["skins"].append({"joints": [nodes[b] for b in sk.names], "inverseBindMatrices": g.accessor(np.array(ibms, np.float32), FLOAT, "MAT4"),
                         "skeleton": nodes[sk.names[0]]})
    pos = np.array([[0, 0, 0], [0.001, 0, 0], [0, 0.001, 0]], np.float32) + np.asarray(sk.gpos[sk.names[0]], np.float32)
    at = {"POSITION": g.accessor(pos, FLOAT, "VEC3", minmax=True), "NORMAL": g.accessor(np.tile(np.float32([[0, 0, 1]]), (3, 1)), FLOAT, "VEC3"),
          "JOINTS_0": g.accessor(np.zeros((3, 4), np.uint8), 5121, "VEC4"),
          "WEIGHTS_0": g.accessor(np.tile(np.float32([[1, 0, 0, 0]]), (3, 1)), FLOAT, "VEC4")}
    g.j["meshes"].append({"name": "body", "primitives": [{"attributes": at}]})
    g.node("body", root, mesh=0, skin=0)
    moved = sorted({b for _, frames, _ in clips.values() for f in frames for b in f[2]})
    for name, (length, frames, scales) in clips.items():
        n = len(frames)
        times = np.linspace(0, length, n).astype(np.float32)
        t_acc = g.accessor(times, FLOAT, "SCALAR", minmax=True)
        t_one = g.accessor(times[:1], FLOAT, "SCALAR", minmax=True)
        samplers, channels = [], []

        def track(bone, path_, arr, kind):
            arr = np.asarray(arr, np.float32)
            still = bool(np.abs(arr - arr[:1]).max() < 1e-5)          # one key says it all
            if kind == "VEC4":                                        # directions of bones: 16 bits a number are plenty
                acc = g.accessor(np.round((arr[:1] if still else arr) * 32767.0).astype(np.int16), 5122, kind)
                g.j["accessors"][acc]["normalized"] = True
            else:
                acc = g.accessor(arr[:1] if still else arr, FLOAT, kind)
            samplers.append({"input": t_one if still else t_acc, "output": acc, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": nodes[bone], "path": path_}})

        for b in sk.names:
            if b in sk.static:
                continue
            q = []
            for L, _, _ in frames:
                x = mat_to_quat(L[b])
                q.append(-x if q and np.dot(x, q[-1]) < 0 else x)
            track(b, "rotation", q, "VEC4")
        for b in getattr(sk, "flat", ()):                              # (the links of a chain that are gathered in the hand are tiny)
            track(b, "scale", [[L.get("size:" + b, 1.0)] * 3 for L, _, _ in frames], "VEC3")
        for b, tr in sorted(scales.items()):
            if b[6:] in nodes:
                track(b[6:], "scale", [[float(Anim.sample(tr, t)[0])] * 3 for t in times], "VEC3")
        for b in moved:
            track(b, "translation", [f[2].get(b, sk.local(b)) for f in frames], "VEC3")
        track(sk.names[0], "translation", [sk.local(sk.names[0]) + f[1] for f in frames], "VEC3")
        g.j["animations"].append({"name": name, "samplers": samplers, "channels": channels})
    g.save(path)
