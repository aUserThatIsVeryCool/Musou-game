"""Simple versions of the big static models for far away (levels of detail).

A house is made of hundreds of small boxes and mouldings: no program that simplifies meshes can take a triangle out of it without
leaving a hole, so at the far end of the street every house used to be drawn with all its window catches. Here its builder
runs again with glb.FAR set: the same house, built from what can still be made out at that distance. Afterwards everything
that shows from no side any more (behind something else, or thinner than a pixel) is taken out.

The simple versions lie in the same file as "<part>_far1" and "<part>_far2"; tools/import_far.gd turns them into levels of detail
of the part itself when Godot imports the file. Low and Medium use them in the distance (Settings.apply_graphics: how
coarse a model may be), High as good as never.
"""
import math

import numpy as np

import glb

# what cannot be made out any more (metres), and what must show at least that wide from some side to stay
LEVELS = ((0.05, 0.03), (0.13, 0.085))
FLAT = 0.1            # from here on windows are painted on the wall instead of let into it (gen_props.window)

_taken = None


def write_static(path, parts, textures=None):
    """glb.write_static, or while a builder runs for one of its versions: hands the parts over to build()."""
    if _taken is None:
        glb.write_static(path, parts, textures)
    else:
        _taken.append((path, [("mesh", parts)] if isinstance(parts, glb.Geo) else list(parts), textures))


def take(*model):
    """For a writer of its own (gen_ships.save): True if a builder runs for one of its versions; the model is kept for build()."""
    if _taken is None:
        return False
    _taken.append(model)
    return True


def _nodes(specs, at=(0.0, 0.0, 0.0)):
    """(name, geo, pivot in the model) of every node of a hierarchy [(name, geo, pivot, children), ...]."""
    for s in specs:
        if s[1] is not None and s[1].arrays():
            yield s[0], s[1], np.asarray(s[2], float)
        yield from _nodes(s[3])


def build(builder, *args, save=None, **kw):
    """Runs the builder of a static model (one that ends in write_static, or in `save`) for near and far and writes one file.
    `save` is called with what it was called with itself, and far={node: [Geo of the first version, of the second]}."""
    global _taken
    versions = []
    for size, thin in ((0.0, 0.0),) + LEVELS:
        _taken = []
        try:
            with glb.far_off(size):
                builder(*args, **kw)
            versions.append(_taken)
        finally:
            _taken = None
    if save is not None:
        for i, model in enumerate(versions[0]):
            versions_, said = {}, [count([(n, g) for n, g, _ in _nodes(model[1])])]
            for lv, (size, thin) in enumerate(LEVELS, 1):
                far = prune([(n, _moved(g, at)) for n, g, at in _nodes(versions[lv][i][1])], size, thin)
                places = {n: at for n, _, at in _nodes(versions[lv][i][1])}
                said.append(count(far))
                for n, g in far:
                    versions_.setdefault(n, [None] * len(LEVELS))[lv - 1] = _moved(g, -places[n])
            print("%s: %s triangles" % (model[0], " > ".join(map(str, said))), flush=True)
            save(*model, far=versions_)
        return
    for i, (path, parts, textures) in enumerate(versions[0]):
        out, said = list(parts), [count(parts)]
        for lv, (size, thin) in enumerate(LEVELS, 1):
            far = prune(versions[lv][i][1], size, thin)
            said.append(count(far))
            out += [(f"{n}_far{lv}", g) for n, g in far]
        print("%s: %s triangles" % (path.split("/")[-1][:-4], " > ".join(map(str, said))), flush=True)
        glb.write_static(path, out, textures)


def _moved(geo, by):
    out = glb.Geo()
    for mat, m in geo.mats.items():
        for key in m:
            out.mats[mat][key] = m[key]
        out.mats[mat]["pos"] = [p + by for p in m["pos"]]
    return out


def count(parts):
    return sum(len(a[0]) for _, g in parts for a in g.arrays().values()) // 3


def _views():
    """Unit vectors towards those who look at the model: from the street up to its eaves, level, and down from a roof."""
    for el, n in ((-16, 8), (4, 16), (28, 12), (55, 8)):
        for k in range(n):
            a, e = 2 * math.pi * (k + 0.37) / n, math.radians(el)
            yield np.array([math.cos(e) * math.cos(a), math.sin(e), math.cos(e) * math.sin(a)])


def _shows(tri, nrm, px):
    """For every triangle: the pixels (px metres wide) it shows from each of the views. (triangles, views)"""
    n = len(tri)
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    views = list(_views())
    out = np.zeros((n, len(views)), np.int32)
    for vi, d in enumerate(views):
        u = glb.normalize(np.cross([0.0, 1.0, 0.0], d))
        w = np.cross(d, u)
        front = np.nonzero(nrm @ d > 0.02)[0]
        P = tri[front]
        x, y, z = P @ u / px, P @ w / px, P @ d
        corners = np.array([[a, b, c] for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])])
        ox, oy = (corners @ u).min() / px - 1, (corners @ w).min() / px - 1
        W, H = int((corners @ u).max() / px - ox) + 3, int((corners @ w).max() / px - oy) + 3
        x, y = x - ox, y - oy
        depth = np.full((H, W), -1e9)
        who = np.full((H, W), -1, np.int64)
        order = np.argsort(-z.max(1))               # the nearest first: most of the rest is rejected at once
        x0, x1 = np.ceil(x.min(1) - 0.5).astype(int), np.floor(x.max(1) - 0.5).astype(int)
        y0, y1 = np.ceil(y.min(1) - 0.5).astype(int), np.floor(y.max(1) - 0.5).astype(int)
        for i in order:
            if x1[i] < x0[i] or y1[i] < y0[i]:
                continue
            gx = np.arange(x0[i], x1[i] + 1) + 0.5
            gy = (np.arange(y0[i], y1[i] + 1) + 0.5)[:, None]
            (ax, bx, cx), (ay, by, cy) = x[i], y[i]
            det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(det) < 1e-9:
                continue
            l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / det
            l1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / det
            l2 = 1.0 - l0 - l1
            zz = l0 * z[i][0] + l1 * z[i][1] + l2 * z[i][2]
            win = depth[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]
            hit = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6) & (zz > win)
            if hit.any():
                win[hit] = zz[hit]
                who[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][hit] = i
        out[front, vi] = np.bincount(who[who >= 0], minlength=len(front))[:len(front)]
    return out


def prune(parts, px, thin):
    """The parts without the faces that show nowhere, or nowhere wider than `thin` metres."""
    rows = [(gi, mat, len(m["pos"]) // 3) for gi, (_, g) in enumerate(parts) for mat, m in g.mats.items() if m["pos"]]
    if not rows:
        return []
    P = np.concatenate([np.array(parts[gi][1].mats[mat]["pos"], float) for gi, mat, _ in rows]).reshape(-1, 3, 3)
    U = np.concatenate([np.array(parts[gi][1].mats[mat]["uv"], float) for gi, mat, _ in rows]).reshape(-1, 3, 2)
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    # neighbours in the list that lie in one plane, touch and have one colour are one face
    face = np.zeros(len(P), np.int64)
    for i in range(1, len(P)):
        same = N[i] @ N[i - 1] > 0.9999 and np.allclose(U[i, 0], U[i - 1, 0], atol=1e-6) and \
            (np.abs(P[i][:, None] - P[i - 1][None]).max(2) < 1e-6).sum() >= 2
        face[i] = face[i - 1] + (0 if same else 1)
    k = face[-1] + 1
    seen = np.zeros((k, 44), np.int64)
    np.add.at(seen, face, _shows(P, N, px))
    long_ = np.zeros((k, 44))
    for vi, d in enumerate(_views()):
        u = glb.normalize(np.cross([0.0, 1.0, 0.0], d))
        w = np.cross(d, u)
        a, b = P @ u, P @ w
        for e in ((0, 1), (1, 2), (2, 0)):
            np.maximum.at(long_[:, vi], face, np.hypot(a[:, e[0]] - a[:, e[1]], b[:, e[0]] - b[:, e[1]]))
    wide = (seen * px * px / np.maximum(long_, px)).max(1)
    keep = (wide >= thin)[face]
    out, o = [], 0
    geos = {}
    for gi, mat, n in rows:
        m, mask = parts[gi][1].mats[mat], np.repeat(keep[o:o + n], 3)
        o += n
        g = geos.setdefault(gi, glb.Geo())
        if mask.any():
            for key in m:
                g.mats[mat][key] = [v for v, ok in zip(m[key], mask) if ok]
    for gi, (name, _) in enumerate(parts):
        if gi in geos and geos[gi].mats:
            out.append((name, geos[gi]))
    return out
