"""A long tool with a heavy head in both hands (Tomas' sledgehammer, August's fire axe). It is swung the way such tools are swung: the
left hand stays at the end of the haft, the right one goes up the haft towards the head to lift it and slides down again while the
blow falls. That slide is what shows how heavy the thing is.

A Haft is a Move (moves.py) with one channel more:

    grip    metres          where on the haft the right hand holds it: 0 its usual place, + towards the head
    earth   weight, height  1: the head of the tool lies on the ground (so far above it), however the hands move meanwhile

and `on` says where on the haft the left hand holds (seen from the right hand's usual place, whatever the right hand does). Whatever is
keyed, the head never goes deeper into the ground than it could strike.

    a.stuck = [(t0, t1)]    the head stays on the very spot where it is at t0: the haft turns about it, the right hand slides along it
"""
import copy
import math

import numpy as np

import clearance
import glb
import moves
from basics import jolt, live
from glb import Anim, Track, align, mat_to_quat, normalize, quat_to_mat, slerp, v3
from moves import Fall, Gait, Move, Rise, smooth


def turned(aim, near):
    """The same direction written so that the way from `near` is the shorter one: every direction has two pairs of angles."""
    best = None
    for y, p, r in ((aim[0], aim[1], aim[2]), (aim[0] + 180.0, 180.0 - aim[1], aim[2] + 180.0)):
        q = (y - 360.0 * round((y - near[0]) / 360.0), p - 360.0 * round((p - near[1]) / 360.0), r)
        d = abs(q[0] - near[0]) + abs(q[1] - near[1])
        if best is None or d < best[0]:
            best = d, q
    return best[1]


class Tool:
    """The measures of a tool (a figure of 1.85 m): how far its head is from the right hand's usual place, half the size of the head
    (across the haft, along the blow, along the haft), where the haft ends behind the hand and how thick it is, how deep a blow goes in."""

    def __init__(self, head, size, end, thick, bite=0.03):
        self.head, self.size, self.end, self.thick, self.bite = head, np.array(size, float), end, thick, bite

    def below(self, G):
        """How far the lowest point of the head is below its middle, for a tool turned like G."""
        return float(np.abs(G[1]) @ self.size)


def _clear(skel, frames, an, body, hidden=None):
    """clearance.apply for the clips of this file: the tool has a head as thick as it is; one that is let go of keeps out of nobody's way."""
    tool = getattr(an, "tool", None)
    if hasattr(an, "settle"):                           # what the hands do once the legs are done
        frames = an.settle(skel, frames, np.linspace(0.0, an.length, len(frames)))
    if tool is None or body is None:
        return clearance.apply(skel, frames, an, body, hidden)
    k, slide = body.k, getattr(skel, "slide", None)
    body = copy.copy(body)
    rows = np.array(body.held["weapon"])
    rows = rows[rows[:, 2] > (tool.end + 0.12) * k]     # (the last of the haft may touch his apron)
    on = np.abs(rows[:, 2] - tool.head * k) < tool.size[2] * k
    rows[on, 3] = np.maximum(rows[on, 3], 0.9 * tool.size[0] * k)
    body.held = {**{b: h for b, h in body.held.items() if b != "weapon"}, **({} if getattr(an, "lost", ()) else {"weapon": rows})}
    skel.slide = 0.30 * k                               # (both hands may be near the end of the haft: the left one has little room to slide)
    try:
        out = clearance.apply(skel, frames, an, body, hidden)
    finally:
        skel.slide = slide
    firm = getattr(an, "firm", None)                    # a left hand that is at something and has to stay there
    if firm is None:
        return out
    T, new = np.linspace(0.0, an.length, len(frames)), []
    for t, (A, a), (B, b) in zip(T, frames, out):
        w = firm(float(t))
        new.append((B, b) if w <= 0.0 else ({**B, **{c: quat_to_mat(slerp(mat_to_quat(B[c]), mat_to_quat(A[c]), w)) for c in moves.ARM_L}}, b))
    return new


class _Left:
    """How the last blow left him, for the one that goes on from there."""

    def __init__(self, c):
        self.c = c

    def leaves(self, sk, t):
        return dict(self.c)


class _Thumbs(moves._Arm):
    """Both thumbs point to the head of the tool, always: a hand that may close round the haft either way changes its grip in the middle
    of a swing."""

    def __call__(self, L, G, P, s, target, how, pole, w=1.0):
        if how is not None and how[0] == "shaft":
            how = (how[0], how[1], False)
        return super().__call__(L, G, P, s, target, how, pole, w)


def elbow(n, side, shaft=None):
    """Which way the elbow of an arm points that reaches along n (seen from the chest; side: 1 the left arm). It turns with the arm: down
    and a little out for hands in front, ahead when they are over the head, back when the arm hangs - and never jumps to the other side.
    shaft: what the hand holds: the elbow goes aside, so that the fist lies across it (out to the side for a haft that stands upright)."""
    e = align(v3(0, 0, 1), n) @ v3(0.38 * side, -0.92, 0.0)
    return e if shaft is None else e - shaft * (0.85 * float(e @ shaft))


class _Hands:
    """What both kinds of clips below do: the right hand slides on the haft, the elbows turn with the arms."""

    clear = staticmethod(_clear)

    def _from_pose(self, sk, pose, near):
        c = super()._from_pose(sk, pose, near)
        c["grip"] = c["earth"] = (0.0, 0.0, 0.0)
        return c

    def _rows(self, c):
        """The keys as Move wants them. c: how the last blow left him (or nothing). The right hand stays where it is on the haft until a key
        says otherwise; short=1 beside an aim: the tool gets there by the short way, even if the angles asked for lie the other way round."""
        grip, aim, down = (c or {}).get("grip", 0.0), (c or {}).get("aim"), (c or {}).get("earth", 0.0) > 0
        rows, last = [], 0.0
        for t, e, ch in sorted(self.rows, key=lambda r: r[0]):
            ch = dict(ch)
            if "pose" in ch:
                grip, aim = 0.0, None
            elif "r" in ch:
                ch.setdefault("grip", grip)
                ch.setdefault("earth", (0.0, 0.0))
            grip = ch.get("grip", grip)
            if "earth" in ch:                           # on the ground from this key on, not already on the way to it; off it at once
                on = ch["earth"][0] > 0
                if on != down and t - last > 0.05:
                    rows.append((t - 0.02 if on else last + 0.04, "lin", {"earth": (0.0, 0.0), **({"legs": ch["legs"]} if "legs" in ch else {})}))
                down, last = on, t
            if "aim" in ch:
                now = tuple(ch["aim"])
                if ch.pop("short", 0) and aim is not None:
                    roll = aim[2] if len(aim) > 2 else 0.0
                    q = turned(now[:2] + (0.0,), aim)
                    if q[2]:                            # it comes in as q and goes on as asked: the same direction, half a turn of the haft
                        end = now[2] if len(now) > 2 else roll + 180.0
                        q = q[:2] + (end - 180.0 * (1 if abs(end - 180.0 - roll) <= abs(end + 180.0 - roll) else -1),)
                        rows.append((t - 0.0005, e, {"aim": q, **({"legs": ch["legs"]} if "legs" in ch else {})}))
                        ch["aim"] = now = now[:2] + (end,)
                aim = now if len(now) > 2 or aim is None else now + tuple(aim[2:])
            rows.append((t, e, ch))
        return rows

    def _tracks(self, sk):
        keep, own, c = self.after, self.rows, None
        if keep is not None:                            # the tool goes on from the last blow by the short way
            c = keep[0].leaves(sk, keep[1])
            c = {"grip": (0.0, 0.0, 0.0), "earth": (0.0, 0.0, 0.0), **c}
            first = next((r[2]["aim"] for r in sorted(own, key=lambda r: r[0]) if "aim" in r[2]), None)
            if first is not None:
                c["aim"] = turned(c["aim"], first)
            self.after = (_Left(c), keep[1])
            c = {"grip": c["grip"][0], "aim": c["aim"], "earth": c["earth"][0]}
        self.rows = self._rows(c)
        try:
            tr = super()._tracks(sk)
        finally:
            self.after, self.rows = keep, own
        for c in ("elR", "elL"):
            if c not in tr:
                tr[c] = Track([(0.0, (0.0, 0.0, 0.0), "smooth"), (self.length, (0.0, 0.0, 0.0), "smooth")])
        return tr

    def _at(self, n, t):
        """A channel as it is keyed (without what sways on top of it)."""
        tr = self._tr.get(n)
        return np.array(Anim.sample(tr, t % self.length if self.loop else min(max(t, 0.0), self.length)), float) if tr else np.zeros(3)

    def _elbow(self, c, side):
        """The channel of an elbow, worked out from where its hand is going to be, as far as no key says where it points (0, 0, 0: none)."""
        place = lambda q: v3(math.sin(math.radians(q[0])) * q[1], q[2], math.cos(math.radians(q[0])) * q[1])

        def fn(t):
            keyed = float(np.linalg.norm(self._at(c, t)))
            if keyed >= 1.0:
                return (0.0, 0.0, 0.0)
            hand, w = place(self._at("r", t)), 1.0
            y, p, _ = self._at("aim", t)
            shaft = moves.turn_of(y, p)[:, 2]
            if side > 0:
                on = self._at("on", t)
                w = min(1.0, max(0.0, on[0]))
                hand = (hand + shaft * (on[1] - self._grip(t))) * w + place(self._at("l", t)) * (1.0 - w)
            C = moves.turn_of(*self._at("che", t)).T
            n = C @ hand - v3(0.222 * side, 0, 0)
            e = elbow(normalize(n), side, C @ shaft * math.sqrt(w)) if np.linalg.norm(n) > 1e-3 else v3(0.4 * side, -1.0, 0.0)
            return e * (1.0 - keyed)
        return fn

    def _grip(self, t):
        return float(self._at("grip", t)[0]) + (float(np.interp(t, *self._slip)) if self._slip is not None else 0.0)

    def _solved(self, sk, times, tip=None):
        """Move.solve with the hand that slides, the thumbs, the elbows; tip: fn(t), what is added to the aim (yaw, pitch)."""
        old, self.extra = self.extra, list(self.extra) + [("on", lambda t: (0.0, -self._grip(t), 0.0)), ("elR", self._elbow("elR", -1)), ("elL", self._elbow("elL", 1))]
        if tip is not None:
            self.extra.append(("aim", lambda t: (*tip(t), 0.0)))
        arm, moves._Arm = moves._Arm, _Thumbs
        try:
            return super().solve(sk, times)
        finally:
            self.extra, moves._Arm = old, arm

    @property
    def tool(self):
        return getattr(self.style, "tool", None)

    _slip = None
    stuck, slides = (), (-0.24, 0.62)       # (slides: how far along the haft the right hand goes to keep the head on its spot)

    def solve(self, sk, times):
        k = float(sk.gpos["head"][1]) / 1.57
        T, tool = np.asarray(times, float), self.tool
        self._slip = None
        frames = self._solved(sk, times)
        yaw, pitch = np.zeros(len(T)), np.zeros(len(T))
        tip = lambda t: (float(np.interp(t, T, yaw)), float(np.interp(t, T, pitch)))
        if tool is not None:
            for _ in range(2):                          # (the hands come after the tool, so once more)
                more = self._to_earth(sk, frames, T, k)
                if np.abs(more).max() < 0.1:
                    break
                pitch += more
                frames = self._solved(sk, times, tip)
            if self.stuck and len(T) > 1:
                dy, dp, slip = self._held_fast(sk, frames, T, k)
                yaw, pitch = yaw + dy, pitch + dp
                self._slip = T, slip
                frames = self._solved(sk, times, tip)
        for (L, _), t in zip(frames, times):
            L["at:weapon"] = sk.local("weapon") - L["weapon"][:, 2] * (self._grip(float(t)) * k)
        return frames

    def _to_earth(self, sk, frames, T, k):
        """By how much more the tool has to point down for its head to lie on the ground (where `earth` asks for it) and not in it."""
        tool, more = self.tool, np.zeros(len(T))
        for i, (L, off) in enumerate(frames):
            G, P = moves._pose(sk, L, off)
            Gw, y = G["weapon"], float(P["weapon"][1]) / k
            far = tool.head - self._grip(T[i])
            now = y + Gw[1, 2] * far - tool.below(Gw)               # the lowest point of the head above the ground
            w, high, _ = self._at("earth", T[i])
            want = now + w * (high - now) if w > 0.0 else now
            want = max(want, -tool.bite)
            if abs(want - now) > 1e-3:
                d = [math.asin(max(-0.98, min(0.98, float(q)))) for q in (-Gw[1, 2], -Gw[1, 2] - (want - now) / far)]
                more[i] = math.degrees(d[1] - d[0]) * (1.0 if math.cos(math.radians(float(self._at("aim", T[i])[1]))) >= 0 else -1.0)
        return more

    def _held_fast(self, sk, frames, T, k):
        """(yaw, pitch, grip) to be added so that the head stays where it is stuck, however the hands and the game move."""
        import footwork
        way, head = footwork.travel_fn(self), self.tool.head
        dy, dp, slip = np.zeros(len(T)), np.zeros(len(T)), np.zeros(len(T))
        gp = [moves._pose(sk, L, off) for L, off in frames]
        spot = lambda i: gp[i][1]["weapon"] + gp[i][0]["weapon"][:, 2] * (head - self._grip(T[i])) * k
        go = lambda t: v3(way(t)[0], 0.0, way(t)[1])
        for t0, t1 in self.stuck:
            i0 = min(int(np.searchsorted(T, t0 - 1e-6)), len(T) - 1)
            at = spot(i0) + go(T[i0])
            for i in range(i0, len(T)):
                if T[i] > t1 + 0.08:
                    break
                w = 1.0 - smooth(T[i], t1, t1 + 0.08)
                P, Gw = gp[i][1], gp[i][0]["weapon"]
                v = at - go(T[i]) - P["weapon"]
                n = float(np.linalg.norm(v))
                d, now = v / n, Gw[:, 2]
                turn = float(self._at("turn", T[i])[0])
                y, p, _ = self._at("aim", T[i])
                a = turned((math.degrees(math.atan2(d[0], d[2])) - turn, math.degrees(math.asin(max(-1.0, min(1.0, -d[1])))), 0.0), (y, p, 0.0))
                b = turned((math.degrees(math.atan2(now[0], now[2])) - turn, math.degrees(math.asin(max(-1.0, min(1.0, -now[1])))), 0.0), (y, p, 0.0))
                dy[i], dp[i] = (a[0] - b[0]) * w, (a[1] - b[1]) * w
                slip[i] = (max(self.slides[0], min(self.slides[1], head - n / k)) - self._grip(T[i])) * w
        return dy, dp, slip


class Haft(_Hands, Move):
    """A blow (or anything else) keyed like a Move."""


class HaftGait(_Hands, Gait):
    """Steps with the tool in both hands."""


def guarded(st, G, speed=2.6, give=1.0, T=0.46):
    """basics.guarded for a guard keyed in channels: the haft between him and them, both hands far apart on it. give: how far the arms give."""
    A = []
    a = Haft("guard", 2.0, st, loop=True)
    a.k(0.0, **G)
    a.soft = False
    A.append(live(a, 2.0, breath=1.0, look=0.0, sway=0.4, grip=0.4))
    for n, way in (("guard_f", (0, 1)), ("guard_b", (0, -1)), ("guard_l", (1, 0)), ("guard_r", (-1, 0))):
        a = HaftGait(n, st, (way[0] * speed, way[1] * speed), T=T, duty=0.54, stand=(0.46, 0.36), lift=0.05, bob=0.016, twist=3.0, carry=0.5)
        a.k(0.0, **G)
        A.append(a)
    a = Haft("guard_hit", 0.35, st)
    a.k(0.0, **G)
    a.soft = False
    for ch, amp, t1, t2 in (("pel", (0.0, -0.08, -0.13), 0.075, 0.34), ("hip", (-3.0, -4.0, 0.0), 0.07, 0.33), ("che", (-4.0, -11.0, 0.0), 0.06, 0.32),
                            ("look", (0.0, -9.0, 0.0), 0.06, 0.30), ("r", (0.0, -0.12, 0.02), 0.045, 0.30), ("aim", (3.0, -7.0, 0.0), 0.05, 0.32)):
        a.extra.append((ch, jolt(tuple(x * give for x in amp), 0.0, t1, t2)))
    A.append(a)
    return A


# --- falling with it ------------------------------------------------------------------------------------------------------------------

def _bulk(sk, G, P, k):
    """The body as balls (place, radius) for something that falls beside it or across it."""
    out = [(P["hips"] + G["hips"] @ v3(0, -0.02, 0) * k, 0.175 * k), (P["spine"] + G["spine"] @ v3(0, 0.05, 0) * k, 0.185 * k), (P["chest"] + G["chest"] @ v3(0, 0.08, 0) * k, 0.20 * k),
           (P["head"] + G["head"] @ v3(0, 0.10, 0.01) * k, 0.125 * k)]
    for s in "LR":
        for a, b, r in ((f"thigh_{s}", f"shin_{s}", 0.085), (f"shin_{s}", f"foot_{s}", 0.065)):
            out += [(P[a] + (P[b] - P[a]) * u, r * k) for u in (0.15, 0.4, 0.65, 0.9)]
    return np.array([c for c, _ in out]), np.array([r for _, r in out])


def _close(sk, L, G, P, R):
    """Puts the right hand on, turned like R; half of the turn about the forearm goes into the forearm. Returns where the palm is then."""
    f = normalize(P["hand_R"] - P["forearm_R"])
    e = G["forearm_R"].T @ align(-R[:, 1], f) @ R
    R = glb._set_hand(sk, L, G, "R", R, math.atan2(e[0, 2] - e[2, 0], e[0, 0] + e[2, 2]))
    return P["hand_R"] - R[:, 1] * sk.grip


class _Fist:
    """A right hand that holds on to a haft while arm and haft go their own ways: it turns with the haft, and round it towards where a wrist
    likes to be, but never from one moment to the next."""

    def __init__(self, step=9.0):
        self.R, self.step = None, math.radians(step)

    def __call__(self, sk, G, P, d):
        f = normalize(P["hand_R"] - P["forearm_R"])
        want, _ = glb._hand_on(f, d, G["forearm_R"])
        if self.R is None:
            self.R = want
            return want
        R = align(self.R[:, 2], d) @ self.R
        q = R.T @ align(want[:, 2], d) @ want
        a = math.atan2(q[1, 0] - q[0, 1], q[0, 0] + q[1, 1])
        self.R = R @ glb.rot_z(max(-self.step, min(self.step, a)))
        return self.R


def _shoved(v, by, most=0.8):
    """The speed of something his body shoves aside: away from him with `most` metres a second at best, it is not flung away."""
    n = float(np.linalg.norm(by))
    if n < 1e-6:
        return v
    by = by / n
    return v + by * max(0.0, min(n, most) - float(v @ by))


class HaftFall(Fall):
    """A fall with a tool like this in the fist. The iron falls by itself: it swings round the hand that holds it, strikes the ground, jumps
    a little and lies there; let go (`drop`), it falls beside him.

    For a long shaft (moves_strahl.py): `slip(t)` says how far along it the hand has slid from its usual place by then (+ to the head),
    and with `long` the end behind his hand keeps out of him too."""

    clear, bulk = staticmethod(_clear), staticmethod(_bulk)
    slip, long = None, False

    def __init__(self, name, clip, st, g=9.81, way=None, **kw):
        super().__init__(name, clip, st.stance, **kw)
        self.tool, self.g, self.way = st.tool, g, way          # way: where the tool points at the start (else as in the stance)

    def solve(self, sk, times):
        k = float(sk.gpos["head"][1]) / 1.57
        n = 2 * int(round(30 * self.length))
        way = self._way(sk, np.linspace(0.0, self.length, n + 1), k)       # worked out the same whatever times are asked for
        mix = lambda A, B, u: quat_to_mat(slerp(mat_to_quat(A), mat_to_quat(B), u))
        out = []
        for (L, off), t in zip(super().solve(sk, times), times):
            x = min(max(float(t) / self.length, 0.0), 1.0) * n
            i = min(int(x), n - 1)
            (A, a, _, Q), (B, b, held, S) = way[i], way[i + 1]
            L = {c: q for c, q in L.items() if c != "at:weapon"}
            G, P = moves._pose(sk, L, off)
            if held:
                _close(sk, L, G, P, mix(Q, S, x - i))
                G, P = moves._pose(sk, L, off)
                L["at:weapon"] = np.array(sk.local("weapon"))
                if self.slip:
                    L["at:weapon"] = L["at:weapon"] - (G["hand_R"].T @ mix(A, B, x - i))[:, 2] * (self.slip(float(t)) * k)
            else:
                L["at:weapon"] = G["hand_R"].T @ (a * (1 - x + i) + b * (x - i) - P["hand_R"])
            L["weapon"] = G["hand_R"].T @ mix(A, B, x - i)
            out.append((L, off))
        return out

    def _way(self, sk, grid, k):
        """What the tool does: [(its axes, the place of its grip, in the hand?, the axes of the hand)] on an even grid of times."""
        frames = [({b: M for b, M in L.items() if b != "at:weapon"}, off) for L, off in super().solve(sk, grid)]
        gp = [moves._pose(sk, L, off) for L, off in frames]
        palm = [P["hand_R"] - G["hand_R"][:, 1] * sk.grip for G, P in gp]
        D = self.tool.head * k
        for last in (False, False, True):               # (the hand turns with the haft, and that moves the palm)
            way, fist, out, new = self._iron(palm, gp, gp[0][0]["weapon"], grid, k, sk), _Fist(), [], []
            for (L, off), (G, P), (M, at, held), p in zip(frames, gp, way, palm):
                R = G["hand_R"]
                if held:
                    head, R = at + M[:, 2] * D, fist(sk, G, P, M[:, 2])
                    p = _close(sk, dict(L), dict(G), P, R)
                    if last:                            # the head is where it fell, the haft runs from there to the hand
                        for _ in range(3):
                            M = align(M[:, 2], normalize(head - p)) @ M
                            p = _close(sk, dict(L), dict(G), P, align(R[:, 2], M[:, 2]) @ R)
                        R = align(R[:, 2], M[:, 2]) @ R
                new.append(p)
                out.append((M, at, held, R))
            palm = new
        return out

    def _iron(self, palm, gp, first, times, k, sk):
        """[(axes of the tool, place of its grip, in the hand?)] for the frames."""
        T, D, E = self.tool, self.tool.head * k, -self.tool.end * k
        g = 0.0
        sub = 8
        dt = float(times[1] - times[0])
        h = dt / sub
        if self.way is not None:
            first = align(first[:, 2], normalize(v3(self.way))) @ first
        d = first[:, 2].copy()
        x = palm[0] + d * D
        low = lambda d: (abs(d[1]) * T.size[2] + math.sqrt(max(0.0, 1.0 - d[1] * d[1])) * T.size[0]) * k        # (it lies on its side)
        x[1] = max(x[1], low(d))
        v = (palm[1] - palm[0]) / dt
        b, vb = palm[0] - d * E, v.copy()
        M = first.copy()
        bulk = [self.bulk(sk, G, P, k) for G, P in gp]
        held, out = True, [(M.copy(), palm[0].copy(), True)]
        for i in range(1, len(times)):
            for q in range(sub):
                u = (q + 1) / sub
                t = float(times[i - 1]) + dt * u
                p = palm[i - 1] * (1 - u) + palm[i] * u
                C, R = bulk[i - 1][0] * (1 - u) + bulk[i][0] * u, bulk[i][1]
                if held and self.slip:
                    g = self.slip(t) * k
                    D, E = T.head * k - g, g - T.end * k
                if held and self.drop is not None and t > self.drop:
                    held = False
                    b, vb = p - d * E, (palm[i] - palm[i - 1]) / dt
                    v, vb = (q * min(1.0, 2.5 / max(float(np.linalg.norm(q)), 1e-6)) for q in (v, vb))      # (it drops, nobody throws it)
                x0, b0, px, pb = x.copy(), b.copy(), np.zeros(3), np.zeros(3)
                v = v * (1.0 - 0.6 * h) - v3(0, self.g * k * h, 0)
                vb = vb * (1.0 - 0.6 * h) - v3(0, self.g * k * h, 0)
                x, b = x + v * h, b + vb * h
                on = False
                for _ in range(6):
                    d = normalize(x - (p if held else b))
                    if held:
                        x = p + d * D
                        b = p - d * E
                        if b[1] < T.thick * k and x[1] > low(d) + 1e-4:       # its other end is on the ground
                            y = min(0.95, max(-0.95, (p[1] - T.thick * k) / E, (low(d) - p[1]) / D))
                            flat = math.hypot(d[0], d[2])
                            s = math.sqrt(1.0 - y * y) / max(flat, 1e-6)
                            d = v3(d[0] * s, y, d[2] * s)
                            x = p + d * D
                    else:
                        gap = float(np.linalg.norm(x - b)) - (D + E)       # the head weighs most of it
                        x, b = x - d * gap * 0.12, b + d * gap * 0.88
                        b[1] = max(b[1], T.thick * k)
                    o = p if held else b
                    for s in np.linspace(0.30 if held else 0.1, 1.0, 9):       # not through his own body
                        c = o + (x - o) * s
                        r = T.size[0] * k if s > 0.95 else T.thick * k
                        w = c - C
                        n = np.linalg.norm(w, axis=1)
                        deep = R + r - n
                        j = int(deep.argmax())
                        if deep[j] > 0:
                            push = w[j] / max(n[j], 1e-6) * deep[j] * 0.6
                            q = push * min(1.0 / s, 2.5) * (1.0 if held else s)
                            x, px = x + q, px + q
                            if not held:
                                q = push * (1.0 - s)
                                b, pb = b + q, pb + q
                    for s in np.linspace(0.25, 1.0, 7) if held and self.long else ():      # nor the end behind his hand: it turns about the fist
                        w = p - d * E * s - C
                        n = np.linalg.norm(w, axis=1)
                        deep = R + T.thick * k - n
                        j = int(deep.argmax())
                        if deep[j] > 0:
                            q = w[j] / max(n[j], 1e-6) * deep[j] * 0.6
                            q = (d * float(q @ d) - q) * min(D / (E * s), 2.5)
                            x, px = x + q, px + q
                    if x[1] < low(d):
                        x[1], on = low(d), True
                v, was = _shoved((x - x0 - px) / h, px / h), v
                vb = _shoved((b - b0 - pb) / h, pb / h)
                if on:                                          # it strikes the ground, jumps a little, scrapes to a halt
                    if was[1] < -1.2:
                        v[1] = -0.22 * was[1]
                    v[[0, 2]] *= max(0.0, 1.0 - 14.0 * h)
                if b[1] < T.thick * k + 1e-3:
                    vb[[0, 2]] *= max(0.0, 1.0 - 14.0 * h)
                s = float(np.linalg.norm(v))
                v *= min(1.0, 14.0 * k / max(s, 1e-6))
                # it rolls over until it lies on its side
                M = align(M[:, 2], d) @ M
                a = math.atan2(float(M[1, 1]), float(M[1, 0]))
                a = (a + math.pi / 2) % math.pi - math.pi / 2
                M = M @ glb.rot_z(a * (1.0 - math.exp(-h * (16.0 if on else 3.0))) * (1.0 - d[1] * d[1]))
            o = palm[i] - d * g if held else b + d * (E - g)
            out.append((M.copy(), np.array(o, float), held))
        return out


class HaftRise(Rise):
    """Getting up with the tool for a crutch: its head stays where it lies until he is on his feet, then he takes it up. fell: what else is
    said about the fall he gets up from (of a HaftFall): the tool has to lie where it left it."""

    clear, slide = staticmethod(_clear), (-0.20, 0.55)      # (slide: how far along the haft the hand may go,
    slid = 0.0                                              #  slid: how far it had gone when he lay there, see HaftFall.slip)

    def __init__(self, name, clip, st, rows, length, lift=(0.52, 0.94), mirror=False, fell=None):
        super().__init__(name, clip, st.stance, rows, length, mirror)
        self.st, self.lift, self.tool, self.fell = st, lift, st.tool, dict(fell or {})

    def solve(self, sk, times):
        st, fell = self.st, self.fell

        class End(HaftFall):
            def __init__(self, name, clip, stance, mirror=False, **kw):
                super().__init__(name, clip, st, mirror=mirror, **fell)
        old, moves.Fall = moves.Fall, End
        try:
            return super().solve(sk, times)
        finally:
            moves.Fall = old

    def settle(self, sk, frames, times):
        k, T = float(sk.gpos["head"][1]) / 1.57, self.tool
        G, P = moves._pose(sk, *frames[0])
        M0 = G["weapon"]
        lies = P["weapon"] + M0[:, 2] * (T.head - self.slid) * k    # here is its head
        a, b = (q * self.length for q in self.lift)
        fist = _Fist(step=9.0 * 60.0 * self.length / max(1, len(frames) - 1))
        fist.R = G["hand_R"]
        out = []
        for (L, off), t in zip(frames, times):
            L = dict(L)
            G, P = moves._pose(sk, L, off)
            end = G["weapon"]                                       # where the poses want it: at last, on his shoulder
            palm = P["hand_R"] - G["hand_R"][:, 1] * sk.grip
            w = smooth(float(t), a, b)
            was = fist.R
            for _ in range(3):
                d = normalize(lies - palm)
                head = lies + v3(0, (abs(d[1]) * T.size[2] + math.sqrt(1.0 - d[1] * d[1]) * T.size[0]) * k - lies[1], 0) * smooth(float(t), 0.0, 0.12)
                d = normalize(head - palm)
                grip = T.head * k - float(np.linalg.norm(head - palm))       # the hand slides along the haft
                grip = max(self.slide[0] * k, min(self.slide[1] * k, grip)) * (1.0 - w)
                M = align(M0[:, 2], d) @ M0
                if w > 0.0:                                         # over the front, not through him
                    up = normalize(v3(d[0] * 0.5, 1.2, d[2] * 0.5 + 0.35))
                    z = normalize(d * (1 - w) ** 2 + up * 2.2 * w * (1 - w) + end[:, 2] * w ** 2)
                    M = align(end[:, 2], z) @ end if w > 0.5 else align(M0[:, 2], z) @ M0
                fist.R = was
                R = fist(sk, G, P, M[:, 2])
                palm = _close(sk, dict(L), dict(G), P, R)
            if w < 1.0:
                _close(sk, L, G, P, R)
                G, P = moves._pose(sk, L, off)
                L["weapon"] = G["hand_R"].T @ M
            L["at:weapon"] = sk.local("weapon") - L["weapon"][:, 2] * grip
            out.append((L, off))
        return out


def falls(st, rise=0.8, down=0.65, weapon_gone=0.45):
    """basics.falls with the tool in the fist. down: how long the game counts a knockdown (from then on until he gets up)."""
    import moves_soldiers as R
    how = {"knockdown": {}, "land": dict(blend=0.0), "knockdown_f": {}, "land_f": dict(blend=0.0, way=(-0.35, 0.25, -0.9))}
    A = [HaftFall(n, n, st, **kw) for n, kw in how.items()]
    for a in A:
        if a.name.startswith("knockdown"):
            a.tail, a.length = a.length - down, down
    A.append(HaftFall("air", "air", st, g=0.0))
    for n, clip, up in (("getup", "knockdown", R.SIT_UP), ("getup_land", "land", R.SIT_UP), ("getup_f", "knockdown_f", R.PUSH_UP), ("getup_land_f", "land_f", R.PUSH_UP)):
        A.append(HaftRise(n, clip, st, [(rise * 0.34, up), (rise * 0.66, R.SQUAT)], rise, fell=how[clip]))
    A.append(HaftFall("death", "death_knees", st, drop=weapon_gone))
    return A
