"""An anchor on its chain (Commodore Skarn's), and a heavy man's feet and hands: worked out frame by frame when the character is
written (glb.write_character) and baked, like Radek's chain (chain_anim).

The anchor is one thing on one bone of its own ("anchor_c", on the hips, see chain_anim for why). Where it is:

    in his hand         as the weapon bone lies, its shank along the bone's +Z
    an.out = [(t, w)]   how far it is on its chain instead (1): it goes the way of
    an.whip             (t, yaw, pitch, reach), as in chain_anim: where its ring is, seen from his chest, the anchor beyond it
    an.way              or [(t, x, y, z, yaw, pitch, roll)]: where its crown is (metres, he stands at 0 and looks along +z) and
                        which way it points (yaw to his left, pitch up); roll 0: its arms level, 90: upright
    an.fly = [(t, w)]   which of the two: an.whip (0) or an.way (1)
    an.roll = [(t, a)]  the roll on its way (an.whip)
    an.pin = [(t, w)]   how far it stands where an.stuck = (x, y, z, yaw, pitch, roll) says; his hands go with it
    an.carry            how far it lies over his right shoulder (default: 0)
    an.dig = [(t, m)]   how deep it may sit in the ground (0)
    an.floor, an.edge   the ground under him, [(t, height)], and the z of a quay's edge behind which there is none (climbing out)

The chain runs from its ring through his right fist (an.fist = [(t, w)], default: as an.out) and in a slack loop to his left
forearm, round which the rest of it is wound:

    an.sag = [(t, m)]   how far it hangs through between the fist and the ring; it does not go below the ground
    an.lag              seconds the ring trails the hand (0.05)
    an.route            fn(t, fist, ring) -> points: a line that it lies along instead
    an.slack            metres between the fist (or the ring) and his forearm
    an.others           somebody else whom the chain must not pass through: (starts, ends, radius, radius) of capsules, the first two
                        with a row for every frame (the finishers)

His limbs (limbs(), called for every clip that has an.limbs = limbs):

    an.feet = {"L": [(x, z, yaw), (t0, t1, x, z, yaw[, lift]), ...], "R": ...}      where a foot stands, and its steps (metres)
    an.heel = {"R": [(t, degrees), ...]}      the heel off the ground, the toes stay
    an.feet_w = [(t, w)]                      how far the feet are placed like that (1) or as the pose says (0)
    an.knees = [(t, y)]                       how far his knees point up (0.15) or down (-1: he falls on his face)
    an.hand_L = fn(t) -> (w, point, rotation of the hand or None)                 his left hand on something that stands still
    an.hand_R = fn(t) -> (w, point, rotation of the weapon bone)                  his right fist
    an.up = [(t, w, x, y, z)]                 his right fist at a place seen from his chest (metres, turned with his hips)
All tracks may be functions of the time.
"""
import math

import numpy as np

import chain_anim
import cloth_anim
import glb
import rope_anim
from chain_anim import _of, along, direction
from glb import Anim, align, mat_to_quat, normalize, quat_to_mat, slerp, v3

RING_END = -0.306           # from the hand to where the chain is made fast, along the shank (of a figure of 1.85 m)
CROWN = 0.800
LENGTH = CROWN - RING_END
POINTS = 49
# what of the anchor could touch the ground: arms, crown, palms, stock, ring
TIPS = np.array([(sx * x, sy * y, z) for x, y, z in ((0.495, 0, 0.503), (0.474, 0, 0.59), (0.437, 0, 0.659), (0.371, 0.016, 0.732), (0.289, 0, 0.806), (0.181, 0, 0.863), (0.062, 0, 0.896),
                                                     (0.395, 0.103, 0.636), (0.342, 0.128, 0.672), (0.122, 0.023, 0.877), (0.011, 0.063, 0.842), (0, 0.022, 0.897),
                                                     (0.026, 0.348, -0.150), (0, 0.340, -0.183), (0, 0, -0.329)) for sx in (1, -1) for sy in (1, -1)])
LIES = (-15.0, 2.0, 0.098)  # pitch and roll of an anchor that lies still, on its arms and one end of the stock, and how high its crown is then


def frame_of(yaw, pitch, roll=0.0):
    """The axes of an anchor that points that way: +Z along its shank to the crown, X along its arms."""
    z, up = direction(yaw, pitch), direction(yaw, pitch + 90.0)
    x = np.cross(up, z)
    r = math.radians(roll)
    X = x * math.cos(r) + up * math.sin(r)
    return np.column_stack([X, np.cross(z, X), z])


def blend(a, b, w):
    """Between two poses (rotation, place)."""
    if w <= 0.0:
        return a
    if w >= 1.0:
        return b
    return quat_to_mat(slerp(mat_to_quat(a[0]), mat_to_quat(b[0]), w)), a[1] * (1 - w) + b[1] * w


def smooth(x, a=0.0, b=1.0):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def pose_all(skel, local, off, place=None):
    """Rotations and places of all bones; place: {bone: translation} of things that have left their parent."""
    G, P = {}, {}
    for b in skel.names:
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            at = place.get(b) if place else None
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ (skel.local(b) if at is None else np.asarray(at, float))
    return G, P


class Tackle:
    """The chain and the anchor of a figure (skel.chain). long / slack: their bones, with how long each is; ring: the bone of the
    anchor; coil: where on the left forearm the chain comes off (figure at rest, metres); carry: (rotation, place) of the anchor on
    his shoulder, seen from the chest; solids: see rope_anim.Rope."""

    leads = "R"                 # the hand that it drags along (moves.calm)

    def __init__(self, long, link_long, slack, link_slack, anchor, coil, carry, k, hang, solids=()):
        self.long, self.ll, self.slack, self.ls, self.anchor = list(long), link_long, list(slack), link_slack, anchor
        self.coil, self.carry, self.k, self.hang, self.solids = np.asarray(coil, float), carry, k, hang, list(solids)
        self.r = 0.033 * k

    # -- where the anchor is -----------------------------------------------------------------------------------------------------
    def shoulder(self, G, P):
        R, p = self.carry
        return G["chest"] @ R, P["chest"] + G["chest"] @ p

    def swung(self, an, t, chest, roll, hand):
        """On its chain, the way an.whip goes."""
        W, k = chain_anim.way(an)[0], self.k
        y0, p0, r0 = W(t)
        lag = getattr(an, "lag", 0.05)
        far = max(r0 - chain_anim.R0, 0.0)
        back = lag * min(1.0, LENGTH / max(far, 0.5)) * smooth(far, 0.0, 0.6)       # the anchor trails the end of the chain
        y1, p1, _ = W(t - back)
        e0 = chest + direction(y0, p0) * r0 * k
        e1 = chest + direction(y1, p1) * (r0 + LENGTH) * k
        near = (hand - chest - direction(y0, p0) * chain_anim.R0 * k) * (1.0 - smooth(far, 0.0, 1.1))
        e0, e1 = e0 + near, e1 + near                       # on a short chain it goes where his hand really is
        z = normalize(e1 - e0)
        up = direction(y0, p0 + 90.0)
        x = normalize(np.cross(up, z))
        up = np.cross(z, x)
        a = math.radians(roll)
        X = x * math.cos(a) + up * math.sin(a)
        R = np.column_stack([X, np.cross(z, X), z])
        return R, e0 - R @ v3(0, 0, RING_END * k)

    def placed(self, x, y, z, yaw, pitch, roll):
        """With its crown at a point."""
        R = frame_of(yaw, pitch, roll)
        return R, v3(x, y, z) - R @ v3(0, 0, CROWN * self.k)

    def above(self, R, p, dig):
        """Not deeper in the ground than `dig`."""
        low = float((TIPS @ R.T)[:, 1].min()) * self.k + p[1]
        return (R, p + v3(0, -dig - low, 0)) if low < -dig else (R, p)

    def poses(self, an, F, dt, chests, hand, limit=True):
        """The anchor in every frame: [(rotation, place)], and how far it is out of his hand."""
        out, pin, dig, roll = (_of(an, n, (d,)) for n, d in (("out", 0.0), ("pin", 0.0), ("dig", 0.0), ("roll", 0.0)))
        way = _of(an, "way", (0.0,) * 6) if getattr(an, "way", None) else None
        whip = getattr(an, "whip", None)
        fly = _of(an, "fly", (0.0 if whip else 1.0,)) if way else None
        got, ws = [], []
        for f in range(F):
            t = f * dt
            a = hand[f]
            w = min(1.0, max(0.0, float(out(t)[0])))
            if w > 0.0:
                q = min(1.0, max(0.0, float(fly(t)[0]))) if way else 0.0
                b = self.swung(an, t, chests[f], float(roll(t)[0]), a[1]) if q < 1.0 else None
                if q > 0.0:
                    c = self.placed(*way(t))
                    b = blend(b, c, q) if b else c
                a = blend(a, b, w)
            q = min(1.0, max(0.0, float(pin(t)[0])))
            if q > 0.0:                                             # (his hands are on it already, see limbs())
                a = blend(a, self.placed(*an.stuck), smooth(q, 0.6, 1.0))
            if limit:
                a = self.above(*a, float(dig(t)[0]))
            got.append(a)
            ws.append(w)
        return got, ws

    def shown(self, an, times):
        """What the hand holds, for clearance: nothing while the anchor is on its chain."""
        if not getattr(an, "out", None):
            return {}
        out = _of(an, "out", (0.0,))
        return {"weapon": [1.0 if float(out(float(t))[0]) < 0.05 else 0.001 for t in times]}

    # -- the bones -------------------------------------------------------------------------------------------------------------------
    def apply(self, skel, frames, an, places=None):
        """New frames with the places, turns and sizes of the anchor's and the chain's bones set. places: [{bone: translation}] of
        things that have left the hand (the finishers)."""
        F = len(frames)
        if F < 2:
            return frames
        k, dt = self.k, an.length / (F - 1)
        poses = [pose_all(skel, *f, places[i] if places else None) for i, f in enumerate(frames)]
        chests = [P["chest"] for _, P in poses]
        A, ws = self.poses(an, F, dt, chests, [(G["weapon"], P["weapon"]) for G, P in poses])
        fist = _of(an, "fist", (0.0,)) if getattr(an, "fist", None) else None
        ring = np.array([p + R @ v3(0, 0, RING_END * k) for R, p in A])
        hand = np.array([P["weapon"] for _, P in poses])
        rest = self.coil - skel.gpos["forearm_L"]
        arm = np.array([P["forearm_L"] + G["forearm_L"] @ rest for G, P in poses])
        # the slack loop: from his forearm to his fist, or to the ring
        E, thru = np.zeros((F, 3)), np.zeros(F)
        most = len(self.slack) * self.ls
        for f in range(F):
            w = thru[f] = smooth(float(fist(f * dt)[0]) if fist else ws[f], 0.0, 0.35)
            d = ring[f] - arm[f]
            j = arm[f] + d * min(1.0, 0.90 * most / max(np.linalg.norm(d), 1e-6))       # (out of its reach the long chain goes on from there)
            if np.linalg.norm(d) > 0.90 * most:
                j[1] = max(self.r, j[1] - 0.5 * smooth(np.linalg.norm(d) / most, 0.90, 1.4))
            E[f] = j * (1 - w) + hand[f] * w
        C0, C1, S0, S1 = chain_anim._solids(self, poses, F)
        more = getattr(an, "others", None)
        if more is not None:
            C0, C1 = np.concatenate([C0, more[0]], 1), np.concatenate([C1, more[1]], 1)
            S0, S1 = np.r_[S0, more[2] + self.r], np.r_[S1, more[3] + self.r]
        n = len(self.slack)
        long_ = max(float(getattr(an, "slack", self.hang)), 1.02 * float(np.linalg.norm(E - arm, axis=1).max()))
        long_ = min(long_, most)
        L = np.full(n, long_ / n)
        d = E[0] - arm[0]
        u = np.linspace(0, 1, n + 1)
        deep = 0.5 * math.sqrt(max(long_ ** 2 - float(d @ d), 0.0)) * 0.9
        x0 = arm[0] + u[:, None] * d + np.outer(4 * u * (1 - u), v3(0, -deep, 0.10))
        rope = rope_anim.Rope([f"_{i}" for i in range(n)], x0[-1], bend=1.25, damp=getattr(an, "damp", 2.8), r=self.r, top=9.0)
        rope.rest = 1.6
        X = rope_anim._simulate(rope, x0, L, arm, None, E, None, C0, C1, S0, S1, dt, an.loop, cloth_anim.floors(an, F, self.r), k, [(G["hips"], P["hips"]) for G, P in poses])
        # the chain he has let out
        sag, lag = _of(an, "sag", (0.04,)), getattr(an, "lag", 0.05)
        route = getattr(an, "route", None)
        whip = chain_anim.way(an)[0] if getattr(an, "whip", None) else None
        fly = _of(an, "fly", (1.0,)) if getattr(an, "way", None) else None
        us = np.linspace(0, 1, POINTS)
        out = []
        N = len(self.long)
        KL = np.zeros((F, N, 3)), np.zeros((F, N, 3, 3)), np.zeros((F, N, 3)), np.zeros((F, N))
        KS = np.zeros((F, n, 3)), np.zeros((F, n, 3, 3)), np.zeros((F, n, 3)), np.zeros((F, n))
        for f in range(F):
            t = f * dt
            a, b = hand[f] * thru[f] + E[f] * (1 - thru[f]), ring[f]
            if route is not None:
                y = along(np.asarray(route(t, a, b), float), POINTS)
            else:
                y = a + us[:, None] * (b - a)
                far = float(np.linalg.norm(b - a))
                led = ws[f] * (1.0 - min(1.0, max(0.0, float(fly(t)[0]))) if fly and whip else 1.0)
                if whip is not None and led > 0.0 and far > 0.05:              # bent back by the swing
                    c, reach = chests[f], float(whip(t)[2])
                    z = np.array([c + direction(*whip(t + lag * (1 - q))[:2]) * (chain_anim.R0 + (reach - chain_anim.R0) * q) * k for q in us])
                    z += (a - z[0]) * ((1 - us) ** 2)[:, None] + (b - z[-1]) * (us ** 2)[:, None]
                    y = y + (z - y) * led
                y[:, 1] -= float(sag(t)[0]) * min(1.0, far / 1.0) * 4 * us * (1 - us)
            edge = getattr(an, "edge", None)
            low = y[:, 1].copy()
            y = chain_anim._keep_out(y, C0[f], C1[f], S0, S1, self.r)
            if edge is not None:
                y[:, 1] = np.where(y[:, 2] < edge, np.minimum(y[:, 1], np.maximum(low, -9.0)), y[:, 1])
            for _ in range(2):
                y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
            y[0], y[-1] = a, b
            G = poses[f][0]["hips"]
            self._lay(y, N, self.ll, G, [q[f] for q in KL])
            self._lay(X[f], n, self.ls, G, [q[f] for q in KS])
        for D, Q, _, _ in (KL, KS):
            rope_anim._untwist(D, Q, an.loop)
        for f, (local, off) in enumerate(frames):
            l = dict(local)
            G, P = poses[f][0]["hips"].T, poses[f][1]["hips"]
            for names, (_, Q, at, size) in ((self.long, KL), (self.slack, KS)):
                for i, b in enumerate(names):
                    l[b], l["at:" + b], l["size:" + b] = G @ Q[f, i], G @ (at[f, i] - P), float(size[f, i])
            R, p = A[f]
            b = self.anchor
            l[b], l["at:" + b], l["size:" + b] = G @ R, G @ (p - P), 1.0
            out.append((l, off))
        return out

    @staticmethod
    def _lay(x, N, link, G, into):
        """N pieces of a chain along a line of points, measured from its end; what is left over is gathered at its start."""
        D, Q, at, size = into
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))]
        E = s[-1]
        k1 = max(1.0, E / (N * link))
        on = lambda q: np.array([np.interp(q, s, x[:, c]) for c in range(3)])
        prev, R = G @ v3(0, 0, 1), G
        for i in range(N):
            e1 = E - (N - 1 - i) * link * k1
            e0 = max(e1 - link * k1, 0.0)
            p0, p1 = on(e0), on(max(e1, 0.0))
            size[i] = min(max((e1 - e0) / link, 0.0012), 1.08) if e1 > 0 and E > 0.02 else 0.0012
            d = p1 - p0
            if e1 <= 0.004 or np.linalg.norm(d) < 1e-4:
                d = on(0.03) - on(0.0)
            if np.linalg.norm(d) < 1e-6:
                d = prev
            d = d / max(np.linalg.norm(d), 1e-9)
            R = rope_anim._arc(prev, d) @ R
            prev = d
            D[i], Q[i], at[i] = d, R, p0


# ---------------------------------------------------------------------------
# Feet and hands
# ---------------------------------------------------------------------------

def walker(foot, speed, T, phase, duty=0.62, lift=0.11):
    """A foot (x, z, yaw) of a slow walk on the spot: the ground carries it back with `speed`, then it steps forward again."""
    span = speed * T * duty

    def at(t):
        u = (t / T + phase) % 1.0
        x, z, yaw = foot
        if u < duty:
            s = u / duty
            return v3(x, z + span * (0.5 - s), yaw), 0.0, 24.0 * smooth(s, 0.72, 1.0)
        s = (u - duty) / (1.0 - duty)
        e = s * s * (3 - 2 * s) * 0.6 + s * 0.4
        return v3(x, z + span * (e - 0.5), yaw), lift * math.sin(math.pi * s ** 0.8), 24.0 * (1 - smooth(s, 0.0, 0.5)) - 12.0 * math.sin(math.pi * smooth(s, 0.4, 1.0))
    return at


def steered(keys):
    """A foot on a way of its own: [(t, x, y, z, yaw, how far the toes point down)], y the height of the sole."""
    tr = chain_anim._track(keys, None)

    def at(t):
        x, y, z, yaw, toe = Anim.sample(tr, t)
        return v3(x, z, yaw), y, toe
    return at


class Steps:
    """Where a foot is: it stands still but for its steps."""

    def __init__(self, rows):
        self.at = [v3(rows[0])]
        self.moves = [(r[0], r[1], v3(r[2:5]), r[5] if len(r) > 5 else None) for r in rows[1:]]

    def __call__(self, t):
        """(x, z, yaw), how high it is lifted, how far the toes point down."""
        p = self.at[0]
        for t0, t1, q, lift in self.moves:
            if t >= t1:
                p = q
            elif t > t0:
                s = (t - t0) / (t1 - t0)
                far = math.hypot(q[0] - p[0], q[1] - p[1])
                h = (0.045 + 0.12 * min(far, 1.0)) if lift is None else lift
                e = s * s * s * (s * (6 * s - 15) + 10)
                toe = 26.0 * math.sin(math.pi * min(1.0, s * 1.5)) * min(1.0, far / 0.4) - 12.0 * math.sin(math.pi * max(0.0, s * 2 - 1.0)) * min(1.0, far / 0.5)
                return p + (q - p) * e, h * math.sin(math.pi * s ** 0.85), toe if h > 0 else 0.0
            else:
                break
        return p, 0.0, 0.0


def _ankle(skel, s, p, lift, toe):
    """The foot's joint and its rotation, for a sole at p = (x, z, yaw)."""
    k = float(skel.gpos["head"][1]) / 1.57
    h = float(skel.gpos[f"foot_{s}"][1])
    b = 0.115 * k if toe >= 0 else -0.050 * k
    Y = glb.rot_y(math.radians(p[2]))
    X = glb.rot_x(math.radians(toe))
    return v3(p[0], lift, p[1]) + Y @ (v3(0, 0, b) + X @ v3(0, h, -b)), Y @ X


def _leg(skel, local, G, P, s, A, Rf, pole, w):
    """The leg bent so that its foot's joint is at A."""
    th, sh, fo = f"thigh_{s}", f"shin_{s}", f"foot_{s}"
    H = P[th]
    a0, b0 = skel.local(sh), skel.local(fo)
    l1, l2 = float(np.linalg.norm(a0)), float(np.linalg.norm(b0))
    v = A - H
    d = min(max(float(np.linalg.norm(v)), abs(l1 - l2) + 1e-3), (l1 + l2) * 0.9995)
    n = normalize(v)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    out = pole - n * float(pole @ n)
    out = normalize(out) if np.linalg.norm(out) > 1e-4 else normalize(np.cross(n, v3(1, 0, 0)))
    K = H + n * x + out * h

    def turn(rest, way):
        """The rotation that lays the bone from `rest` along `way`, the knee's axis square to the leg."""
        def F(u, side):
            u = normalize(-u)
            side = normalize(side - u * float(side @ u))
            return np.column_stack([side, u, np.cross(side, u)])
        side = np.cross(-n, out)
        return F(way, side) @ F(rest, v3(1, 0, 0)).T
    Gt, Gs = turn(a0, K - H), turn(b0, H + n * d - K)
    want = {th: G[skel.parent[th]].T @ Gt, sh: Gt.T @ Gs, fo: Gs.T @ Rf}
    for b, M in want.items():
        local[b] = M if w >= 0.999 else quat_to_mat(slerp(mat_to_quat(local[b]), mat_to_quat(M), w))


def _weapon_to(skel, local, off, R, p, w, tries=4):
    """The right arm brings the weapon bone to a place and a turn."""
    G, P = pose_all(skel, local, off)
    want = quat_to_mat(slerp(mat_to_quat(G["weapon"]), mat_to_quat(R), w))
    goal = P["weapon"] * (1 - w) + p * w
    local["weapon"] = G["hand_R"].T @ want
    for _ in range(tries):
        G, P = pose_all(skel, local, off)
        glb._hold(skel, local, G, "R", want)
        G, P = pose_all(skel, local, off)
        e = goal - P["weapon"]
        if np.linalg.norm(e) < 0.002:
            break
        glb._bring(skel, local, G, P, e)
    G, P = pose_all(skel, local, off)
    glb._hold(skel, local, G, "R", want)


def _over(x, loop):
    """Never below x, but without its corners."""
    if not x.any():
        return x
    body = x[:-1] if loop else x
    p = np.pad(body, 8, mode="wrap" if loop else "edge")
    hi = np.array([p[i - 3:i + 4].max() for i in range(3, len(p) - 3)])
    g = np.exp(-0.5 * (np.arange(-3, 4) / 1.5) ** 2)
    y = np.maximum(np.convolve(hi, g / g.sum(), "valid")[2:2 + len(body)], body)
    return np.r_[y, y[:1]] if loop else y


def limbs(skel, frames, an):
    """The feet where they stand, the hands where they hold on (called by glb right after the poses)."""
    F, dt = len(frames), an.length / (len(frames) - 1)
    T = skel.chain
    feet = {s: r if callable(r) else Steps(r) for s, r in (getattr(an, "feet", None) or {}).items()}
    heel = {s: _of(type("H", (), {"heel": r, "length": an.length, "loop": an.loop}), "heel", (0.0,)) for s, r in (getattr(an, "heel", None) or {}).items()}
    fw, carry, pin, knees = (_of(an, n, (d,)) for n, d in (("feet_w", 1.0), ("carry", 0.0), ("pin", 0.0), ("knees", 0.15)))
    tr = an.resolved(["ikL", "ikL@pole"])
    has_l = "ikL" in an.base or any("ikL" in q[1] for q in an.keys)
    left, right = getattr(an, "hand_L", None), getattr(an, "hand_R", None)
    up = _of(an, "up", (0.0,) * 4) if getattr(an, "up", None) else None
    out = []
    drop = np.zeros(F)
    legs = {s: float(np.linalg.norm(skel.local(f"shin_{s}")) + np.linalg.norm(skel.local(f"foot_{s}"))) for s in "LR"}
    place = []
    for f, (local, off) in enumerate(frames):                       # how far the hips have to come down for both legs to reach
        t = f * dt
        w = min(1.0, max(0.0, float(fw(t)[0]))) if feet else 0.0
        row = {}
        if w > 0.0:
            G, P = pose_all(skel, local, off)
            for s, st in feet.items():
                q, lift, toe = st(t)
                A, Rf = _ankle(skel, s, q, lift, toe + (float(heel[s](t)[0]) if s in heel else 0.0))
                row[s] = (A, Rf, q[2])
                v = A - P[f"thigh_{s}"]
                flat, most = math.hypot(v[0], v[2]), legs[s] * 0.985
                drop[f] = max(drop[f], w * (-v[1] - math.sqrt(max(most * most - flat * flat, 0.04))))
        place.append((w, row))
    drop = _over(np.maximum(drop, 0.0), an.loop)
    for f, (local, off) in enumerate(frames):
        t = f * dt
        local = dict(local)
        off = np.asarray(off, float) - v3(0, drop[f], 0)
        w, row = place[f]
        if w > 0.0:
            G, P = pose_all(skel, local, off)
            fwd = G["hips"] @ v3(0, 0, 1)
            fwd = normalize(v3(fwd[0], 0, fwd[2])) if math.hypot(fwd[0], fwd[2]) > 0.2 else v3(0, 0, 1)
            for s, (A, Rf, yaw) in row.items():
                own = direction(yaw + (8 if s == "L" else -8), 0)
                _leg(skel, local, G, P, s, A, Rf, normalize(own * 0.7 + fwd * 0.3 + v3(0, float(knees(t)[0]), 0)), w)
        moved = False
        if up is not None and up(t)[0] > 0.001:
            G, P = pose_all(skel, local, off)
            f_ = G["hips"] @ v3(0, 0, 1)
            _weapon_to(skel, local, off, G["weapon"], P["chest"] + glb.rot_y(math.atan2(f_[0], f_[2])) @ v3(up(t)[1:]), min(1.0, float(up(t)[0])))
            moved = True
        c = min(1.0, max(0.0, float(carry(t)[0])))
        if c > 0.0:
            G, P = pose_all(skel, local, off)
            _weapon_to(skel, local, off, *T.shoulder(G, P), c)
            moved = True
        q = min(1.0, max(0.0, float(pin(t)[0])))
        if q > 0.0:
            grip = getattr(an, "grip", None)
            _weapon_to(skel, local, off, *(grip(t) if grip else T.placed(*an.stuck)), q)
            moved = True
        if right is not None:
            wr, point, R = right(t)
            if wr > 0.0:
                _weapon_to(skel, local, off, R, v3(point), min(1.0, wr))
                moved = True
        G, P = pose_all(skel, local, off)
        if moved and has_l and Anim.sample(tr["ikL"], t)[0] > 0.01:    # the left hand goes with the right one
            wl, dist, _ = Anim.sample(tr["ikL"], t)
            pole = Anim.sample(tr["ikL@pole"], t)
            H = G["hips"]
            dist = glb._slide(skel, local, G, P["upperarm_L"], P["weapon"], G["weapon"][:, 2], dist, min(1.0, wl), pole, H)
            glb._reach(skel, local, G, P["upperarm_L"], P["weapon"] + G["weapon"][:, 2] * dist, G["weapon"][:, 2], min(1.0, wl), pole, H)
        if left is not None:
            hold(skel, local, off, *left(t))
        out.append((local, off))
    return out


def hold(skel, local, off, w, point, R=None, pole=(0.6, -0.6, -0.5)):
    """The left hand (its palm) at a point; R: how the hand is turned there."""
    if w <= 0.0:
        return
    G, P = pose_all(skel, local, off)
    ua, fa, hd = "upperarm_L", "forearm_L", "hand_L"
    a0, b0 = skel.local(fa), skel.local(hd)
    l1, l2 = float(np.linalg.norm(a0)), float(np.linalg.norm(b0))
    g = getattr(skel, "grip", 0.09)
    Rh = G[hd] if R is None else R
    W, S = v3(point) + Rh[:, 1] * g, P[ua]
    v = W - S
    d = min(max(float(np.linalg.norm(v)), abs(l1 - l2) + 1e-3), (l1 + l2) * 0.995)
    n = normalize(v)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    e = G["chest"] @ v3(pole)
    e = normalize(e - n * float(e @ n))
    E = S + n * x + e * h
    Gua = align(normalize(a0), E - S)
    Gfa = Gua @ align(normalize(b0), Gua.T @ (S + n * d - E))
    want = {ua: G[skel.parent[ua]].T @ Gua, fa: Gua.T @ Gfa, hd: Gfa.T @ Rh}
    if R is not None:                                                # half of the turn of the wrist in the forearm
        L2 = {**local, ua: want[ua], fa: want[fa]}
        G2 = {**G, ua: Gua, fa: Gfa}
        rel = Gfa.T @ Rh
        tw = math.atan2(rel[0, 2] - rel[2, 0], rel[0, 0] + rel[2, 2])
        glb._set_hand(skel, L2, G2, "L", Rh, max(-2.0, min(2.0, tw)))
        want = {b: L2[b] for b in (ua, fa, hd)}
    for b, M in want.items():
        local[b] = M if w >= 0.999 else quat_to_mat(slerp(mat_to_quat(local[b]), mat_to_quat(M), min(1.0, w)))
