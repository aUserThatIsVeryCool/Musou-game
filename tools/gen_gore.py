"""Severed parts and wound caps of the Directorate's soldiers (scripts/units/dismember.gd).

    assets/models/gore.glb
    assets/models/gore_<model>.glb     the same for the troop a map has of its own (TROOPS)

For every soldier model (MODELS) the file holds, as separate static meshes in the rest pose:

    <model>__head     the head with a stub of neck and everything worn on it (helmet, cap, gas mask)
    <model>__arm_L/R  the arm from the shoulder down: sleeve, hand (and a strapped-on shield)
    <model>__leg_L/R  the leg from the hip down, boot and all
    <model>__torso    the trunk with the kit on it (explosions tear a soldier apart)
    <model>__weapon   what the right hand holds (it drops when that arm goes)
    <model>__shield   the shield trooper's shield (it drops when that arm goes) and __shield_a/b, the two halves of it
                      when it is split (Enemy.split_shield)
    <model>__stump_*  the caps the game puts on a body where a part was cut off

Each part is cut from the model's own triangles (the same occlusion, material classes and rest-pose
data as the skinned body, so CharShading lights it the same way): the gear on the part's bones and the
skin and clothes that move with them, clipped where the blade went through - under the jaw, just below
the shoulder and the hip joints - and the cut closed with a wound cap: a domed slab of meat the shape of
the limb's section, a dark rim and a band of fat at the edge, the bone (or the windpipe and the spine in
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

# the soldier models that can lose a part (Enemy kinds: grunt and rifleman in their four kinds, shield trooper,
# officer, flamethrower trooper, sniper, riot police, grenadier, machine gunner)
MODELS = ("soldier", "soldier_b", "soldier_c", "soldier_d", "shield_trooper", "officer", "flamer", "sniper",
          "riot_police", "grenadier", "mg_gunner")
# every map's own troop (tools/gen_companies.py): a file each, so that a map loads only the one it needs
TROOPS = ("soldier_works", "soldier_warder", "soldier_herald", "soldier_marine", "soldier_snow", "soldier_guard")

# part: (the bone it is placed on, cut: the joint it is cut off at, or None). A part takes that bone and
# everything that hangs from it (part_bones); the trunk is what is left, coat tails and cape included.
PARTS = {
    "head": ("neck", "neck"),
    "arm_L": ("upperarm_L", "upperarm_L"),
    "arm_R": ("upperarm_R", "upperarm_R"),
    "leg_L": ("thigh_L", "thigh_L"),
    "leg_R": ("thigh_R", "thigh_R"),
    "torso": ("hips", None),
    "weapon": ("weapon", None),
    "shield": ("shield", None),     # only the shield trooper has that bone
}
# stump: (the bone the game collapses, the bone the cap rides on)
STUMPS = {"head": ("neck", "chest"), "arm_L": ("upperarm_L", "chest"), "arm_R": ("upperarm_R", "chest"),
          "leg_L": ("thigh_L", "hips"), "leg_R": ("thigh_R", "hips")}
SEGS = 18          # sides of a wound cap


def part_bones(sk):
    """{part: its bones}: what hangs from its root bone, except what belongs to another part."""
    roots = {root: part for part, (root, _) in PARTS.items()}
    out = {part: [] for part in PARTS}
    for b in sk.names:
        p = b
        while p is not None and p not in roots:
            p = sk.parent[p]
        out[roots[p] if p else "torso"].append(b)
    return out


# what a corner of a triangle carries: position, normal, palette (or face) uv, colour, place in the fold
# textures, and how much it belongs to each of LIMBS
COLS = {"pos": slice(0, 3), "nrm": slice(3, 6), "uv": slice(6, 8), "col": slice(8, 12), "cuv": slice(12, 14)}
LIMBS = ("head", "arm_L", "arm_R", "leg_L", "leg_R")
ALPHA, WEIGHT = 11, 14
WHOLE = 16   # added to the owner of gear that is not cut: what hangs from the forearm or the hand


def _soup(sk, geo):
    """The model's triangles as glb.write_character leaves them: {mat: (corners (T, 3, columns), owner)}.
    owner: index of the part (in PARTS) a piece of gear belongs to (+ WHOLE if it hangs from the forearm or the
    hand, like a shield that reaches above the shoulder), -1 for the figure's own surface (skin and clothes),
    which runs on from the trunk into the limbs and is cut."""
    if hasattr(geo, "host"):  # the folds of the clothes, as in the finished model
        import people
        people.settle(geo, sk)
    extra = CS.attributes(sk, geo)
    bones = part_bones(sk)
    order = list(PARTS)
    part_of = np.zeros(len(sk.names), int)
    for i, part in enumerate(order):
        part_of[[sk.idx(b) for b in bones[part]]] = i
    torso = order.index("torso")
    held = np.array([b.startswith(("forearm_", "hand_")) for b in sk.names])
    out = {}
    for m, (pos, nrm, uv, jnt) in geo.arrays().items():
        e = extra[m]
        n = len(pos)
        w = np.zeros((n, len(LIMBS)))
        own, whole = part_of[jnt[0::3]].copy(), held[jnt[0::3]]
        for o, c in geo._chunk_rows(m):
            k = len(c["pos"])
            t = slice(o // 3, (o + k) // 3)
            if c.get("owner"):  # armour laid over a joint goes with the limb as a whole
                own[t], whole[t] = part_of[sk.idx(c["owner"])], False
                continue
            if c.get("gear"):  # coat tails and skirts swing with the legs, but they stay with the coat
                if (own[t] == torso).any():
                    q = own[t]
                    q[np.isin(q, [order.index(x) for x in LIMBS[1:]])] = torso
                    if (q == order.index("head")).mean() < 0.5:     # a shoulder board that only touches the neck
                        q[:] = torso
                    own[t], whole[t] = q, False
                continue
            own[t], whole[t] = -1, False
            for i, limb in enumerate(LIMBS):
                if limb == "head" and c.get("cuv") is not None:
                    continue        # the clothes close round the neck, but no scrap of them goes with the head
                w[o:o + k, i] = (c["weights"] * (part_of[c["joints"]] == order.index(limb))).sum(1)
        own[whole] += WHOLE
        cuv = e.get("TEXCOORD_3", np.zeros((n, 2)))
        a = np.concatenate([pos, nrm, uv, e["COLOR_0"], cuv, w], 1).astype(np.float64)
        out[m] = (a.reshape(n // 3, 3, -1), own)
    return out


class Mesh:
    """Triangle soup per material, in the model's rest space."""

    def __init__(self):
        self.m = {}

    def put(self, mat, att):
        """Corners (T, 3, columns) as _soup makes them."""
        if len(att):
            self.m.setdefault(mat, []).append(att[:, :, :WEIGHT])

    def add(self, mat, pos, nrm, uv, col):
        a = np.zeros((len(pos), WEIGHT))
        for k, v in (("pos", pos), ("nrm", nrm), ("uv", uv), ("col", col)):
            a[:, COLS[k]] = v
        self.put(mat, a.reshape(-1, 3, WEIGHT))

    def extend(self, other):
        for mat, parts in other.m.items():
            for a in parts:
                self.put(mat, a)

    def arrays(self):
        out = {}
        for mat, parts in self.m.items():
            a = np.concatenate(parts).reshape(-1, WEIGHT)
            out[mat] = {k: a[:, c] for k, c in COLS.items()}
        return out

    def centroid(self):
        pts = np.concatenate([a["pos"] for a in self.arrays().values()])
        return (pts.min(0) + pts.max(0)) / 2


# ---------------------------------------------------------------------------
# cutting
# ---------------------------------------------------------------------------

def split(att, d):
    """Cuts triangles (T, 3, columns) where d (T, 3), given at their corners, is 0. Returns the part where
    d <= 0, the rest, and the points of the cut (K, 3)."""
    if not len(att):
        return att, att, np.zeros((0, 3))
    neg = d <= 0
    a, b = [att[neg.all(1)]], [att[~neg.any(1)]]
    seg = []
    for t in np.nonzero(neg.any(1) & ~neg.all(1))[0]:
        poly = ([], [])
        for i in range(3):
            j = (i + 1) % 3
            poly[0 if neg[t, i] else 1].append(att[t, i])
            if neg[t, i] != neg[t, j]:
                k = d[t, i] / (d[t, i] - d[t, j])
                q = att[t, i] + (att[t, j] - att[t, i]) * k
                q[ALPHA] = att[t, i if k < 0.5 else j, ALPHA]  # the class code there is not blended
                q[COLS["nrm"]] = normalize(q[COLS["nrm"]])
                poly[0].append(q)
                poly[1].append(q)
                seg.append(q[:3])
        for out, pl in zip((a, b), poly):
            for k in range(1, len(pl) - 1):
                out.append(np.stack([pl[0], pl[k], pl[k + 1]])[None])
    return np.concatenate(a), np.concatenate(b), np.array(seg).reshape(-1, 3)


def neck_wall(soup, o, up):
    """Down at the cut the neck already runs out over the shoulders; on a head that comes off, that would stand
    out like wings. Returns f(points) -> (points drawn in to the width the neck has a little higher up, the
    way out from its middle, how far outside that width they lay)."""
    P = np.concatenate([a[(own < 0) & (a[:, :, WEIGHT] > 0.5).all(1)][:, :, :3].reshape(-1, 3) for a, own in soup.values()])
    h = (P - o) @ up
    q = P[(h > 0.030) & (h < 0.055)]
    if len(q) < 30:
        return lambda p: (p, np.zeros_like(p), np.full(len(p), -1.0))
    e1 = normalize(v3(1, 0, 0) - up * up[0])
    e2 = np.cross(up, e1)
    u, v = (q - o) @ e1, (q - o) @ e2
    c = np.array([(u.min() + u.max()) / 2, (v.min() + v.max()) / 2])
    n = 24
    turn = lambda a, b: np.arctan2(b - c[1], a - c[0]) / (2 * math.pi) * n
    sec, r = turn(u, v).round().astype(int) % n, np.hypot(u - c[0], v - c[1])
    R = np.array([r[sec == k].max() if (sec == k).any() else np.nan for k in range(n)])
    ok = ~np.isnan(R)
    R = np.interp(np.arange(n), np.arange(n)[ok], R[ok], period=n)
    R = np.minimum(R, 1.15 * np.median(R)) * 1.02

    def f(p):
        a, b, k = (p - o) @ e1, (p - o) @ e2, (p - o) @ up
        r = np.maximum(np.hypot(a - c[0], b - c[1]), 1e-6)
        lim = np.interp(turn(a, b), np.arange(n), R, period=n)
        out = (np.outer(a - c[0], e1) + np.outer(b - c[1], e2)) / r[:, None]
        far = np.where(k < 0.045, r - lim, -1.0)
        return p - out * np.maximum(far, 0.0)[:, None], out, far
    return f


def take(soup, part, plane):
    """Takes a limb out of the soup: its gear and the figure's own surface as far as it belongs to the limb,
    beyond plane = (point, normal pointing from the limb to the body). Returns (limb, what stays of the
    model, points where the limb's surface crosses the plane)."""
    o, nn = plane
    pi, li = list(PARTS).index(part), LIMBS.index(part)
    torso = list(PARTS).index("torso")
    limb, rest, pts = Mesh(), {}, []
    wall = neck_wall(soup, o, -nn) if part == "head" else None
    for mat, (a, own) in soup.items():
        w = a[:, :, WEIGHT + li]
        body = (own < 0) & (w > 0.02).any(1)
        gear, whole = own == pi, own == pi + WHOLE
        limb.put(mat, a[whole])
        keep, kown = [a[~body & ~gear & ~whole]], [own[~body & ~gear & ~whole]]

        def stays(q, who):
            keep.append(q)
            kown.append(np.full(len(q), who))
        for sel, who in ((body, -1), (gear, torso)):
            on = a[sel]
            if who < 0 and part != "head":  # between arm and chest, thigh and hip: where it belongs to both alike
                on, off, _ = split(on, 0.5 - on[:, :, WEIGHT + li])
                stays(off, who)
            on, off, seg = split(on, (on[:, :, :3] - o) @ nn)
            stays(off, who)
            if who < 0 and wall and len(on):
                q = on.reshape(-1, on.shape[2]).copy()
                q[:, :3], out, far = wall(q[:, :3])
                stays(split(on, far.reshape(-1, 3))[1], who)      # the shoulders stay with the body
                q[far > 0, COLS["nrm"]] = out[far > 0]
                on = q.reshape(on.shape)
                seg = wall(seg)[0] if len(seg) else seg
            if who < 0:
                pts.append(seg)
            limb.put(mat, on)
        rest[mat] = (np.concatenate(keep), np.concatenate(kown))
    return limb, rest, np.concatenate(pts)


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
    rad = np.minimum(np.minimum(rad, sm * 1.08), 1.25 * np.median(rad))
    rad = 0.5 * rad + 0.25 * (np.roll(rad, 1) + np.roll(rad, -1))
    return np.zeros(2), rad


# ---------------------------------------------------------------------------
# wound caps
# ---------------------------------------------------------------------------

def _uv(name):
    return glb.pal_uv(name)


def _tri(mesh, a, b, c, color, out_dir, normals=None, occ=0.9, mat="cloth"):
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
    mesh.add(mat, [a, b, c], ns, [uv, uv, uv], [[o, o, o, 0.0] for o in occs])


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
    # the neck: half way up, sloping down to the front, so it shows above the collar
    nk, up = g["neck"], normalize(v3(0, 1, 0.22))
    k = float(np.linalg.norm(g["head"] - nk)) / 0.07
    out["neck"] = (nk + v3(0, 0.036, 0.008) * k, -up, up, v3(1, 0, 0))
    for s, sx in (("L", 1.0), ("R", -1.0)):
        a = normalize(g["forearm_" + s] - g["upperarm_" + s])          # down the arm
        out["upperarm_" + s] = (g["upperarm_" + s] + a * 0.035, -a, normalize(v3(sx, -0.5, 0.0)), v3(0, 0, 1))
        a = normalize(g["shin_" + s] - g["thigh_" + s])
        out["thigh_" + s] = (g["thigh_" + s] + a * 0.06, -a, normalize(v3(sx * 0.3, -1.0, 0.0)), v3(1, 0, 0))
    return out


def collar_floor(mesh, soup, o, nn, e1, e2):
    """Between a stump and the collar one would look into the hollow jacket: a dark floor that ends at the jacket or
    the collar, whichever is closer."""
    pts = []
    for a, own in soup.values():
        a = a[(own == list(PARTS).index("torso")) | a[:, :, COLS["cuv"]].any(axis=(1, 2))]     # (clothes have a place in the fold textures)
        pts.append(split(a, (a[:, :, :3] - o) @ nn)[2])
    q = np.concatenate(pts) - o
    u, v = q @ e1, q @ e2
    sec, d = (np.arctan2(v, u) / (2 * math.pi) * SEGS).round().astype(int) % SEGS, np.hypot(u, v)
    near = d < 0.16
    r = np.array([d[near & (sec == k)].min() if (near & (sec == k)).any() else np.nan for k in range(SEGS)])
    ok = ~np.isnan(r)
    if ok.sum() < 4:
        return
    r = np.interp(np.arange(SEGS), np.arange(SEGS)[ok], r[ok], period=SEGS)
    r = np.minimum(np.minimum(r, np.roll(r, 1)), np.roll(r, -1)) * 0.99
    ring = [o + (e1 * math.cos(t) + e2 * math.sin(t)) * r[k] for k, t in enumerate(2 * math.pi * np.arange(SEGS) / SEGS)]
    for k in range(SEGS):
        _tri(mesh, o, ring[k], ring[(k + 1) % SEGS], "gore_dark", -nn, occ=0.45)


# where the shield breaks: height over its middle and how far to the side (m), from its foot to its head
CRACK = ((-0.60, 0.020), (-0.33, 0.034), (-0.21, -0.030), (-0.06, 0.026), (0.07, -0.036), (0.20, 0.018), (0.34, -0.024), (0.60, 0.010))


def shield_halves(sk, geo):
    """The shield torn in two from top to bottom along CRACK: [(name, Mesh)], the bright edge of the tear on both."""
    c = sk.gpos["shield"]
    extra = CS.attributes(sk, geo)
    halves = [Mesh(), Mesh()]
    for m, (pos, nrm, uv, jnt) in geo.arrays().items():
        on = np.repeat(jnt[0::3] == sk.idx("shield"), 3)
        if not on.any():
            continue
        e = extra[m]
        a = np.concatenate([pos, nrm, uv, e["COLOR_0"], e.get("TEXCOORD_3", np.zeros((len(pos), 2))), np.zeros((len(pos), len(LIMBS)))], 1)
        rest = a[on].astype(np.float64).reshape(-1, 3, WEIGHT + len(LIMBS))
        for (y0, x0), (y1, x1) in zip(CRACK, CRACK[1:]):       # band by band: within one the crack is straight
            band, rest, _ = split(rest, rest[:, :, 1] - (c[1] + y1)) if y1 < CRACK[-1][0] else (rest, rest[:0], None)
            left, right, _ = split(band, (c[0] + x0 + (x1 - x0) * (band[:, :, 1] - c[1] - y0) / (y1 - y0)) - band[:, :, 0])
            halves[0].put(m, left)
            halves[1].put(m, right)
    for h, side in zip(halves, (-1.0, 1.0)):                    # the torn sheet: bare steel between front and back
        for (y0, x0), (y1, x1) in zip(CRACK, CRACK[1:]):
            y0, y1 = max(y0, -0.475), min(y1, 0.475)
            q = [c + v3(x, y, z) for x, y, z in ((x0, y0, -0.002), (x1, y1, -0.002), (x1, y1, 0.036), (x0, y0, 0.036))]
            for t in ((0, 1, 2), (0, 2, 3)):
                _tri(h, q[t[0]], q[t[1]], q[t[2]], "steel_edge", v3(side, 0.0, 0.0), occ=1.0, mat="metal")
    return [("shield_a", halves[0]), ("shield_b", halves[1])]


def model_parts(sk, geo, seed=1):
    """{node name: (Mesh in rest space, node origin, node basis, wound (origin, basis) or None)}."""
    soup = _soup(sk, geo)
    cs = cuts(sk)
    order = list(PARTS)
    out, stumps, shut = {}, {}, Mesh()

    def across(n, hint):
        e1 = normalize(hint - n * np.dot(hint, n))
        return e1, np.cross(n, e1)
    for part in LIMBS:
        cut, on_bone = STUMPS[part]
        o, nn, n_out, hint = cs[cut]
        kind = "neck" if part == "head" else "limb"
        mesh, soup, pts = take(soup, part, (o, nn))
        # the outline of the cut, seen from the body (the piece's cap) and from the piece (the body's)
        e1, e2 = across(nn, hint)
        if kind == "neck" and len(pts) > 20:    # round the middle of the neck, which lies behind its joint
            mid = [np.percentile((pts - o) @ e, (10, 90)).mean() for e in (e1, e2)]
            o = o + e1 * mid[0] + e2 * mid[1]
        _, radii = section(pts, o, e1, e2, 0.06)
        mesh.extend(wound_cap(o, nn, e1, radii * 1.03, kind, seed + len(out)))
        out[part] = (mesh, mesh.centroid(), np.eye(3), (o, frame_for(nn, e1)))
        f1, f2 = across(-nn, hint)
        _, rb = section(pts, o, f1, f2, 0.06)
        end = wound_cap(o, -nn, f1, rb * 1.01, kind, seed + 40 + len(stumps))
        if kind == "neck":
            collar_floor(end, soup, o + nn * 0.022, nn, f1, f2)
        shut.extend(end)
        # what the game puts on the body, whose limb has shrunk into the joint: a neck standing in the
        # collar, a cap over the hole at a shoulder or hip
        if part == "head":
            cap, centre, n_out = end, o, -nn
            wide = 2.2 * float(np.median(rb))       # as far as there is skin under the collar
            for mat, (a, own) in soup.items():
                r = np.hypot(a[:, :, 0] - o[0], a[:, :, 2] - sk.gpos["neck"][2])
                near = (own < 0) & (a[:, :, WEIGHT] > 0.3).all(1) & (r < wide).all(1)
                cap.put(mat, a[near])
        else:
            centre = sk.gpos[cut] + n_out * (0.01 if cut.startswith("upperarm") else 0.02)
            cap = wound_cap(centre, n_out, hint, radii * 0.95, kind, seed + 40 + len(stumps))
        stumps[part] = on_bone
        out["stump_" + part] = (cap, centre, frame_for(n_out, hint), None)
    for part in ("torso", "weapon", "shield"):
        mesh = Mesh()
        for mat, (a, own) in soup.items():
            mesh.put(mat, a[(own == order.index(part)) | ((own < 0) & (part == "torso"))])
        if part == "torso":  # the trunk, with the stumps of everything it lost
            mesh.extend(shut)
        if mesh.m:
            out[part] = (mesh, mesh.centroid(), np.eye(3), None)
    if "shield" in sk.names:
        for part, mesh in shield_halves(sk, geo):
            out[part] = (mesh, mesh.centroid(), np.eye(3), None)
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


def _mesh_into(g, name, mesh, origin, basis, textures):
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
        if a["cuv"].any():
            extra[mat]["TEXCOORD_3"] = a["cuv"].astype(np.float32)
    return g.mesh(name, _Soup(geo_arr), extra=extra, textures=textures, opaque=tuple(textures))


def write(built, path=OUT):
    """built: {model: (sk, geo)}. Writes gore.glb; returns the triangle count per model."""
    g = GLTF()
    root = g.node("gore")
    tris = {}
    for model, (sk, geo) in built.items():
        parts, stumps = model_parts(sk, geo)
        tris[model] = {}
        # a painted face: a material of its own for every model that has one (CharShading goes by "face")
        textures = {f"{m}_{model}": (t() if callable(t) else t) for m, t in geo.textures.items()}
        for part, (mesh, origin, basis, wound) in parts.items():
            name = f"{model}__{part}"
            mesh.m = {f"{m}_{model}" if m in geo.textures else m: d for m, d in mesh.m.items()}
            mi = _mesh_into(g, name, mesh, origin, basis, textures)
            if part.startswith("stump_"):
                on_bone = stumps[part[6:]]
                rel = origin - sk.gpos[on_bone]
            else:
                rel = origin - sk.gpos["shield" if part.startswith("shield_") else PARTS[part][0]]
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
    for m in sys.argv[1:] or (None,) + TROOPS:       # gen_gore.py [soldier_snow ...]: only these files
        names = MODELS if m is None else (m,)
        print(write({n: chars[n][0]() for n in names}, OUT if m is None else OUT.replace(".glb", "_%s.glb" % m)), "%.1fs" % (time.time() - t), flush=True)
