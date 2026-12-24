"""An arm as it is built: the elbow is a hinge, the upper arm rolls so that the forearm bends the way it can, and the elbow points where
elbows point. For free hands of a Move (tools/moves.py): the palm ends up where it is keyed, and no arm turns over on its way."""
import math

import numpy as np

from glb import Anim, align, normalize, v3


def elbow(n, sg):
    """Which way the elbow points when the hand lies in the direction n from the shoulder (both seen from the chest; sg: 1 left, -1 right): down
    and out when the hand is ahead, back when it hangs, ahead when it is overhead. Carried along from one direction to the next, so that it
    never jumps; the only place where it could is behind the back."""
    return align(normalize(v3(0.55 * sg, 0.0, 0.84)), n) @ v3(0.60 * sg, -1.0, 0.0)


def limb(sk, L, G, P, s, palm, pole=None, hand=None):
    """Puts the palm of an arm (s: "L" or "R") somewhere; the fist goes on from the forearm (hand: its own turn against it). pole: which way the
    elbow points, seen from the chest."""
    ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
    a0, f0 = sk.local(fa), sk.local(hd)
    la, lf = float(np.linalg.norm(a0)), float(np.linalg.norm(f0)) + sk.grip
    A, C = P[ua], G[sk.parent[ua]]
    d = palm - A
    far = float(np.linalg.norm(d))
    n = d / max(far, 1e-9)
    far = min(max(far, abs(la - lf) + 0.05), (la + lf) * 0.992)
    e = C @ (elbow(C.T @ n, 1.0 if s == "L" else -1.0) if pole is None else pole)
    e = normalize(e - n * float(e @ n))
    x = (la * la - lf * lf + far * far) / (2 * far)
    E = A + n * x + e * math.sqrt(max(la * la - x * x, 1e-8))
    u, v = normalize(E - A), normalize(A + n * far - E)
    bend = normalize(u * float(e @ u) - e)
    a, z = normalize(a0), v3(0, 0, 1)
    z = normalize(z - a * float(z @ a))
    Gu = np.column_stack([u, bend, np.cross(u, bend)]) @ np.column_stack([a, z, np.cross(a, z)]).T
    L[ua], L[fa], L[hd] = C.T @ Gu, Gu.T @ align(Gu @ normalize(f0), v) @ Gu, np.eye(3) if hand is None else hand


def chan(an, n, t, d=(0.0, 0.0, 0.0)):
    """A channel of a Move that has been solved, with everything that is added to its keys."""
    v = np.array(Anim.sample(an._tr[n], t) if n in an._tr else d, float)
    for c, fn in an.extra:
        if c == n:
            v = v + np.asarray(fn(t), float)
    return v


def place(an, sk, P, c, t):
    """Where the channels r and l (angle, far, high) put a hand."""
    k = float(sk.gpos["head"][1]) / 1.57
    a = math.radians(float(c[0]) + float(chan(an, "turn", t)[0]))
    return 0.5 * (P["upperarm_L"] + P["upperarm_R"]) + v3(math.sin(a) * c[1], c[2], math.cos(a) * c[1]) * k


def pole(an, s, t):
    """The elbow's direction if it is keyed (elL, elR)."""
    e = chan(an, "el" + s, t)
    return e if float(np.abs(e).max()) > 1e-3 else None
