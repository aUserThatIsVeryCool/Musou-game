"""The bodies of the characters: figures from tools/human.py dressed, measured and bound to the skeleton.

`People` is the half of gen_characters.Body that deals with the person; the other half (gear, weapons, hats)
puts things on it. Two spaces:

  * the mannequin: the heights every garment and piece of gear is modelled at (hips 0.95, knees 0.51 ...).
    Body's primitives, `ts` (trunk), `hs` (head), limb_sec() and P() all speak it.
  * the figure: the finished person, with an adult's longer legs. `figure_y` turns mannequin heights into
    the figure's; CharGeo does it for everything bound to the trunk and the legs as it is added.

The figure's own surfaces (skin, cloth) are made in place and added whole (Geo.add_mesh).
"""
import math

import numpy as np

import glb
import human as H
from glb import normalize, v3

# (mannequin, figure)
HEIGHTS = np.array([(0.0, 0.0), (0.10, 0.10), (0.51, 0.53), (0.91, 0.955), (0.95, 0.995), (1.10, 1.135),
                    (1.27, 1.29), (1.44, 1.44), (1.49, 1.49), (1.57, 1.57)])
GRIP = 0.09          # how far below the wrist a closed hand holds a grip (the weapon bone)
# half the width between the shoulder joints and between the hip joints
BUILDS = {"man": (0.195, 0.098), "woman": (0.178, 0.096), "slim": (0.187, 0.096), "big": (0.222, 0.108),
          "huge": (0.245, 0.118)}
HEAD_SIZE = 1.0545   # size of a head per HEAD_K (heads are drawn a little larger than life)
EYE_Y, EYE_Z = 0.1286, 0.091   # the eyes above and in front of the head joint, per HEAD_K


def figure_y(y):
    y = np.asarray(y, float)
    m, f = HEIGHTS.T
    return np.where((y < 0) | (y > m[-1]), y, np.interp(y, m, f))


def mannequin_y(y):
    y = np.asarray(y, float)
    m, f = HEIGHTS.T
    return np.where((y < 0) | (y > f[-1]), y, np.interp(y, f, m))


def joints(build="man"):
    """The standard bones [(name, parent, position)] of an adult of 1.85 m."""
    sh, th = BUILDS[build] if isinstance(build, str) else build
    out = [("hips", None, (0, 0.995, 0)), ("spine", "hips", (0, 1.135, 0)), ("chest", "spine", (0, 1.29, 0)),
           ("neck", "chest", (0, 1.49, 0)), ("head", "neck", (0, 1.57, 0))]
    for s, k in (("L", 1), ("R", -1)):
        out += [(f"upperarm_{s}", "chest", (k * sh, 1.44, 0)), (f"forearm_{s}", f"upperarm_{s}", (k * (sh + 0.019), 1.17, 0)),
                (f"hand_{s}", f"forearm_{s}", (k * (sh + 0.027), 0.93, 0))]
        if s == "R":
            out.append(("weapon", "hand_R", (k * (sh + 0.027), 0.93 - GRIP, 0)))
    for s, k in (("L", 1), ("R", -1)):
        out += [(f"thigh_{s}", "hips", (k * th, 0.955, 0)), (f"shin_{s}", f"thigh_{s}", (k * th, 0.53, 0)),
                (f"foot_{s}", f"shin_{s}", (k * th, 0.10, 0))]
    return out


# where the bones were on the mannequin (further bones of a character are given in its space)
MANNEQUIN_ARMS = {"upperarm": (0.21, 1.44), "forearm": (0.235, 1.17), "hand": (0.245, 0.93), "weapon": (0.245, 0.87)}


def place_extra(name, parent, pos, bones, parents):
    """Position in the figure of a further bone given on the mannequin: it goes with the standard bone it
    hangs from."""
    q = parent
    while q is not None and q not in bones:
        q = parents.get(q)
    x, y, z = pos
    key = (q or "").rsplit("_", 1)[0] if (q or "").endswith(("_L", "_R")) else q
    if key in MANNEQUIN_ARMS:
        mx, my = MANNEQUIN_ARMS[key]
        sx = 1.0 if q.endswith("_L") or bones[q][0] > 0 else -1.0
        b = bones[q]
        return (x - sx * mx + b[0], y - my + b[1], z)
    if q == "head":
        return pos
    return (x, float(figure_y(y)), z)


class Mannequin:
    """A measured surface asked in the mannequin's heights (the interface of gen_characters.Shape)."""

    def __init__(self, m, up=None, down=None):
        self.m = m
        self.up = up or (lambda y: float(figure_y(y)))
        self.down = down or (lambda y: float(mannequin_y(y)))
        self.rows = [(self.down(y),) for y in m.ys]
        self.bumps = []

    def at(self, y):
        return (y,) + tuple(self.m.at(self.up(y))[1:])

    def front_bump(self, x, y, inflate=0.0):
        return 0.0

    def point(self, ang, y, inflate=0.0):
        p = self.m.point(ang, self.up(y), inflate)
        return v3(p[0], y, p[2])

    def ring(self, y, segs=12, inflate=0.0):
        return [self.point(2 * math.pi * j / segs, y, inflate) for j in range(segs)]

    def z(self, x, y, side=1, inflate=0.0):
        return self.m.z(x, self.up(y), side, inflate)

    def surf(self, x, y, side=1, inflate=0.0):
        p, R = self.m.surf(x, self.up(y), side, inflate)
        return v3(p[0], y, p[2]), R


def hull(pts):
    """Convex hull (counter-clockwise) of 2D points."""
    pts = sorted(set((round(float(a), 5), round(float(b), 5)) for a, b in pts))

    def half(ps):
        out = []
        for p in ps:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    a, b = half(pts), half(pts[::-1])
    return np.array(a[:-1] + b[:-1])


def section(P, T, o, n):
    """Points where a mesh crosses the plane through o with normal n."""
    d = (P - o) @ n
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    a, b = d[e[:, 0]], d[e[:, 1]]
    m = (a > 0) != (b > 0)
    e, a, b = e[m], a[m], b[m]
    t = (a / (a - b))[:, None]
    return P[e[:, 0]] * (1 - t) + P[e[:, 1]] * t


class People:
    """Mixin of gen_characters.Body: the person inside the clothes."""

    def _bones_in_mannequin(self):
        """Bones whose things are modelled at the mannequin's heights: trunk, legs, whatever hangs off them."""
        sk = self.sk
        out = set()
        if "thigh_L" not in sk.gpos or "upperarm_L" not in sk.gpos:
            return out
        stop = ("neck", "upperarm_L", "upperarm_R")
        for name in sk.names:
            q = name
            while q is not None and q not in stop:
                if q == "hips":
                    out.add(name)
                    break
                q = sk.parent[q]
        return out

    # -- the figure ------------------------------------------------------------------------------------
    def human(self, sex="male", muscle=0.35, weight=0.0, ideal=0.3, race=None, age=0.0, face=None, arm=1.0,
              leg=1.0, width=1.0, depth=1.0, hand=1.08, neck=1.0, loose=1.0, sleeves=1.0, trousers=1.0,
              hands=("grip", "grip"), detail=None, taut=30, folds=("uniform", "uniform"), fold=1.0, fingers=""):
        """Makes the person: see human.Figure for the shape. loose / sleeves / trousers: how much air the
        clothes have. hands: what the left and the right hand do ("grip" or "relaxed"). detail: level of
        the clothes (-1 finest .. 2). folds: how the jacket and the trousers fall ("uniform", "work",
        "heavy"; tools/gen_cloth.py), fold: how deep the folds are (0 smooth .. 1). fingers: the hands ("L",
        "R", "LR") that can open: they get bones of their own (glb.open_hands moves them)."""
        s = self.s
        J = {n: np.asarray(self.sk.gpos[n]) / s for n in self.sk.names}
        k = self.head_k
        self.fig = H.Figure(J, sex=sex, muscle=muscle, weight=weight, ideal=ideal, race=race, age=age, face=face,
                            head=HEAD_SIZE * k, eye=J["head"][1] + EYE_Y * k, eye_z=EYE_Z * k, arm=arm, leg=leg,
                            width=width, depth=depth, hand=hand, neck=neck)
        self.fig.pose_hand("l", hands[0])
        self.fig.pose_hand("r", hands[1])
        self.fingers, self._more_bones = fingers, []
        for q in fingers:
            self._finger_bones(q)
        self.sk.real_hands, self.sk.grip = True, GRIP * s
        self.lod = {"cloth": (-1 if self.hi else 1) if detail is None else detail, "head": 1 if self.hi else 2,
                    "hand": 1 if self.hi else 2, "arm": 0 if self.hi else 1}
        self.cloth = H.Cloth(self.fig, loose=loose, sleeves=sleeves, trousers=trousers, taut=taut, folds=folds,
                             amount=fold)
        self._worn = {}
        self._cs = self._ns = self._sk_shape = None
        self._skin_shape = {}
        self.sleeved = True
        self._cut = {}
        self._measure()
        self._measure_head()
        return self.fig

    def bone(self, name, parent, p):
        """One more bone at p (figure space), added while the person is being made."""
        self.sk.add(name, parent, np.asarray(p, float) * self.s)
        self._cs = self._sy = None  # they carry weights over all bones
        self.bind_mannequin()

    def chain(self, name, parent, pts):
        """A chain of bones for cloth or hair along pts (figure space), the last one is where it ends:
        name1, name2 ... (glb.write_character makes them swing, tools/cloth_anim.py)."""
        for i, p in enumerate(pts[:-1], 1):
            self.bone(f"{name}{i}", parent if i == 1 else f"{name}{i - 1}", p)
        if not hasattr(self.sk, "tips"):
            self.sk.tips = {}
        self.sk.tips[f"{name}{len(pts) - 1}"] = np.asarray(pts[-1], float) * self.s

    def _finger_bones(self, S):
        """fingers_S, fingertips_S and thumb_S: the hand is modelled closed, they open it."""
        q = S.lower()
        sx = 1.0 if S == "L" else -1.0
        J = self.fig.hand_joints[q]
        mean = lambda k: np.mean([J[f][k] for f in H.FINGERS], axis=0)
        self.bone(f"fingers_{S}", f"hand_{S}", mean(0))
        self.bone(f"fingertips_{S}", f"fingers_{S}", mean(1))
        self.bone(f"thumb_{S}", f"hand_{S}", J["thumb"][0])
        turn = lambda v: math.atan2(-sx * v[0], -v[1])  # how far a finger is bent towards the palm
        a = np.mean([turn(J[f][1] - J[f][0]) for f in H.FINGERS])
        c = np.mean([turn(J[f][3] - J[f][1]) for f in H.FINGERS]) - a
        wr, k = self.fig.J[f"hand_{S}"], self.fig.spec["hand"]
        want = wr + np.array([sx * -0.012, -0.112, 0.082]) * k - J["thumb"][0]
        have = J["thumb"][3] - J["thumb"][0]
        ax = np.cross(have, want)
        n = float(np.linalg.norm(ax))
        ang = math.atan2(n, float(have @ want))
        if not hasattr(self.sk, "open"):
            self.sk.open = {}
        # turns (radians, about z / as a vector) that lay the hand flat
        self.sk.open[S] = (sx * (a - math.radians(4)), sx * (c - math.radians(6)), ax / max(n, 1e-9) * ang)

    def _surface(self):
        return self.cloth.surf(self.lod["cloth"])

    def _measure(self):
        """Trunk and limbs as things to put gear on, from the finished clothes."""
        s = self.surface = self._surface()
        aa = np.abs(s.f["arm"])
        self._trunk_T = s.T[(aa[s.T] < 0.5).all(1)]
        self.ts = Mannequin(H.Measured(s.P, self._trunk_T, 0.84, 1.56, blur=2))
        self.limb_shape = {}
        J = self.fig.J
        for S, sx in (("L", 1), ("R", -1)):
            A = s.T[(s.f["arm"][s.T] * sx > 0.4).all(1)]
            L = s.T[(s.f["leg"][s.T] * sx > 0.4).all(1)]
            for part, a, b, T in (("upperarm", "upperarm", "forearm", A), ("forearm", "forearm", "hand", A),
                                  ("thigh", "thigh", "shin", L), ("shin", "shin", "foot", L)):
                self.limb_shape[f"{part}_{S}"] = H.LimbShape(s.P, T, J[f"{a}_{S}"], J[f"{b}_{S}"])
        # how thick the dressed body is, for the cloth that swings against it (cloth_anim)
        solid = self.sk.solids = {}
        for S in ("L", "R"):
            for part in ("thigh", "shin"):
                r = [sum(self.limb_shape[f"{part}_{S}"].sec(t)[4:6]) / 2 for t in (0.12, 0.9)]
                solid[f"{part}_{S}"] = tuple((q + 0.006) * self.s for q in r)
        limbs = self.sk.limbs = []
        for S in ("L", "R"):
            for part, ts in (("thigh", (0.05, 0.35, 0.68, 0.98)), ("shin", (0.02, 0.38, 0.95))):
                q = [self.limb_shape[f"{part}_{S}"].sec(t) for t in ts]
                j = J[f"{part}_{S}"]
                for a, b in zip(q[:-1], q[1:]):
                    limbs.append((f"{part}_{S}", (a[0] - j) * self.s, (b[0] - j) * self.s, a[2], a[3],
                                  (a[4] * self.s, a[5] * self.s), (b[4] * self.s, b[5] * self.s)))
        dep = lambda y: abs(float(self.ts.z(0.0, y, -1))) + 0.006
        solid["torso"] = (dep(1.12) * self.s, dep(1.36) * self.s)
        solid["hips"] = (dep(0.98) * self.s,) * 2

    def _measure_head(self):
        fig, k = self.fig, self.head_k
        o = np.array([0.0, fig.J["head"][1], 0.0])
        P = (fig.P - o) / k + o  # as hats and hair are modelled: before the head is drawn larger
        T = fig.tris("head", 1)
        T = T[~fig.d["ear"][T].any(1) & ~fig.d["inner"][T].any(1)]
        top = float(P[np.unique(T), 1].max())
        ident = lambda y: y
        self.hs = Mannequin(H.Measured(P, T, 1.568, top - 0.0015, dy=0.004, nang=96, blur=1), ident, ident)
        self._bumps = []

    def tip(self, bone, p):
        """Where the last bone of a chain of cloth or hair ends (figure space; hair: as hats are modelled)."""
        p = np.asarray(p, float)
        if self.sk.names and bone.startswith("hair"):
            o = np.array([0.0, self.fig.J["head"][1], 0.0])
            p = (p - o) * self.head_k + o
        if not hasattr(self.sk, "tips"):
            self.sk.tips = {}
        self.sk.tips[bone] = p * self.s

    # -- adding surfaces -------------------------------------------------------------------------------------
    def sk_weights(self, W):
        """Weights over the figure's bones -> over the skeleton's."""
        out = np.zeros((len(W), len(self.sk.names)))
        for i, b in enumerate((list(self.fig.bones) + self._more_bones)[:W.shape[1]]):
            out[:, self.sk.idx(b)] += W[:, i]
        return out

    def put(self, surf, color, mat="cloth", cls=None):
        """Adds a Surf of the finished figure in one palette colour."""
        if len(surf.T) == 0:
            return
        s = surf.compact()
        t = s.T.reshape(-1)
        cuv = off = None
        if self.cloth.folds and "bx" in s.f:
            B = np.stack([s.f["bx"], s.f["by"], s.f["bz"]], 1)
            cuv, panel = H.garment().uv(B, s.f["arm"], s.f["leg"], s.T)
            up, low = [H.KINDS.index(k) for k in self.cloth.folds]
            cuv[:, 0] += np.repeat(np.where(panel >= 3, low, up), 3)
            off = np.stack([s.f["ox"], s.f["oy"], s.f["oz"]], 1)[t] * self.s
        self.g.add_mesh(mat, s.P[t] * self.s, s.N[t], glb.pal_uv(color), self.sk_weights(s.W)[t], cls, cuv=cuv, off=off)

    def hem(self, surf, field, value, color, inset=0.006, depth=0.02, roll=0.003, axis=None):
        """Turns in the edge of a garment that was cut at field = value: a rounded edge and the inside of
        the cloth going back up, so an open sleeve or trouser leg has a thickness. axis(P): direction the
        cloth ends in (default: away from where the cloth is)."""
        F = surf.f[field]
        T = surf.T
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        ue, inv, c = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
        inv = np.asarray(inv).reshape(-1)
        m = (c[inv] == 1) & (np.abs(F[e] - value) < 1e-6).all(1)
        e = e[m]
        if not len(e):
            return
        ids, ii = np.unique(e, return_inverse=True)
        ii = np.asarray(ii).reshape(-1, 2)
        P, N, W = surf.P[ids], surf.N[ids], surf.W[ids]
        if axis is None:
            # the middle of the triangles at the edge -> the edge
            tri = np.nonzero(np.isin(T, ids).sum(1) >= 2)[0]
            mid = surf.P[T[tri]].mean(1)
            d = unit3(np.mean(P, 0) - mid.mean(0))
            D = np.repeat(d[None], len(P), 0)
        else:
            D = axis(P)
        N = N - D * np.einsum("ij,ij->i", N, D)[:, None]
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        R0, R1, R2 = P, P + D * roll - N * inset * 0.6, P - D * depth - N * inset
        rows = [(R0, N), (R1, D), (R2, -N)]
        for (A, NA), (B, NB) in zip(rows, rows[1:]):
            a, b = ii[:, 0], ii[:, 1]
            t = np.concatenate([np.stack([A[b], A[a], B[a]], 1), np.stack([A[b], B[a], B[b]], 1)]).reshape(-1, 3)
            n = np.concatenate([np.stack([NA[b], NA[a], NB[a]], 1), np.stack([NA[b], NB[a], NB[b]], 1)]).reshape(-1, 3)
            w = np.concatenate([np.stack([W[b], W[a], W[a]], 1), np.stack([W[b], W[a], W[b]], 1)]).reshape(-1, W.shape[1])
            self.g.add_mesh("cloth", t * self.s, n, glb.pal_uv(color), self.sk_weights(w))

    # -- clothes on trunk and limbs -------------------------------------------------------------------------------
    def torso(self, chest_col, belly_col, pelvis_col, neckline=0.080, open_neck=False, dip=0.0, rise=0.0, **_old):
        """The trunk's part of the clothes: colours of the chest (above 1.24), the belly and the hips (below
        1.03). neckline: how far from the middle of the neck the cloth ends, dip: how much further down in
        front (an open collar); open_neck: show the skin inside it in this colour; rise: how much higher it may lie on
        heavy shoulders."""
        self._worn["torso"] = (chest_col, belly_col, pelvis_col, (neckline, dip, rise), open_neck)
        if "limbs" in self._worn:
            self._dress()

    def limbs(self, sleeve, forearm, glove, pants, shin, boots, arm_r=1.0, leg_r=1.0, boot_top=0.34, boot="jack",
              cuff=None, rolled=None, laces=None, sole="black", thigh_r=1.0, sides=8, folds=True, worn=False,
              blouse=True, tread_r=None, sleeve_end=None, taper=0.16):
        """Sleeves, hands, trouser legs and boots. forearm: a skin colour for rolled-up sleeves (rolled: the
        colour of the roll). blouse: the trouser legs bunch over the boot tops. thigh_r: breeches, wide
        round the thighs. worn: scuffed and muddy boots."""
        self.arm_r = self.leg_r = self.thigh_r = 1.0
        bare = forearm.startswith("skin")
        self.sleeved = not bare
        self._shape_legs(thigh_r, boot_top if blouse else None, boot_top)
        if not bare:
            self._shape_arms(taper)
        self._measure()
        self._worn["limbs"] = dict(sleeve=sleeve, forearm=forearm, glove=glove, pants=pants, shin=shin,
                                   boot_top=boot_top, bare=bare, rolled=rolled, end=sleeve_end)
        if "torso" in self._worn:
            self._dress()
        for s in ("L", "R"):
            if cuff:  # sleeve gathered into a deep cuff at the wrist
                self.limb_band(s, "forearm", 0.7, 0.97, cuff, gap=0.004, lip=0.005, grow=0.004)
            if rolled:  # sleeve rolled up over the elbow: two soft turns of cloth
                self.limb_band(s, "forearm", -0.10, 0.03, rolled, gap=0.005, lip=0.006, grow=0.002)
                self.limb_band(s, "forearm", 0.0, 0.12, rolled, gap=0.0025, lip=0.006, grow=0.002)
            self.hand(s, glove)
            self.boot(s, boots, boot_top, style=boot, lr=1.0, laces=laces, sole=sole, worn=worn, tread_r=tread_r)
        J = self.fig.J
        # what coats, capes and aprons must stay clear of: below the knee it is the shaft of the boot, not the leg in it
        top = float(figure_y(boot_top))
        for S, sx in (("L", 1.0), ("R", -1.0)):
            if boot_top <= 0.16:
                break
            axis, rad = self._leg_outline(S)
            j, ex, ez = J[f"shin_{S}"], np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
            leg = [x for x in self.sk.limbs if x[0] == f"shin_{S}"]
            old = [(j + a / self.s, r) for _, a, _, _, _, r, _ in leg] + [(j + leg[-1][2] / self.s, leg[-1][6])]
            ys = np.array([p[1] for p, _ in old])[::-1]
            at = lambda y, k: float(np.interp(y, ys, np.array([(p[0], p[2], r[0], r[1]) for p, r in old])[::-1, k]))
            q = [old[0]]
            if top < old[0][0][1] - 0.03:      # the leg above the boot as it is
                q.append((np.array([at(top + 0.012, 0), top + 0.012, at(top + 0.012, 1)]), (at(top + 0.012, 2), at(top + 0.012, 3))))
            y0 = min(top - 0.004, old[0][0][1] - 0.012)
            for y in np.linspace(y0, 0.14, max(2, int(math.ceil((y0 - 0.14) / 0.075)) + 1)):
                c = axis(np.array(y))
                f, o, b, i = (float(rad(y, a)) for a in (0.0, 90.0, 180.0, -90.0))
                q.append((np.array([c[0] + sx * (o - i) / 2, y, c[1] + (f - b) / 2]),
                          (max((o + i) / 2 * self.s, at(y, 2)), max((f + b) / 2 * self.s, at(y, 3)))))
            self.sk.limbs[:] = [x for x in self.sk.limbs if x[0] != f"shin_{S}"] + [
                (f"shin_{S}", (a - j) * self.s, (b - j) * self.s, ex, ez, ra, rb) for (a, ra), (b, rb) in zip(q[:-1], q[1:])]

    def _shape_arms(self, taper=0.16):
        """Sleeves narrowing towards the wrist (never closer than 4 mm to the arm)."""
        c, J = self.cloth, self.fig.J
        for S, sx in (("L", 1), ("R", -1)):
            m = np.nonzero(c.arm * sx > 0.5)[0]
            a, b = J[f"forearm_{S}"], J[f"hand_{S}"]
            d = (b - a) / np.linalg.norm(b - a)
            for A in (c.P,):
                q = A[m] - a
                C = a + np.outer(q @ d, d)
                r = np.linalg.norm(A[m] - C, axis=1)
                r0 = np.linalg.norm(c.S[m] - C, axis=1)
                f = 1.0 - taper * H.smooth(c.t[m], 1.35, 1.95)
                rr = np.maximum(r * f, np.minimum(r, r0 + 0.004))
                A[m] = C + (A[m] - C) * (rr / np.maximum(r, 1e-6))[:, None]

    def _shape_legs(self, thigh_r, blouse, boot_top):
        """Breeches (wide thighs), trouser legs bunching over the boots, or hanging straight down over a shoe."""
        c = self.cloth
        J = self.fig.J
        P = c.P
        ll = np.abs(c.leg)
        f = np.ones(len(P))
        if thigh_r != 1.0:
            f *= 1.0 + (thigh_r - 1.0) * np.exp(-((c.t - 0.42) / 0.3) ** 2)
        if blouse is not None and blouse > 0.16:
            y = float(figure_y(blouse))
            f *= 1.0 + 0.2 * np.exp(-((P[:, 1] - y - 0.045) / 0.04) ** 2)
        for S, sx in (("L", 1), ("R", -1)):
            m = c.leg * sx > 0.02
            a, b, d = J[f"thigh_{S}"], J[f"shin_{S}"], J[f"foot_{S}"]
            C = np.stack([np.interp(P[m, 1], [d[1], b[1], a[1]], [d[k], b[k], a[k]]) for k in range(3)], 1)
            C[:, 1] = P[m, 1]
            w = (1 + (f[m] - 1) * H.smooth(ll[m], 0.2, 0.95))[:, None]
            P[m] = C + (P[m] - C) * w
            if boot_top <= 0.16:  # from the knee down a wide tube, that ends round the ankle and the upper of the shoe
                q, y = P[m], P[m, 1]
                k = H.smooth(b[1] - 0.02 - y, 0.0, b[1] - 0.22)
                cx, cz = C[:, 0] + (d[0] - C[:, 0]) * k, C[:, 2] + (-0.020 - C[:, 2]) * k
                u, v = q[:, 0] - cx, q[:, 2] - cz
                r = np.maximum(np.hypot(u, v), 1e-6)
                tube = 1.0 / np.sqrt((u / r / 0.060) ** 2 + (v / r / 0.075) ** 2)
                end = H.smooth(0.21 - y, 0.0, 0.06)
                rr = np.maximum(r, tube * k) * (1 - end) + tube * end
                q[:, 0], q[:, 2] = cx + u / r * rr, cz + v / r * rr
                P[m] = q
                i, j = (self.fig.bones.index(f"{n}_{S}") for n in ("shin", "foot"))
                c.W[m, i] += c.W[m, j]      # and does not bend with the foot
                c.W[m, j] = 0.0
            else:  # the trouser leg goes into the shaft
                y = float(figure_y(boot_top))
                r = np.linalg.norm((P[m] - C)[:, [0, 2]], axis=1)
                r0 = np.linalg.norm((c.S[m] - C)[:, [0, 2]], axis=1) + 0.0015
                k = H.smooth(-P[m][:, 1], -(y + 0.022), -(y + 0.002))
                rr = r * (1 - k) + np.minimum(r, r0) * k
                P[m] = C + (P[m] - C) * np.stack([rr / np.maximum(r, 1e-6), np.ones(len(r)), rr / np.maximum(r, 1e-6)], 1)

    def stripes(self, color, every, width, y0=1.40):
        """Clothes with horizontal stripes in a second colour (call before torso() and limbs()): one every `every` metres,
        `width` wide, one of them starting at height y0."""
        self._stripes = (color, every, width, y0)

    def _put_cloth(self, s, color):
        """Adds a piece of the clothes, with its stripes."""
        st = getattr(self, "_stripes", None)
        if st is None or not len(s.T):
            return self.put(s, color)
        c2, every, width, y0 = st
        y = s.P[s.T][:, :, 1]
        a, b = int(math.floor((y.min() - y0) / every)) - 1, int(math.ceil((y.max() - y0) / every)) + 1
        for i in range(a, b + 1):
            for q in (y0 + i * every, y0 + i * every + width):
                if s.f["y"].min() < q < s.f["y"].max():
                    s = s.cut("y", q)
        u = (s.P[s.T][:, :, 1].mean(1) - y0) % every
        self.put(s.take(u >= width), color)
        self.put(s.take(u < width), c2)

    def _tuck_in(self, y):
        """Cuts the trouser legs at the height where they go into the boots and puts that line inside the shaft, so that no
        triangle of the cloth cuts through its rim."""
        s = self.surface = self.surface.cut("y", y)
        for S, sx in (("L", 1.0), ("R", -1.0)):
            m = np.nonzero((np.abs(s.P[:, 1] - y) < 1e-5) & (s.f["leg"] * sx > 0.4))[0]
            if not len(m):
                continue
            a, b = float(self.fig.J[f"shin_{S}"][1]), float(self.fig.J[f"foot_{S}"][1])
            ring = np.array(self._shin_skin(S).ring((a - y) / (a - b), 48, 0.0, 1.0))
            c = ring.mean(0)
            u, q = s.P[m] - c, ring - c
            th, r = np.arctan2(q[:, 0], q[:, 2]), np.hypot(q[:, 0], q[:, 2])
            o = np.argsort(th)
            lim = np.interp(np.arctan2(u[:, 0], u[:, 2]), th[o], r[o], period=2 * math.pi) + 0.0015
            f = np.minimum(1.0, lim / np.maximum(np.hypot(u[:, 0], u[:, 2]), 1e-6))
            s.P[m, 0], s.P[m, 2] = c[0] + u[:, 0] * f, c[2] + u[:, 2] * f

    def _dress(self):
        """Cuts the clothes into their coloured pieces and adds them."""
        self._cs = self._sk_shape = None
        chest, belly, pelvis, (nr, dip, rise), open_neck = self._worn["torso"]
        L = self._worn["limbs"]
        if L["boot_top"] > 0.16:
            self._tuck_in(float(figure_y(L["boot_top"])) + 0.002)
        s = self.surface
        s.f["aa"], s.f["ll"] = np.abs(s.f["arm"]), np.abs(s.f["leg"])
        # the neckline: a ring round the axis of the neck, which leans forward
        nx = self.neck_axis = lambda y: -0.012 + 0.16 * (np.asarray(y) - 1.47)
        x, y, z = s.P[:, 0], s.P[:, 1], s.P[:, 2] - nx(s.P[:, 1])
        r = np.hypot(x, z)
        c = np.where(r > 1e-6, z / np.maximum(r, 1e-6), 0.0)
        back = H.smooth(-c, 0.0, 0.7)
        low = 1.40 - dip
        lim = (nr + dip * np.clip(c, 0, 1) ** 3) * H.smooth(y, low * (1 - back) + 1.445 * back, (low + 0.012) * (1 - back) + 1.488 * back)
        end = 1.500 + rise + 0.016 * back + 0.07 * (1 - np.abs(c))      # nothing up the nape
        beside = (np.abs(c + 0.42) < 0.16) & (r > nr + 0.036) & (y < 1.60)
        if beside.any():                          # but over the muscles that rise from the shoulders to the neck
            up = min(float(y[beside].max()), 1.585 + rise / 2)
            end = end + np.maximum(up - end, 0) * H.smooth(c, -0.98, -0.5) * (1 - H.smooth(c, -0.1, 0.5))
        s.f["nl"] = np.maximum(lim - r, y - end)
        s = s.cut("nl")
        s = s.take(~s.where("nl", 0.0))
        self._neckline(s)
        s = s.cut("aa", 0.5)
        arm = s.where("aa", 0.5)
        # -- sleeves
        A = s.take(arm)
        end = L["end"] if L["end"] is not None else (1.09 if L["bare"] else 1.86)
        sq = np.zeros(len(A.P))  # cut square to the forearm as its hem or roll is, and the folds run out towards it
        for S, sx in (("L", 1.0), ("R", -1.0)):
            p, q = self.fig.J[f"forearm_{S}"], self.fig.J[f"hand_{S}"]
            m = A.f["arm"] * sx > 0
            sq[m] = 1.0 + (A.P[m] - p) @ (q - p) / float((q - p) @ (q - p))
        k = 1.0 - H.smooth(sq, end - 0.26, end - 0.03)
        A.f = {**A.f, "sq": sq, **{c: A.f[c] * k for c in ("ox", "oy", "oz")}}
        A = A.cut("sq", end)
        A = A.take(~A.where("sq", end))
        if not L["bare"] and L["forearm"] != L["sleeve"]:
            A = A.cut("t", 1.0)
            lo = A.where("t", 1.0)
            self._put_cloth(A.take(~lo), L["sleeve"])
            self._put_cloth(A.take(lo), L["forearm"])
        else:
            self._put_cloth(A, L["sleeve"])
        if L["bare"] and not L["rolled"]:
            self.hem(A, "sq", end, L["sleeve"])
        elif not L["bare"]:
            for S in ("L", "R"):
                self.sleeve_end(S, L["forearm"])
        # -- trunk and legs
        B = s.take(~arm)
        tall = L["boot_top"] > 0.16
        foot = float(figure_y(L["boot_top"] - 0.022 if tall else 0.088))
        # no folds inside the boot, and over a shoe they run out towards the hem
        y, w = (float(figure_y(L["boot_top"])) + 0.004, 0.046) if tall else (foot + 0.012, 0.08)
        k = np.where(B.f["ll"] > 0.5, H.smooth(B.f["y"], y, y + w), 1.0)
        for c in ("ox", "oy", "oz"):
            B.f[c] = B.f[c] * k
        B = B.cut("y", foot)
        B = B.take(B.where("y", foot))
        if not tall:
            self.hem(B, "y", foot, L["shin"], axis=lambda P: np.repeat([[0.0, -1.0, 0.0]], len(P), 0))
        waist, ribs = float(figure_y(1.03)), float(figure_y(1.24))
        if belly != pelvis or pelvis != L["pants"]:
            B = B.cut("y", waist)
        if chest != belly:
            B = B.cut("y", ribs)
        if pelvis != L["pants"]:
            B = B.cut("ll", 0.5)
        if L["shin"] != L["pants"]:
            B = B.cut("t", 1.0)
        y = B.P[B.T][:, :, 1].mean(1)
        up = y > waist if belly != pelvis or pelvis != L["pants"] else y > 1.0
        hi = up & (y > ribs) if chest != belly else np.zeros(len(y), bool)
        leg = ~up & (B.f["ll"][B.T].mean(1) > 0.5) if pelvis != L["pants"] else ~up
        low = leg & (B.f["t"][B.T].mean(1) > 1.0) & (B.f["ll"][B.T].mean(1) > 0.5) if L["shin"] != L["pants"] else np.zeros(len(y), bool)
        self._put_cloth(B.take(hi), chest)
        self._put_cloth(B.take(up & ~hi), belly)
        self._put_cloth(B.take(~up & ~leg), pelvis)
        self._put_cloth(B.take(leg & ~low), L["pants"])
        self._put_cloth(B.take(low), L["shin"])
        if open_neck:
            self.skin("chest", open_neck)
        self.g.host = (self.surface.P * self.s, self.sk_weights(self.surface.W))

    def skin(self, group, color, level=0, inflate=0.0, keep=None, cls=None, extra=()):
        """Adds a surface of the bare body in one palette colour. keep(P): which part of it. extra: groups
        whose triangles join in for smooth normals across the seam."""
        fig = self.fig
        T = fig.tris(group, level)
        n = len(fig.P)
        allT = np.concatenate([T] + [fig.tris(g, level) for g in extra])
        N = H.tri_normals(fig.P, allT)
        P = fig.P + N * inflate if inflate else fig.P
        W = self.body_weights()
        s = H.Surf(P, T, W, N)
        if keep is not None:
            s = s.take(keep(P)[T].all(1))
        self.put(s, color, cls=cls)
        return s

    def body_weights(self):
        """Weights of the figure's bones for every vertex of the base."""
        fig = self.fig
        if getattr(fig, "_bw", None) is None:
            W = fig.bone_weights(np.arange(len(fig.P)), fig.P)
            col = lambda b: fig.d["W"][:, fig.d["bones"].index(b)]
            for S in getattr(self, "fingers", ""):  # the fingers' share goes to their own bones
                q, h = S.lower(), fig.bones.index(f"hand_{S}")
                part = [sum(col(f"{f}_01_{q}") for f in H.FINGERS), sum(col(f"{f}_0{i}_{q}") for f in H.FINGERS for i in (2, 3)),
                        sum(col(f"thumb_0{i}_{q}") for i in (1, 2, 3))]
                total = np.maximum(col(f"hand_{q}") + sum(part), 1e-9)
                own = W[:, h].copy()
                W = np.concatenate([W] + [(own * x / total)[:, None] for x in part], 1)
                W[:, h] = own * (1 - np.minimum(sum(part) / total, 1))
                self._more_bones += [f"fingers_{S}", f"fingertips_{S}", f"thumb_{S}"]
            fig._bw = W
        return fig._bw

    # -- limbs as things to put gear on ------------------------------------------------------------------------------
    def limb_sec(self, s, part, t, k=None):
        """Cross-section of a limb with its clothes at fraction t along `part` (mannequin space):
        (centre, axis direction, x axis, z axis, half width, half depth)."""
        L = self.limb_shape[f"{part}_{s}"]
        c, d, x, z, rx, rz = L.sec(min(max(t, -0.12), 1.12), 1.0 if k is None else k / self.arm_or_leg(part))
        c = v3(c) + L.d * ((t - min(max(t, -0.12), 1.12)) * L.L)
        if part in ("thigh", "shin"):
            c[1] = float(mannequin_y(c[1]))
        return c, d, x, z, rx, rz

    def arm_or_leg(self, part):
        return 1.0

    def limb_ring(self, s, part, t, segs, gap=0.0, k=1.0):
        """The limb's real outline at t, `gap` outside its clothes (mannequin space)."""
        L = self.limb_shape[f"{part}_{s}"]
        tt = min(max(t, -0.12), 1.12)
        out = [v3(p) + L.d * ((t - tt) * L.L) for p in L.ring(tt, segs, gap, k)]
        if part in ("thigh", "shin"):
            for p in out:
                p[1] = float(mannequin_y(p[1]))
        return out

    def limb_band(self, s, part, t0, t1, color, k=None, gap=0.004, lip=0.003, mat="cloth", joint=None, segs=None,
                  grow=0.0, grow0=0.0):
        """A band hugging a limb between t0 and t1 along `part` (sleeve cuff, armband, stripe, rolled sleeve,
        armour ring): it follows the outline of the sleeve, `gap` outside it, with rounded edges turning in by
        `lip`; grow widens the far end (a flared cuff)."""
        segs = segs or (22 if self.hi else 14)
        L = self.limb_shape[f"{part}_{s}"].L
        rows = [(t0 - lip * 0.6 / L, gap + grow0 - lip), (t0, gap + grow0),
                ((t0 + t1) / 2, gap + (grow + grow0) * 0.3 + 0.001), (t1, gap + grow), (t1 + lip * 0.6 / L, gap + grow - lip)]
        kk = 1.0 if k is None else k
        rings = [self.limb_ring(s, part, t, segs, g, kk) for t, g in rows]
        self.loft(rings, color, joint or f"{part}_{s}", mat, cap0=True, cap1=True, subdiv=0)

    def sleeve_end(self, s, color, t0=0.80, t1=0.90, inner=None, gap=0.0022):
        """The hem of a sleeve at the wrist: a turned, stitched edge with a thickness, dark inside."""
        segs = 22 if self.hi else 14
        rows = [(t0, -0.0005), (t0 + 0.004, gap), (t0 + 0.6 * (t1 - t0), gap * 0.8), (t1 - 0.012, gap * 1.2), (t1, gap * 0.4),
                (t1, -0.0035), (t0 + 0.4 * (t1 - t0), -0.006)]
        L = self.limb_shape[f"forearm_{s}"]
        # an even outline: the real one, smoothed
        rings = []
        for t, g in rows:
            c, d, x, z, rx, rz = L.sec(t)
            real = np.array(L.ring(t, segs, g))
            a = 2 * math.pi * np.arange(segs) / segs
            oval = c + np.outer((rx + g) * np.cos(a), x) + np.outer((rz + g) * np.sin(a), z)
            rings.append([v3(p) for p in real * 0.35 + oval * 0.65])
        dark = "black" if color in ("black", "charcoal") else glb_fold(color)
        self.loft(rings, color, f"forearm_{s}", subdiv=0, colors=[color] * 4 + [inner or dark] * 2)

    # -- hands ------------------------------------------------------------------------------------------------------
    def fist(self, s, back, fingers=None, thumb=None, ar=1.0):
        """The hand of side s in the colour of its glove or skin; fingers: colour of the bare fingers of a
        fingerless glove."""
        fig = self.fig
        q = s.lower()
        lv = self.lod["hand"]
        d = fig.d
        T = fig.tris(f"hand_{q}", lv)
        Ta = fig.tris(f"arm_{q}", self.lod["arm"])
        L = self._worn.get("limbs", {})
        glove = not back.startswith("skin")
        N = H.tri_normals(fig.P, np.concatenate([T, Ta]))
        P = fig.P + N * 0.0014 if glove else fig.P
        W = self.body_weights()
        f = {"y": P[:, 1].copy()}
        if fingers and fingers != back:
            col = lambda b: d["W"][:, d["bones"].index(b)]
            f["fi"] = sum(col(f"{n}_0{i}_{q}") for n in H.FINGERS + ("thumb",) for i in (2, 3)) - 0.5
        hand = H.Surf(P, T, W, N, f)
        if fingers and fingers != back:
            hand = hand.cut("fi")
            m = hand.where("fi", 0.0)
            self.put(hand.take(~m), back)
            self.put(hand.take(m), fingers)
        else:
            self.put(hand, back)
        # the wrist, or the whole forearm below a rolled sleeve
        bare = L.get("bare")
        wr, el = fig.J[f"hand_{s}"][1], fig.J[f"forearm_{s}"][1]
        cuff = wr + (0.035 if bare else 0.05)  # where the glove ends
        for Q, lo, hi, color in ((fig.P, cuff if glove else 0.0, el - 0.02 if bare else cuff, L.get("forearm")),
                                 (P, 0.0, cuff, back if glove else None)):
            if color is None or hi <= lo:
                continue
            arm = H.Surf(Q, Ta, W, N, {"y": fig.P[:, 1].copy()}).cut("y", hi)
            arm = arm.take(~arm.where("y", hi))
            if lo:
                arm = arm.cut("y", lo)
                arm = arm.take(arm.where("y", lo))
            self.put(arm, color)

    def hand(self, s, color, ar=1.0):
        self.fist(s, color, ar=ar)

    # -- the head ------------------------------------------------------------------------------------------------------------
    def fz(self, x, y):
        """Depth of the face at (x, y) (as hats and hair are modelled)."""
        return self.hs.z(x, y)

    def _clothed(self, P, margin=0.022):
        """Which points of the skin lie under the clothes, further than `margin` beyond the neckline: they are left
        out, so that they never come through when a strap or a fold presses the cloth in."""
        if getattr(self, "neck_loop", None) is None:
            return np.zeros(len(P), bool)
        x, z = P[:, 0], P[:, 2] - self.neck_z
        q = self.neck_loop(np.arctan2(x, z))
        return (np.hypot(x, z) > np.hypot(q[:, 0], q[:, 2] - self.neck_z) + margin) & (P[:, 1] < q[:, 1] + 0.012)

    def neck_head(self, skin, face=True, ears=True, top=None, **kw):
        """Head and neck. face=False: only the shape in one colour (hidden behind a mask); top: cut the
        skull off at this height (under a helmet)."""
        fig = self.fig
        lv = self.lod["head"] if face else 3
        T = fig.tris("head", lv)
        P = fig.P
        if not ears:  # laid flat against the head
            P = P.copy()
            k, oy = self.head_k, fig.J["head"][1]
            for i in np.nonzero(fig.d["ear"])[0]:
                x, y, z = P[i][0] / k, (P[i][1] - oy) / k + oy, P[i][2] / k
                zc = self.hs.at(y)[4]
                a = math.atan2(z - zc, x)
                r = self.hs.m.radius(a, y) - 0.002
                f = min(1.0, r / max(math.hypot(x, z - zc), 1e-6))
                P[i] = (x * f * k, P[i][1], (zc + (z - zc) * f) * k)
        T = T[~self._clothed(P)[T].all(1)]
        N = H.tri_normals(P, T)
        s = H.Surf(P, T, self.body_weights(), N, {"y": P[:, 1].copy()})
        if top is not None:
            y = (top - fig.J["head"][1]) * self.head_k + fig.J["head"][1]
            s = s.cut("y", y)
            s = s.take(~s.where("y", y))
        self.put(s, skin)
        self.bare_head = None if face else self.g.chunks["cloth"][-1]   # what a mask is laid over
        if face:
            for g in ("eye_l", "eye_r"):
                self.skin(g, "eye_white")

    def face(self, look=None, mood=None, top=None, lash=0.7, level=None, size=None, shapes=None, name="face"):
        """The head with a painted face that can blink, talk and shout (tools/faces.py). look: what the
        person looks like (faces.Face.DEFAULT); mood: facial action units that are always on (a frown, half a
        smile); top: leave the skull out above this height (under a hat, as hats are modelled)."""
        import faces
        import gen_character_shading as S
        fig = self.fig
        f = self.face_paint = faces.Face(fig, look or {}, size or (1024 if self.hi else 512))
        y = 9.0 if top is None else (top - fig.J["head"][1]) * self.head_k + fig.J["head"][1]
        gone = lambda P: (P[:, 1] > y) | self._clothed(P)
        W = self.sk_weights(self.body_weights())
        head = np.zeros((1, W.shape[1]))
        head[0, self.sk.idx("head")] = 1
        lv = self.lod["head"] if level is None else level
        kw = {} if shapes is None else {"shapes": shapes}
        for P, T, N, uvc, cls, sh in f.parts(lv, mood, lash_len=lash, gone=gone, **kw):
            t = T.reshape(-1)
            w = W[t] if cls == "skin" else np.repeat(head, len(t), 0)
            self.g.add_mesh(name, P[t] * self.s, N[t], uvc, w, S.C[cls], {n: (a * self.s, b) for n, (a, b) in sh.items()})
        self.g.textures[name] = f.texture
        return f

    def hair(self, color, **kw):
        """A comb and scissors for this head (tools/hair.py)."""
        import hair
        return hair.Hair(self, color, **kw)

    # -- straps ------------------------------------------------------------------------------------------------------------
    def loop(self, o, n, width, inflate, segs=48, trunk=None, over=None):
        """A strap pulled tight round the trunk along the plane through o with normal n (figure space):
        [(left edge, right edge, outward, middle)] in order round the body. A taut strap spans the hollows, so
        its line is the convex hull of the body's section. over: triangles (n, 3, 3) of things it lies over."""
        P, T = self.surface.P, self._trunk_T if trunk is None else trunk
        if over is not None and len(over):
            T = np.concatenate([T, len(P) + np.arange(len(over) * 3).reshape(-1, 3)])
            P = np.concatenate([P, over.reshape(-1, 3)])
        o, n = v3(o), normalize(v3(n))
        u = normalize(np.cross(n, (0.0, 1.0, 0.0)) if abs(n[1]) < 0.95 else v3(1, 0, 0))
        w = np.cross(n, u)
        K = np.linspace(-0.5, 0.5, 9)
        H2 = [hull(np.stack([(X - o) @ u, (X - o) @ w], 1)) for X in (section(P, T, o + n * (k * width), n) for k in K)]
        c = H2[4].mean(0)
        ang = 2 * math.pi * np.arange(segs) / segs
        R = np.array([[ray_hull(h, c, a) for a in ang] for h in H2])
        ring = np.array([[1.0, 2.0, 1.0]]).T / 4

        def soft(V):  # evened out round the loop
            return sum(np.roll(V, i - 1, 0) * ring[i, 0] for i in range(3))

        def at(k, r):
            return o + np.outer(k * width, n) + np.outer(c[0] + r * np.cos(ang), u) + np.outer(c[1] + r * np.sin(ang), w)
        # where the body lies aslant to the plane the strap would spread out: there its edges are closer to the middle
        q = 0.5 * soft(np.clip(width / np.maximum(np.linalg.norm(at(K[-1], R[-1]) - at(K[0], R[0]), axis=1), 1e-6), 0.4, 1.0))
        lo, hi = (np.array([np.interp(e, K, R[:, j]) for j, e in enumerate(sg * q)]) for sg in (-1, 1))
        mid = np.maximum(R[4], (lo + hi) / 2)      # it arches over what bulges, never the other way
        k = np.minimum(np.abs(K)[:, None] / q, 1.0)
        over_it = np.where(np.abs(K)[:, None] < q, R - (mid * (1 - k) + np.where(K[:, None] < 0, lo, hi) * k), 0.0).max(0)
        lift = soft(np.maximum.reduce([np.roll(np.maximum(over_it, 0.0), i) for i in (-1, 0, 1)]))
        A, B, M = at(-q, lo + lift), at(q, hi + lift), at(q * 0.0, mid + lift)
        N = np.cross(np.roll(M, -1, 0) - np.roll(M, 1, 0), B - A)
        N *= np.sign((N * (M - o - u * c[0] - w * c[1])).sum(1))[:, None]
        N = soft(N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None])
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
        return [(A[j] + N[j] * inflate, B[j] + N[j] * inflate, N[j], M[j] + N[j] * inflate) for j in range(segs)]

    def trunk_joint(self, p):
        """Bone of the trunk at a height (mannequin space, scaled)."""
        y = p[1] / self.s
        return self.J("hips" if y < 1.0 else "spine" if y < 1.22 else "chest")

    def ribbon(self, loop, thick, color, closed=True, mat="cloth", joint=None):
        """Lays a strap (Body.loop, or part of one) as a ribbon with rounded edges."""
        rings = []
        for a, b, o, m in loop:
            e = (b - a) * 0.1
            pts = [a, a + e + o * thick, m + o * thick, b - e + o * thick, b, m - o * thick * 0.3]
            pts = [v3(p) for p in pts]
            for p in pts:
                p[1] = float(mannequin_y(p[1]))
            rings.append(pts)
        if closed:
            rings.append(rings[0])
        self.loft(rings, color, joint or self.trunk_joint, mat, cap0=not closed, cap1=not closed, subdiv=0)

    def top(self, x, z):
        """Height of the shoulders (the highest point of the clothes) above (x, z), in mannequin space."""
        s = self.surface
        tri = s.P[s.T]
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        d = np.where(np.abs(d) < 1e-12, 1e-12, d)
        u = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
        v = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
        m = (u >= 0) & (v >= 0) & (u + v <= 1)
        if not m.any():
            return 1.44
        y = u * a[:, 1] + v * b[:, 1] + (1 - u - v) * c[:, 1]
        return float(mannequin_y(y[m].max()))


def glb_fold(color):
    return color + "_fold" if color + "_fold" in glb.PALETTE else color


def unit3(v):
    return np.asarray(v, float) / max(float(np.linalg.norm(v)), 1e-12)


def ray_hull(h, c, a):
    """Distance from c to the hull polygon in direction a."""
    d = np.array([math.cos(a), math.sin(a)])
    p, q = h - c, np.roll(h, -1, 0) - c
    e = q - p
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    r = (p[:, 0] * e[:, 1] - p[:, 1] * e[:, 0]) / den
    t = (p[:, 0] * d[1] - p[:, 1] * d[0]) / den
    ok = (t >= -1e-6) & (t <= 1 + 1e-6) & (r > 0)
    return float(r[ok].max()) if ok.any() else 0.0


def settle(geo, skel):
    """Lets the folds of the clothes in once all the gear is on: every corner of the cloth moves by its
    offset, but where a belt, a strap or a pouch lies on it the cloth is pressed down under it."""
    from scipy.spatial import cKDTree
    rows = [(m, c) for m, cs in geo.chunks.items() for c in cs if c.get("off") is not None]
    if not rows:
        return
    P = np.concatenate([c["pos"] for _, c in rows]).astype(float)
    N = np.concatenate([c["nrm"] for _, c in rows]).astype(float)
    D = np.concatenate([c["off"] for _, c in rows])
    jn = np.concatenate([c["jnt"] for _, c in rows])
    key, inv = np.unique(np.round(P * 1e4).astype(np.int64), axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    n = len(key)
    cnt = np.bincount(inv, minlength=n).astype(float)
    mean = lambda A: np.stack([np.bincount(inv, A[:, k], n) for k in range(3)], 1) / cnt[:, None]
    p, d, nr = mean(P), mean(D), mean(N)
    nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
    # the gear: points spread over its faces
    names = skel.names
    arm = lambda b: b.startswith(("upperarm", "forearm", "hand"))
    skip = {i for i, b in enumerate(names) if b.startswith(("weapon", "head", "hair", "item", "hand", "finger", "thumb"))}
    side = np.array([0 if not arm(b) else (1 if b.endswith("L") else -1) for b in names])
    G, GN, GS, GE, GL = [], [], [], [], []

    def spread(q, s, deep=None, low=False):
        """Points spread over triangles, close enough together that no corner of the cloth finds a gap between them."""
        fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        size = np.sqrt(np.maximum(np.linalg.norm(q[:, 1] - q[:, 0], axis=1), np.linalg.norm(q[:, 2] - q[:, 0], axis=1))
                       * np.maximum(np.linalg.norm(q[:, 2] - q[:, 1], axis=1), 1e-4))
        k = np.clip(np.ceil(size / 0.007), 1, 24).astype(int)
        for kk in np.unique(k):
            t = q[k == kk]
            a, b = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing="ij")
            on = a + b <= kk
            u, v = a[on] / kk, b[on] / kk
            pts = t[:, None, 0] + u[None, :, None] * (t[:, None, 1] - t[:, None, 0]) + v[None, :, None] * (t[:, None, 2] - t[:, None, 0])
            G.append(pts.reshape(-1, 3))
            GN.append(np.repeat(fn[k == kk], on.sum(), 0))
            GS.append(np.repeat(s[k == kk], on.sum()))
            e = np.zeros((len(t), 3)) if deep is None else deep.reshape(-1, 3)[k == kk]
            GE.append((e[:, :1] + u[None] * (e[:, 1:2] - e[:, :1]) + v[None] * (e[:, 2:3] - e[:, :1])).reshape(-1))
            GL.append(np.full(len(t) * on.sum(), low))
    for mat, m in geo.mats.items():
        if not m["pos"]:
            continue
        q = np.array(m["pos"], float).reshape(-1, 3, 3)
        j = np.array(m["jnt"])[0::3]
        q, j = q[~np.isin(j, list(skip))], j[~np.isin(j, list(skip))]
        if len(q):
            spread(q, side[j])
    press = np.zeros(n)
    for c in [c for cs in geo.chunks.values() for c in cs if c.get("gear")]:
        q = c["pos"].astype(float).reshape(-1, 3, 3)
        spread(q, np.zeros(len(q), int), c.get("cover"), c.get("low", False))
    h0 = np.einsum("ij,ij->i", d, nr)
    if G:
        G, GN, GS, GE, GL = [np.concatenate(a) for a in (G, GN, GS, GE, GL)]
        mine = np.zeros(n, int)
        mine[inv] = side[jn]
        limit = np.full(n, 9.0)
        for sd in (0, 1, -1):
            g = np.nonzero(GS == sd)[0]
            v = np.nonzero(mine == sd)[0]
            if not len(g) or not len(v):
                continue
            tree = cKDTree(G[g])
            near = tree.query_ball_point(p[v], 0.03, workers=2)
            for i, ids in zip(v, near):
                if not ids:
                    continue
                q = g[ids]
                rel = G[q] - p[i]
                hh = rel @ nr[i]
                lat = np.linalg.norm(rel - hh[:, None] * nr[i], axis=1)
                ok = (lat < 0.0065) & (GN[q] @ nr[i] > 0.25) & (hh > -0.014)
                if ok.any():
                    limit[i] = (hh - GE[q])[ok].max() - 0.0035
                    if (ok & GL[q]).any():      # a scarf that has straps over it
                        limit[i] = min(limit[i], (hh - GE[q])[ok & GL[q]].max() - 0.0035)
        press = np.maximum(h0 - limit, 0.0)
        hit = np.nonzero(press > 0)[0]
        if len(hit):  # the cloth beside the strap slopes down to it
            dist, idx = cKDTree(p[hit]).query(p, k=min(12, len(hit)), distance_upper_bound=0.022)
            dist, idx = dist.reshape(n, -1), idx.reshape(n, -1)
            val = np.where(np.isfinite(dist), press[hit][np.minimum(idx, len(hit) - 1)] * (1 - np.minimum(dist, 0.022) / 0.022), 0.0)
            press = np.maximum(press, val.max(1))
    # what is sewn on the cloth (armbands, patches, stripes) stays above it: the cloth goes down as far as it does
    lift = mean(np.concatenate([c["lift"] if c.get("lift") is not None else np.zeros((len(c["pos"]), 3)) for _, c in rows]).astype(float))
    top = np.linalg.norm(lift, axis=1)
    on, under = np.nonzero(top > 1e-5)[0], np.nonzero(top <= 1e-5)[0]
    if len(on) and len(under):
        dist, idx = cKDTree(p[under]).query(p[on] - lift[on], distance_upper_bound=3e-4)
        ok = np.isfinite(dist)
        np.maximum.at(press, under[idx[ok]], press[on[ok]] - top[on[ok]] + np.minimum(top[on[ok]], 0.0025))
    q = (p + d - nr * press[:, None])[inv]
    o = 0
    for _, c in rows:
        k = len(c["pos"])
        c["pos"] = q[o:o + k].astype(np.float32)
        c["off"] = None
        o += k


def follow_host(geo, skel, mat, pos, jnt, joints, weights, reach=0.035):
    """Gear lying on the clothes moves exactly like the cloth under it: vertices close to the figure's
    surface take its weights there; small metal parts (buckles, buttons) take them as one piece."""
    host = getattr(geo, "host", None)
    n0 = len(geo.mats[mat]["pos"]) if mat in geo.mats else 0
    if host is None or n0 == 0:
        return joints, weights
    from scipy.spatial import cKDTree
    HP, HW = host
    names = skel.names
    body = [i for i, b in enumerate(names) if b in ("hips", "spine", "chest") or b.startswith(
        ("upperarm", "forearm", "thigh", "shin"))]
    on = np.nonzero(np.isin(jnt[:n0], body))[0]
    if not len(on):
        return joints, weights
    arms = [i for i, b in enumerate(names) if b.startswith(("upperarm", "forearm", "hand"))]
    A = HW[:, arms].sum(1)
    side = np.where(A > 0.5, np.sign(HP[:, 0]), 0.0)
    trees = {q: (np.nonzero(side == q)[0]) for q in (0.0, 1.0, -1.0)}
    p = pos[on].astype(float)
    want = np.array([0.0 if b in ("hips", "spine", "chest") or b.startswith(("thigh", "shin")) else
                     1.0 if skel.gpos[b][0] > 0 else -1.0 for b in names])[jnt[on]]
    if mat != "cloth":  # one spot for a whole small part
        import scipy.sparse as sp
        key = np.unique(np.round(p * 2e3).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
        t = key.reshape(-1, 3)
        m = key.max() + 1
        A = sp.coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(m, m))
        comp = sp.csgraph.connected_components(A, directed=False)[1][key]
        cnt = np.bincount(comp)
        cen = np.stack([np.bincount(comp, p[:, k]) / cnt for k in range(3)], 1)
        size = np.zeros(len(cnt))
        np.maximum.at(size, comp, np.linalg.norm(p - cen[comp], axis=1))
        q = cen[comp]
        ok = size[comp] < 0.09
    else:
        q, ok = p, np.ones(len(p), bool)
    dist, idx = np.full((len(q), 4), 9.0), np.zeros((len(q), 4), np.int64)
    for k, ids in trees.items():  # things on the trunk never take hold of the arm that hangs next to them
        m = want == k
        if m.any() and len(ids) >= 4:
            dd, ii = cKDTree(HP[ids]).query(q[m], k=4)
            dist[m], idx[m] = dd, ids[ii]
    w = 1.0 / np.maximum(dist, 1e-4)
    w /= w.sum(1, keepdims=True)
    W = np.einsum("nk,nkb->nb", w, HW[idx])
    # its own joint must have a hold there; the trunk counts as one, for a belt reaches from the hips to the spine
    core = [names.index(b) for b in ("hips", "spine", "chest")]
    own = np.where(np.isin(jnt[on], core), W[:, core].sum(1), W[np.arange(len(on)), jnt[on]])
    ok &= (dist[:, 0] < reach * float(skel.gpos["head"][1]) / 1.57) & (own > 0.02)
    sel = on[ok]
    W = W[ok]
    belt = getattr(geo, "belt", None)
    if belt is not None:  # the belt and what runs under it do not lean with a raised knee
        y = pos[sel][:, 1]
        m = (y > belt[0] - 0.006) & (y < belt[1] + 0.006)
        th = [names.index("thigh_L"), names.index("thigh_R")]
        W[m, names.index("hips")] += W[m][:, th].sum(1)
        W[np.ix_(m, th)] = 0.0
    top = np.argsort(-W, axis=1, kind="stable")[:, :4]
    tw = np.take_along_axis(W, top, 1)
    tw = np.where(tw < 0.02, 0.0, tw)
    tw /= np.maximum(tw.sum(1, keepdims=True), 1e-9)
    joints[sel] = np.where(tw > 0, top, 0).astype(joints.dtype)
    weights[sel] = tw.astype(weights.dtype)
    return joints, weights
