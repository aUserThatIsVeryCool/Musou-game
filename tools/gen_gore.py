"""Severed parts and wound caps of the Directorate's soldiers (scripts/units/dismember.gd).

    assets/models/gore.glb

For every soldier model (MODELS) the file holds, as separate static meshes in the rest pose:

    <model>__head     the head with a stub of neck and everything worn on it (helmet, cap, gas mask)
    <model>__arm_L/R  the arm from the shoulder down: sleeve, hand (and a strapped-on shield)
    <model>__leg_L/R  the leg from the hip down, boot and all
    <model>__torso    the trunk with the kit on it (explosions tear a soldier apart)
    <model>__weapon   what the right hand holds (it drops when that arm goes)
    <model>__stump_*  the caps the game puts on a body where a part was cut off

Each part is cut from the model's own triangles (the same occlusion, material classes and rest-pose
data as the skinned body, so CharShading lights it the same way): the triangles of the part's bones,
clipped where the blade went through - at the base of the neck, just below the shoulder and the
hip joints - and the cut closed with a wound cap: a domed slab of meat the shape of the
limb's section, a dark rim and a band of fat at the edge, the bone (or the windpipe and the spine in
the neck) in the middle. A part's node is placed relative to its root bone (the game puts it where
that bone is at the moment of the blow); its child `<part>__wound` marks the cap (+Y points out of
the wound: the blood jet follows it). A stump's node is placed relative to the bone the part hung
from, with +Y out of the wound.
"""
import math
import os

import numpy as np

import glb
import gen_character_shading as CS
from glb import GLTF, normalize, v3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models", "gore.glb")

# the soldier models that can lose a part (Enemy kinds: grunt and rifleman, shield trooper, officer,
# flamethrower trooper, sniper, riot police, grenadier, machine gunner)
MODELS = ("soldier", "shield_trooper", "officer", "flamer", "sniper", "riot_police", "grenadier", "mg_gunner")

# part: (bones it takes, root bone it is placed on, cut: the joint it is cut off at, or None)
PARTS = {
    "head": (("neck", "head"), "neck", "neck"),
    "arm_L": (("upperarm_L", "forearm_L", "hand_L"), "upperarm_L", "upperarm_L"),
    "arm_R": (("upperarm_R", "forearm_R", "hand_R"), "upperarm_R", "upperarm_R"),
    "leg_L": (("thigh_L", "shin_L", "foot_L"), "thigh_L", "thigh_L"),
    "leg_R": (("thigh_R", "shin_R", "foot_R"), "thigh_R", "thigh_R"),
    "torso": (("hips", "spine", "chest"), "hips", None),
    "weapon": (("weapon",), "weapon", None),
}
# stump: (the bone the game collapses, the bone the cap rides on)
STUMPS = {"head": ("neck", "chest"), "arm_L": ("upperarm_L", "chest"), "arm_R": ("upperarm_R", "chest"),
          "leg_L": ("thigh_L", "hips"), "leg_R": ("thigh_R", "hips")}
SEGS = 18          # sides of a wound cap


def _soup(sk, geo):
    """The model's triangles with the attributes write_character gives them: {mat: dict of arrays}."""
    arrays = geo.arrays()
    extra = CS.attributes(sk, geo)
    out = {}
    for m, (pos, nrm, uv, jnt) in arrays.items():
        e = extra[m]
        out[m] = {"pos": pos.astype(np.float64), "nrm": nrm.astype(np.float64), "uv": uv.astype(np.float64),
                  "jnt": jnt, "col": e["COLOR_0"].astype(np.float64)}
    return out


class Mesh:
    """Triangle soup per material, in the model's rest space (positions, normals, palette uvs, colour)."""

    def __init__(self):
        self.m = {}

    def add(self, mat, pos, nrm, uv, col):
        d = self.m.setdefault(mat, {"pos": [], "nrm": [], "uv": [], "col": []})
        d["pos"].append(np.asarray(pos, np.float64).reshape(-1, 3))
        d["nrm"].append(np.asarray(nrm, np.float64).reshape(-1, 3))
        d["uv"].append(np.asarray(uv, np.float64).reshape(-1, 2))
        d["col"].append(np.asarray(col, np.float64).reshape(-1, 4))

    def extend(self, other):
        for mat, d in other.m.items():
            for i in range(len(d["pos"])):
                self.add(mat, d["pos"][i], d["nrm"][i], d["uv"][i], d["col"][i])

    def arrays(self):
        out = {}
        for mat, d in self.m.items():
            if d["pos"]:
                out[mat] = {k: np.concatenate(v) for k, v in d.items()}
        return out

    def centroid(self):
        a = self.arrays()
        pts = np.concatenate([v["pos"] for v in a.values()])
        lo, hi = pts.min(0), pts.max(0)
        return (lo + hi) / 2


# ---------------------------------------------------------------------------
# cutting
# ---------------------------------------------------------------------------

def _clip_tri(p, n, uv, col, d):
    """The part of one triangle where d <= 0 (d: signed distance of its corners): a list of
    triangles (p, n, uv, col), and the segment where it crosses the plane (or None)."""
    poly, seg = [], []
    for i in range(3):
        j = (i + 1) % 3
        if d[i] <= 0:
            poly.append((p[i], n[i], uv[i], col[i]))
        if (d[i] <= 0) != (d[j] <= 0):
            t = d[i] / (d[i] - d[j])
            near = i if t < 0.5 else j  # the class / rim code in the colour's alpha is not blended
            c = col[i] + (col[j] - col[i]) * t
            c[3] = col[near][3]
            q = p[i] + (p[j] - p[i]) * t
            poly.append((q, normalize(n[i] + (n[j] - n[i]) * t), uv[i] + (uv[j] - uv[i]) * t, c))
            seg.append(q)
    tris = []
    for k in range(1, len(poly) - 1):
        tris.append((poly[0], poly[k], poly[k + 1]))
    return tris, (seg if len(seg) == 2 else None)


def _skirts(soup, sk, bone, child):
    """Triangle masks (per material) of what hangs loose round a thigh - a tunic or coat skirt, the
    plates over it - rather than being the leg: whole pieces of surface (connected triangles) that
    stand well off the leg's own surface at their height. A severed leg leaves those with the body."""
    o, end = sk.gpos[bone], sk.gpos[child]
    ax = end - o
    L = float(np.linalg.norm(ax))
    ax = ax / L
    bi = sk.idx(bone)
    nb = 24
    core = np.full(nb, np.inf)
    rad = {}
    for mat, a in soup.items():
        p = a["pos"]
        t = (p - o) @ ax / L
        r = np.linalg.norm((p - o) - np.outer(t * L, ax), axis=1)
        rad[mat] = (t, r)
        on = np.repeat(a["jnt"][0::3] == bi, 3) & (t > -0.1) & (t < 1.0)
        b = np.clip(((t[on] + 0.1) / 1.1 * nb).astype(int), 0, nb - 1)
        np.minimum.at(core, b, r[on])
    good = np.isfinite(core)
    core = np.interp(np.arange(nb), np.nonzero(good)[0], core[good])
    out = {}
    for mat, a in soup.items():
        t, r = rad[mat]
        mask = np.zeros(len(a["pos"]) // 3, bool)
        tri = np.nonzero(a["jnt"][0::3] == bi)[0]
        if len(tri):
            # connected pieces of surface: triangles sharing a corner
            key = np.round(a["pos"].reshape(-1, 3, 3)[tri] * 1e4).astype(np.int64).reshape(-1, 3)
            _, vid = np.unique(key, axis=0, return_inverse=True)
            vid = np.asarray(vid).reshape(-1, 3)
            parent = list(range(len(tri)))

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            first = {}
            for ti in range(len(tri)):
                for v in vid[ti]:
                    if v in first:
                        ra, rb = find(first[v]), find(ti)
                        if ra != rb:
                            parent[ra] = rb
                    else:
                        first[v] = ti
            comp = np.array([find(x) for x in range(len(tri))])
            tt, rr = t.reshape(-1, 3)[tri].mean(1), r.reshape(-1, 3)[tri].mean(1)
            bins = np.clip(((tt + 0.1) / 1.1 * nb).astype(int), 0, nb - 1)
            gap = rr - core[bins]
            for c in np.unique(comp):
                sel = comp == c
                if tt[sel].min() < 0.95 and np.percentile(gap[sel], 60) > 0.022:
                    mask[tri[sel]] = True
        out[mat] = mask
    return out


def take(soup, sk, bones, plane=None, section_bones=(), drop=None):
    """The triangles of `bones`, clipped to the side of `plane` = (point, normal) the normal points
    away from (and without those `drop` marks). Returns the Mesh and the points where triangles of
    `section_bones` cross the plane."""
    ids = {sk.idx(b) for b in bones}
    sec_ids = {sk.idx(b) for b in section_bones}
    out = Mesh()
    cut_pts = []
    for mat, a in soup.items():
        j = a["jnt"][0::3]
        sel = np.array([x in ids for x in j])
        if drop is not None:
            sel &= ~drop[mat]
        if not sel.any():
            continue
        tri = np.nonzero(sel)[0]
        P = a["pos"].reshape(-1, 3, 3)[tri]
        N = a["nrm"].reshape(-1, 3, 3)[tri]
        U = a["uv"].reshape(-1, 3, 2)[tri]
        C = a["col"].reshape(-1, 3, 4)[tri]
        if plane is None:
            out.add(mat, P.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), C.reshape(-1, 4))
            continue
        o, nn = plane
        D = (P - o) @ nn
        keep = (D <= 0).all(1)
        out.add(mat, P[keep].reshape(-1, 3), N[keep].reshape(-1, 3), U[keep].reshape(-1, 2), C[keep].reshape(-1, 4))
        cross = np.nonzero(~keep & (D <= 0).any(1))[0]
        for t in cross:
            tris, seg = _clip_tri(P[t], N[t], U[t], C[t], D[t])
            for c in tris:
                out.add(mat, [x[0] for x in c], [x[1] for x in c], [x[2] for x in c], [x[3] for x in c])
            if seg is not None and j[tri[t]] in sec_ids:
                cut_pts.extend(seg)
    return out, np.array(cut_pts).reshape(-1, 3)


def section(pts, centre, e1, e2, fallback):
    """The outline of a limb's cut as SEGS radii round `centre` in the plane (e1, e2): per sector the
    innermost surface the plane crosses (the limb itself, not the straps, plates and coat skirts
    outside it), smoothed. Returns (centre offset in the plane, radii)."""
    if len(pts) < 8:
        return np.zeros(2), np.full(SEGS, fallback)
    q = np.stack([(pts - centre) @ e1, (pts - centre) @ e2], 1)
    r = np.linalg.norm(q, axis=1)
    med = float(np.median(r))
    ok = r > 0.35 * med
    q, r = q[ok], r[ok]
    ang = np.arctan2(q[:, 1], q[:, 0])
    sec = ((ang / (2 * math.pi)) * SEGS).round().astype(int) % SEGS
    rad = np.full(SEGS, np.nan)
    for k in range(SEGS):
        s = r[sec == k]
        if len(s):
            rad[k] = s.min()
    good = ~np.isnan(rad)
    if good.sum() < 4:
        return np.zeros(2), np.full(SEGS, fallback)
    idx = np.arange(SEGS)
    rad = np.interp(idx, idx[good], rad[good], period=SEGS)
    # no sector much further out than its neighbours (a strap seen through a gap)
    sm = np.array([np.median(np.roll(rad, -k)[[-1, 0, 1]]) for k in range(SEGS)])
    rad = np.minimum(rad, sm * 1.08)
    rad = 0.5 * rad + 0.25 * (np.roll(rad, 1) + np.roll(rad, -1))
    return np.zeros(2), rad


# ---------------------------------------------------------------------------
# wound caps
# ---------------------------------------------------------------------------

def _uv(name):
    return glb.pal_uv(name)


def _tri(mesh, a, b, c, color, out_dir, normals=None, occ=0.9):
    a, b, c = v3(*a), v3(*b), v3(*c)
    fn = np.cross(b - a, c - a)
    if np.linalg.norm(fn) < 1e-12:
        return
    if np.dot(fn, out_dir) < 0:
        b, c = c, b
        if normals is not None:
            normals = (normals[0], normals[2], normals[1])
    fn = normalize(np.cross(b - a, c - a))
    ns = [fn, fn, fn] if normals is None else [normalize(x) for x in normals]
    uv = _uv(color)
    occs = occ if isinstance(occ, (list, tuple)) else (occ, occ, occ)
    mesh.add("cloth", [a, b, c], ns, [uv, uv, uv], [[o, o, o, 0.0] for o in occs])


def wound_cap(centre, n, e1, radii, kind, seed, lift=0.0):
    """A wound in the plane through `centre` facing `n`: the section's outline (radii round centre,
    starting along e1) with a ragged, blood-dark rim and a broken line of fat under it, lumpy domed
    meat mottled with clots; a bone standing out of a limb, the windpipe in front and the spine behind
    in a neck (+Z, the body's front, stays at the front)."""
    rng = np.random.default_rng(seed)
    n = normalize(n)
    e1 = normalize(e1 - n * np.dot(e1, n))
    e2 = np.cross(n, e1)
    if kind == "neck" and np.dot(e2, v3(0, 0, 1)) < 0:
        e1, e2 = -e1, -e2  # keep the windpipe at the front whichever way the cap faces
    R = float(np.mean(radii))
    H = 0.15 * R
    mesh = Mesh()
    angs = [2 * math.pi * k / SEGS for k in range(SEGS)]
    # rings from the rim inwards (fraction of the outline) and the occlusion there
    fr = [1.0, 0.95, 0.88, 0.75, 0.6, 0.45, 0.32]
    occ = [0.5, 0.6, 0.72, 0.82, 0.9, 0.95, 1.0]
    nr = len(fr)
    lump = rng.uniform(-1, 1, (nr, SEGS)) * 0.05 * R
    lump[0] = 0.0
    rag = 1.0 + rng.uniform(-0.03, 0.05, SEGS)          # a ragged edge, mostly a little proud of the cloth
    tone = rng.uniform(0, 1, (nr, SEGS))

    def h(f):
        return lift + H * (1.0 - f * f)

    def pt(i, k):
        a = angs[k % SEGS]
        rr = radii[k % SEGS] * fr[i] * (rag[k % SEGS] if i == 0 else 1.0)
        return centre + (e1 * math.cos(a) + e2 * math.sin(a)) * rr + n * (h(fr[i]) + lump[i, k % SEGS])

    def nrm(i, k):
        a = angs[k % SEGS]
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        return normalize(n + radial * (1.6 * H * fr[i] / max(R, 1e-6)))

    def colour(i, k):
        t = tone[i, k % SEGS]
        if i == 0:
            return "gore_dark"
        if i == 1:
            return "gore_fat" if t > 0.4 else "gore_meat"
        return "gore_meat" if t < 0.2 else "gore_flesh"

    # mottling through the occlusion channel: smooth darker and lighter patches of meat
    mott = 0.45 + 0.55 * rng.uniform(0, 1, (nr, SEGS))
    occ = [[occ[i] * (mott[i, k] if i >= 2 else 1.0) for k in range(SEGS)] for i in range(nr)]

    for i in range(nr - 1):
        for k in range(SEGS):
            c = colour(i, k)
            a0, a1, b0, b1 = pt(i, k), pt(i, k + 1), pt(i + 1, k), pt(i + 1, k + 1)
            o00, o01 = occ[i][k], occ[i][(k + 1) % SEGS]
            o10, o11 = occ[i + 1][k], occ[i + 1][(k + 1) % SEGS]
            _tri(mesh, a0, a1, b1, c, n, (nrm(i, k), nrm(i, k + 1), nrm(i + 1, k + 1)), (o00, o01, o11))
            _tri(mesh, a0, b1, b0, c, n, (nrm(i, k), nrm(i + 1, k + 1), nrm(i + 1, k)), (o00, o11, o10))
    last = nr - 1
    if kind == "limb":
        # the bone: a short, splintered stub standing out of the meat, its marrow showing
        rb = 0.2 * R
        base = centre + (e1 * 0.05 + e2 * 0.03) * R
        bs = 10
        ba = [2 * math.pi * k / bs for k in range(bs)]
        lo = [base + (e1 * math.cos(a) + e2 * math.sin(a)) * rb * 1.15 + n * h(0.25) for a in ba]
        hi = [base + (e1 * math.cos(a) + e2 * math.sin(a)) * rb + n * (h(0.0) + (0.2 + (0.1 if k % 3 == 0 else 0.0)
              + rng.uniform(-0.03, 0.03)) * R) for k, a in enumerate(ba)]
        # meat closing in on the bone: each inner-ring vertex to the bone vertex facing it
        for k in range(SEGS):
            kb0 = int(round(angs[k] / (2 * math.pi) * bs)) % bs
            kb1 = int(round(angs[(k + 1) % SEGS] / (2 * math.pi) * bs)) % bs
            c = colour(last, k)
            _tri(mesh, pt(last, k), pt(last, k + 1), lo[kb1], c, n, None, (occ[last][k], occ[last][(k + 1) % SEGS], 0.7))
            if kb0 != kb1:
                _tri(mesh, pt(last, k), lo[kb1], lo[kb0], c, n, None, (1.0, 0.85, 0.85))
        for k in range(bs):
            q0, q1, r0, r1 = lo[k], lo[(k + 1) % bs], hi[k], hi[(k + 1) % bs]
            rad0 = normalize(q0 - base - n * np.dot(q0 - base, n))
            rad1 = normalize(q1 - base - n * np.dot(q1 - base, n))
            out = normalize(rad0 + rad1)
            _tri(mesh, q0, q1, r1, "gore_bone", out, (rad0, rad1, rad1), (0.75, 0.75, 1.0))
            _tri(mesh, q0, r1, r0, "gore_bone", out, (rad0, rad1, rad0), (0.75, 1.0, 1.0))
        top_c = base + n * (h(0.0) + 0.16 * R)
        mar = [base + (r - base) * 0.6 + n * (-0.02 * R) for r in hi]
        for k in range(bs):
            _tri(mesh, hi[k], hi[(k + 1) % bs], mar[(k + 1) % bs], "gore_bone", n, None, 1.0)
            _tri(mesh, hi[k], mar[(k + 1) % bs], mar[k], "gore_bone", n, None, 1.0)
            _tri(mesh, mar[k], mar[(k + 1) % bs], top_c, "gore_marrow", n, None, 0.8)
    else:
        # neck: meat to the middle, then the windpipe (a dark hole in a pale ring of cartilage) in front
        # and a vertebra with the spinal cord behind
        mid = centre + n * h(0.0)
        for k in range(SEGS):
            _tri(mesh, pt(last, k), pt(last, k + 1), mid, colour(last, k), n, (nrm(last, k), nrm(last, k + 1), n),
                 (occ[last][k], occ[last][(k + 1) % SEGS], 0.8))

        def disc(c2, rx, ry, rise, ring_col, hole_col, hole_k, segs=10, stub=0.0):
            cc = centre + e1 * c2[0] * R + e2 * c2[1] * R
            f = min(1.0, float(np.hypot(*c2)))
            z0 = h(f) + rise * R
            outer = [cc + (e1 * math.cos(2 * math.pi * k / segs) * rx + e2 * math.sin(2 * math.pi * k / segs) * ry) * R
                     + n * z0 for k in range(segs)]
            low = [o - n * (stub + 0.08) * R for o in outer]
            for k in range(segs):  # a short column standing out of the meat
                o0, o1 = outer[k], outer[(k + 1) % segs]
                l0, l1 = low[k], low[(k + 1) % segs]
                out = normalize((o0 + o1) / 2 - cc - n * np.dot((o0 + o1) / 2 - cc, n))
                _tri(mesh, l0, l1, o1, ring_col, out, None, 0.75)
                _tri(mesh, l0, o1, o0, ring_col, out, None, 0.75)
            inner = [cc + (o - cc) * hole_k + n * 0.004 * R for o in outer]
            dark = hole_col == "gore_dark"
            top = cc + n * (z0 + (-0.05 if dark else 0.01) * R)
            for k in range(segs):
                _tri(mesh, outer[k], outer[(k + 1) % segs], inner[(k + 1) % segs], ring_col, n, None, 0.95)
                _tri(mesh, outer[k], inner[(k + 1) % segs], inner[k], ring_col, n, None, 0.95)
                _tri(mesh, inner[k], inner[(k + 1) % segs], top, hole_col, n, None, 0.5 if dark else 0.85)

        disc((0.0, 0.42), 0.22, 0.17, 0.02, "gore_fat", "gore_dark", 0.62)            # windpipe
        disc((0.0, -0.3), 0.19, 0.17, 0.1, "gore_bone", "gore_marrow", 0.4, stub=0.1)  # spine
    return mesh


def frame_for(n, hint):
    """A right-handed basis with +Y = n and +X as close to `hint` as possible (columns x, y, z)."""
    y = normalize(n)
    x = hint - y * np.dot(hint, y)
    if np.linalg.norm(x) < 1e-6:
        x = v3(0, 0, 1) - y * y[2]
    x = normalize(x)
    z = np.cross(x, y)
    return np.column_stack([x, y, z])


# ---------------------------------------------------------------------------
# the parts of one model
# ---------------------------------------------------------------------------

def cuts(sk):
    """Per cut joint: (plane point, plane normal pointing from the severed part to the body, outward
    normal of the body's stump, the e1 hint of the outline (the body's left))."""
    g = sk.gpos
    out = {}
    nk = g["neck"]
    out["neck"] = (nk + v3(0, 0.012, 0), v3(0, -1, 0), v3(0, 1, 0), v3(1, 0, 0))
    for s, sx in (("L", 1.0), ("R", -1.0)):
        a = normalize(g["forearm_" + s] - g["upperarm_" + s])          # down the arm
        out["upperarm_" + s] = (g["upperarm_" + s] + a * 0.035, -a, normalize(v3(sx, -0.5, 0.0)), v3(0, 0, 1))
        a = normalize(g["shin_" + s] - g["thigh_" + s])
        out["thigh_" + s] = (g["thigh_" + s] + a * 0.06, -a, normalize(v3(sx * 0.3, -1.0, 0.0)), v3(1, 0, 0))
    return out


def model_parts(sk, geo, seed=1):
    """{node name: (Mesh in rest space, node origin, node basis, wound (origin, basis) or None)}."""
    soup = _soup(sk, geo)
    cs = cuts(sk)
    out = {}
    sections = {}
    for part, (bones, root, cut) in PARTS.items():
        if cut is None:
            continue
        o, nn, _, hint = cs[cut]
        cut_bone = bones[0]
        drop = _skirts(soup, sk, cut, "shin" + cut[5:]) if cut.startswith("thigh") else None
        mesh, pts = take(soup, sk, bones, (o, nn), (cut_bone,), drop)
        # the plane's own frame: e1 along the hint, e2 = n x e1 (for the piece, n faces the body)
        n_piece = nn
        e1 = normalize(hint - n_piece * np.dot(hint, n_piece))
        e2 = np.cross(n_piece, e1)
        fallback = 0.06
        off, radii = section(pts, o, e1, e2, fallback)
        sections[cut] = (radii * 1.03, e1, e2)
        cap = wound_cap(o, n_piece, e1, radii * 1.03, "neck" if cut == "neck" else "limb", seed + len(out))
        mesh.extend(cap)
        c = mesh.centroid()
        out[part] = (mesh, c, np.eye(3), (o, frame_for(n_piece, e1)))
    # stumps: the same sections, on the body side, facing out of it
    stumps = {}
    for part, (cut, on_bone) in STUMPS.items():
        o, nn, n_out, hint = cs[cut]
        radii, e1, e2 = sections[cut]
        centre = sk.gpos[cut] if cut != "neck" else o - v3(0, 0.004, 0)
        if cut.startswith("upperarm"):
            centre = sk.gpos[cut] + n_out * 0.01
        elif cut.startswith("thigh"):
            centre = sk.gpos[cut] + n_out * 0.02
        cap = wound_cap(centre, n_out, hint, radii * (0.96 if cut == "neck" else 0.92),
                        "neck" if cut == "neck" else "limb", seed + 40 + len(stumps), lift=0.0)
        stumps[part] = (cap, centre, frame_for(n_out, hint), on_bone)
        out["stump_" + part] = (cap, centre, frame_for(n_out, hint), None)
    # the trunk, with the stumps of everything it lost
    torso, _ = take(soup, sk, PARTS["torso"][0])
    for part, (cap, _, _, _) in stumps.items():
        torso.extend(cap)
    out["torso"] = (torso, torso.centroid(), np.eye(3), None)
    weapon, _ = take(soup, sk, PARTS["weapon"][0])
    if weapon.m:
        out["weapon"] = (weapon, weapon.centroid(), np.eye(3), None)
    return out, stumps


# ---------------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------------

class _Soup:
    def __init__(self, arr):
        self._a = arr

    def arrays(self):
        return self._a


def _quat(R):
    return glb.mat_to_quat(R)


def _mesh_into(g, name, mesh, origin, basis):
    """Adds the mesh (rest space) expressed in the node frame (origin, basis) to the GLTF."""
    arr = mesh.arrays()
    geo_arr, extra = {}, {}
    for mat, a in arr.items():
        rest = a["pos"]
        local = (rest - origin) @ basis      # = basis^T (p - origin) per row
        nl = a["nrm"] @ basis
        geo_arr[mat] = (local.astype(np.float32), nl.astype(np.float32), a["uv"].astype(np.float32),
                        np.zeros(len(rest), np.int32))
        extra[mat] = {"COLOR_0": a["col"].astype(np.float32),
                      "TEXCOORD_1": rest[:, :2].astype(np.float32),
                      "TEXCOORD_2": np.stack([rest[:, 2], CS._pack_normal(a["nrm"])], 1).astype(np.float32)}
    return g.mesh(name, _Soup(geo_arr), extra=extra)


def write(built, path=OUT):
    """built: {model: (sk, geo)}. Writes gore.glb; returns the triangle count per model."""
    g = GLTF()
    root = g.node("gore")
    tris = {}
    for model, (sk, geo) in built.items():
        parts, stumps = model_parts(sk, geo)
        tris[model] = {}
        for part, (mesh, origin, basis, wound) in parts.items():
            name = f"{model}__{part}"
            mi = _mesh_into(g, name, mesh, origin, basis)
            if part.startswith("stump_"):
                on_bone = stumps[part[6:]][3]
                rel = origin - sk.gpos[on_bone]
            else:
                rel = origin - sk.gpos[PARTS[part][1]]
            node = g.node(name, root, translation=rel, rotation=_quat(basis), mesh=mi)
            if wound is not None:
                wo, wb = wound
                g.node(name + "__wound", node, translation=(wo - origin) @ basis, rotation=_quat(basis.T @ wb))
            tris[model][part] = sum(len(a["pos"]) for a in mesh.arrays().values()) // 3
    g.save(path)
    return tris


if __name__ == "__main__":
    import sys
    import time
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_assets as B
    chars = B.characters()
    t = time.time()
    built = {m: chars[m][0]() for m in MODELS}
    print(write(built), "%.1fs" % (time.time() - t))
