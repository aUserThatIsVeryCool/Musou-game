"""A long tool with a heavy head in both hands (Tomas' sledgehammer, August's fire axe). It is swung the way such tools are swung: the
left hand stays at the end of the haft, the right one goes up the haft towards the head to lift it and slides down again while the
blow falls. That slide is what shows how heavy the thing is.

A Haft is a Move (moves.py) with one channel more:

    grip    metres          where on the haft the right hand holds it: 0 its usual place, + towards the head
    earth   weight, height  1: the head of the tool lies on the ground (so far above it), however the hands move meanwhile

and `on` says where on the haft the left hand holds (seen from the right hand's usual place, whatever the right hand does). Whatever is
keyed, the head never goes deeper into the ground than it could strike."""
import copy
import math

import numpy as np

import clearance
import moves
from basics import jolt, live
from glb import Anim, Track, align, normalize, v3
from moves import Gait, Move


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


_aside = clearance.apply


def _apply(skel, frames, an, body, hidden=None):
    """clearance.apply looks for the tool where the hand usually holds it. For the clips of this file it is shown where the hand really
    has it on the haft, with a head as thick as it is; one that is let go of keeps out of nobody's way."""
    tool = getattr(an, "tool", None)
    if tool is None or body is None:
        return _aside(skel, frames, an, body, hidden)
    k, pose, slide = body.k, clearance._pose, getattr(skel, "slide", None)
    body = copy.copy(body)
    rows = np.array(body.held["weapon"])
    rows = rows[rows[:, 2] > (tool.end + 0.12) * k]     # (the last of the haft may touch his apron)
    on = np.abs(rows[:, 2] - tool.head * k) < tool.size[2] * k
    rows[on, 3] = np.maximum(rows[on, 3], 0.9 * tool.size[0] * k)
    body.held = {**{b: h for b, h in body.held.items() if b != "weapon"}, **({} if getattr(an, "lost", ()) else {"weapon": rows})}

    def real(sk, local, off):
        G, P = pose(sk, local, off)
        if "at:weapon" in local:
            P["weapon"] = P["hand_R"] + G["hand_R"] @ local["at:weapon"]
        return G, P
    clearance._pose, skel.slide = real, 0.30 * k        # (both hands may be near the end of the haft: the left one has little room to slide)
    try:
        return _aside(skel, frames, an, body, hidden)
    finally:
        clearance._pose, skel.slide = pose, slide


clearance.apply = _apply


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
        self._own = [c for c in ("elR", "elL") if c not in tr]      # elbows nobody has asked for anything
        for c in self._own:
            tr[c] = Track([(0.0, (0.0, 0.0, 0.0), "smooth"), (self.length, (0.0, 0.0, 0.0), "smooth")])
        return tr

    def _at(self, n, t):
        """A channel as it is keyed (without what sways on top of it)."""
        tr = self._tr.get(n)
        return np.array(Anim.sample(tr, t % self.length if self.loop else min(max(t, 0.0), self.length)), float) if tr else np.zeros(3)

    def _elbow(self, c, side):
        """The channel of an elbow, worked out from where its hand is going to be."""
        place = lambda q: v3(math.sin(math.radians(q[0])) * q[1], q[2], math.cos(math.radians(q[0])) * q[1])

        def fn(t):
            if c not in self._own:
                return (0.0, 0.0, 0.0)
            hand, w = place(self._at("r", t)), 1.0
            y, p, _ = self._at("aim", t)
            shaft = moves.turn_of(y, p)[:, 2]
            if side > 0:
                on = self._at("on", t)
                w = min(1.0, max(0.0, on[0]))
                hand = (hand + shaft * (on[1] - self._at("grip", t)[0])) * w + place(self._at("l", t)) * (1.0 - w)
            C = moves.turn_of(*self._at("che", t)).T
            n = C @ hand - v3(0.222 * side, 0, 0)
            return elbow(normalize(n), side, C @ shaft * math.sqrt(w)) if np.linalg.norm(n) > 1e-3 else (0.4 * side, -1.0, 0.0)
        return fn

    def _solved(self, sk, times, tip=None):
        """Move.solve with the hand that slides, the thumbs, the elbows; tip: fn(t), by how much more the tool points down."""
        old, self.extra = self.extra, list(self.extra) + [("on", lambda t: (0.0, -float(self._at("grip", t)[0]), 0.0)), ("elR", self._elbow("elR", -1)), ("elL", self._elbow("elL", 1))]
        if tip is not None:
            self.extra.append(("aim", lambda t: (0.0, tip(t), 0.0)))
        arm, moves._Arm = moves._Arm, _Thumbs
        try:
            return super().solve(sk, times)
        finally:
            self.extra, moves._Arm = old, arm

    @property
    def tool(self):
        return getattr(self.style, "tool", None)

    def solve(self, sk, times):
        k = float(sk.gpos["head"][1]) / 1.57
        frames = self._solved(sk, times)
        tool = self.tool
        if tool is not None:
            add = np.zeros(len(frames))
            for _ in range(2):                          # (the hands come after the tool, so once more)
                more = np.zeros(len(frames))
                for i, ((L, off), t) in enumerate(zip(frames, times)):
                    G, P = moves._pose(sk, L, off)
                    Gw, y = G["weapon"], float(P["weapon"][1]) / k
                    far = tool.head - float(self._at("grip", float(t))[0])
                    now = y + Gw[1, 2] * far - tool.below(Gw)               # the lowest point of the head above the ground
                    w, high, _ = self._at("earth", float(t))
                    want = now + w * (high - now) if w > 0.0 else now
                    want = max(want, -tool.bite)
                    if abs(want - now) > 1e-3:
                        d = [math.asin(max(-0.98, min(0.98, float(q)))) for q in (-Gw[1, 2], -Gw[1, 2] - (want - now) / far)]
                        more[i] = math.degrees(d[1] - d[0]) * (1.0 if math.cos(math.radians(float(self._at("aim", float(t))[1]))) >= 0 else -1.0)
                if np.abs(more).max() < 0.1:
                    break
                add += more
                T = np.asarray(times, float)
                frames = self._solved(sk, times, lambda t: float(np.interp(t, T, add)))
        for (L, _), t in zip(frames, times):
            L["at:weapon"] = sk.local("weapon") - L["weapon"][:, 2] * (float(self._at("grip", float(t))[0]) * k)
        return frames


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
