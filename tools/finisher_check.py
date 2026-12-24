"""Looks for weapons that go through a fighter in the finishers where they should not.

    python3 tools/finisher_check.py                     # every take
    python3 tools/finisher_check.py tomas_kreutz        # only these

Every solved take of tools/gen_finishers.py is held against the skinned model of the other fighter: how much of a weapon's
axis (from the hand to its point) is inside it, where and when. A villain's weapon has no business inside a hero at all;
of the hero's own weapon only the blows are meant to go in. FINISHER_CACHE and RIG_CACHE save time, see gen_finishers.py.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import gen_finishers as F  # noqa: E402

TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}
_MESH = {}


def mesh(name):
    """The model of a fighter without its weapons: positions, bones, weights, triangles, the main bone of each vertex."""
    if name in _MESH:
        return _MESH[name]
    raw = open(os.path.join(F.MODELS, f"{name}.glb"), "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, data = json.loads(raw[20:20 + n]), raw[28 + n:]

    def read(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
        q = np.ndarray((a["count"], w), t, data, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride") or t.itemsize * w, t.itemsize))
        return q / np.iinfo(t).max if a.get("normalized") else q.copy()
    pos, bones, weights, tris, at = [], [], [], [], 0
    for nd in j["nodes"]:
        if "mesh" not in nd or "skin" not in nd:
            continue
        names = np.array([j["nodes"][x]["name"] for x in j["skins"][nd["skin"]]["joints"]])
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            q = p["attributes"]
            pos.append(read(q["POSITION"]).astype(np.float64))
            bones.append(names[read(q["JOINTS_0"])])
            w = read(q["WEIGHTS_0"]).astype(np.float64)
            weights.append(w / w.sum(1, keepdims=True))
            tris.append(read(p["indices"]).reshape(-1, 3).astype(np.int64) + at)
            at += len(pos[-1])
    pos, bones, weights, tris = (np.concatenate(x) for x in (pos, bones, weights, tris))
    main = bones[np.arange(at), weights.argmax(1)]
    _MESH[name] = pos, bones, weights, tris[~np.isin(main[tris[:, 0]], ("weapon", "weapon_L"))], main
    return _MESH[name]


def posed(act, i):
    """The model as it stands in frame i of a solved act."""
    pos, bones, weights, _, _ = mesh(act.rig.name)
    G, P = act.gp[i]
    names = np.unique(bones)
    A = np.array([G.get(b, np.eye(3)) for b in names])
    B = np.array([P[b] - G[b] @ act.rig.sk.gpos[b] if b in G else np.zeros(3) for b in names])
    k = np.searchsorted(names, bones)
    return np.einsum("vk,vkij,vj->vi", weights, A[k], pos) + np.einsum("vk,vki->vi", weights, B[k])


def through(X, tris, p0, p1):
    """Where the line from p0 to p1 meets the triangles: 0..1 along it, in order, and which triangles."""
    a, b, c = (X[tris[:, i]] for i in range(3))
    k = np.nonzero(((np.maximum(np.maximum(a, b), c) >= np.minimum(p0, p1)) & (np.minimum(np.minimum(a, b), c) <= np.maximum(p0, p1))).all(1))[0]
    a, e1, e2, d = a[k], b[k] - a[k], c[k] - a[k], p1 - p0
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    flat = np.abs(det) < 1e-12                       # (a triangle without an area, or one seen exactly from its edge)
    det = np.where(flat, 1.0, det)
    u = ((p0 - a) * h).sum(1) / det
    q = np.cross(p0 - a, e1)
    v, t = (q @ d) / det, (e2 * q).sum(1) / det
    ok = ~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)
    o = np.argsort(t[ok])
    return t[ok][o], k[ok][o]


def lines(rig, weapon, balls):
    """A weapon as lines in its own frame: from the hand to its point; an anchor also has arms and a stock."""
    x, y = np.median(balls[:, :2], axis=0)
    out = [(np.array([x, y, max(balls[:, 2].min(), 0.10)]), np.array([x, y, balls[:, 2].max()]))]
    if rig.name == "commodore" and weapon == "weapon":
        import gen_skarn as S
        arm = [np.array([p[0], 0.0, p[1]]) * rig.k for p in (S.arm_at(q) for q in np.linspace(-66, 66, 9))]
        out += list(zip(arm, arm[1:])) + [(np.array([0.0, -0.34, S.STOCK_Z]) * rig.k, np.array([0.0, 0.34, S.STOCK_Z]) * rig.k)]
    return out


def check(take):
    """[(whose weapon, from, to, centimetres inside, bones)] for a take of two."""
    who = F.takes()[take][2:]
    a, b = (F.Solved(w[0], d) for w, d in zip(who, F.solve(take)[1]["acts"]))
    rows = []
    for own, other in ((a, b), (b, a)):
        tris, main = mesh(other.rig.name)[3:]
        for weapon, balls in own.rig.solid.held.items():
            parts, now = lines(own.rig, weapon, balls), None
            for i in range(min(own.n, other.n)):
                G, P = own.gp[i]
                cm, bones, X = 0.0, set(), None
                for q0, q1 in parts:
                    p0, p1 = P[weapon] + G[weapon] @ q0, P[weapon] + G[weapon] @ q1
                    size = np.linalg.norm(q1 - q0)
                    if min(np.linalg.norm((p0 + p1) / 2 - other.gp[i][1][q]) for q in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R")) >= size / 2 + 0.7:
                        continue
                    X = posed(other, i) if X is None else X
                    t, k = through(X, tris, p0, p1)
                    if len(t):
                        cm += ((t[-1] - t[0]) if len(t) > 1 else 1 - t[0]) * size * 100
                        bones |= set(main[tris[k, 0]])
                if not bones:
                    now = None
                    continue
                where = "+".join(sorted(bones))
                if now is None:
                    now = [own.rig.name, i * own.dt, i * own.dt, cm, where]
                    rows.append(now)
                now[2] = i * own.dt
                if cm > now[3]:
                    now[3:] = cm, where
    return take, rows


def main():
    import multiprocessing as mp
    pairs = [n for n, t in F.takes().items() if len(t) == 4 and not n.startswith("wait")]
    names = [n for n in sys.argv[1:] if n in pairs] or pairs          # (alone with the car there is nobody to run through)
    for w in {w[0] for t in names for w in F.takes()[t][2:]}:
        F.rig(w)
        mesh(w)
    bad = 0
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as pool:
        for take, rows in pool.imap(check, names):
            villain = F.takes()[take][3][0]
            for who, t0, t1, cm, where in rows:
                wrong = who == villain and not all(b.startswith("chain") for b in where.split("+"))      # (a chain is there to catch it)
                bad += wrong
                print(f"  {'!!' if wrong else '  '} {take}: the weapon of {who} in {where}, {t0:.2f}-{t1:.2f} s, {cm:.0f} cm")
    print(f"{len(names)} takes, {bad} times a villain's weapon touches a hero")


if __name__ == "__main__":
    main()
