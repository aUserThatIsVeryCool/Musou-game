"""Packs the public-domain human model behind the game's faces, hands, jackets and trousers.

    python3 tools/human_pack.py <data folder>      ->  tools/data/human.npz

Only needed to change WHAT is packed: the models are built from the packed file (tools/human.py).

Sources, both CC0 1.0 (public domain):
  * MakeHuman / MPFB2 core data: base mesh, shape targets, "game engine" rig weights
    (https://github.com/makehumancommunity/mpfb2)
  * Face Units 01 by Mika Suominen: 52 facial expression targets
<data folder> holds them as mpfb2/{3dobjs,targets,rigs} and faceunits01/targets.

The packed file keeps just what the characters use: the head, the hands and forearms, the clothing
proxy ("tights", a smooth layer round the body), the skirt, eyes, teeth, tongue and lashes; their rig
weights; the joint markers; a choice of shape targets. For soldiers and distant figures it also holds
reduced triangle lists. They index the same vertices, so every shape, weight and expression works at
every level of detail.
"""
import gzip
import heapq
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "human.npz")

SEXES, AGES = ("female", "male"), ("young", "old")
MACRO = [f"macrodetails/{r}-{s}-{a}" for r in ("caucasian", "african", "asian") for s in SEXES for a in AGES]
MACRO += [f"macrodetails/universal-{s}-young-{m}muscle-{w}weight" for s in SEXES for m, w in
          (("max", "average"), ("max", "max"), ("average", "max"), ("average", "min"), ("min", "min"))]
MACRO += [f"macrodetails/universal-{s}-old-averagemuscle-averageweight" for s in SEXES]
MACRO += [f"macrodetails/proportions/{s}-young-averagemuscle-averageweight-idealproportions" for s in SEXES]
# the features a face is made from; "l-" targets bring their "r-" twin along
DETAIL = """
head: oval round square rectangular diamond triangular invertedtriangular fat-decr fat-incr
  scale-horiz-decr scale-horiz-incr scale-depth-decr scale-depth-incr age-incr
chin: bones-decr bones-incr cleft-incr height-decr height-incr jaw-drop-decr jaw-drop-incr
  prognathism-decr prognathism-incr prominent-decr prominent-incr triangle width-decr width-incr
nose: base-down base-up curve-concave curve-convex flaring-decr flaring-incr greek-decr greek-incr hump-decr
  hump-incr point-down point-up point-width-decr point-width-incr scale-depth-decr scale-depth-incr
  scale-horiz-decr scale-horiz-incr scale-vert-decr scale-vert-incr volume-decr volume-incr width1-decr
  width1-incr width2-decr width2-incr width3-decr width3-incr
mouth: angles-down angles-up cupidsbow-incr laugh-lines-in laugh-lines-out lowerlip-volume-decr
  lowerlip-volume-incr upperlip-volume-decr upperlip-volume-incr scale-horiz-decr scale-horiz-incr
  trans-backward trans-forward trans-up trans-down
eyebrows: angle-down angle-up trans-down trans-forward trans-up
forehead: nubian-decr nubian-incr scale-vert-decr scale-vert-incr temple-decr temple-incr trans-backward
neck: double-incr scale-horiz-decr scale-horiz-incr scale-depth-decr scale-depth-incr
"""
DETAIL_LR = """
cheek: bones-decr bones-incr inner-decr inner-incr volume-decr volume-incr
eyes: bag-decr bag-incr corner1-down corner2-down corner2-up epicanthus-in eyefold-down eyefold-up height2-decr
  height2-incr scale-decr scale-incr trans-in trans-out push2-in
ears: scale-decr scale-incr wing-decr wing-incr
hands: fingers-diameter-incr fingers-length-incr scale-incr
"""
BODY = ["torso/torso-vshape-incr", "torso/torso-muscle-dorsi-incr", "torso/torso-muscle-pectoral-incr",
        "stomach/stomach-pregnant-incr", "stomach/stomach-tone-incr", "hip/hip-scale-horiz-incr",
        "hip/hip-scale-horiz-decr", "breast/breast-dist-incr"]


def _names(block, pre=""):
    out, d = [], ""
    for word in block.split():
        if word.endswith(":"):
            d = word[:-1]
        else:
            stem = {"eyebrows": "eyebrows", "ears": "ear", "eyes": "eye", "hands": "hand"}.get(d, d)
            out.append(f"{d}/{pre}{stem}-{word}")
    return out


def load_obj(path):
    V, VT, F, FT, g = [], [], {}, {}, "none"
    for ln in open(path):
        if ln.startswith("v "):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith("vt "):
            VT.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith(("g ", "o ")):
            g = ln.split()[1]
        elif ln.startswith("f "):
            t = [x.split("/") for x in ln.split()[1:]]
            F.setdefault(g, []).append([int(x[0]) - 1 for x in t])
            FT.setdefault(g, []).append([int(x[1]) - 1 for x in t])
    return np.array(V) * 0.1, np.array(VT), F, FT  # decimetres -> metres


def load_target(path):
    for e in ("", ".target", ".target.gz"):
        if os.path.isfile(path + e):
            path += e
            break
    else:
        raise FileNotFoundError(path)
    I, X = [], []
    with (gzip.open(path, "rt") if path.endswith(".gz") else open(path)) as f:
        for ln in f:
            t = ln.split()
            if len(t) >= 2 and ln[0] != "#":
                I.append(int(t[0]))
                X.append(([float(a) for a in t[1:4]] + [0.0] * 3)[:3])
    return np.array(I, np.int64), np.array(X, float).reshape(-1, 3) * 0.1


def tris(faces):
    return np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)], np.int64)


def reduce_mesh(T, P, target, mirror, keep=None, hold=None):
    """Quadric-error half-edge collapse of the triangles T down to about `target`, always onto existing
    vertices, both halves of the body alike. P: (vertices, k, 3): positions in k poses or shapes (a
    detail that matters in any of them is kept). keep: factor on the error per vertex; hold: vertices
    that must stay."""
    T = [tuple(int(x) for x in t) for t in T]
    n, k = len(P), P.shape[1]
    keep = np.ones(n) if keep is None else keep
    hold = set() if hold is None else set(int(x) for x in hold)
    Q = np.zeros((n, k, 4, 4))
    vt = {}
    ecount = {}
    for i, t in enumerate(T):
        for a in range(3):
            vt.setdefault(t[a], set()).add(i)
            e = (t[a], t[(a + 1) % 3])
            ecount[tuple(sorted(e))] = ecount.get(tuple(sorted(e)), 0) + 1
        for q in range(k):
            p = P[list(t), q]
            nn = np.cross(p[1] - p[0], p[2] - p[0])
            ar = np.linalg.norm(nn)
            if ar < 1e-14:
                continue
            nn = nn / ar
            pl = np.append(nn, -nn @ p[0])
            K = np.outer(pl, pl) * ar
            for v in t:
                Q[v, q] += K
    for (a, b), c in ecount.items():  # open borders stay where they are
        if c == 1:
            i = next(iter(vt[a] & vt[b]))
            for q in range(k):
                pa, pb = P[a, q], P[b, q]
                p = P[list(T[i]), q]
                fn = np.cross(p[1] - p[0], p[2] - p[0])
                nn = np.cross(pb - pa, fn)
                ln = np.linalg.norm(nn)
                if ln < 1e-14:
                    continue
                nn = nn / ln
                pl = np.append(nn, -nn @ pa)
                K = np.outer(pl, pl) * 40.0 * float((pb - pa) @ (pb - pa))
                Q[a, q] += K
                Q[b, q] += K
    alive = [True] * len(T)
    count = len(T)
    H1 = np.concatenate([P, np.ones((n, k, 1))], 2)

    def cost(u, v):
        q = Q[u] + Q[v]
        h = H1[v]
        e = float(np.einsum("ki,kij,kj->", h, q, h)) * (keep[u] + keep[v]) * 0.5
        d = P[u, 0] - P[v, 0]
        return e + 1e-9 * float(d @ d)

    stamp = np.zeros(n, np.int64)
    heap = []

    def nbrs(u):
        return {x for i in vt[u] for x in T[i]} - {u}

    def push(u):
        if u in hold:
            return
        for v in nbrs(u):
            if mirror[u] == u and mirror[v] != v:
                continue  # the centre line stays on the centre line
            heapq.heappush(heap, (cost(u, v), u, v, stamp[u], stamp[v]))

    def legal(u, v):
        if v not in vt or u not in vt or v not in nbrs(u):
            return False
        both = nbrs(u) & nbrs(v)
        shared = len(vt[u] & vt[v])
        if len(both) != shared or shared == 0:
            return False
        bu = any(len(vt[u] & vt[x]) == 1 for x in nbrs(u))
        if bu and shared != 1:
            return False  # a border vertex only slides along its border
        for i in vt[u] - vt[v]:
            t = T[i]
            t2 = [v if x == u else x for x in t]
            for q in range(k):
                a, b = P[list(t), q], P[t2, q]
                n0 = np.cross(a[1] - a[0], a[2] - a[0])
                n1 = np.cross(b[1] - b[0], b[2] - b[0])
                l0, l1 = np.linalg.norm(n0), np.linalg.norm(n1)
                if l1 < 1e-12 or (l0 > 1e-12 and n0 @ n1 < 0.35 * l0 * l1):
                    return False
        return True

    def collapse(u, v):
        nonlocal count
        for i in list(vt[u]):
            t = T[i]
            if v in t:
                alive[i] = False
                count -= 1
                for x in t:
                    if x in vt:
                        vt[x].discard(i)
            else:
                T[i] = tuple(v if x == u else x for x in t)
                vt[v].add(i)
        del vt[u]
        Q[v] += Q[u]
        stamp[v] += 1
        return v

    for u in list(vt):
        push(u)
    while count > target and heap:
        c, u, v, su, sv = heapq.heappop(heap)
        if u not in vt or v not in vt or stamp[u] != su or stamp[v] != sv or not legal(u, v):
            continue
        mu, mv = int(mirror[u]), int(mirror[v])
        pair = mu != u
        if pair and (mu not in vt or mv not in vt):
            continue
        touched = {collapse(u, v)}
        if pair:
            if legal(mu, mv):
                touched.add(collapse(mu, mv))
        for w in touched:
            if w in vt:
                push(w)
                for x in nbrs(w):
                    if x not in hold and not (mirror[x] == x and mirror[w] != w):
                        heapq.heappush(heap, (cost(x, w), x, w, stamp[x], stamp[w]))
    return np.array([t for t, a in zip(T, alive) if a], np.int64)


def main(src):
    mp = os.path.join(src, "mpfb2")
    V, VT, F, FT = load_obj(os.path.join(mp, "3dobjs", "base.obj"))
    W = json.load(open(os.path.join(mp, "rigs", "standard", "weights.game_engine.json")))
    assert W["license"] == "CC0"
    bones = sorted(W["weights"])
    wt = np.zeros((len(V), len(bones)))
    for bi, b in enumerate(bones):
        for i, w in W["weights"][b]:
            wt[i, bi] += w
    wt /= np.maximum(wt.sum(1, keepdims=True), 1e-9)
    col = lambda *names: sum(wt[:, bones.index(b)] for b in names)
    fingers = [b[:-2] for b in bones if b.endswith("_l") and b[:3] in ("ind", "mid", "rin", "pin", "thu")]

    # -- the surfaces: faces of the base mesh, by region
    body = F["body"]
    fc = np.array([V[f].mean(0) for f in body])
    fv = lambda w: np.array([w[f].min() for f in body])
    head_w = fv(col("head", "neck_01"))
    groups = {}
    # head and neck down into the collar, and the triangle of chest an open collar shows
    neck_y = V[np.unique([i for f in F["joint-neck"] for i in f])].mean(0)[1]
    k = (fc[:, 1] > neck_y - 0.02) & (np.abs(fc[:, 0]) < 0.17) | (head_w > 0.9)
    groups["head"] = [f for f, q in zip(body, k) if q]
    k2 = ~k & (fc[:, 1] > neck_y - 0.17) & (fc[:, 2] > 0.0) & (np.abs(fc[:, 0]) < 0.10 + 0.4 * (fc[:, 1] - neck_y + 0.02))
    groups["chest"] = [f for f, q in zip(body, k2) if q]
    for s in ("l", "r"):
        hand = col(f"hand_{s}", *[b + "_" + s for b in fingers])
        fore = col(f"lowerarm_{s}")
        up = col(f"upperarm_{s}")
        hw = fv(hand)
        groups[f"hand_{s}"] = [f for f, q in zip(body, hw > 0.45) if q]
        # a bare forearm: from above the elbow to the wrist, meeting the hand edge to edge
        el = V[np.unique([i for f in F[f"joint-{s}-elbow"] for i in f])].mean(0)
        sh = V[np.unique([i for f in F[f"joint-{s}-shoulder"] for i in f])].mean(0)
        d = (el - sh) / np.linalg.norm(el - sh)
        t = (fc - sh) @ d / np.linalg.norm(el - sh)
        arm = fv(hand + fore + up) > 0.5
        groups[f"arm_{s}"] = [f for f, q in zip(body, arm & (hw <= 0.45) & (t > 0.45)) if q]
    tight = F["helper-tights"]
    groups["tights"] = tight
    groups["skirt"] = F["helper-skirt"]
    groups["eye_l"], groups["eye_r"] = F["helper-l-eye"], F["helper-r-eye"]
    groups["teeth_up"], groups["teeth_low"] = F["helper-upper-teeth"], F["helper-lower-teeth"]
    groups["tongue"] = F["helper-tongue"]
    for s in ("l", "r"):
        groups[f"lash_up_{s}"], groups[f"lash_low_{s}"] = F[f"helper-{s}-eyelashes-2"], F[f"helper-{s}-eyelashes-1"]
    joints = {g[6:]: np.unique([i for f in F[g] for i in f]) for g in F if g.startswith("joint-")
              and "toe" not in g}
    # inside the mouth: its own island of the texture map
    uv_of = {}
    for f, t in zip(F["body"], FT["body"]):
        for a, b in zip(f, t):
            uv_of.setdefault(a, set()).add(b)
    inner = np.zeros(len(V), bool)
    for f, t in zip(F["body"], FT["body"]):
        c = VT[t].mean(0)
        if c[0] > 0.755 and c[1] < 0.14:
            inner[f] = True

    used = np.unique(np.concatenate([np.unique([i for f in g for i in f]) for g in groups.values()]
                                    + list(joints.values())))
    remap = np.full(len(V), -1)
    remap[used] = np.arange(len(used))
    P = V[used]
    # mirror twin of every vertex (the base mesh is symmetric)
    key = {}
    for i, p in enumerate(P):
        key.setdefault(tuple(np.round(p * 2e4).astype(int)), []).append(i)
    mirror = np.full(len(P), -1)
    for i, p in enumerate(P):
        best, bj = math.inf, -1
        q = np.round(p * v3(-1, 1, 1) * 2e4).astype(int)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in key.get((q[0] + dx, q[1] + dy, q[2] + dz), ()):
                        d = float(((P[j] - p * v3(-1, 1, 1)) ** 2).sum())
                        if d < best:
                            best, bj = d, j
        mirror[i] = bj
    print("vertices", len(P), "without a twin", int((mirror < 0).sum()))
    mirror[mirror < 0] = np.nonzero(mirror < 0)[0]

    # -- shape targets
    names = MACRO + _names(DETAIL) + BODY
    names += [x for y in _names(DETAIL_LR, "l-") for x in (y, y.replace("/l-", "/r-"))]
    units = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(src, "faceunits01", "targets", "faceunits"))
                   if f.endswith(".target"))
    tn, tidx, tval, tscale, toff = [], [], [], [], [0]
    dense = {}
    for nm, root in [(n, os.path.join(mp, "targets")) for n in names] + \
                    [("unit/" + u, os.path.join(src, "faceunits01", "targets", "faceunits")) for u in units]:
        I, X = load_target(os.path.join(root, nm.replace("unit/", "")))
        k = (I < len(V)) if len(I) else np.zeros(0, bool)
        I, X = I[k], X[k]
        j = remap[I] if len(I) else I
        X, j = X[j >= 0], j[j >= 0]
        k = np.abs(X).max(1) > 2e-5 if len(X) else np.zeros(0, bool)
        X, j = X[k], j[k]
        d = np.zeros((len(P), 3))
        np.add.at(d, j, X)
        j = np.nonzero(np.abs(d).max(1) > 2e-5)[0]
        X = d[j]
        s = max(float(np.abs(X).max()) if len(X) else 0.0, 1e-9) / 32000.0
        tn.append(nm)
        tidx.append(j.astype(np.uint16))
        tval.append(np.round(X / s).astype(np.int16))
        tscale.append(s)
        toff.append(toff[-1] + len(j))
        dense[nm] = d
    print("targets", len(tn), "entries", toff[-1])

    # -- triangles, with reduced levels
    out = {}
    base = P + dense["macrodetails/caucasian-male-young"]
    wom = P + dense["macrodetails/caucasian-female-young"]
    unit = lambda **kw: sum(dense["unit/" + k] * w for k, w in kw.items())
    poses = np.stack([base, wom, base + unit(jawOpen=0.8, browDownLeft=0.8, browDownRight=0.8, noseSneerLeft=0.5,
                                             noseSneerRight=0.5), base + unit(eyeBlinkLeft=1.0, eyeBlinkRight=1.0)], 1)
    two = np.stack([base, wom], 1)
    keep = np.ones(len(P))
    face_front = np.linalg.norm(dense["unit/jawOpen"], axis=1) + np.linalg.norm(dense["unit/eyeBlinkLeft"], axis=1) * 3 \
        + np.linalg.norm(dense["unit/eyeBlinkRight"], axis=1) * 3
    keep += 5.0 * np.clip(face_front / 0.006, 0, 1)
    lips = np.linalg.norm(dense["mouth/mouth-lowerlip-volume-incr"] + dense["mouth/mouth-upperlip-volume-incr"], axis=1)
    keep += 10.0 * np.clip(lips / max(lips.max() * 0.4, 1e-9), 0, 1)
    back = base[:, 2] < 0.0
    keep[back] *= 0.5  # the back of the skull lies under hair and hats
    levels = {"head": (4600, 2400, 1200), "hand_l": (1300, 560), "hand_r": (1300, 560), "tights": (3600, 2200),
              "arm_l": (420,), "arm_r": (420,), "tongue": (120,), "eye_l": (90,), "eye_r": (90,)}
    same = np.arange(len(P))
    for g, faces in groups.items():
        q = [[int(remap[i]) for i in f] for f in faces]
        T = tris(q)
        out["quads_" + g] = np.array([f if len(f) == 4 else f + [f[-1]] for f in q], np.uint16)
        for lv, want in enumerate(levels.get(g, ()), 1):
            if g.endswith("_r"):  # the right side is the left one mirrored
                R = mirror[out[f"lod{lv}_{g[:-2]}_l"]][:, ::-1]
            else:
                R = reduce_mesh(T, poses if g == "head" else two, want, same if g.endswith("_l") else mirror,
                                keep if g == "head" else None)
            out[f"lod{lv}_{g}"] = R.astype(np.uint16)
            print("  %-8s level %d: %d of %d triangles" % (g, lv, len(R), len(T)))
    # nearest weights (4 per vertex are plenty)
    wt = wt[used]
    top = np.argsort(-wt, 1)[:, :4]
    wv = np.take_along_axis(wt, top, 1)
    wv /= np.maximum(wv.sum(1, keepdims=True), 1e-9)
    ears = np.linalg.norm(dense["ears/l-ear-scale-incr"], axis=1) + np.linalg.norm(dense["ears/r-ear-scale-incr"], axis=1)
    out.update(
        V=P.astype(np.float32), mirror=mirror.astype(np.uint16), inner=inner[used], ear=ears > 2e-4,
        bones=np.array(bones), wb=top.astype(np.uint8), ww=np.round(wv * 65535).astype(np.uint16),
        joint_names=np.array(sorted(joints)),
        joint_ids=np.stack([remap[joints[j]][:8] for j in sorted(joints)]).astype(np.uint16),
        t_names=np.array(tn), t_off=np.array(toff, np.uint32), t_scale=np.array(tscale, np.float64),
        t_idx=np.concatenate(tidx), t_val=np.concatenate(tval),
        license=np.array("CC0 1.0. MakeHuman / MPFB2 core data (makehumancommunity) and "
                         "Face Units 01 by Mika Suominen; selected and packed by tools/human_pack.py"))
    np.savez_compressed(OUT, **out)
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


def v3(*a):
    return np.array(a, float)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
