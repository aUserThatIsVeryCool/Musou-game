"""Baked ambient occlusion and cavity for the characters (glb.write_character).

The rest-pose mesh is voxelised (1 cm cells, one occupancy bit per rigid group, see groups()) and
from every vertex a fixed fan of rays is marched through the grid over the hemisphere of its normal.
A ray that meets other geometry within REACH darkens the vertex, the more the nearer the hit
(cosine-weighted obscurance); hits within CAVITY count again as cavity, for tight seams. Samples
less than LIFT above the vertex's own tangent plane are ignored, so flat and convex surfaces never
shadow themselves and stay untouched, while armpits, the gap between the legs, the undersides of
collars and hat brims, belt lines and the skin behind straps go dark.

Held things (weapons, a shield on the forearm, a pistol) move freely against the body: each is its
own group that only occludes itself, and the body ignores them. The arms swing away from the body,
so arms and body darken each other only by ARM_SOFT (armpits stay a little dark).

Deterministic (fixed ray fan, no random numbers) and pure numpy: about a second per character.
"""
import math

import numpy as np

VOXEL = 0.01        # grid cell (m)
REACH = 0.42        # occluders further away than this don't count (m)
CAVITY = 0.045      # near field (m)
LIFT = 2.4          # samples count from this many cells above the vertex's tangent plane
STEP = 0.75         # march step in cells, up to STEP_FAR (m); two cells beyond
STEP_FAR = 0.1
DIRS = 72           # rays over the whole sphere (about half of them face away from the normal)
FLOOR = 0.3         # darkest occlusion (vertices buried inside other parts)
CONTRAST = 2.0      # creases read clearly: occlusion is raised to this power
FEET = 0.16         # darkening at the soles, fading out over the lower FEET_SPAN of the body height
FEET_SPAN = 0.3

ARM = ("upperarm", "forearm", "hand", "finger", "thumb")
ARM_SOFT = 0.4      # how much the arms and the body (which they swing away from) darken each other


def groups(names, parent):
    """Occlusion group per bone: 0 for the body, 1 for the arms, 2.. for every thing held in or strapped
    to an arm (a bone that is not an arm bone itself but hangs off one, and everything below it), and
    after those a rider's horse."""
    out = np.zeros(len(names), np.int32)
    held = {}
    for i, n in enumerate(names):
        b, root = n, None
        while b is not None:
            p = parent[b]
            if p is not None and not b.startswith(ARM) and p.startswith(ARM):
                root = b
            b = p
        if root is not None:
            out[i] = held.setdefault(root, len(held) + 2)
        elif n.startswith(ARM):
            out[i] = 1
    if "horse" in parent and "hips" in parent:
        # a mount and its rider: the rider's rest pose stands inside the horse, so the horse is one more
        # group that only occludes itself
        g = len(held) + 2
        for i, n in enumerate(names):
            b = n
            while b is not None and b != "hips":
                b = parent[b]
            if b is None:
                out[i] = g
    return out


def _fan(n):
    """n directions spread evenly over the sphere (Fibonacci lattice)."""
    i = np.arange(n) + 0.5
    phi = np.arccos(1.0 - 2.0 * i / n)
    th = math.pi * (1.0 + math.sqrt(5.0)) * i
    return np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1)


def _surface_points(tris, spacing):
    """Points on every triangle (T, 3, 3) no further than `spacing` apart, and the triangle of each."""
    e = np.maximum.reduce([np.linalg.norm(tris[:, 1] - tris[:, 0], axis=1),
                           np.linalg.norm(tris[:, 2] - tris[:, 1], axis=1),
                           np.linalg.norm(tris[:, 0] - tris[:, 2], axis=1)])
    n = np.clip(np.ceil(e / spacing), 1, 400).astype(np.int32)
    pts, ids = [], []
    for k in np.unique(n):
        sel = np.nonzero(n == k)[0]
        i, j = np.mgrid[0:k + 1, 0:k + 1]
        m = (i + j) <= k
        w = np.stack([i[m], j[m]], 1).astype(np.float64) / k
        w = np.concatenate([w, 1.0 - w.sum(1, keepdims=True)], 1)  # (L, 3) barycentrics
        t = tris[sel]
        p = np.einsum("lk,tkc->tlc", w, t).reshape(-1, 3)
        pts.append(p)
        ids.append(np.repeat(sel, len(w)))
    return np.concatenate(pts), np.concatenate(ids)


def bake(pos, nrm, grp, body_height=None):
    """pos, nrm: (N, 3) unwelded vertices, three per triangle; grp: (N,) occlusion group per vertex.
    Returns (ao, cavity): (N,) floats in 0..1, 1 = open."""
    pos = np.asarray(pos, np.float64)
    nrm = np.asarray(nrm, np.float64)
    grp = np.asarray(grp, np.int32)
    nl = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = nrm / np.maximum(nl, 1e-9)
    bits = (1 << np.minimum(grp, 7)).astype(np.uint8)   # past 6 held things they share a bit
    # what darkens a vertex fully, and what only by ARM_SOFT: body and arms are soft to each other
    full = bits.copy()
    soft = np.where(grp == 0, 2, np.where(grp == 1, 1, 0)).astype(np.uint8)

    # the grid: every group writes its own bit, dilated by a cell so rays cannot slip through a shell
    lo = pos.min(0) - (REACH + 2 * VOXEL)
    hi = pos.max(0) + (REACH + 2 * VOXEL)
    dims = np.ceil((hi - lo) / VOXEL).astype(np.int64) + 1
    grid = np.zeros(dims, np.uint8)
    tris = pos.reshape(-1, 3, 3)
    tbits = bits[0::3]
    pts, tid = _surface_points(tris, VOXEL * 0.5)
    cell = np.floor((pts - lo) / VOXEL).astype(np.int64)
    flat = (cell[:, 0] * dims[1] + cell[:, 1]) * dims[2] + cell[:, 2]
    gflat = grid.reshape(-1)
    for b in np.unique(tbits):
        gflat[flat[tbits[tid] == b]] |= b
    d = grid.copy()
    for ax in range(3):
        sl = [slice(None)] * 3
        sr = [slice(None)] * 3
        sl[ax], sr[ax] = slice(1, None), slice(None, -1)
        d[tuple(sl)] |= grid[tuple(sr)]
        d[tuple(sr)] |= grid[tuple(sl)]
    gflat = d.reshape(-1)

    # unique sample points: one per position / normal / group
    key = np.concatenate([np.round(pos * 2e3), np.round(nrm * 1e2), grp[:, None]], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    P, Nn, Bf, Bs = pos[first], nrm[first], full[first], soft[first]

    fan = _fan(DIRS)
    cos = Nn @ fan.T                                    # (V, D)
    vi, di = np.nonzero(cos > 0.06)
    c = cos[vi, di]
    wsum = np.zeros(len(P))
    np.add.at(wsum, vi, c)
    # march: t from LIFT / cos (above the tangent plane) to REACH, in STEP cells
    t0 = (LIFT * VOXEL) / c
    hit = np.full(len(vi), np.inf)
    hw = np.zeros(len(vi))                              # weight of what was hit
    start = (P[vi] - lo) / VOXEL                        # in cells
    dirs = fan[di]
    mfull = Bf[vi]
    mask = mfull | Bs[vi]
    stride = np.array([dims[1] * dims[2], dims[2], 1], np.int64)
    live = np.nonzero(t0 <= REACH)[0]
    t = t0[live]
    while live.size:
        x = start[live] + dirs[live] * (t / VOXEL)[:, None]
        ix = x.astype(np.int64)                         # x > 0: inside the padded grid
        cellv = gflat[ix @ stride]
        found = (cellv & mask[live]) != 0
        hit[live[found]] = t[found]
        hw[live[found]] = np.where((cellv[found] & mfull[live[found]]) != 0, 1.0, ARM_SOFT)
        # longer steps further out (the dilated shells are three cells thick: none is skipped)
        t = t + VOXEL * np.where(t < STEP_FAR, STEP, 2.0)
        # rays that hit, or have passed REACH, are done
        keep = ~found & (t <= REACH)
        live, t = live[keep], t[keep]
    far = np.clip(1.0 - hit / REACH, 0.0, 1.0) ** 1.5
    near = np.clip(1.0 - hit / CAVITY, 0.0, 1.0)
    o_far = np.zeros(len(P))
    o_near = np.zeros(len(P))
    np.add.at(o_far, vi, c * far * hw)
    np.add.at(o_near, vi, c * near * hw)
    ws = np.maximum(wsum, 1e-9)
    ao = 1.0 - o_far / ws
    cav = 1.0 - o_near / ws
    ao = np.where(wsum > 0, ao, 1.0)
    cav = np.where(wsum > 0, cav, 1.0)
    ao, cav = ao[inv], cav[inv]

    # a faint darkening towards the soles, on the body only
    if body_height is None:
        body = grp == 0
        body_height = float(pos[body, 1].max()) if body.any() else float(pos[:, 1].max())
    y = pos[:, 1] / max(body_height * FEET_SPAN, 1e-3)
    s = np.clip(y, 0.0, 1.0)
    feet = 1.0 - FEET * (1.0 - s * s * (3.0 - 2.0 * s)) * (grp == 0)
    return np.clip(ao, 0.0, 1.0), np.clip(cav, 0.0, 1.0), feet


def shade(ao, cav, feet):
    """The single occlusion value stored in the vertex colour (what the shaders darken by)."""
    occ = ao ** CONTRAST * (0.55 + 0.45 * cav) * feet
    return np.clip(occ, FLOOR, 1.0)
