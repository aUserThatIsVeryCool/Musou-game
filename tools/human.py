"""People for the character models: the public-domain human base (tools/data/human.npz, packed by
tools/human_pack.py) shaped into a figure and moved into the pose and proportions of our skeleton.

    fig = Figure(joints, sex="male", muscle=0.6, face={"chin/chin-width-incr": 0.5}, ...)

    fig.P            every vertex in the skeleton's rest pose (arms hanging, unscaled metres)
    fig.tris(g, lv)  triangles of a surface (head, tights, hand_l ...) at a level of detail
    fig.weights      per vertex: how much each of the skeleton's bones moves it
    fig.unit(name)   what a facial expression does to every vertex

Conventions as in gen_characters: +Z forward, +X the figure's left, Y up.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_data = None

FINGERS = ("index", "middle", "ring", "pinky")
# our bones, and which bones of the base's rig they stand for
TRUNK = ("Root", "pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01", "head")


def data():
    """The packed base, unpacked once: arrays, plus the shape targets as {name: (indices, offsets)}."""
    global _data
    if _data is None:
        z = np.load(os.path.join(HERE, "data", "human.npz"))
        d = {k: z[k] for k in z.files if not k.startswith("t_")}
        off, sc = z["t_off"], z["t_scale"]
        idx, val = z["t_idx"].astype(np.int64), z["t_val"]
        d["targets"] = {str(n): (idx[off[i]:off[i + 1]], val[off[i]:off[i + 1]] * sc[i])
                        for i, n in enumerate(z["t_names"])}
        d["V"] = d["V"].astype(np.float64)
        d["bones"] = [str(b) for b in d["bones"]]
        d["joints"] = {str(n): ids.astype(np.int64) for n, ids in zip(d["joint_names"], d["joint_ids"])}
        n = len(d["V"])
        W = np.zeros((n, len(d["bones"])))
        rows = np.arange(n)
        for k in range(4):
            np.add.at(W, (rows, d["wb"][:, k]), d["ww"][:, k] / 65535.0)
        d["W"] = W
        _data = d
    return _data


def smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def frame3(d, side):
    """Orthonormal columns (d, side made square to d, their cross product)."""
    d = unit(d)
    s = unit(np.asarray(side, float) - d * float(np.dot(side, d)))
    return np.column_stack([d, s, np.cross(d, s)])


def rot_axis(axis, ang):
    a = unit(axis)
    c, s = math.cos(ang), math.sin(ang)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def tri_normals(P, T, n=None):
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N = np.zeros((n or len(P), 3))
    for k in range(3):
        np.add.at(N, T[:, k], f)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def quads_to_tris(Q):
    Q = np.asarray(Q, np.int64)
    T = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    return T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]


class Figure:
    """One person. joints: {bone: position} of our skeleton at rest, unscaled.

    sex, race {"caucasian": 1.0, ...}, age 0 (young) .. 1 (old), muscle / weight -1 .. 1, ideal 0 .. 1
    (idealised proportions), face {target: weight} ("l-" targets take their "r-" twin along).
    head: size of the head (1 = life size on a man of 1.75 m), eye: height of the eyes.
    arm / leg: thickness of the limbs, hand: size of the hands."""

    def __init__(self, joints, sex="male", race=None, age=0.0, muscle=0.0, weight=0.0, ideal=0.3, face=None,
                 head=1.13, eye=1.708, eye_z=0.1, width=1.0, depth=1.0, arm=1.0, leg=1.0, hand=1.06, neck=1.0):
        d = self.d = data()
        self.J = {k: np.asarray(v, float) for k, v in joints.items()}
        self.sex = sex
        self.spec = dict(head=head, eye=eye, eye_z=eye_z, width=width, depth=depth, arm=arm, leg=leg, hand=hand,
                         neck=neck)
        V = d["V"].copy()
        race = race or {"caucasian": 1.0}
        tot = sum(race.values())
        for r, w in race.items():
            for a, wa in (("young", 1.0 - age), ("old", age)):
                V = self._add(V, f"macrodetails/{r}-{sex}-{a}", w / tot * wa)
        V = self._add(V, f"macrodetails/universal-{sex}-old-averagemuscle-averageweight", age)
        # muscle and weight: the corner of the square the figure leans to
        m, f = max(-1.0, min(1.0, muscle)), max(-1.0, min(1.0, weight))
        corner = lambda mm, ww, k: self._add(V, f"macrodetails/universal-{sex}-young-{mm}muscle-{ww}weight", k)
        if m >= 0 and f >= 0:
            both = m * f
            V = corner("max", "max", both)
            V = corner("max", "average", m - both)
            V = corner("average", "max", f - both)
        elif f < 0:
            both = max(0.0, -m) * -f
            V = corner("min", "min", both)
            V = corner("average", "min", -f - both)
            V = corner("max", "average", max(0.0, m))
        else:
            V = corner("average", "max", f)
        V = self._add(V, f"macrodetails/proportions/{sex}-young-averagemuscle-averageweight-idealproportions", ideal)
        for n, w in (face or {}).items():
            V = self._add(V, n, w)
            if "/l-" in n:
                V = self._add(V, n.replace("/l-", "/r-"), w)
        self.V = V
        self.mj = {n: V[ids].mean(0) for n, ids in d["joints"].items()}
        self._pose()

    def _add(self, V, name, w):
        if not w:
            return V
        idx, val = self.d["targets"][name]
        V = V.copy()
        V[idx] += val * w
        return V

    # -- the pose ------------------------------------------------------------------------------------
    def _pose(self):
        d, V, mj, J, sp = self.d, self.V, self.mj, self.J, self.spec
        W, bones = d["W"], d["bones"]
        col = lambda b: W[:, bones.index(b)]
        self.b_trunk = sum(col(b) for b in TRUNK)
        # the head keeps its shape: scaled as a whole and set on the eyes
        le, re = np.unique(d["quads_eye_l"]), np.unique(d["quads_eye_r"])
        eyes = np.concatenate([V[le], V[re]])
        ec = (eyes.min(0) + eyes.max(0)) / 2
        front = eyes[:, 2].max()
        hs = self.head_s = sp["head"]
        self.head_o = np.array([0.0, ec[1], front])
        self.head_t = np.array([0.0, sp["eye"], sp["eye_z"]])
        Phead = (V - self.head_o) * hs + self.head_t
        # the trunk: heights through the joints, widths by height, the spine's natural curve kept
        ys = np.array([mj["l-knee"][1], mj["l-upper-leg"][1], mj["l-shoulder"][1], mj["neck"][1], mj["head"][1]])
        neck_y = (mj["neck"][1] - self.head_o[1]) * hs + self.head_t[1]
        head_y = (mj["head"][1] - self.head_o[1]) * hs + self.head_t[1]
        yt = np.array([J["shin_L"][1], J["thigh_L"][1], J["upperarm_L"][1], neck_y, head_y])
        self._yk, self._yv = ys, yt
        Y = np.interp(V[:, 1], ys, yt, left=None)
        lo = V[:, 1] < ys[0]
        Y[lo] = yt[0] + (V[lo, 1] - ys[0])
        up = V[:, 1] > ys[-1]
        Y[up] = yt[-1] + (V[up, 1] - ys[-1])
        sxs = J["upperarm_L"][0] / mj["l-shoulder"][0]
        sxh = 0.5 + 0.5 * J["thigh_L"][0] / mj["l-upper-leg"][0]
        k = smooth(V[:, 1], mj["l-upper-leg"][1], mj["spine-1"][1])
        kn = smooth(V[:, 1], mj["l-shoulder"][1] - 0.02, mj["neck"][1])
        kx = (sxh + (sxs - sxh) * k) * sp["width"]
        kx = kx + (sp["neck"] * hs - kx) * kn
        kz = sp["depth"] + (sp["neck"] * hs - sp["depth"]) * kn
        # the neck leans forward from the shoulders to where the head sits
        zoff = np.interp(V[:, 1], [mj["l-shoulder"][1], mj["neck"][1]],
                         [0.0, (mj["neck"][2] - front) * hs + sp["eye_z"] - mj["neck"][2]])
        zc = np.interp(V[:, 1], [mj["l-shoulder"][1], mj["neck"][1]], [0.0, mj["neck"][2]])
        # the shoulder and hip joints of our skeleton lie in one plane: the trunk moves over them
        zoff = zoff + np.interp(V[:, 1], [mj["l-upper-leg"][1], mj["spine-1"][1], mj["l-shoulder"][1], mj["neck"][1]],
                                [-0.014, -0.02, -mj["l-shoulder"][2], 0.0])
        Ptr = np.stack([V[:, 0] * kx, Y, (V[:, 2] - zc) * kz + zc + zoff], 1)
        h = smooth(V[:, 1], mj["neck"][1] - 0.03, mj["head"][1] + 0.01)[:, None]
        Ptr = Ptr * (1 - h) + Phead * h
        P = Ptr * self.b_trunk[:, None]
        self.ax = {}
        for s, sx in (("l", 1.0), ("r", -1.0)):
            S = s.upper()
            sh, el, wr = mj[f"{s}-shoulder"], mj[f"{s}-elbow"], mj[f"{s}-hand"]
            hinge = np.cross(el - sh, wr - el)  # the elbow's axis
            JS, JE, JW = J[f"upperarm_{S}"], J[f"forearm_{S}"], J[f"hand_{S}"]
            segs = [(f"upperarm_{s}", sh, el, hinge, JS, JE, (-1, 0, 0), sp["arm"]),
                    (f"lowerarm_{s}", el, wr, hinge, JE, JW, (-1, 0, 0), sp["arm"])]
            hp, kn_, an = mj[f"{s}-upper-leg"], mj[f"{s}-knee"], mj[f"{s}-ankle"]
            segs += [(f"thigh_{s}", hp, kn_, (1, 0, 0), J[f"thigh_{S}"], J[f"shin_{S}"], (1, 0, 0), sp["leg"]),
                     (f"calf_{s}", kn_, an, (1, 0, 0), J[f"shin_{S}"], J[f"foot_{S}"], (1, 0, 0), sp["leg"])]
            for bone, a, b, sd, A, B, SD, k in segs:
                Fm, Fo = frame3(b - a, sd), frame3(B - A, SD)
                L = float(np.linalg.norm(B - A) / np.linalg.norm(b - a))
                M = Fo @ np.diag([L, k, k]) @ Fm.T
                P += col(bone)[:, None] * ((V - a) @ M.T + A)
                self.ax[bone] = (a, M, A)
            foot = col(f"foot_{s}") + col(f"ball_{s}")
            a, M, A = self.ax[f"calf_{s}"]
            P += foot[:, None] * ((V - an) + J[f"foot_{S}"])
            P += self._hand(s, sx)
        self.P = P

    def _hand(self, s, sx):
        """The hand and its fingers, straight down from the wrist, the thumb to the front, the palm
        facing the thigh; fingers as the base has them (Figure.grip curls them)."""
        d, V, mj, J, sp = self.d, self.V, self.mj, self.J, self.spec
        W, bones = d["W"], d["bones"]
        S = s.upper()
        wr = mj[f"{s}-hand"]
        kn = {f: mj[f"{s}-finger-{i}-1"] for i, f in enumerate(FINGERS, 2)}
        mid = (kn["middle"] + kn["ring"]) / 2
        across = kn["pinky"] - kn["index"]  # from the index finger to the little one: backwards
        Fm = frame3(mid - wr, across)
        Fo = frame3((0, -1, 0), (0, 0, -1))
        M = Fo @ Fm.T * sp["hand"]
        if np.linalg.det(M) < 0:
            raise ValueError("mirrored hand")
        self.ax[f"hand_{s}"] = (wr, M, J[f"hand_{S}"])
        w = sum(W[:, bones.index(b)] for b in [f"hand_{s}"] + [f"{f}_0{k}_{s}" for f in FINGERS + ("thumb",)
                                                              for k in (1, 2, 3)])
        return w[:, None] * ((V - wr) @ M.T + J[f"hand_{S}"])

    # -- the hands -----------------------------------------------------------------------------------
    GRIP_R = 0.017      # radius of the bar a closed hand holds

    def _hand_joints(self, s):
        """Finger joints {finger: [knuckle, middle, last joint, tip]} in the figure's pose."""
        o, M, t = self.ax[f"hand_{s}"]
        q = lambda n: (self.mj[n] - o) @ M.T + t
        return {f: [q(f"{s}-finger-{i}-{k}") for k in (1, 2, 3, 4)] for i, f in enumerate(("thumb",) + FINGERS, 1)}

    def pose_hand(self, s, kind="grip", curl=(28.0, 34.0, 22.0)):
        """Closes the hand of side s ("l" / "r") round a bar that runs forward (+Z) below the wrist
        ("grip": the bar's middle ends up GRIP below the wrist joint, in line with the forearm), or
        leaves it hanging relaxed (kind "relaxed": curl = bend of the three finger joints, degrees).
        self.hand_joints[s] then holds the pivots of the finger bones."""
        d, bones, W = self.d, self.d["bones"], self.d["W"]
        sx = 1.0 if s == "l" else -1.0
        k = self.spec["hand"]
        wr = self.J[f"hand_{s.upper()}"]
        palm = np.array([-sx, 0.0, 0.0])
        down = np.array([0.0, -1.0, 0.0])
        J = self._hand_joints(s)
        col = lambda b: W[:, bones.index(b)]
        P = self.P
        w_all = col(f"hand_{s}") + sum(col(f"{f}_0{i}_{s}") for f in FINGERS + ("thumb",) for i in (1, 2, 3))
        sel = np.nonzero(w_all > 0)[0]
        X = P[sel]
        OUT = col(f"hand_{s}")[sel][:, None] * X
        piv = {}
        rho = self.GRIP_R + 0.0082 * k          # from the bar's middle to the middle of a finger
        kn = np.mean([J[f][0] for f in FINGERS], axis=0)
        bar = kn + palm * (rho + 0.004 * k) - down * 0.027 * k
        turn = lambda a: math.cos(a) * down + math.sin(a) * palm
        for f in FINGERS:
            q = J[f]
            pos = [q[0]]
            for j in range(3):
                a0 = np.asarray(q[j + 1] - q[j])
                L = float(np.linalg.norm(a0))
                if kind == "grip":
                    # turn the bone towards the palm until it touches the bar
                    lo = 0.0 if j == 0 else ang
                    ang = lo
                    c = bar - pos[j]
                    c[2] = 0.0
                    while ang < lo + math.radians((88.0, 105.0, 75.0)[j]):
                        v = turn(ang + math.radians(1.0))
                        t = min(max(float(np.dot(c, v)), 0.0), L)
                        if float(np.linalg.norm(c - v * t)) < rho and float(np.dot(c, v)) > -0.2 * L:
                            break
                        ang += math.radians(1.0)
                else:
                    ang = (0.0 if j == 0 else ang) + math.radians(curl[j])
                v = turn(ang)
                if kind != "grip":  # relaxed fingers keep a little of their spread
                    v = unit(v + np.array([0, 0, 0.45 * a0[2] / L]))
                side = np.cross(v, turn(ang + 1.0))
                side0 = np.cross(a0, palm)
                R = frame3(v, side) @ frame3(a0, side0).T
                w = col(f"{f}_0{j + 1}_{s}")[sel][:, None]
                OUT += w * ((X - q[j]) @ R.T + pos[j])
                pos.append(pos[j] + v * L)
            piv[f] = pos
        q = J["thumb"]
        if kind == "grip":
            goal = [wr + np.array([sx * x, y, z]) * k for x, y, z in ((-0.030, -0.048, 0.044), (-0.056, -0.066, 0.036),
                                                                    (-0.067, -0.082, 0.010))]
        else:
            goal = [wr + np.array([sx * x, y, z]) * k for x, y, z in ((-0.018, -0.052, 0.050), (-0.026, -0.078, 0.060),
                                                                    (-0.030, -0.106, 0.062))]
        pos = [q[0]]
        for j in range(3):
            a0 = q[j + 1] - q[j]
            L = float(np.linalg.norm(a0))
            v = unit(goal[j] - pos[j])
            ax = np.cross(unit(a0), v)
            sn = float(np.linalg.norm(ax))
            R = rot_axis(ax, math.atan2(sn, float(np.dot(unit(a0), v)))) if sn > 1e-6 else np.eye(3)
            w = col(f"thumb_0{j + 1}_{s}")[sel][:, None]
            OUT += w * ((X - q[j]) @ R.T + pos[j])
            pos.append(pos[j] + v * L)
        piv["thumb"] = pos
        OUT += (1.0 - w_all[sel])[:, None] * X
        # the wrist bends back until the bar lies in line with the forearm
        if kind == "grip":
            c = bar - wr
            a = math.atan2(sx * -c[0], -c[1])
        else:
            a = math.radians(4.0)
        R = rot_axis((0, 0, 1), sx * a)
        ease = smooth(w_all[sel], 0.0, 0.6)[:, None]
        OUT = OUT * (1 - ease) + ((OUT - wr) @ R.T + wr) * ease
        P = P.copy()
        P[sel] = OUT
        self.P = P
        self.grip_down = float(np.linalg.norm((bar - wr)[:2]))
        turn2 = lambda p: R @ (p - wr) + wr
        self.hand_joints = getattr(self, "hand_joints", {})
        self.hand_joints[s] = {f: [turn2(p) for p in v] for f, v in piv.items()}

    # -- access ------------------------------------------------------------------------------------------
    def tris(self, group, level=0):
        d = self.d
        while level > 0 and f"lod{level}_{group}" not in d:
            level -= 1
        if level:
            return d[f"lod{level}_{group}"].astype(np.int64)
        return quads_to_tris(d["quads_" + group])

    def unit(self, name, w=1.0):
        """Offsets of every vertex for a facial expression, on the posed head."""
        out = np.zeros_like(self.V)
        idx, val = self.d["targets"]["unit/" + name]
        out[idx] = val * w * self.head_s
        return out


# ---------------------------------------------------------------------------
# surfaces: a triangle mesh with per-vertex arrays that can be refined and cut
# ---------------------------------------------------------------------------

class Surf:
    """Triangles T over per-vertex arrays: P positions, N normals, W bone weights (columns: the figure's
    bones) and any further fields in f."""

    def __init__(self, P, T, W, N=None, f=None):
        self.P, self.T, self.W = np.asarray(P, float), np.asarray(T, np.int64), np.asarray(W, float)
        self.N = tri_normals(self.P, self.T) if N is None else N
        self.f = dict(f or {})

    def copy(self):
        return Surf(self.P.copy(), self.T.copy(), self.W.copy(), self.N.copy(), {k: v.copy() for k, v in self.f.items()})

    def compact(self):
        """Drops vertices no triangle uses."""
        u, inv = np.unique(self.T.reshape(-1), return_inverse=True)
        return Surf(self.P[u], inv.reshape(-1, 3), self.W[u], self.N[u], {k: v[u] for k, v in self.f.items()})

    def cut(self, field, value=0.0, eps=1e-7):
        """Splits the triangles along field = value, so that a colour or an edge follows the line exactly.
        field: a name in f or an array."""
        F = (self.f[field] if isinstance(field, str) else np.asarray(field, float)) - value
        F = np.where(np.abs(F) < eps, eps, F)
        T = self.T
        s = F[T] > 0
        cross = ~(s.all(1) | (~s).all(1))
        if not cross.any():
            return self
        C, sc = T[cross], s[cross]
        # rotate every crossing triangle so that its first corner is alone on its side
        k = sc.sum(1)
        alone = np.where(k == 1, np.argmax(sc, 1), np.argmin(sc, 1))
        r = np.arange(len(C))
        a, b, c = C[r, alone], C[r, (alone + 1) % 3], C[r, (alone + 2) % 3]
        E = np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)])
        Es = np.sort(E, 1)
        ue, inv = np.unique(Es, axis=0, return_inverse=True)
        inv = np.asarray(inv).reshape(-1)
        n = len(self.P)
        t = F[ue[:, 0]] / (F[ue[:, 0]] - F[ue[:, 1]])
        mix = lambda X: np.concatenate([X, X[ue[:, 0]] + (X[ue[:, 1]] - X[ue[:, 0]]) * (t if X.ndim == 1 else t[:, None])])
        ab, ac = n + inv[:len(C)], n + inv[len(C):]
        T2 = np.concatenate([T[~cross], np.stack([a, ab, ac], 1), np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)])
        N = mix(self.N)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        out = Surf(mix(self.P), T2, mix(self.W), N, {k_: mix(v) for k_, v in self.f.items()})
        if isinstance(field, str):  # exactly on the line
            out.f[field][n:] = value
        return out

    def where(self, field, lo=-np.inf, hi=np.inf):
        """The triangles whose middle lies between lo and hi of the field (cut it there first)."""
        F = self.f[field] if isinstance(field, str) else np.asarray(field, float)
        m = F[self.T].mean(1)
        return (m >= lo) & (m <= hi)

    def take(self, mask):
        return Surf(self.P, self.T[mask], self.W, self.N, self.f)


def adjacency(T, n):
    """Row-normalised neighbour matrix of a triangle mesh."""
    from scipy.sparse import coo_matrix
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    e = np.unique(e, axis=0)
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    from scipy.sparse import diags
    return diags(1.0 / np.maximum(deg, 1)) @ A


def refine(P, Q, arrays):
    """One Catmull-Clark step on quads (n, 4): (positions, quads, arrays interpolated along)."""
    n, nf = len(P), len(Q)
    fc = P[Q].mean(1)
    E = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    ue, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    ne = len(ue)
    owner = np.tile(np.arange(nf), 4)
    cnt = np.bincount(inv, minlength=ne)
    fsum = np.stack([np.bincount(inv, fc[owner, k], ne) for k in range(3)], 1)
    mid = P[ue].mean(1)
    inner = cnt == 2
    ep = np.where(inner[:, None], (2 * mid + fsum) / 4, mid)
    val = np.bincount(ue.reshape(-1), minlength=n).astype(float)
    R = np.stack([np.bincount(ue.reshape(-1), np.repeat(mid[:, k], 2), n) for k in range(3)], 1)
    vf = np.bincount(Q.reshape(-1), minlength=n).astype(float)
    F = np.stack([np.bincount(Q.reshape(-1), np.repeat(fc[:, k], 4), n) for k in range(3)], 1)
    v = np.maximum(val, 1)[:, None]
    NP = (F / np.maximum(vf, 1)[:, None] + 2 * R / v + (v - 3) * P) / v
    be = ue[~inner]
    on = np.zeros(n, bool)
    on[be.reshape(-1)] = True
    bm = np.repeat(P[be].mean(1), 2, 0)
    bs = np.stack([np.bincount(be.reshape(-1), bm[:, k], n) for k in range(3)], 1)
    bc = np.bincount(be.reshape(-1), minlength=n)
    NP[on] = (bs[on] / np.maximum(bc[on], 1)[:, None] + P[on]) / 2
    lost = val == 0
    NP[lost] = P[lost]
    e = inv.reshape(4, nf) + n + nf
    f = np.arange(nf) + n
    NQ = np.concatenate([np.stack([Q[:, k], e[k], f, e[(k + 3) % 4]], 1) for k in range(4)])
    out = [np.concatenate([X, X[Q].mean(1), X[ue].mean(1)]) for X in arrays]
    return np.concatenate([NP, fc, ep]), NQ, out


# ---------------------------------------------------------------------------
# clothes
# ---------------------------------------------------------------------------

_folds = None


def fold_data(name):
    global _folds
    if _folds is None:
        _folds = dict(np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "cloth.npz")))
    return _folds[name].astype(float) / 20000.0


KINDS = ("uniform", "work", "heavy")  # as in gen_cloth.py


class Cloth:
    """Jacket and trousers in one piece round a figure: the clothing layer of the base, standing off the
    body and drawn taut over its hollows. Vertices are those of the base, so every level of detail works;
    `limb` tells torso, sleeves and trouser legs apart and `t` runs down a limb (0 joint of the shoulder
    or hip, 1 elbow or knee, 2 wrist or ankle)."""

    # how far the cloth stands off the body at least: down the sleeve and the trouser leg (by t), by the
    # height of the trunk (fraction from the hip joint, 0, to the shoulder, 1)
    SLEEVE = [(-0.3, 0.006), (0.0, 0.009), (0.5, 0.010), (0.9, 0.011), (1.2, 0.013), (1.7, 0.012), (1.95, 0.008)]
    LEGS = [(-0.2, 0.010), (0.1, 0.011), (0.6, 0.013), (0.95, 0.013), (1.3, 0.016), (1.8, 0.018), (2.0, 0.016)]
    TRUNK = [(-0.2, 0.010), (0.1, 0.011), (0.35, 0.015), (0.6, 0.014), (0.9, 0.010), (1.1, 0.007), (1.3, 0.005)]

    def __init__(self, fig, loose=1.0, sleeves=1.0, trousers=1.0, taut=30, shape=None, folds=None, amount=1.0):
        """loose: ease of the whole outfit; sleeves / trousers: further factors on theirs; taut: how far
        the cloth bridges hollows; shape(P, cloth) -> P: a last change of the cut (flared breeches);
        folds: how the cloth falls, (jacket, trousers) of "uniform", "work", "heavy" (tools/gen_cloth.py),
        amount: how deep the folds are."""
        d = fig.d
        self.fig = fig
        Q = d["quads_tights"].astype(np.int64)
        self.ids = np.unique(Q)
        loc = np.full(len(d["V"]), -1)
        loc[self.ids] = np.arange(len(self.ids))
        self.loc = loc
        self.Q = loc[Q]
        S = fig.P[self.ids]
        T = quads_to_tris(self.Q)
        n = len(S)
        A = adjacency(T, n)
        W = fig.d["W"][self.ids]
        col = lambda names: sum(W[:, d["bones"].index(b)] for b in names)
        J = fig.J
        self.arm = np.zeros(n)
        self.leg = np.zeros(n)
        self.t = np.zeros(n)
        x, y = S[:, 0], S[:, 1]
        for s, sx in (("l", 1), ("r", -1)):
            a = col([f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"] + [f"{f}_0{k}_{s}" for f in FINGERS + ("thumb",)
                                                                     for k in (1, 2, 3)])
            g = col([f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"ball_{s}"])
            self.arm += sx * a
            self.leg += sx * g
        SH, EL, WR = J["upperarm_L"][1], J["forearm_L"][1], J["hand_L"][1]
        H, K, F = J["thigh_L"][1], J["shin_L"][1], J["foot_L"][1]
        ta = np.interp(y, [2 * WR - EL, WR, EL, SH, 2 * SH - EL], [3, 2, 1, 0, -1])
        tl = np.interp(y, [2 * F - K, F, K, H, 2 * H - K], [3, 2, 1, 0, -1])
        aa, ll = np.abs(self.arm), np.abs(self.leg)
        self.t = np.where(aa > 0.5, ta, np.where(ll > 0.5, tl, 0.0))
        u = (y - H) / (SH - H)
        e = np.interp(u, *zip(*self.TRUNK)) * np.maximum(0.0, 1 - aa - ll)
        e = e + np.interp(ta, *zip(*self.SLEEVE)) * aa * sleeves + np.interp(tl, *zip(*self.LEGS)) * ll * trousers
        e = e * loose
        # the skin's normals, evened out: cloth does not repeat every bump of the body
        NS = tri_normals(S, T)
        for _ in range(3):
            NS = NS + A @ NS
            NS /= np.maximum(np.linalg.norm(NS, axis=1, keepdims=True), 1e-12)
        P = S + NS * e[:, None]
        edge = self._border(T, n)
        for i in range(taut):  # stretched like cloth: evened out, but never closer than the ease
            P2 = 0.5 * P + 0.5 * (A @ P)
            P2[edge] = P[edge]
            gap = np.einsum("ij,ij->i", P2 - S, NS)
            P = P2 + NS * np.maximum(0.0, e - gap)[:, None]
        if shape:
            P = shape(P, self)
        self.P, self.S, self.T0 = P, S, T
        self.W = fig.bone_weights(self.ids, P)
        self.folds, self.amount = folds, amount

    @staticmethod
    def _border(T, n):
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        ue, c = np.unique(np.sort(e, 1), axis=0, return_counts=True)
        out = np.zeros(n, bool)
        out[ue[c == 1].reshape(-1)] = True
        return out

    def surf(self, level=0, P=None):
        """The cloth as a Surf: level -1 refined once, 0 as it is, 1, 2 reduced. Fields: arm, leg (signed
        share of the limb, + left), t, x, y, z; bx, by, bz: the place in the fold textures (Garment);
        ox, oy, oz: how far the folds move the point."""
        P = self.P if P is None else P
        f = np.stack([self.arm, self.leg, self.t], 1)
        B = self.fig.d["V"][self.ids]
        D = np.zeros_like(P)
        if level < 0:
            P2, Q2, (W, f, B) = refine(P, self.Q, [self.W, f, B])
            T = quads_to_tris(Q2)
            if self.folds:
                D = self._folds("fine", f[:, 1])
        else:
            P2, W = P, self.W
            T = self.loc[self.fig.tris("tights", level)]
            if self.folds:
                D = self._folds("coarse", f[:, 1]) * (1.0 if level == 0 else 0.8)
        N = tri_normals(P2, T)
        S = Surf(P2, T, W, N, {"arm": f[:, 0], "leg": f[:, 1], "t": f[:, 2], "x": P2[:, 0].copy(),
                               "y": P2[:, 1].copy(), "z": P2[:, 2].copy()})
        for i, c in enumerate("xyz"):
            S.f["b" + c], S.f["o" + c] = B[:, i].copy(), D[:, i].copy()
        return S

    def _folds(self, size, leg):
        """Offsets of the folds: the jacket's and the trousers' cloth, blended at the hips."""
        up, low = self.folds
        k = np.clip((np.abs(leg) - 0.35) / 0.3, 0, 1)[:, None]
        return (fold_data(f"{up}_{size}") * (1 - k) + fold_data(f"{low}_{size}") * k) * self.amount


def _bone_weights(self, ids, P):
    """Weights of our bones (columns: self.bones) for vertices `ids` of the base at positions P. The trunk
    is shared out by height, limbs take the base's own weights."""
    d, J = self.d, self.J
    W = d["W"][ids]
    names = self.bones = ["hips", "spine", "chest", "neck", "head"] + [
        f"{b}_{s}" for s in ("L", "R") for b in ("upperarm", "forearm", "hand", "thigh", "shin", "foot")]
    col = lambda *b: sum(W[:, d["bones"].index(q)] for q in b)
    out = np.zeros((len(ids), len(names)))
    y = P[:, 1]
    trunk = col("Root", "pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")
    up = smooth(y, J["spine"][1] - 0.075, J["spine"][1] + 0.075)
    ch = smooth(y, J["chest"][1] - 0.08, J["chest"][1] + 0.07)
    out[:, 0] = trunk * (1 - up)
    out[:, 1] = trunk * up * (1 - ch)
    out[:, 2] = trunk * up * ch
    out[:, 3] = col("neck_01")
    out[:, 4] = col("head")
    for s in ("l", "r"):
        S = s.upper()
        k = lambda b: names.index(f"{b}_{S}")
        out[:, k("upperarm")] = col(f"upperarm_{s}")
        out[:, k("forearm")] = col(f"lowerarm_{s}")
        out[:, k("hand")] = col(f"hand_{s}", *[f"{f}_0{i}_{s}" for f in FINGERS + ("thumb",) for i in (1, 2, 3)])
        out[:, k("thigh")] = col(f"thigh_{s}")
        out[:, k("shin")] = col(f"calf_{s}")
        out[:, k("foot")] = col(f"foot_{s}", f"ball_{s}")
    return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


Figure.bone_weights = _bone_weights


# ---------------------------------------------------------------------------
# measuring a surface, so that things can be put on it
# ---------------------------------------------------------------------------

def slices(P, T, ys, angs, centre):
    """Radius of the outermost surface round a vertical axis, per height and direction (nan: nothing
    there). centre: (n, 2) x, z of the axis at every height."""
    tri = P[T]
    lo, hi = tri[:, :, 1].min(1), tri[:, :, 1].max(1)
    dirs = np.stack([np.cos(angs), np.sin(angs)], 1)
    R = np.full((len(ys), len(angs)), np.nan)
    for i, y in enumerate(ys):
        t = tri[(lo <= y) & (hi > y)]
        if not len(t):
            continue
        s = t[:, :, 1] > y
        k = s.sum(1)
        alone = np.where(k == 1, np.argmax(s, 1), np.argmin(s, 1))
        r = np.arange(len(t))
        a, b, c = t[r, alone], t[r, (alone + 1) % 3], t[r, (alone + 2) % 3]
        f = lambda p, q: p + (q - p) * ((y - p[:, 1]) / np.where(np.abs(q[:, 1] - p[:, 1]) < 1e-12, 1e-12, q[:, 1] - p[:, 1]))[:, None]
        p0, p1 = f(a, b)[:, [0, 2]] - centre[i], f(a, c)[:, [0, 2]] - centre[i]
        e = p1 - p0
        den = dirs[:, 0][:, None] * e[:, 1] - dirs[:, 1][:, None] * e[:, 0]
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        rr = (p0[:, 0] * e[:, 1] - p0[:, 1] * e[:, 0]) / den
        u = (p0[:, 0] * dirs[:, 1][:, None] - p0[:, 1] * dirs[:, 0][:, None]) / den
        ok = (u >= -1e-6) & (u <= 1 + 1e-6) & (rr > 0)
        rr = np.where(ok, rr, -1.0)
        m = rr.max(1)
        R[i] = np.where(m > 0, m, np.nan)
    return R


def fill_holes(R):
    """Closes gaps round a ring (the armholes) by going round from edge to edge, then up and down."""
    R = R.copy()
    n = R.shape[1]
    idx = np.arange(n)
    for r in R:
        ok = np.isfinite(r)
        if ok.sum() >= n * 0.3 and not ok.all():
            r[:] = np.interp(idx, idx[ok], r[ok], period=n)
        elif not ok.all():
            r[:] = np.nan
    rows = np.isfinite(R).all(1)
    good = np.nonzero(rows)[0]
    for i in np.nonzero(~rows)[0]:
        R[i] = R[good[np.argmin(np.abs(good - i))]]
    return R


class Measured:
    """A surface round a vertical axis measured on a mesh: the same questions as gen_characters.Shape
    answers for its superellipses (at, point, ring, z, surf), answered from the real thing."""

    def __init__(self, P, T, y0, y1, dy=0.006, nang=120, blur=1, zc=None):
        self.ys = np.arange(y0, y1 + dy / 2, dy)
        self.dy = dy
        self.nang = nang
        self.angs = 2 * math.pi * np.arange(nang) / nang
        c = np.zeros((len(self.ys), 2))
        if zc is None:  # the axis runs up the middle, front to back
            two = slices(P, T, self.ys, np.array([math.pi / 2, -math.pi / 2]), c)
            mid = (two[:, 0] - two[:, 1]) / 2
            ok = np.isfinite(mid)
            mid = np.interp(self.ys, self.ys[ok], mid[ok])
            k = np.ones(9) / 9
            mid = np.convolve(np.pad(mid, 4, "edge"), k, "valid")
        else:
            mid = np.full(len(self.ys), float(zc))
        c[:, 1] = mid
        self.zc = mid
        R = fill_holes(slices(P, T, self.ys, self.angs, c))
        for _ in range(blur):
            R = 0.5 * R + 0.25 * (np.roll(R, 1, 1) + np.roll(R, -1, 1))
            q = np.pad(R, ((1, 1), (0, 0)), "edge")
            R = 0.5 * R + 0.25 * (q[:-2] + q[2:])
        self.R = R
        self.bumps = []
        self.rows = [(float(y),) for y in self.ys]
        # front and back as heights over x
        self.nx = 121
        X = np.linspace(-1, 1, self.nx)
        cs, sn = np.cos(self.angs), np.sin(self.angs)
        self.rx = np.maximum((R * np.abs(cs)).max(1), 1e-4)
        self.F = np.zeros((len(self.ys), self.nx))
        self.B = np.zeros((len(self.ys), self.nx))
        h = nang // 2
        for i in range(len(self.ys)):
            x, z = R[i] * cs / self.rx[i], R[i] * sn
            fx, fz = x[:h + 1][::-1], z[:h + 1][::-1]
            bx, bz = np.append(x[h:], x[0]), np.append(z[h:], z[0])
            self.F[i] = np.interp(X, np.maximum.accumulate(fx), fz)
            self.B[i] = np.interp(X, np.maximum.accumulate(bx), bz)

    def _row(self, y):
        u = (y - self.ys[0]) / self.dy
        u = min(max(u, 0.0), len(self.ys) - 1.000001)
        i = int(u)
        return i, u - i

    def _mix(self, A, y):
        i, f = self._row(y)
        return A[i] * (1 - f) + A[i + 1] * f

    def at(self, y):
        zc = float(self._mix(self.zc, y))
        q = self.nang // 4
        r = self._mix(self.R, y)
        return (y, float(self._mix(self.rx, y)), float(r[q]), float(r[3 * q]), zc, 2.4, 2.4)

    def radius(self, ang, y):
        r = self._mix(self.R, y)
        u = (ang / (2 * math.pi)) % 1.0 * self.nang
        i = int(u) % self.nang
        f = u - int(u)
        return float(r[i] * (1 - f) + r[(i + 1) % self.nang] * f)

    def front_bump(self, x, y, inflate=0.0):
        return 0.0

    def point(self, ang, y, inflate=0.0):
        r = self.radius(ang, y) + inflate
        return np.array([r * math.cos(ang), y, float(self._mix(self.zc, y)) + r * math.sin(ang)])

    def ring(self, y, segs=12, inflate=0.0):
        return [self.point(2 * math.pi * j / segs, y, inflate) for j in range(segs)]

    def z(self, x, y, side=1, inflate=0.0):
        rx = float(self._mix(self.rx, y))
        u = max(-1.0, min(1.0, x / (rx + inflate)))
        row = self._mix(self.F if side > 0 else self.B, y)
        v = (u + 1) / 2 * (self.nx - 1)
        i = min(int(v), self.nx - 2)
        z = float(row[i] + (row[i + 1] - row[i]) * (v - i))
        m = float(row[self.nx // 2])
        k = 1.0 + inflate / max(abs(m), 1e-3)
        return float(self._mix(self.zc, y)) + z * k

    def surf(self, x, y, side=1, inflate=0.0, h=0.006):
        """Point on the front / back surface and a rotation whose +Z faces out of it."""
        z = self.z(x, y, side, inflate)
        zx = (self.z(x + h, y, side, inflate) - self.z(x - h, y, side, inflate)) / (2 * h)
        zy = (self.z(x, y + h, side, inflate) - self.z(x, y - h, side, inflate)) / (2 * h)
        n = unit(np.array([-zx, -zy, 1.0]) if side > 0 else np.array([zx, zy, -1.0]))
        x_ = unit(np.cross((0.0, 1.0, 0.0), n))
        return np.array([x, y, z]), np.column_stack([x_, np.cross(n, x_), n])


class LimbShape:
    """One limb segment measured along its bone: radius by position t (0 near joint, 1 far joint) and
    direction (0 = +x across the body, 90 degrees = front)."""

    def __init__(self, P, T, a, b, t0=-0.12, t1=1.12, n=26, nang=48):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        d = self.b - self.a
        self.L = float(np.linalg.norm(d))
        self.d = d / self.L
        self.x = unit(np.array([1.0, 0, 0]) - self.d * self.d[0])
        self.zz = np.cross(self.d, self.x)
        M = np.stack([self.x, self.d, self.zz], 1)
        Q = (P - self.a) @ M
        Q[:, 1] /= self.L
        self.m = Measured(Q, T, t0, t1, (t1 - t0) / n, nang, blur=1, zc=0.0)
        cs, sn = np.cos(self.m.angs), np.sin(self.m.angs)
        X, Z = self.m.R * cs, self.m.R * sn
        self.box = np.stack([(X.max(1) + X.min(1)) / 2, (Z.max(1) + Z.min(1)) / 2,
                             (X.max(1) - X.min(1)) / 2, (Z.max(1) - Z.min(1)) / 2], 1)

    def sec(self, t, k=1.0):
        """(centre, axis, x axis, z axis, half width, half depth) of the section at t."""
        ox, oz, rx, rz = self.m._mix(self.box, t)
        return (self.a + self.d * (t * self.L) + self.x * ox + self.zz * oz, self.d, self.x, self.zz,
                float(rx) * k, float(rz) * k)

    def ring(self, t, segs, gap=0.0, k=1.0, phase=0.0):
        """The section's real outline, `gap` outside the surface."""
        out = []
        o = self.a + self.d * (t * self.L)
        for j in range(segs):
            a = 2 * math.pi * j / segs + phase
            r = self.m.radius(a, t) * k + gap
            out.append(o + self.x * (r * math.cos(a)) + self.zz * (r * math.sin(a)))
        return out

    def point(self, t, ang, gap=0.0, k=1.0):
        r = self.m.radius(ang, t) * k + gap
        return self.a + self.d * (t * self.L) + self.x * (r * math.cos(ang)) + self.zz * (r * math.sin(ang))


# ---------------------------------------------------------------------------
# the garment's texture layout
# ---------------------------------------------------------------------------

class Garment:
    """Where a point of the clothing layer lies in the fold textures (assets/textures/cloth_folds.png,
    tools/gen_cloth.py). The layout belongs to the base mesh in its own pose, arms away from the body, so it is
    the same for every figure: a panel for the trunk, one per sleeve, one per trouser leg, each unrolled round
    its axis (u: angle, 0 = front or outside, seams run over into a margin; v: along the axis)."""

    SIZE = (2048, 1024)
    MARGIN = 0.16  # of a turn repeated on either side of a panel
    # name: (rectangle in the texture x0, y0, x1, y1 as fractions; range along the axis in metres of the base)
    PANELS = {
        "trunk": ((0.012, 0.012, 0.420, 0.500), None),
        "arm_l": ((0.012, 0.515, 0.208, 0.988), None),
        "arm_r": ((0.224, 0.515, 0.420, 0.988), None),
        "leg_l": ((0.434, 0.012, 0.708, 0.988), None),
        "leg_r": ((0.722, 0.012, 0.988, 0.988), None),
    }
    NAMES = list(PANELS)

    def __init__(self):
        d = self.d = data()
        V = d["V"]
        mj = {n: V[ids].mean(0) for n, ids in d["joints"].items()}
        ids = np.unique(d["quads_tights"])
        B, W = V[ids], d["W"][ids]
        bones = d["bones"]
        self.ax = {}
        for s, sx in (("l", 1.0), ("r", -1.0)):
            for part, a, m, b, names in (("arm", "shoulder", "elbow", "hand", ("upperarm", "lowerarm", "hand")),
                                         ("leg", "upper-leg", "knee", "ankle", ("thigh", "calf", "foot"))):
                A, M, E = mj[f"{s}-{a}"], mj[f"{s}-{m}"], mj[f"{s}-{b}"]
                w = sum(W[:, bones.index(f"{n}_{s}")] for n in names)
                t = unit(E - A)
                # the middle line through the cross-sections
                on = w > 0.6
                al = (B[on] - A) @ t
                q = B[on] - A - al[:, None] * t
                g = np.linspace(np.percentile(al, 4), np.percentile(al, 96), 14)
                c = np.array([self._middle(al, q, x) for x in g])
                e0 = unit(np.array([sx, 0, 0]) - t * t[0] * sx) if part == "arm" else unit(np.array([0, 0, 1.0]) - t * t[2])
                e1 = np.cross(t, e0)
                self.ax[f"{part}_{s}"] = (A, t, e0, e1, g, c, float(np.linalg.norm(E - A)))
        # the trunk: middle line by height
        tr = (sum(W[:, bones.index(f"{n}_{s}")] for s in "lr" for n in ("upperarm", "thigh")) < 0.3)
        y = B[tr, 1]
        g = np.linspace(y.min() + 0.03, y.max() - 0.02, 12)
        self.trunk = (g, np.array([self._middle(y, B[tr], q)[2] for q in g]))
        self.range = {}
        arm, leg = self.shares(W)
        for n in self.NAMES:
            m = self.weight(n, arm, leg) > 0.42
            v = self.coords(n, B[m])[1]
            self.range[n] = (float(v.min()) - 0.02, float(v.max()) + 0.02)

    @staticmethod
    def _middle(along, P, at):
        """Middle of the points around a place on the axis."""
        d = np.abs(along - at)
        m = d <= max(0.045, np.sort(d)[11])
        return (P[m].max(0) + P[m].min(0)) / 2

    def shares(self, W):
        b = self.d["bones"]
        col = lambda ns: sum(W[:, b.index(n)] for n in ns)
        arm, leg = 0.0, 0.0
        for s, sx in (("l", 1), ("r", -1)):
            fingers = [f"{f}_0{k}_{s}" for f in FINGERS + ("thumb",) for k in (1, 2, 3)]
            arm = arm + sx * col([f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"] + fingers)
            leg = leg + sx * col([f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"ball_{s}"])
        return arm, leg

    @staticmethod
    def weight(panel, arm, leg):
        """How much a vertex belongs to a panel."""
        if panel == "trunk":
            return 1.0 - np.maximum(np.abs(arm), np.abs(leg))
        k = arm if panel.startswith("arm") else leg
        return k if panel.endswith("_l") else -k

    def coords(self, panel, B):
        """(angle in turns -0.5 .. 0.5, distance along the axis) of base positions."""
        if panel == "trunk":
            g, zc = self.trunk
            x, z = B[:, 0], B[:, 2] - np.interp(B[:, 1], g, zc)
            r = np.hypot(x, z) - 0.05
            # on the shoulders and under the seat the surface lies nearly flat: there the way out from the axis counts
            # too, above in one direction, below in the other
            up = np.clip(B[:, 1] / 0.34, 0.0, 1.0)
            return np.arctan2(x, z) / (2 * math.pi), -B[:, 1] + 0.75 * (up * np.maximum(r, 0.0) - (1.0 - up) * r)
        A, t, e0, e1, g, c, _ = self.ax[panel]
        p = B - A
        al = p @ t
        q = p - al[:, None] * t - np.stack([np.interp(al, g, c[:, k]) for k in range(3)], 1)
        return np.arctan2(q @ e1, q @ e0) / (2 * math.pi), al

    def place(self, panel, th, v):
        """Texture coordinates of a panel's own coordinates (th may run past +-0.5 into the margin)."""
        (x0, y0, x1, y1), _ = self.PANELS[panel]
        lo, hi = self.range[panel]
        span = 1.0 + 2 * self.MARGIN
        return (x0 + (x1 - x0) * np.clip((th + 0.5 + self.MARGIN) / span, 0, 1),
                y0 + (y1 - y0) * np.clip((v - lo) / (hi - lo), 0, 1))

    def uv(self, B, arm, leg, T):
        """Texture coordinates (3 * triangles, 2) for the corners of the triangles T."""
        c = np.stack([self.weight(n, arm, leg)[T].mean(1) for n in self.NAMES], 1).argmax(1)
        out = np.zeros((len(T), 3, 2))
        for i, n in enumerate(self.NAMES):
            m = c == i
            if not m.any():
                continue
            t = T[m]
            th, v = self.coords(n, B)
            a = th[t]
            a = a - np.round(a - a[:, :1])  # corners on the same side of the seam
            mid = a.mean(1, keepdims=True)
            a = a - np.round(mid)
            out[m] = np.stack(self.place(n, a, v[t]), -1)
        return out.reshape(-1, 2), c


_garment = None


def garment():
    global _garment
    if _garment is None:
        _garment = Garment()
    return _garment
