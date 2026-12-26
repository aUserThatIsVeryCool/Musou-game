"""The cable between the coils on Chief Engineer Strahl's back and his lance: a rope (rope_anim) that is tied to the weapon wherever the weapon
really is - in his fist, sliding through it, fallen from it, thrown away in a finisher. Where it flies farther than the cable is long, the
plug is torn out of the lance and the end of the cable drops."""
import math

import numpy as np

import people
import rope_anim
from fighter_parts import spline
from glb import normalize, v3

LINKS = 14
LENGTH = 1.92           # of a figure of 1.85 m


class Cable(rope_anim.Rope):
    """plug, way: where the cable ends and how it runs into the plug there, seen from the weapon bone."""

    def __init__(self, bones, end, plug, way, **kw):
        super().__init__(bones, end, led=led, **kw)
        self.plug, self.way = np.asarray(plug, float), normalize(v3(way))


def lances(skel, an, frames, poses):
    """The axes and the place of the weapon bone in every frame, also when it has left the hand."""
    out, act = [], getattr(an, "act", None)                         # (a take of the finishers, see finisher_rig.Act)
    hand = skel.parent["weapon"]
    for f, ((L, off), (G, P)) in enumerate(zip(frames, poses)):
        at = L.get("at:weapon")
        if act is not None:
            L0, off0, tr = act.fr[f]
            at = tr.get("weapon")
            if any(c["bone"] == "weapon" and c["t0"] - 1e-6 <= f * act.dt <= c["t1"] + 1e-6 for c in act.frees):       # in the air
                G0, P0 = act._globals(L0, off)
                out.append((G0[hand] @ L0["weapon"], P0[hand] + G0[hand] @ at))
                continue
        out.append((G["weapon"], P[hand] + G[hand] @ (skel.local("weapon") if at is None else np.asarray(at, float))))
    return out


def led(skel, r, an, frames, poses, rest, L, A):
    """Its points in every frame (rope_anim.apply)."""
    F, dt = len(frames), an.length / (len(frames) - 1)
    k, g = float(skel.gpos["head"][1]) / 1.57, skel.gpos
    par = skel.parent[r.bones[0]]
    W = lances(skel, an, frames, poses)
    B = np.array([p + R @ r.plug for R, p in W])
    B1 = B - np.array([R @ r.way for R, _ in W]) * L[-1]
    A1 = A + np.array([G[par] @ np.asarray(r.out, float) for G, P in poses]) * L[0]
    C0 = np.array([[P[b] + G[b] @ np.asarray(a, float) for b, a, *_ in r.solids] for G, P in poses]).reshape(F, -1, 3)
    C1 = np.array([[P[b] + G[b] @ np.asarray(e, float) for b, _, e, *_ in r.solids] for G, P in poses]).reshape(F, -1, 3)
    R0, R1 = np.array([s[3] for s in r.solids]) + r.r, np.array([s[4] for s in r.solids]) + r.r
    far = np.linalg.norm(B1 - A1, axis=1)
    off = np.nonzero(far > float(L[1:-1].sum()) * 0.985)[0]
    torn = int(off[0]) if len(off) else None
    x0 = rope_anim.fit((rest - rest[0]) @ poses[0][0][par].T + A[0], A[0], B[0], L)
    X = rope_anim._simulate(r, x0, L, A, A1, B, B1, C0, C1, R0, R1, dt, an.loop, r.r + 0.004, k, [(G[par], P[par]) for G, P in poses], loose=torn)
    r.torn = None if torn is None else torn * dt                    # (for whoever wants to know: the notes, the checks)
    for f in range(F):
        X[f] = rope_anim.fit(X[f], A[f], B[f] if torn is None or f < torn else None, L)
    return X


def fit_cable(b, sk, start, out, plug, way, radius, length=LENGTH):
    """Lays the cable from the pack (start and out: as modelled on the mannequin) to the plug on the lance, both as they are at rest, and
    tells the skeleton how it moves."""
    a = v3(start[0], float(people.figure_y(start[1])), start[2])
    w = sk.gpos["weapon"] / b.s
    e, way = w + v3(plug), normalize(v3(way))

    def line(sag):
        low = min(a[1], e[1])
        q = [a, a + out * 0.10, v3(a[0] - 0.12, a[1] * 0.6 + low * 0.4 - 0.45 * sag, a[2] - 0.04), v3((a[0] + e[0]) / 2 - 0.12, low - 0.10 - 0.60 * sag, (a[2] + e[2]) / 2 - 0.06),
             v3(e[0] - 0.03, e[1] - 0.10 - 0.45 * sag, e[2] - 0.16), e - way * 0.11, e]
        return spline(q, 14)
    lo, hi = 0.0, 1.4
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if float(np.linalg.norm(np.diff(line(m), axis=0), axis=1).sum()) < length else (lo, m)
    P = line(lo)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    pts = [v3(*[np.interp(d[-1] * i / LINKS, d, P[:, c]) for c in range(3)]) for i in range(LINKS + 1)]
    bones = rope_anim.chain_bones(sk, "cable_", "chest", [p * b.s for p in pts])
    b.sk = sk
    braid = lambda i, n: "canvas_jute_dark" if i % 4 == 3 else "brown"         # a braided sleeve with a light tracer in it
    rope_anim.tube(b, pts, radius, "brown", bones, first="chest", step=0.018, sides=9, colors=braid)
    k = b.s
    sk.ropes = [Cable(bones, pts[-1] * k, v3(plug) * k, way, out=normalize(v3(out)), r=radius * k, bend=1.86, damp=4.6, top=9.0, solids=solids(k, start))]


def solids(k, start):
    """What the cable lies against: the coat, the legs in it, the coil on his right."""
    z = start[2]
    return [("chest", (0.03 * k, -0.10 * k, 0.0), (0.03 * k, 0.14 * k, 0.0), 0.165 * k, 0.150 * k), ("chest", (-0.03 * k, -0.10 * k, 0.0), (-0.03 * k, 0.14 * k, 0.0), 0.165 * k, 0.150 * k),
            ("spine", (0.0, -0.02 * k, 0.0), (0.0, 0.10 * k, 0.0), 0.185 * k, 0.175 * k), ("hips", (0.05 * k, -0.02 * k, -0.01 * k), (-0.05 * k, -0.02 * k, -0.01 * k), 0.195 * k, 0.195 * k),
            ("thigh_L", (0, 0, 0), (0.03 * k, -0.42 * k, 0), 0.180 * k, 0.215 * k), ("thigh_R", (0, 0, 0), (-0.03 * k, -0.42 * k, 0), 0.180 * k, 0.215 * k),
            ("shin_L", (0, 0, 0), (0, -0.30 * k, -0.02 * k), 0.190 * k, 0.170 * k), ("shin_R", (0, 0, 0), (0, -0.30 * k, -0.02 * k), 0.190 * k, 0.170 * k),
            ("upperarm_R", (0, 0, 0), (-0.019 * k, -0.27 * k, 0), 0.075 * k, 0.075 * k), ("forearm_R", (0, 0, 0), (-0.008 * k, -0.20 * k, 0), 0.080 * k, 0.065 * k),
            ("chest", (-0.118 * k, -0.150 * k, z * k), (-0.118 * k, 0.36 * k, z * k), 0.075 * k, 0.060 * k), ("head", (0, 0.04 * k, 0.01 * k), (0, 0.15 * k, 0.01 * k), 0.120 * k, 0.120 * k)]
