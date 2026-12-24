"""Feet that stand on the ground, and steps that carry the body.

The moves are written as joint angles from the hips outwards, so nobody ever told the feet where the ground is: they slid,
hung in the air and never took a step. When a character is written (glb.write_character), this module looks at each clip that is
no walk or run, plans where the feet stand and when they step, and solves the legs for it. The upper body stays as it was
written; the pelvis comes down as far as the legs need it.

How it plans. The game moves the figure while the clip plays (the lunge of an attack, the push of a blow: an.travel), and the
pelvis moves in the clip itself. So at every moment there is a place where each foot would like to be: below the hips, apart as
in the pose, turned with the body. A foot stays where it stands until that place is too far away; then it steps to where it will
be wanted when it lands. One foot at a time, the one that leaves the body in balance first. In a fast spin one foot turns on its
ball and the other one steps round it. In a jump the legs do what the pose says, with a push-off before and a landing after.

What a clip can say about its feet (glb.Anim):

    an.travel = (speed, until[, from]) or fn(t) -> (x, z)   how the game moves the figure meanwhile (metres; it looks along +z)
    an.front  = [(t, "L" | "R" | "=")]                  which foot is in front from t on ("=": as in the pose)
    an.stand  = [(t, apart, wide)]                      how far the feet stand apart (front to back, side to side)
    an.steps  = [(foot, t0, t1, x, z[, yaw[, lift]])]   steps set by hand, x and z seen from the pelvis at t1; nothing else is planned
    an.free   = [(t0, t1)]                              the legs follow the pose (a kick, a fall)
    an.begin  = {"L": (x, z, yaw), "R": ...}            where the feet stand at the start (a combo goes on from the last blow)
    an.footwork = False                                 leave this clip alone
"""
import math

import numpy as np

import glb
from glb import Anim, Track, mat_to_quat, normalize, quat_to_mat, rot_x, rot_y, rot_z, slerp, v3

BALL, HEEL, TOE = 0.148, -0.055, 0.185      # along the sole, seen from the ankle (figure of 1.85 m)
STEP_AT = 0.13                              # a foot steps when it stands this far from where it should (m)
TURN_AT = 38.0                              # ... or is turned this much away (degrees)
OUT, IN = 62.0, 34.0                        # how far a foot may be turned outwards and inwards against the hips
SPIN = 330.0                                # degrees a second: faster than this it is a spin
RATE = 60                                   # the plan is made this many times a second
LOW = 0.11                                  # the pelvis comes down at most this far so that a foot can stay where it is (m)


def smooth(x, a=0.0, b=1.0):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def jerk(s):
    s = min(1.0, max(0.0, s))
    return s * s * s * (s * (6 * s - 15) + 10)


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def pose_all(skel, local, off):
    G, P = {}, {}
    for b in skel.names:
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ skel.local(b)
    return G, P


def legs_only(skel, local, off):
    """The bones the feet hang on."""
    G, P = {}, {}
    for b in ("hips", "thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R"):
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ skel.local(b)
    return G, P


def yaw_of(R, y=None):
    """Heading of a thing by its z axis (its y axis lying flat does not fool it)."""
    z = R[:, 2]
    if math.hypot(z[0], z[2]) < 0.25:
        z = -R[:, 1] * math.copysign(1, z[1])
    return math.degrees(math.atan2(z[0], z[2]))


def travel_fn(an):
    tr = getattr(an, "travel", None)
    if tr is None:
        return lambda t: (0.0, 0.0)
    if callable(tr):
        return tr
    import anim_check
    return lambda t: (0.0, float(anim_check.way(*tr, t)))


class Foot:
    """Where one foot is at each moment of the plan: place of the ball on the ground, heading, height, pitch (+ heel up)."""

    def __init__(self, s, n):
        self.s = s
        self.pos = np.zeros((n, 2))
        self.yaw = np.zeros(n)
        self.lift = np.zeros(n)
        self.pitch = np.zeros(n)
        self.air = np.zeros(n, bool)         # swinging


class Plan:
    def __init__(self, skel, frames, an):
        self.skel, self.an = skel, an
        self.k = k = float(skel.gpos["head"][1]) / 1.57
        self.L = L = an.length + (getattr(an, "tail", 0.0) if getattr(an, "ends", None) is None else 0.0)
        self.n = n = max(3, int(round(L * RATE)) + 1)
        self.dt = L / (n - 1)
        self.t = np.arange(n) * self.dt
        self.ankle_h = float(skel.gpos["foot_L"][1])
        self.legs = float(np.linalg.norm(skel.local("shin_L")) + np.linalg.norm(skel.local("foot_L")))
        F = len(frames)
        src = np.linspace(0, F - 1, n)
        way = travel_fn(an)
        self.way = np.array([way(t) for t in self.t]) if getattr(an, "travel", None) is not None else np.zeros((n, 2))
        # the pelvis and what the written legs would do
        hip = np.zeros((F, 3))
        up = np.zeros(F)
        yaw = np.zeros(F)
        sole = {s: np.zeros((F, 5)) for s in "LR"}      # x, z (from the pelvis, turned back by its heading), yaw against the hips, height, pitch
        for i, (local, off) in enumerate(frames):
            G, P = legs_only(skel, local, off)
            hip[i] = P["hips"]
            up[i] = G["hips"][1, 1]
            yaw[i] = yaw_of(G["hips"])
            H = rot_y(math.radians(yaw[i]))
            for s in "LR":
                R = G[f"foot_{s}"]
                b = P[f"foot_{s}"] + R @ v3(0, -self.ankle_h, BALL * k)
                h = P[f"foot_{s}"] + R @ v3(0, -self.ankle_h, HEEL * k)
                q = H.T @ (b - P["hips"])
                fy = yaw_of(R)
                pit = math.degrees(math.asin(max(-1.0, min(1.0, -float(R[1, 2])))))
                sole[s][i] = q[0], q[2], wrap(fy - yaw[i]), min(b[1], h[1]), pit
        yaw = np.degrees(np.unwrap(np.radians(yaw)))
        ip = lambda a: np.stack([np.interp(src, np.arange(F), a[:, c]) for c in range(a.shape[1])], 1) if a.ndim == 2 else np.interp(src, np.arange(F), a)
        self.hip = ip(hip)
        self.hip[:, [0, 2]] += self.way
        self.up = ip(up)
        self.yaw = ip(yaw)
        self.sole = {s: ip(sole[s]) for s in "LR"}
        self.stand_y = float(skel.gpos["hips"][1])
        self.free = self._free()
        self.want = {s: self._want(s) for s in "LR"}
        self.feet = {s: Foot(s, n) for s in "LR"}

    # -- when the legs are free --------------------------------------------------------------------------------------------
    def _free(self):
        n, k = self.n, self.k
        given = getattr(self.an, "free", None)
        out = {}
        y = self.hip[:, 1] - self.stand_y
        both = (y > np.where(np.gradient(y, self.dt) < -0.8 * k, 0.0, 0.10) * k) | (self.up < 0.55)
        for s in "LR":
            out[s] = both | (self.sole[s][:, 3] > 0.27 * k)          # a foot the pose really lifts
        for s in "LR":
            out[s] |= both
            if given is not None:
                for a, b, *who in given:
                    if not who or s in who[0]:
                        out[s] |= (self.t >= a - 1e-6) & (self.t <= b + 1e-6)
        return out

    # -- where a foot would like to be -----------------------------------------------------------------------------------------
    def _switch(self, name, t, d):
        rows = getattr(self.an, name, None)
        v = d
        for r in rows or ():
            if t >= r[0] - 1e-9:
                v = r[1:] if len(r) > 2 else r[1]
        return v

    def _want(self, s):
        """x, z, heading on the stage at every moment."""
        k, n = self.k, self.n
        out = np.zeros((n, 3))
        sg = 1.0 if s == "L" else -1.0
        for i in range(n):
            t = self.t[i]
            a, b = self.sole["L"][i], self.sole["R"][i]
            H = rot_y(math.radians(self.yaw[i]))
            # the stance of the pose, in the direction the body looks along (the hips may be turned against it)
            pa, pb = (H @ v3(q[0], 0, q[1]) for q in (a, b))
            front = self._switch("front", t, "=")
            apart = min(abs(pa[2] - pb[2]), 0.95 * k)
            wide = min(max(abs(pa[0] - pb[0]), 0.20 * k), 0.62 * k)
            st = self._switch("stand", t, None)
            if st is not None:
                apart, wide = st[0] * k, st[1] * k
            mid = 0.5 * (pa + pb)
            if front == "=":
                mine = pa if s == "L" else pb
                x, z = mine[0], mine[2]
                if abs(pa[0] - pb[0]) < 0.17 * k and abs(pa[2] - pb[2]) < 0.35 * k:      # never on a line
                    x = mid[0] + sg * 0.10 * k
                ahead = z > (pb if s == "L" else pa)[2]
            else:
                ahead = front == s
                x = mid[0] * 0.4 + sg * wide * 0.5
                z = (0.52 if ahead else -0.48) * apart
            # headings: the front foot looks ahead, the one behind is turned out and turns in with the hips
            hy = self.yaw[i]
            near = round(hy / 360.0) * 360.0
            rel = hy - near
            far = smooth(apart, 0.18 * k, 0.45 * k)
            if ahead:
                fy = 0.45 * max(-60.0, min(60.0, rel)) + sg * 6.0
            else:
                turn = rel if s == "R" else -rel                # + the hips turn away from this foot's side
                fy = sg * (8.0 + 30.0 * far * (1.0 - smooth(turn, -15.0, 40.0))) + 0.45 * max(-60.0, min(60.0, rel))
            out[i] = self.hip[i, 0] + x, self.hip[i, 2] + z, near + fy
        return out

    # -- spins -----------------------------------------------------------------------------------------------------------------
    def _spins(self):
        """Stretches in which the body turns fast and far: [(first, last, +1 left | -1 right)]."""
        w = np.gradient(self.yaw, self.dt)
        out, i = [], 0
        while i < self.n:
            if abs(w[i]) < SPIN:
                i += 1
                continue
            j = i
            while j + 1 < self.n and abs(w[j + 1]) >= SPIN * 0.7 and w[j + 1] * w[i] > 0:
                j += 1
            if abs(self.yaw[j] - self.yaw[i]) > 200.0:
                out.append((i, j, 1 if w[i] > 0 else -1))
            i = j + 1
        return out

    # -- the plan ----------------------------------------------------------------------------------------------------------------
    def make(self):
        n, dt = self.n, self.dt
        at = self._start()
        spins = self._spins()
        turning = np.zeros(n, bool)
        for a, b, _ in spins:
            turning[max(0, a - 1):b + 2] = True
        hand = getattr(self.an, "steps", None)
        i = 0
        while i < n:
            if any(self.free[s][i] for s in "LR"):
                i = self._fly(i, at)
            elif hand is not None:
                i = self._by_hand(i, at, hand)
            elif turning[i]:
                i = self._spin(i, next(q for q in spins if q[0] - 1 <= i <= q[1] + 1), at)
            else:
                j = i
                while j < n and not turning[j] and not any(self.free[s][j] for s in "LR"):
                    j += 1
                if j < n and turning[j] and (j - i) * dt < 0.09:                # no time for a step before the spin: it begins with this one
                    i = self._spin(i, next(q for q in spins if q[0] - 1 <= j <= q[1] + 1), at)
                    continue
                self._ground(i, j, at)
                i = j
        for f in self.feet.values():
            f.yaw = np.degrees(np.unwrap(np.radians(f.yaw)))
        return self

    def _start(self):
        begin = getattr(self.an, "begin", None)
        at = {}
        for s in "LR":
            i0 = int(np.argmin(self.free[s])) if self.free[s][0] else 0
            w = self.want[s][i0]
            at[s] = [np.array(w[:2]), float(w[2])]
            if begin and s in begin and not self.free[s][0]:
                b = begin[s]
                at[s] = [np.array([self.hip[0, 0] + b[0], self.hip[0, 2] + b[1]]), float(b[2])]
        return at

    def _fly(self, i, at):
        """In the air (or lying): the feet follow the pose, and come down where they are wanted. Until the legs have let go of the ground
        (apply) a foot belongs where it last stood, on its toes."""
        j, left = i, {}
        while j < self.n and any(self.free[s][j] for s in "LR"):
            for s in "LR":
                f = self.feet[s]
                p, y = at[s][0], at[s][1]
                if self.free[s][j]:
                    if s not in left:                                   # where it leaves the ground
                        left[s] = (j, f.pos[j - 1].copy(), float(f.yaw[j - 1])) if j > 0 else (j, at[s][0].copy(), at[s][1])
                    m = j
                    while m < self.n - 1 and self.free[s][m]:
                        m += 1
                    w = self.want[s][m]
                    at[s] = [np.array(w[:2]), float(w[2])]
                    u = smooth((j - left[s][0]) * self.dt, 0.05, 0.09) if i > 0 else 1.0
                    p = left[s][1] * (1.0 - u) + at[s][0] * u
                    y = left[s][2] + wrap(at[s][1] - left[s][2]) * u
                    up = smooth((j - left[s][0] + 1) * self.dt, 0.0, 0.10) if i > 0 else 1.0
                    f.lift[j] = up * max(0.0, float(self.sole[s][j, 3])) if m < self.n - 1 or not self.free[s][m] else 0.0     # it comes down there
                    f.pitch[j] = -8.0 * u + 30.0 * (1.0 - u)
                elif s in left:
                    del left[s]
                f.pos[j], f.yaw[j], f.air[j] = p, y, self.free[s][j]
            j += 1
        return j

    def _put(self, s, i, j, at, to, yaw, lift=None):
        """Writes a step: off the ground at i, down again at j."""
        f, k = self.feet[s], self.k
        a, ya = at[s][0].copy(), at[s][1]
        to = np.asarray(to[:2], float)
        far = float(np.linalg.norm(to - a))
        yb = ya + wrap(yaw - ya)
        if lift is None:
            lift = (0.016 + 0.095 * min(1.0, far / (0.8 * k))) * k
        d = (to - a) / max(far, 1e-6)
        r = min(1.0, far / (0.45 * k))
        for q in range(i, min(j, self.n)):
            u = (q - i) / max(1, j - i)
            e = jerk((u - 0.10) / 0.84)                       # up first, then across, then down
            f.pos[q] = a + (to - a) * e
            f.yaw[q] = ya + (yb - ya) * smooth(u, 0.05, 0.95)
            f.lift[q] = lift * math.sin(math.pi * u ** 0.62) ** 0.8
            fwd = float(d @ np.array([math.sin(math.radians(f.yaw[q])), math.cos(math.radians(f.yaw[q]))]))
            heel = 40.0 * r * math.sin(math.pi * min(1.0, u * 1.35)) ** 0.8
            toes = 15.0 * r * math.sin(math.pi * max(0.0, u * 1.8 - 0.8))
            f.pitch[q] = heel - toes if fwd > -0.1 else 0.55 * heel + 0.9 * toes
            f.air[q] = True
        at[s][0], at[s][1] = to, yb

    def _stand(self, s, i, j, at, turn_to=None):
        """The foot stands from i to j; turn_to: it turns on its ball meanwhile."""
        f = self.feet[s]
        ya = at[s][1]
        yb = ya if turn_to is None else ya + wrap(turn_to - ya)
        y0 = ya                                                         # (hips that turn too far take it along: it goes on from there)
        for q in range(i, min(j, self.n)):
            u = (q - i) / max(1, j - i)
            e = smooth(u, 0.05, 0.9)
            y = y0 if turn_to is None else y0 + (y0 + wrap(yb - y0) - y0) * e
            rel = wrap(y - self.yaw[q]) * (1 if s == "L" else -1)       # + turned outwards
            if rel > OUT:
                y -= (rel - OUT) * (1 if s == "L" else -1)
            elif rel < -IN:
                y += (-IN - rel) * (1 if s == "L" else -1)
            if turn_to is None:
                y0 = y
            f.pos[q], f.yaw[q] = at[s][0], y
            if abs(yb - ya) > 12.0:                                     # the heel comes off the ground to turn
                f.pitch[q] = max(f.pitch[q], min(16.0, abs(yb - ya) * 0.4) * math.sin(math.pi * u))
            at[s][1] = y

    # -- on the ground: from one stance to the next --------------------------------------------------------------------------------
    def _rests(self, a, b, at):
        """[(first, last, goal)]: when the body stays about where it is, and the stance it has there."""
        thr = STEP_AT * self.k
        W = {s: self.want[s] for s in "LR"}

        def off(i, p):
            return max(float(np.linalg.norm(W[s][i, :2] - p[s][:2])) for s in "LR")
        rows, i = [], a
        long_ = int(round(0.30 / self.dt))          # so long a movement without a rest is cut up into strides
        calm = int(round(0.10 / self.dt))
        while i < b:
            # the stance here lasts as long as the feet are wanted near it
            j = i
            lo = {s: W[s][i, :2].copy() for s in "LR"}
            hi = {s: W[s][i, :2].copy() for s in "LR"}
            while j + 1 < b:
                l2 = {s: np.minimum(lo[s], W[s][j + 1, :2]) for s in "LR"}
                h2 = {s: np.maximum(hi[s], W[s][j + 1, :2]) for s in "LR"}
                if max(float(np.linalg.norm(h2[s] - l2[s])) for s in "LR") > 1.35 * thr:
                    break
                lo, hi, j = l2, h2, j + 1
            if j - i >= calm or j >= b - 1 or not rows and i == a:
                q = (i + j) // 2 if rows else i
                last = j >= b - 1
                q = j if last else q
                goal = {s: np.r_[0.5 * (lo[s] + hi[s]) if not last else W[s][j, :2], W[s][q, 2]] for s in "LR"}
                rows.append((i, j, goal))
                i = j + 1
            else:
                i += 1
            if rows and i - rows[-1][1] > long_ and i < b:
                goal = {s: W[s][i].copy() for s in "LR"}
                rows.append((i, i, goal))
                i += 1
        return rows

    def _ground(self, a, b, at):
        rests = self._rests(a, b, at)
        i = a
        # where it stands now may not be where it is wanted at the start (a combo that goes on, a landing)
        for n_, (r0, r1, goal) in enumerate(rests):
            i0 = i if n_ == 0 else rests[n_ - 1][1]
            i0 = max(i, i0 - int(round(0.02 / self.dt)))
            i1 = max(r0, i0 + 1)
            nxt = rests[n_ + 1][0] if n_ + 1 < len(rests) else b
            brief = n_ == 0 and r0 == a and len(rests) > 1 and (r1 - r0) * self.dt < 0.35
            seq = [] if brief else self._sequence(i0, i1, nxt, at, goal, b)       # (he does not tidy up his stance before he moves on)
            for s in "LR":
                q = i
                mine = [r for r in seq if r[0] == s]
                for (_, t0, t1, to, yaw) in mine:
                    self._stand(s, q, t0, at)
                    self._put(s, t0, t1, at, to, yaw)
                    q = t1
                end = max(q, min(r1 + 1, b))
                y = goal[s][2]
                turn_ = abs(wrap(y - at[s][1])) > 9.0 and not mine and not brief
                if turn_:                              # it stays, but turns on its ball with the hips
                    self._stand(s, q, min(max(i1, q + 2), end), at, y)
                    q = min(max(i1, q + 2), end)
                self._stand(s, q, end, at)
            # both have been written up to the same moment
            i = max([min(r1 + 1, b)] + [r[2] for r in seq])
            for s in "LR":
                f = self.feet[s]
                done = max([min(r1 + 1, b)] + [r[2] for r in seq if r[0] == s])
                self._stand(s, done, min(i, b), at)
            if i >= b:
                break
        for s in "LR":
            self._stand(s, min(i, b), b, at)

    def _sequence(self, i0, i1, nxt, at, goal, b):
        """The steps from where the feet are to the next stance: [(foot, off, down, to, yaw)]."""
        k, dt = self.k, self.dt
        thr = STEP_AT * k
        d = {s: goal[s][:2] - at[s][0] for s in "LR"}
        far = {s: float(np.linalg.norm(d[s])) for s in "LR"}
        need = [s for s in "LR" if far[s] > thr or abs(wrap(goal[s][2] - at[s][1])) > 60.0]
        if not need:
            return []
        fr = lambda t: int(round(t / dt))
        T = max(i1 - i0, fr(0.09))
        late = max(i1, i0 + T)
        room = max(nxt, late + fr(0.05))                # so long the next movement does not start
        plans = []
        secs = lambda q: max(0.10, min(0.30, 0.10 + 0.13 * q / k, ))
        if len(need) == 1:
            s = need[0]
            L = fr(secs(far[s]))
            for down in {late, i0 + L, min(room, late + fr(0.06)), (i0 + late) // 2 + L // 2}:
                down = max(down, i0 + fr(0.085))
                up = max(i0, down - L)
                plans.append([(s, up, down, goal[s][:2], goal[s][2])])
        else:
            hipb = self.hip[min(self.n - 1, late), [0, 2]]
            for order in (("L", "R"), ("R", "L"), ("l", "R", "L"), ("r", "L", "R")):
                for lap in (0.0, 0.25, 0.55):
                    for end in {late, min(room, late + fr(0.09)), min(room, late + fr(0.20)), min(room, late + fr(0.32))}:
                        m = len(order)
                        span = end - i0
                        each = span / (m - (m - 1) * lap)
                        if each < fr(0.085):
                            continue
                        rows, p = [], {s: at[s][0] for s in "LR"}
                        for q, o in enumerate(order):
                            s = o.upper()
                            up = i0 + each * (1 - lap) * q
                            down = up + each
                            if o.islower():             # first under the body
                                sg = 1.0 if s == "L" else -1.0
                                to = 0.5 * (hipb + self.hip[min(self.n - 1, int(down)), [0, 2]]) + np.array([sg * 0.10 * k, 0.0])
                            else:
                                to = goal[s][:2]
                            L = min(each, fr(secs(float(np.linalg.norm(to - p[s])))) + 1.0)
                            if q == m - 1:
                                down = min(down, up + L)
                            else:
                                up = max(up, down - L)
                            rows.append((s, int(round(up)), max(int(round(down)), int(round(up)) + 3), to, goal[s][2]))
                            p[s] = to
                        plans.append(rows)
        return min(plans, key=lambda r: self._cost(r, at, goal, i0, late))

    def _cost(self, rows, at, goal, i0, late):
        k, dt = self.k, self.dt
        end = max(r[2] for r in rows)
        p = {s: at[s][0] for s in "LR"}
        c = 0.045 * len(rows)
        for s, up, down, to, _ in rows:
            v = 1.9 * float(np.linalg.norm(to - p[s])) / max((down - up) * dt, 1e-3) / k
            c += 0.10 * max(0.0, v - 7.0) ** 2 * 0.05
            p[s] = to
        # whoever goes somewhere sends the foot ahead that will stand ahead there; the other one pushes
        go = self.hip[min(self.n - 1, late), [0, 2]] - self.hip[i0, [0, 2]]
        far = float(np.linalg.norm(go))
        if len(rows) > 1 and far > 0.10 * k:
            first = "L" if float((goal["L"][:2] - goal["R"][:2]) @ go) > 0 else "R"
            if rows[0][0] != first:
                c += 0.05 + 0.25 * min(1.5, far / k)
        # the foot in front should be down when the blow lands
        ahead = "L" if goal["L"][1] > goal["R"][1] else "R"
        last = max([r[2] for r in rows if r[0] == ahead] or [i0])
        c += 1.6 * max(0, last - late) * dt
        p = {s: at[s][0] for s in "LR"}
        for i in range(i0, end + 1):
            i_ = min(i, self.n - 1)
            hip = self.hip[i_, [0, 2]]
            v = float(np.linalg.norm(self.hip[min(self.n - 1, i_ + 2), [0, 2]] - self.hip[max(0, i_ - 2), [0, 2]])) / (4 * dt)
            on = []
            for s in "LR":
                air = False
                for q, up, down, to, _ in rows:
                    if q == s and up <= i < down:
                        air = True
                    if q == s and i >= down:
                        p[s] = to
                if not air:
                    on.append(p[s])
            if not on:
                c += dt * (0.9 if v > 2.5 * k else 3.0)
                continue
            if len(on) == 1:
                out = float(np.linalg.norm(hip - on[0])) / k - 0.17 - 0.09 * min(v, 5.0)
            else:
                e = on[1] - on[0]
                u = min(1.0, max(0.0, float((hip - on[0]) @ e) / max(float(e @ e), 1e-6)))
                out = float(np.linalg.norm(hip - on[0] - e * u)) / k - 0.12 - 0.05 * min(v, 5.0)
                if abs(on[0][0] - on[1][0]) < 0.08 * k and abs(on[0][1] - on[1][1]) < 0.22 * k:
                    c += 0.4 * dt
            for q in on:
                c += 14.0 * max(0.0, float(np.linalg.norm(hip - q)) / k - 0.72) ** 2 * dt * 10
            c += 9.0 * max(0.0, out) ** 2 * dt * 10 + 0.8 * max(0.0, out) * dt * 4
        return c

    # -- by hand --------------------------------------------------------------------------------------------------------------------
    def _by_hand(self, i, at, rows):
        b = i
        while b < self.n and not any(self.free[s][b] for s in "LR"):
            b += 1
        for s in "LR":
            q = i
            for r in sorted([r for r in rows if r[0] == s], key=lambda r: r[1]):
                t0, t1 = int(round(r[1] / self.dt)), int(round(r[2] / self.dt))
                if t1 <= i or t0 >= b:
                    continue
                t0, t1 = max(t0, q), min(t1, self.n - 1)
                self._stand(s, q, t0, at)
                to = np.array([self.hip[t1, 0] + r[3] * self.k, self.hip[t1, 2] + r[4] * self.k])
                yaw = self.want[s][t1][2] if len(r) < 6 or r[5] is None else r[5]
                self._put(s, t0, t1, at, to, yaw, r[6] * self.k if len(r) > 6 else None)
                q = t1
            self._stand(s, q, b, at)
        return b

    # -- spins -----------------------------------------------------------------------------------------------------------------------
    def _spin(self, i, spin, at):
        """Turn after turn: a step on to one foot, which turns on its ball under the body, while the other one swings round it."""
        a, b, d = spin
        n, dt, k = self.n, self.dt, self.k
        stay, go = ("L", "R") if d > 0 else ("R", "L")
        end = min(n, b + 2)
        Y = (self.yaw[i:end] - self.yaw[i]) * d
        total = float(Y[-1])
        when = lambda deg: i + int(np.searchsorted(Y, deg))          # when it has turned so far
        sg = 1.0 if go == "L" else -1.0
        own = -sg * 10.0
        quick = max(4, int(round(0.085 / dt)))
        rows = []                                                     # (the other foot off, down)
        m = 0
        while True:
            up = when(360.0 * m + (50.0 if m == 0 else 75.0))
            up = max(up, (i if m == 0 else rows[-1][1]) + quick)
            down = max(when(360.0 * m + 262.0), up + quick)
            if down >= end - 1:
                down = end - 1
            if down - up < quick:
                break
            rows.append((up, down))
            m += 1
            if 360.0 * m + 130.0 > total:
                break
        under = lambda p, q: self.hip[p:q + 1, [0, 2]].mean(0) - np.array([sg * 0.03 * k, 0.0])
        # the foot it turns on
        fs, q = self.feet[stay], i
        for up, down in rows:
            to = under(up, down)
            if float(np.linalg.norm(to - at[stay][0])) > 0.07 * k:    # it is put where the body will be over it
                on = max(q, up - max(quick, int(round(0.12 / dt))))
                self._turning(stay, q, on, at, own)
                y0 = self.yaw[on] + wrap(at[stay][1] - self.yaw[on])
                self._put(stay, on, up, at, to, self.yaw[min(n - 1, up)] + own, lift=0.035 * k)
                for x in range(on, min(up, n)):                      # (it goes on turning with the body, the long way round)
                    fs.yaw[x] = y0 + (self.yaw[x] + own - y0) * smooth((x - on) * dt, 0.0, 0.05)
                q = up
            self._turning(stay, q, down, at, own)
            q = down
        self._turning(stay, q, end, at, own)
        # the foot that goes round
        q = i
        for up, down in rows:
            self._stand(go, q, up, at)
            y = self.yaw[down] + d * 24.0
            w = (down - up) * dt
            o = rot_y(math.radians(y)) @ v3(sg * 0.34 * k, 0, 0.10 * k)
            self._put(go, up, down, at, self.hip[down, [0, 2]] + np.array([o[0], o[2]]), y + sg * 12.0, lift=0.06 * k)
            f = self.feet[go]
            c0, p0 = self.hip[up, [0, 2]], f.pos[up].copy()
            y0 = self.yaw[up] + wrap(f.yaw[up] - self.yaw[up])           # (it lags behind the body when it leaves the ground, and catches up)
            p1 = at[go][0]
            v0, v1 = p0 - c0, p1 - self.hip[down, [0, 2]]
            a0, a1 = math.atan2(v0[0], v0[1]), math.atan2(v1[0], v1[1])
            sweep = (a1 - a0) * d % (2 * math.pi) * d
            turn = np.radians(self.yaw[up:down + 1] - self.yaw[up])
            r0, r1 = float(np.linalg.norm(v0)), float(np.linalg.norm(v1))
            for x in range(up, min(down, n)):                         # on an arc round the body, not through the other leg: the body takes it along
                u = (x - up) / max(1, down - up)
                e = smooth(u, 0.0, 1.0)
                r = (r0 + (r1 - r0) * smooth(u, 0.0, 0.40)) * (1.0 - 0.22 * math.sin(math.pi * u))      # (drawn in: that is what makes a spin fast)
                ang = a0 + turn[x - up] + (sweep - turn[-1]) * e
                q0 = self.hip[x, [0, 2]] + r * np.array([math.sin(ang), math.cos(ang)])
                w0, w1 = smooth(u, 0.0, 0.30), smooth(u, 0.72, 1.0)
                q0 = p0 * (1.0 - w0) + q0 * w0
                f.pos[x] = q0 * (1.0 - w1) + p1 * w1
                f.yaw[x] = y0 + (self.yaw[x] + sg * 12.0 + d * 24.0 * e - y0) * smooth(u, 0.0, 0.55)
            q = down
        self._stand(go, q, end, at)
        return end

    def _turning(self, s, i, j, at, own):
        """The foot turns on its ball with the hips."""
        f = self.feet[s]
        y0 = at[s][1]
        for q in range(i, min(j, self.n)):
            y = self.yaw[q] + own
            y0_ = y + wrap(y0 - y)
            w = smooth((q - i) * self.dt, 0.0, 0.06)
            f.pos[q], f.yaw[q] = at[s][0], y0_ + (y - y0_) * w
            f.pitch[q] = 12.0 * w
            at[s][1] = f.yaw[q]

    # -- asking the plan ---------------------------------------------------------------------------------------------------------
    def at(self, s, t):
        """Ball of the foot (x, z), heading, height, pitch, whether it swings."""
        x = min(max(t / self.dt, 0.0), self.n - 1.0)
        i = min(int(x), self.n - 2)
        f, u = self.feet[s], x - i
        p = f.pos[i] * (1 - u) + f.pos[i + 1] * u
        y = f.yaw[i] + (f.yaw[i + 1] - f.yaw[i]) * u if abs(f.yaw[i + 1] - f.yaw[i]) < 200 else f.yaw[i + 1]
        return p, y, f.lift[i] * (1 - u) + f.lift[i + 1] * u, f.pitch[i] * (1 - u) + f.pitch[i + 1] * u, bool(f.air[i] or f.air[i + 1])

    def end(self, t):
        """Where the feet stand at t, seen from the pelvis' place on the ground: the start of the clip that goes on from there."""
        i = min(self.n - 1, int(round(t / self.dt)))
        h = self.hip[i, [0, 2]]
        out = {}
        for s in "LR":
            f = self.feet[s]
            near = round(self.yaw[i] / 360.0) * 360.0
            out[s] = (float(f.pos[i, 0] - h[0]), float(f.pos[i, 1] - h[1]), float(f.yaw[i] - near))
        return out


def ankle_at(skel, k, ball, yaw, lift, pitch, s):
    """The foot's joint and axes for a ball of the foot at a place on the ground."""
    h = float(skel.gpos[f"foot_{s}"][1])
    Y = rot_y(math.radians(yaw))
    X = rot_x(math.radians(pitch))
    piv = v3(0, 0, BALL * k) if pitch >= 0 else v3(0, 0, HEEL * k)
    if pitch > 0:                           # (a boot does not bend at the ball: its tip would go into the ground)
        lift = lift + 0.62 * (TOE - BALL + 0.018) * math.sin(math.radians(pitch)) * k
    base = v3(ball[0], lift, ball[1]) - Y @ v3(0, 0, BALL * k)
    return base + Y @ (piv + X @ (v3(0, h, 0) - piv)), Y @ X


def bend(skel, local, G, P, s, A, Rf, pole, w):
    """Bends the leg so that the foot's joint is at A, the knee towards the pole."""
    th, sh, fo = f"thigh_{s}", f"shin_{s}", f"foot_{s}"
    H = P[th]
    l1, l2 = float(np.linalg.norm(skel.local(sh))), float(np.linalg.norm(skel.local(fo)))
    v = A - H
    far = float(np.linalg.norm(v))
    near = math.sqrt(l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * math.cos(math.radians(25.0)))         # (a knee bends no further than this)
    if far < near:                                      # the foot goes aside, not up or down
        flat = v3(v[0], 0.0, v[2])
        if np.linalg.norm(flat) < 0.02:
            flat = -v3(pole[0], 0.0, pole[2])
        v = normalize(flat) * math.sqrt(max(near * near - v[1] * v[1], 0.0)) + v3(0, v[1], 0)
        far = float(np.linalg.norm(v))
    d = min(max(far, near), (l1 + l2) * 0.9985)
    n = v / max(far, 1e-9)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    out = pole - n * float(pole @ n)
    out = normalize(out) if np.linalg.norm(out) > 1e-4 else normalize(np.cross(n, v3(1, 0, 0)))
    K = H + n * x + out * h
    y1, y2 = -normalize(K - H), -normalize(H + n * d - K)
    X = np.cross(out, n)                                # the axis of the knee
    G1 = np.column_stack([X, y1, np.cross(X, y1)])
    G2 = np.column_stack([X, y2, np.cross(X, y2)])
    want = {th: G[skel.parent[th]].T @ G1, sh: G1.T @ G2, fo: G2.T @ Rf}
    for b, M in want.items():
        local[b] = M if w >= 0.999 else quat_to_mat(slerp(mat_to_quat(local[b]), mat_to_quat(M), w))


def _even(x, loop, r=4, s=1.7):
    """Never below x, without its corners."""
    if not x.any():
        return x
    body = x[:-1] if loop else x
    m = min(r + 3, len(body) - 1) if loop else r + 3
    p = np.pad(body, m, mode="wrap" if loop else "edge")
    hi = np.array([p[max(0, i - 3):i + 4].max() for i in range(len(p))])
    g = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    y = np.convolve(np.pad(hi, r, mode="edge"), g / g.sum(), "valid")[m:m + len(body)]
    y = np.maximum(y, body)
    return np.r_[y, y[:1]] if loop else y


def from_game(model, anims):
    """Tells the clips of a fighter how the game moves them (the lunges in its attack table)."""
    import anim_check
    import moves
    table = anim_check.lunges(model)
    for an in anims:
        if getattr(an, "travel", None) is None and an.name in table and table[an.name][0]:
            an.travel = table[an.name]
    combo = sorted((a.name for a in anims if a.name.startswith("atk") and a.name[3:].isdigit()), key=lambda n: int(n[3:]))
    stand = next((a for a in anims if a.name == "idle"), None)
    if combo and hasattr(stand, "style") and not any(a.name == "idle_low" for a in anims):      # every fighter can be at the end of his strength
        import basics
        anims.append(basics.spent(stand.style))
    return moves.chain(anims, combo, anim_check.cancels(model))


def wanted(skel, an):
    """Whether this module has anything to do with the clip."""
    if getattr(an, "footwork", None) is False or getattr(an, "feet", None):
        return False
    if "thigh_L" not in skel.parent or "foot_L" not in skel.parent or skel.parent["hips"] is not None:      # (a rider's feet are in the stirrups)
        return False
    return not any(callable(getattr(fn, "stance", None)) and fn.stance(0.0) is not None for fn in an.overlays)


def apply(skel, frames, an):
    """New frames with the legs solved for feet that stand and step."""
    if not wanted(skel, an) or len(frames) < 3:
        return frames
    if getattr(an, "after", None) and getattr(an, "begin", None) is None:       # the next blow of a combo: the feet stand where the last one left them
        an.begin = _left(skel, *an.after)
    plan = an.plan = Plan(skel, frames, an).make()
    k, F = plan.k, len(frames)
    dt = plan.L / (F - 1)
    lim = plan.legs * 0.992
    # how firmly each foot follows the plan: not at all in the air; it lets go after the push-off and reaches for the ground before it lands
    hold = {}
    for s in "LR":
        fr = plan.free[s]
        g = np.ones(plan.n)
        i = 0
        while i < plan.n:
            if not fr[i]:
                i += 1
                continue
            j = i
            while j + 1 < plan.n and fr[j + 1]:
                j += 1
            for q in range(i, j + 1):
                off = 1.0 - smooth((q - i + 1) * plan.dt, 0.0, 0.07) if i > 0 else 0.0
                down = smooth((q - j - 1) * plan.dt, -0.13, 0.0) if j < plan.n - 1 else 0.0
                down *= smooth(plan.up[q], 0.25, 0.75) if q < j else 1.0         # (not while it is still head over heels)
                g[q] = max(off, down)
            i = j + 1
        hold[s] = np.interp(np.arange(F) * dt, plan.t, g)
    rows, drop = [], np.zeros(F)
    for i, (local, off) in enumerate(frames):
        t = i * dt
        G, P = legs_only(skel, local, off)
        w0 = np.interp(t, plan.t, plan.way[:, 0]), np.interp(t, plan.t, plan.way[:, 1])
        row = {}
        for s in "LR":
            w = float(hold[s][i])
            if w <= 0.0:
                continue
            ball, yaw, lift, pit, air = plan.at(s, t)
            ball = ball - np.array(w0)
            hip = P[f"thigh_{s}"]
            # a leg that is left behind comes up on its toes before the foot slips
            a, R = ankle_at(skel, k, ball, yaw, lift, pit, s)
            back = -float((ball - np.array([P["hips"][0], P["hips"][2]])) @ np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))])) / k
            if not air:
                pit = max(pit, 30.0 * smooth(back, 0.20, 0.62))
                a, R = ankle_at(skel, k, ball, yaw, lift, pit, s)
            if np.linalg.norm(a - hip) > lim:
                for q in np.arange(max(pit, 0.0) + 2.0, 64.0, 2.0) if back > -0.12 else ():      # (not the heel of the foot in front)
                    a, R = ankle_at(skel, k, ball, yaw, lift, q, s)
                    pit = q
                    if np.linalg.norm(a - hip) <= lim:
                        break
                d = a - hip
                far = float(np.linalg.norm(d))
                if far > lim:
                    flat = math.hypot(d[0], d[2])
                    need = -d[1] - math.sqrt(max(lim * lim - flat * flat, (0.35 * lim) ** 2)) if flat < lim else 0.3 * k
                    need = max(0.0, need)
                    drop[i] = max(drop[i], min(need, LOW * k) * w)
                    if need > LOW * k:                              # beyond that its toes drag over the ground
                        low = hip - v3(0, LOW * k, 0)
                        way = np.array([low[0] - a[0], low[2] - a[2]])
                        far = float(np.linalg.norm(way))
                        up = a[1] - low[1]
                        reach = math.sqrt(max(lim * lim - up * up, 0.0))
                        ball = ball + way * max(0.0, 1.0 - reach / max(far, 1e-6))
            row[s] = (ball, yaw, lift, pit, w)
        rows.append(row)
    drop = _even(drop, an.loop)
    out = []
    for i, (local, off) in enumerate(frames):
        if not rows[i]:
            out.append((local, off))
            continue
        local, off = dict(local), np.asarray(off, float) - v3(0, drop[i], 0)
        G, P = legs_only(skel, local, off)
        hy = yaw_of(G["hips"])
        for s, (ball, yaw, lift, pit, w) in rows[i].items():
            a, R = ankle_at(skel, k, ball, yaw, lift, pit, s)
            hip = P[f"thigh_{s}"]
            d = a - hip
            far = float(np.linalg.norm(d))
            if far > plan.legs * 0.9985:                                    # still too far: it drags on its toes
                a = hip + d * (plan.legs * 0.9985 / far)
            sg = 1.0 if s == "L" else -1.0
            q = math.radians(hy + 0.62 * max(-75.0, min(75.0, wrap(yaw - hy))) + sg * 9.0)
            bend(skel, local, G, P, s, a, R, v3(math.sin(q), 0.12, math.cos(q)), w)
        out.append((local, off))
    return above(skel, out, plan)


def _left(skel, an, t):
    """Where the feet of a clip are at t."""
    if getattr(an, "after", None) and getattr(an, "begin", None) is None:
        an.begin = _left(skel, *an.after)
    n = max(3, int(round(an.length * 30)) + 1)
    return Plan(skel, an.solve(skel, np.linspace(0, an.length, n)), an).make().end(t)


def above(skel, frames, plan):
    """A foot in the air does not go through the floor either."""
    k, F = plan.k, len(frames)
    out = []
    for i, (local, off) in enumerate(frames):
        t = i * plan.L / (F - 1)
        q = min(plan.n - 1, int(round(t / plan.dt)))
        if plan.up[q] > 0.55 and any(plan.free[s][q] for s in "LR"):
            local = dict(local)
            G, P = legs_only(skel, local, off)
            for s in "LR":
                f = f"foot_{s}"
                pts = [P[f] + G[f] @ v3(0, -plan.ankle_h, z * k) for z in (HEEL, TOE)]
                low = min(p[1] for p in pts)
                if low < 0.012 * k and plan.free[s][q]:
                    a = P[f] + v3(0, 0.012 * k - low, 0)
                    knee = P[f"shin_{s}"] - 0.5 * (P[f"thigh_{s}"] + P[f])
                    pole = normalize(knee) if np.linalg.norm(knee) > 0.02 else G["hips"][:, 2]
                    bend(skel, local, G, P, s, a, G[f], pole, 1.0)
        out.append((local, off))
    return out


def run(skel, frames, an, loco, feet):
    """A run or an easy walk: the feet go the way gen_characters.run_overlay has worked out for an upright pelvis, however the real one turns,
    leans and sways; close to one line, as people run. Returns new frames and the speed over the ground (metres a second)."""
    F = len(frames)
    dt = an.length / (F - 1)
    k = float(skel.gpos["thigh_L"][1]) / 0.925
    hx = abs(float(skel.gpos["thigh_L"][0] - skel.gpos["hips"][0]))
    walk = bool(getattr(getattr(loco, "inner", loco), "walk", False))
    narrow = getattr(loco, "narrow", 0.66 if walk else 0.52) * hx
    legs = (float(np.linalg.norm(skel.local("shin_L"))) + float(np.linalg.norm(skel.local("foot_L")))) * 0.992
    ident = {b: np.eye(3) for b in skel.names}
    # the plain model: a pelvis that only goes up and down
    model, corr, planted = [], [None] * F, []
    for i in range(F):
        L = dict(ident)
        swing = {}
        for s, (th, kn, an_, q) in loco.legs_at(i * dt).items():
            L[f"thigh_{s}"], L[f"shin_{s}"], L[f"foot_{s}"] = rot_x(math.radians(th)), rot_x(math.radians(kn)), rot_x(math.radians(an_))
            swing[s] = q
        pts = glb._foot_points(skel, L, v3(0, 0, 0), feet)
        G, P = legs_only(skel, L, v3(0, 0, 0))
        model.append((G, P, swing, pts))
        st = [f for f in (loco.stance(i * dt) or []) if f in feet]
        planted.append(st)
        if st:
            corr[i] = -min(float(pts[f][:, 1].min()) for f in st)
    known = [i for i in range(F) if corr[i] is not None]
    n = F - 1
    for i in range(F):
        if corr[i] is None:
            prev = [q for q in known if q < i]
            nxt = [q for q in known if q > i]
            a = prev[-1] if prev else known[-1] - n
            b = nxt[0] if nxt else known[0] + n
            w = (i - a) / (b - a)
            corr[i] = corr[a % n] * (1 - w) + corr[b % n] * w + loco.lift(i * dt)
    corr[-1] = corr[0]
    speeds = []
    for i in range(F - 1):
        for f in planted[i]:
            if f in planted[i + 1]:
                v = model[i][3][f]
                j = int(np.argmin(v[:, 1]))
                speeds.append(-(model[i + 1][3][f][j, 2] - v[j, 2]) / dt)
    speed = float(np.median(speeds)) if speeds else None
    # the real pelvis over those feet
    mean = float(np.mean([off[1] for _, off in frames[:-1]]))
    rows, drop = [], np.zeros(F)
    offs = []
    for i, (local, off) in enumerate(frames):
        off = np.array([off[0], corr[i] + 0.8 * (off[1] - mean), off[2]], float)
        G, P = legs_only(skel, local, off)
        Gm, Pm, swing, _ = model[i]
        row = {}
        for s, sg in (("L", 1.0), ("R", -1.0)):
            q = swing[s]
            A = Pm[f"foot_{s}"] + v3(0, corr[i], 0)
            A[0] = sg * (narrow + (0.030 if walk else 0.022) * k * math.sin(math.pi * q))
            A[1] += (0.026 if walk else 0.0) * k * math.sin(math.pi * q)
            out = 7.0 if walk else 4.0
            Rf = rot_y(math.radians(sg * out)) @ Gm[f"foot_{s}"]
            hip = P[f"thigh_{s}"]
            v = A - hip
            far = float(np.linalg.norm(v))
            if far > legs:
                if q <= 0.0:                                # on the ground: the hips come down to it
                    flat = math.hypot(v[0], v[2])
                    drop[i] = max(drop[i], -v[1] - math.sqrt(max(legs * legs - flat * flat, 0.04)))
                else:
                    A = hip + v * (legs / far)
            row[s] = (A, Rf)
        rows.append(row)
        offs.append(off)
    drop = _even(np.maximum(drop, 0.0), True)
    done = []
    for i, (local, _) in enumerate(frames):
        local = dict(local)
        off = offs[i] - v3(0, drop[i], 0)
        G, P = legs_only(skel, local, off)
        hy = yaw_of(G["hips"])
        for s, (A, Rf) in rows[i].items():
            q = math.radians(0.45 * hy + (5.0 if s == "L" else -5.0))
            bend(skel, local, G, P, s, A, Rf, v3(math.sin(q), 0.15, math.cos(q)), 1.0)
        done.append((local, off))
    return done, speed
