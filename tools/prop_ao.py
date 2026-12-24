"""Baked occlusion for big set pieces that stand too far away for real shadows (tools/gen_ships.py, tools/gen_harbour.py).

The sun's shadows end 90 m from the camera and screen-space occlusion reaches a few centimetres, so a warship at anchor
200 m out would look like a cardboard cut-out. Every vertex therefore gets a grey in COLOR_0 that says how much of the open
sky it sees past the model itself: bright on decks and roofs, dark under platforms, between funnels and behind boats. The
surface shader and the plain imported material both multiply their colour by it (scripts/world/surface_shading.gd).

The model is voxelised and a fixed fan of rays is marched from every vertex, as tools/char_ao.py does for the characters.
"""
import math

import numpy as np

from char_ao import _fan, _surface_points


def bake(pos, nrm, solid=None, voxel=0.25, reach=9.0, dirs=64, floor=0.36, strength=1.0, sky=0.45):
    """pos, nrm: (N, 3), three rows per triangle. solid: more triangles (M, 3) that only cast. voxel: grid cell (m); reach:
    how far something can stand and still darken (m); sky: how much more the light from above counts than that from the side;
    floor: the darkest value. Returns (N,) greys."""
    pos, nrm = np.asarray(pos, np.float64), np.asarray(nrm, np.float64)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    cast = pos if solid is None else np.concatenate([pos, np.asarray(solid, np.float64)])
    lo, hi = cast.min(0) - 2 * voxel, cast.max(0) + 2 * voxel
    dims = np.ceil((hi - lo) / voxel).astype(np.int64) + 1
    grid = np.zeros(int(dims.prod()), bool)
    pts, _ = _surface_points(cast.reshape(-1, 3, 3), voxel * 0.6)
    cell = np.floor((pts - lo) / voxel).astype(np.int64)
    grid[(cell[:, 0] * dims[1] + cell[:, 1]) * dims[2] + cell[:, 2]] = True

    key = np.concatenate([np.round(pos * 200), np.round(nrm * 20)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    P, N = pos[first], nrm[first]
    fan = _fan(dirs)
    cos = N @ fan.T
    vi, di = np.nonzero(cos > 0.08)
    c = cos[vi, di] * (1.0 + sky * fan[di, 1])                 # the sky gives more light than the water
    c = np.maximum(c, 0.0)
    wsum = np.bincount(vi, c, len(P))
    start = (P[vi] + N[vi] * voxel * 1.3 - lo) / voxel         # off the surface it belongs to
    step = fan[di]
    stride = np.array([dims[1] * dims[2], dims[2], 1], np.int64)
    hit = np.full(len(vi), np.inf)
    live = np.arange(len(vi))
    t = np.full(len(vi), voxel * 0.9)
    while live.size:
        x = start[live] + step[live] * (t / voxel)[:, None]
        ix = np.floor(x).astype(np.int64)
        inside = ((ix >= 0) & (ix < dims)).all(1)
        found = np.zeros(len(live), bool)
        found[inside] = grid[ix[inside] @ stride]
        hit[live[found]] = t[found]
        t = t + voxel * np.where(t < voxel * 8, 0.9, 1.6)
        keep = inside & ~found & (t <= reach)
        live, t = live[keep], t[keep]
    far = np.where(np.isfinite(hit), np.clip(1.0 - hit / reach, 0.0, 1.0) ** 0.7, 0.0)
    occ = np.bincount(vi, c * far, len(P)) / np.maximum(wsum, 1e-9)
    a = np.clip(1.0 - occ * strength, 0.0, 1.0)
    return np.clip(floor + (1.0 - floor) * a, floor, 1.0)[inv]


def attributes(geo, tints=None, mottle=0.0, **k):
    """{material: {"COLOR_0": ...}} for GLTF.mesh(extra=...): the occlusion of a Geo by itself (and by `solid`), times the
    stains painted on it: tints is a table of linear RGB factors, picked by the row's joint number (0 = none; props have no
    bones, so the number is free). mottle: how much paint and planks vary from place to place."""
    arr = geo.arrays()
    mats = list(arr)
    if not mats:
        return {}
    pos = np.concatenate([arr[m][0] for m in mats])
    nrm = np.concatenate([arr[m][1] for m in mats])
    a = bake(pos, nrm, **k)
    out, o = {}, 0
    for m in mats:
        n = len(arr[m][0])
        col = np.ones((n, 4), np.float32)
        col[:, :3] = a[o:o + n, None]
        if tints is not None:
            col[:, :3] *= np.asarray(tints, np.float32)[arr[m][3]]
        if mottle:
            p = arr[m][0]
            w = np.sin(p[:, 0] * 0.83 + 1.7 * np.sin(p[:, 1] * 0.61 + p[:, 2] * 0.47)) + np.sin(p[:, 2] * 1.31 - p[:, 0] * 0.37 + 1.3 * np.sin(p[:, 1] * 0.9))
            col[:, :3] *= (1.0 - mottle * (0.5 + 0.25 * w))[:, None]
        out[m] = {"COLOR_0": col}
        o += n
    return out
