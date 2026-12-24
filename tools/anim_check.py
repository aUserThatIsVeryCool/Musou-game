#!/usr/bin/env python3
"""Measures the animations in the finished models: do the feet stand still while they are on the ground, does anybody hover
or sink, does a joint jump from one frame to the next?

    python3 tools/anim_check.py [<folder with .glb files>] [model,model ...] [-v]

Every clip is played on a floor that moves as the game moves the figure (the lunges in the fighters' attack tables, the ground
speed of a walk or a run). Per clip:

    slip    metres a foot slides over the ground while it stands on it
    hover   share of the time in which no foot touches the ground although the body is no higher than when it stands
    sink    how deep the lowest sole goes into the ground (cm)
    turn    fastest turn of a joint between two frames (degrees)
"""
import json
import os
import re
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOLE = np.array([(0, 0, -0.06), (0, 0, 0.03), (0, 0, 0.125), (0, 0, 0.19)])   # heel, arch, ball and toes, seen from the ankle (1.85 m)
FIGHTERS = {"hero": "MARA", "tomas": "TOMAS", "vesna": "VESNA", "ivo": "IVO"}
CLOSE = 0.020            # a sole this near to the floor stands on it


def table(model):
    """The text of a fighter's attack table in the game."""
    try:
        if model in FIGHTERS:
            t = open(os.path.join(ROOT, "scripts/units/player.gd")).read()
            i = t.index(f"const ATK_{FIGHTERS[model]} := {{")
            t = t[i:t.index("\n}\n", i)]
        else:
            t = open(os.path.join(ROOT, f"scripts/data/fighters/{model}.gd")).read()
    except (OSError, ValueError):
        return ""
    return t


def cancels(model):
    """{clip: the time from which the next blow may follow}."""
    return {a: float(c) for a, c in re.findall(r'"(\w+)": \{"cancel": ([\d.]+),', table(model))}


def lunges(model):
    """{clip: (speed, until, from)}: how the game moves a fighter during a blow."""
    t = table(model)
    return {a: (float(v), float(s), float(f or 0)) for a, v, s, f in
            re.findall(r'"(\w+)": \{"cancel": [\d.]+, "lunge": (-?[\d.]+), "lunge_t": ([\d.]+)(?:, "lunge_from": ([\d.]+))?', t)}


def way(speed, secs, t0, t=None):
    """How far the game has carried the figure by t (see Player.lunge_pace): speed times secs in all, between t0 and secs."""
    if t is None:
        t0, t = 0.0, t0
    u = np.clip((np.asarray(t, float) - t0) / max(secs - t0, 1e-6), 0.0, 1.0)
    return speed * secs * (EASE * (1.5 * u - 0.5 * u ** 3) + (1 - EASE) * u)


EASE = float(os.environ.get("LUNGE_EASE", 1.0))      # 0: at an even speed, as it used to be


class Model:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.j = json.loads(b[20:20 + n])
        self.bin = b[20 + n + 8:]
        self.nodes = self.j["nodes"]
        self.name = os.path.basename(path)[:-4]
        self.parent = {c: i for i, q in enumerate(self.nodes) for c in q.get("children", [])}
        self.id = {q.get("name", str(i)): i for i, q in enumerate(self.nodes)}

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        ty = {5126: np.float32, 5122: np.int16, 5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        x = np.frombuffer(self.bin, ty, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
        return x / 32767.0 if a.get("normalized") and ty is np.int16 else x.astype(float)

    def clips(self):
        for an in self.j.get("animations", []):
            tr = {}
            for c in an["channels"]:
                s = an["samplers"][c["sampler"]]
                tr[(c["target"]["node"], c["target"]["path"])] = (self.acc(s["input"])[:, 0], self.acc(s["output"]))
            yield an["name"], tr

    def pose(self, tr, times, want):
        """Rotations (F,3,3) and places (F,3) of the wanted nodes."""
        G, P = {}, {}

        def one(i):
            if i in G:
                return
            q = self.nodes[i]
            F = len(times)
            r = np.tile(quat(np.array([q.get("rotation", [0, 0, 0, 1])], float)), (F, 1, 1))
            t = np.tile(np.array(q.get("translation", [0, 0, 0]), float), (F, 1))
            if (i, "rotation") in tr:
                T, V = tr[(i, "rotation")]
                k = np.clip(np.searchsorted(T, times, side="right") - 1, 0, max(len(T) - 2, 0))
                if len(T) > 1:
                    f = np.clip((times - T[k]) / np.maximum(T[k + 1] - T[k], 1e-9), 0, 1)[:, None]
                    a, b_ = V[k], V[k + 1]
                    b_ = np.where((a * b_).sum(1, keepdims=True) < 0, -b_, b_)
                    v = a * (1 - f) + b_ * f
                else:
                    v = np.tile(V[:1], (F, 1))
                r = quat(v / np.linalg.norm(v, axis=1, keepdims=True))
            if (i, "translation") in tr:
                T, V = tr[(i, "translation")]
                t = np.stack([np.interp(times, T, V[:, c]) for c in range(3)], 1)
            p = self.parent.get(i)
            if p is None:
                G[i], P[i] = r, t
            else:
                one(p)
                G[i] = G[p] @ r
                P[i] = P[p] + np.einsum("fij,fj->fi", G[p], t)
        for n in want:
            if n in self.id:
                one(self.id[n])
        return G, P


def quat(q):
    x, y, z, w = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)


def measure(m, name, tr, lunge, gs):
    end = max(T[-1] for T, _ in tr.values())
    times = np.arange(0.0, end + 1e-6, 1 / 60.0)
    if len(times) < 3:
        return None
    G, P = m.pose(tr, times, ["foot_L", "foot_R", "hips"])
    hip = P[m.id["hips"]]
    rest_hip = 0.995 * scale(m)
    k = scale(m)
    ank = ankle(m)
    if callable(lunge):                                   # fn(t) -> (x, z)
        go = np.array([lunge(float(t)) for t in times])
    elif np.ndim(gs) == 1:                                # metres a second (x, z)
        go = np.outer(times, gs)
    else:
        z = way(*lunge, times) if lunge else gs * times
        go = np.stack([np.zeros_like(z), z], 1)
    slip, lows = 0.0, []
    for s in "LR":
        i = m.id[f"foot_{s}"]
        pts = P[i][:, None] + np.einsum("fij,pj->fpi", G[i], SOLE * k - np.array([0, ank, 0]))
        lows.append(pts[:, :, 1].min(1))
        w = pts[:, :, [0, 2]] + go[:, None]
        on = (pts[:-1, :, 1] < CLOSE) & (pts[1:, :, 1] < CLOSE)
        d = np.linalg.norm(w[1:] - w[:-1], axis=2)
        d = np.where(on, d, np.inf).min(1)             # (it rolls over heel and toes: the point that moves least counts)
        slip += float(d[np.isfinite(d)].sum())
    low = np.minimum(*lows)
    up = hip[:, 1] < rest_hip + 0.03
    flat = G[m.id["hips"]][:, 1, 1] > 0.6                 # on his feet, not lying
    hover = float(((low > CLOSE) & up & flat).mean())
    turn = 0.0
    for (n, path), (T, V) in tr.items():
        if path == "rotation" and len(T) > 1 and any(q in self_name(m, n) for q in ("arm", "hand", "thigh", "shin", "foot", "spine", "chest", "hips", "head", "neck")):
            c = np.abs((V[1:] * V[:-1]).sum(1)) / np.maximum(np.linalg.norm(V[1:], axis=1) * np.linalg.norm(V[:-1], axis=1), 1e-9)
            turn = max(turn, float(np.degrees(2 * np.arccos(np.clip(c, 0, 1)) / np.maximum(np.diff(T) * 30, 1e-6)).max()))
    return dict(slip=slip, hover=hover, sink=max(0.0, -100 * float(low.min())), turn=turn, secs=end, stand=float(((low <= CLOSE) & flat).mean()))


def self_name(m, n):
    return m.nodes[n].get("name", "")


def scale(m):
    q = m.id["hips"]
    return m.nodes[q].get("translation", [0, 0.995, 0])[1] / 0.995


def ankle(m):
    i, y = m.id["foot_L"], 0.0
    while i is not None:
        y += m.nodes[i].get("translation", [0, 0, 0])[1]
        i = m.parent.get(i)
    return y


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    folder = next((a for a in args if os.path.isdir(a)), os.path.join(ROOT, "assets/models"))
    names = next((a.split(",") for a in args if not os.path.isdir(a)), None)
    meta = json.load(open(os.path.join(ROOT, "tools/cache/anim_meta.json")))
    total = np.zeros(4)
    for f in names or sorted(meta):
        path = os.path.join(folder, f + ".glb")
        if not os.path.exists(path):
            continue
        m = Model(path)
        if "foot_L" not in m.id:
            continue
        lu, rows = lunges(f), []
        for name, tr in m.clips():
            q = meta.get(f, {}).get(name, {})
            r = measure(m, name, tr, lu.get(name), q.get("way", q.get("ground_speed", 0.0)))
            if r:
                rows.append((name, r))
        s = np.array([[r["slip"], r["hover"] * r["secs"], r["sink"], r["secs"]] for _, r in rows])
        total += (s[:, 0].sum(), s[:, 1].sum(), 0, s[:, 3].sum())
        print(f"{f:16s} {len(rows):3d} clips  slip {s[:, 0].sum() / s[:, 3].sum() * 100:6.1f} cm/s  hover {s[:, 1].sum() / s[:, 3].sum() * 100:5.1f} %  sink {s[:, 2].max():5.1f} cm")
        if "-v" in sys.argv:
            for name, r in rows:
                print(f"    {name:14s} slip {r['slip'] * 100:6.1f} cm  hover {r['hover'] * 100:4.0f} %  sink {r['sink']:5.1f} cm  turn {r['turn']:4.0f}")
    if total[3]:
        print(f"all: slip {total[0] / total[3] * 100:.1f} cm/s, hover {total[1] / total[3] * 100:.1f} %")


if __name__ == "__main__":
    main()
