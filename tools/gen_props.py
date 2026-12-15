"""Static world props: buildings, the Ministry, walls, the dictator statue, street furniture,
vehicles and camp clutter of Kaldor. Everything is built from the primitives of glb.py.

Style: still clean low-poly, but closer to a real 1930s-1970s Eastern-European city: chamfered
edges, framed windows with mullions, sills and lintels, cornices and string courses, plinths,
balconies, drainpipes, roof furniture; props built from their real parts (planks, hoops, slats,
rivets, horns, tyres ...). Hidden faces are skipped where it is cheap to do so (qbox) to keep the
triangle counts of the 126 buildings of the city low.
"""
import json
import math
import os
import random
from contextlib import contextmanager

import numpy as np

import glb
from glb import GLTF, Geo, basis_from_axis, euler_deg, normalize, round_sides, v3, write_static

META = {}
UP = (0, 1, 0)


def tessellation(edge, max_sides=None):
    """Decorator: round parts of this model are tessellated for a target edge length of `edge` metres
    (glb.DETAIL). Buildings, seen from the street and placed by the hundred, use coarser circles than
    the props the camera gets close to."""
    def deco(fn):
        def wrapped(*a, **k):
            old = dict(glb.DETAIL)
            glb.DETAIL["edge"] = edge
            if max_sides:
                glb.DETAIL["max_sides"] = max_sides
            try:
                return fn(*a, **k)
            finally:
                glb.DETAIL.update(old)
        wrapped.__name__ = fn.__name__
        wrapped.__doc__ = fn.__doc__
        return wrapped
    return deco


@contextmanager
def polygonal():
    """Round parts made inside keep exactly the number of sides asked for (octagonal kiosks, hexagonal
    nuts): no automatic re-tessellation."""
    old = glb.DETAIL["max_sides"]
    glb.DETAIL["max_sides"] = 0
    try:
        yield
    finally:
        glb.DETAIL["max_sides"] = old


def collide(name, *boxes):
    """Register collision boxes: (center xyz, size xyz)."""
    META[name] = {"boxes": [{"c": [round(float(x), 3) for x in c], "s": [round(float(x), 3) for x in s]}
                            for c, s in boxes]}


# ---------------------------------------------------------------------------
# Geometry helpers (local to the props; glb.py is shared with the characters)
# ---------------------------------------------------------------------------

@contextmanager
def frame(geos, origin, right, normal, up=UP):
    """Local frame for all given Geos: x = right, y = up, z = normal (out of a wall), at origin."""
    if isinstance(geos, Geo):
        geos = [geos]
    R = np.column_stack([v3(right), v3(up), v3(normal)])
    assert np.linalg.det(R) > 0, "frame must be right-handed (right = up x normal)"
    for gg in geos:
        gg.push(R, origin)
    try:
        yield
    finally:
        for gg in geos:
            gg.pop()


_QF = {  # face key -> (axis, sign)
    "X": (0, 1), "x": (0, -1), "Y": (1, 1), "y": (1, -1), "Z": (2, 1), "z": (2, -1),
}


def qbox(g, c, size, color, mat="stone", faces="xXyYzZ", rot=None, colors=None):
    """Box that only emits the listed faces (X=+x, x=-x, Y=+y, ...): skips faces hidden against a wall."""
    c = v3(c)
    h = v3(size) / 2
    R = np.eye(3) if rot is None else np.array(rot)
    for f in faces:
        ax, sg = _QF[f]
        o = [i for i in range(3) if i != ax]
        pts = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = [0.0, 0.0, 0.0]
            p[ax] = sg * h[ax]
            p[o[0]] = a * h[o[0]]
            p[o[1]] = b * h[o[1]]
            pts.append(R @ v3(p) + c)
        d = [0.0, 0.0, 0.0]
        d[ax] = sg
        g._oriented(pts, R @ v3(d), (colors or {}).get(f, color), 0, mat)


def extrude(g, outline, y0, y1, color, mat="stone", side_color=None):
    """Extrude a star-shaped 2D outline [(x, z), ...] between y0 and y1 (caps fanned from the centroid)."""
    n = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n))
    cx = sum(p[0] for p in outline) / n
    cz = sum(p[1] for p in outline) / n
    for y, s in ((y1, 1), (y0, -1)):
        for i in range(n):
            j = (i + 1) % n
            g._oriented([v3(cx, y, cz), v3(outline[i][0], y, outline[i][1]), v3(outline[j][0], y, outline[j][1])],
                        v3(0, s, 0), color, 0, mat)
    for i in range(n):
        j = (i + 1) % n
        ex, ez = outline[j][0] - outline[i][0], outline[j][1] - outline[i][1]
        nrm = v3(ez, 0, -ex) if area > 0 else v3(-ez, 0, ex)
        g._oriented([v3(outline[i][0], y0, outline[i][1]), v3(outline[j][0], y0, outline[j][1]),
                     v3(outline[j][0], y1, outline[j][1]), v3(outline[i][0], y1, outline[i][1])], nrm,
                    side_color or color, 0, mat)


def quad(g, pts, color, mat="stone", double=False):
    g.poly([v3(p) for p in pts], color, 0, mat)
    if double:
        g.poly([v3(p) for p in reversed(pts)], color, 0, mat)


def beam(g, p0, p1, w, t, color, mat="cloth", up=UP, bevel=None, faces=None):
    """Square timber / steel bar from p0 to p1, cross-section w (along `side`) x t. Timber (mat "cloth")
    gets softly rounded long edges by default (bevel=None); bevel=0 keeps a hard box."""
    p0, p1 = v3(p0), v3(p1)
    a = p1 - p0
    L = float(np.linalg.norm(a))
    a = a / L
    upv = v3(up)
    if abs(np.dot(upv, a)) > 0.95:
        upv = v3(0, 0, 1) if abs(a[2]) < 0.9 else v3(1, 0, 0)
    side = normalize(np.cross(upv, a))
    top = np.cross(a, side)
    R = np.column_stack([side, a, top])  # local y runs along the beam
    c = (p0 + p1) / 2
    if bevel is None:
        bevel = min(0.025, max(0.006, 0.2 * min(w, t))) if (mat == "cloth" and faces is None and min(w, t) >= 0.03) \
            else 0.0
    if bevel > 0:
        bar(g, p0, p1, w, t, color, mat, side, top, bevel)
    else:
        qbox(g, c, (w, L, t), color, mat, faces or "xXzZyY", rot=R)


def bar(g, p0, p1, w, t, color, mat, side, top, bevel, caps=True):
    """Bar with rounded long edges: an octagonal section (chamfers shaded as fillets) and flat ends."""
    p0, p1 = v3(p0), v3(p1)
    hw, ht = w / 2, t / 2
    b = min(bevel, hw * 0.45, ht * 0.45)
    sec = [(hw, -ht + b), (hw, ht - b), (hw - b, ht), (-hw + b, ht), (-hw, ht - b), (-hw, -ht + b), (-hw + b, -ht),
           (hw - b, -ht)]
    fn = [(1, 0), (1, 0), (0, 1), (0, 1), (-1, 0), (-1, 0), (0, -1), (0, -1)]  # face each point lies on
    P = lambda e, k: e + side * sec[k][0] + top * sec[k][1]
    N = lambda k: side * fn[k][0] + top * fn[k][1]
    for k in range(8):
        j = (k + 1) % 8
        quadp = [P(p0, k), P(p0, j), P(p1, j), P(p1, k)]
        mid = side * (sec[k][0] + sec[j][0]) + top * (sec[k][1] + sec[j][1])
        g._oriented(quadp, mid, color, 0, mat, normals=[N(k), N(j), N(j), N(k)])
    if caps:
        d = normalize(p1 - p0)
        g._oriented([P(p0, k) for k in range(8)], -d, color, 0, mat)
        g._oriented([P(p1, k) for k in range(8)], d, color, 0, mat)


def rot_between(a, b):
    """Rotation matrix turning unit vector a onto b."""
    a, b = normalize(v3(a)), normalize(v3(b))
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else euler_deg(180, 0, 0)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1 / (1 + c))


def loft(g, rings, color, mat="cloth", smooth=True, close=True, cap0=False, cap1=False, colors=None,
         flip=False, inward=False, center=None, crease=None):
    """Skin a sequence of rings (lists of equal length of 3D points). Closed rings face away from their
    centre (towards it with inward=True); open strips keep their winding (reversed with flip=True).
    Smooth normals are the average of the adjacent face normals. colors: one per ring gap.
    center: reference point for the orientation of closed shapes with flat ends (pillows).
    crease: with smooth shading, edges sharper than this many degrees stay hard (armour plates, stones)."""
    rings = [[v3(p) for p in r] for r in rings]
    nr, n = len(rings), len(rings[0])
    span = n if close else n - 1
    centers = [sum(r, v3(0, 0, 0)) / n for r in rings]
    fn = {}
    for i in range(nr - 1):
        m = (centers[i] + centers[i + 1]) / 2 if center is None else v3(center)
        for j in range(span):
            k = (j + 1) % n
            a, b, c, d = rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]
            f = np.cross(c - a, d - b)
            if np.linalg.norm(f) < 1e-12:
                fn[(i, j)] = v3(0, 0, 0)
                continue
            f = normalize(f)
            if close:
                want = (a + b + c + d) / 4 - m
                if inward:
                    want = -want
                if np.dot(f, want) < 0:
                    f = -f
            elif flip:
                f = -f
            fn[(i, j)] = f
    vn = {}
    cos_c = math.cos(math.radians(crease)) if crease is not None else -2.0
    if smooth:
        for i in range(nr):
            for j in range(n):
                adj = []
                for di in (i - 1, i):
                    for dj in ((j - 1) % n if close else j - 1, j):
                        if (di, dj) in fn and np.linalg.norm(fn[(di, dj)]) > 1e-9:
                            adj.append(fn[(di, dj)])
                vn[(i, j)] = adj

    def corner_n(key, face):
        acc = v3(0, 0, 0)
        for f in vn[key]:
            if np.dot(f, face) >= cos_c:
                acc = acc + f
        return normalize(acc) if np.linalg.norm(acc) > 1e-9 else face

    for i in range(nr - 1):
        col = colors[i] if colors else color
        for j in range(span):
            k = (j + 1) % n
            pts = [rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]]
            idx = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
            out = fn[(i, j)]
            if np.linalg.norm(out) < 1e-9:
                continue
            if smooth:
                g._oriented(pts, out, col, 0, mat, normals=[corner_n(x, out) for x in idx])
            else:
                g._oriented(pts, out, col, 0, mat)
    if cap0:
        out = centers[0] - centers[1]
        g._oriented(rings[0], out, colors[0] if colors else color, 0, mat)
    if cap1:
        out = centers[-1] - centers[-2]
        g._oriented(rings[-1], out, colors[-1] if colors else color, 0, mat)


def ellipse_ring(c, rx, rz, n, y=None, phase=0.0, axis="y"):
    """Ring of n points: an ellipse around the y axis (or z axis) through c."""
    c = v3(c)
    out = []
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        if axis == "y":
            out.append(c + v3(math.cos(a) * rx, 0, math.sin(a) * rz))
        else:  # around z: x/y ellipse
            out.append(c + v3(math.cos(a) * rx, math.sin(a) * rz, 0))
    return out


def rock(g, c, r, color, rng, mat="stone", flat=0.6, segs=6, rings=3):
    """Irregular stone: a jittered, flattened low-poly sphere with flat shading."""
    c = v3(c)
    pts = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        row = []
        for j in range(segs):
            th = 2 * math.pi * (j + 0.5 * (i % 2)) / segs
            k = rng.uniform(0.75, 1.15) if 0 < i < rings else 1.0
            row.append(c + v3(r * k * math.sin(phi) * math.cos(th), r * flat * math.cos(phi) * (1 if i else 1),
                              r * k * math.sin(phi) * math.sin(th)))
        pts.append(row)
    for i in range(rings):
        for j in range(segs):
            k = (j + 1) % segs
            quadp = [pts[i][j], pts[i][k], pts[i + 1][k], pts[i + 1][j]]
            cen = sum(quadp, v3(0, 0, 0)) / 4
            if i == 0:
                g._oriented([quadp[0], quadp[2], quadp[3]], cen - c, color, 0, mat)
            elif i == rings - 1:
                g._oriented([quadp[0], quadp[1], quadp[2]], cen - c, color, 0, mat)
            else:
                g._oriented([quadp[0], quadp[1], quadp[2]], cen - c, color, 0, mat)
                g._oriented([quadp[0], quadp[2], quadp[3]], cen - c, color, 0, mat)


def spline_path(pts, step=None, max_turn=12.0):
    """Catmull-Rom resampling of a polyline: spans next to a bend get extra points (about one per
    `max_turn` degrees of turning), straight spans stay single segments."""
    pts = [v3(p) for p in pts]
    n = len(pts)
    if n < 3:
        return pts
    def ang(a, b):
        la, lb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
        if la < 1e-9 or lb < 1e-9:
            return 0.0
        return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b)) / (la * lb)))))

    out = []
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[0] - (pts[1] - pts[0])
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else pts[-1] + (pts[-1] - pts[-2])
        # how much the curve turns over this span: chord against the spline tangents at both ends
        turn = ang(p2 - p0, p3 - p1)
        m = max(1, min(8, int(math.ceil(turn / max_turn))))
        for k in range(m):
            t = k / m
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


def curve_tube(g, pts, r, color, mat="metal", sides=6, r_end=None, smooth=True, caps=True, max_turn=15.0):
    """Tube along a polyline (bent bars, ropes, branches). Smooth tubes follow a spline through the
    points and get enough sides to look round; smooth=False keeps the faceted polyline (wire)."""
    r_end = r if r_end is None else r_end
    if smooth:
        pts = spline_path(pts, max_turn=max_turn)
        sides = round_sides(max(sides, 6), max(r, r_end))
    pts = [v3(p) for p in pts]
    rings, nrms = [], []
    n = len(pts)
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + float(np.linalg.norm(pts[i] - pts[i - 1])))
    total = cum[-1] or 1.0
    u = None
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = normalize(pts[i + 1] - pts[i]) + normalize(pts[i] - pts[i - 1])
        t = normalize(t)
        helper = v3(0, 1, 0) if abs(t[1]) < 0.9 else v3(1, 0, 0)
        if u is None:
            u = normalize(np.cross(helper, t))
        else:  # parallel transport of the previous u
            u = normalize(u - t * np.dot(u, t))
        w = np.cross(t, u)
        rr = r + (r_end - r) * cum[i] / total
        dirs = [u * math.cos(2 * math.pi * j / sides) + w * math.sin(2 * math.pi * j / sides) for j in range(sides)]
        rings.append([p + d * rr for d in dirs])
        nrms.append(dirs)
    if not smooth:
        loft(g, rings, color, mat, smooth=False, cap0=caps, cap1=caps)
        return
    for i in range(n - 1):
        for j in range(sides):
            k = (j + 1) % sides
            pq = [rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]]
            nq = [nrms[i][j], nrms[i][k], nrms[i + 1][k], nrms[i + 1][j]]
            g._oriented(pq, nq[0] + nq[1] + nq[2] + nq[3], color, 0, mat, normals=nq)
    if caps:
        g._oriented(rings[0], pts[0] - pts[1], color, 0, mat)
        g._oriented(rings[-1], pts[-1] - pts[-2], color, 0, mat)


def fillet_poly(pts, radii, n=2, closed=True):
    """Round the corners of a polygon / polyline (2D or 3D points): corner i becomes n + 1 points of a
    quadratic Bezier between the points radii[i] back along both edges (at most 45 % of an edge).
    Every corner yields the same number of points, so rings filleted alike can still be lofted."""
    P = [np.asarray(p, dtype=float) for p in pts]
    m = len(P)
    if not hasattr(radii, "__len__"):
        radii = [radii] * m
    out = []
    for i in range(m):
        if not closed and (i == 0 or i == m - 1):
            out.append(P[i])
            continue
        a, b = P[i - 1], P[(i + 1) % m]
        ea, eb = a - P[i], b - P[i]
        la, lb = float(np.linalg.norm(ea)), float(np.linalg.norm(eb))
        if radii[i] <= 0 or la < 1e-9 or lb < 1e-9:
            out += [P[i]] * (n + 1)
            continue
        d = min(radii[i], 0.45 * la, 0.45 * lb)
        s, e = P[i] + ea / la * d, P[i] + eb / lb * d
        for k in range(n + 1):
            t = k / n
            out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * P[i] + t * t * e)
    return out


def fillet_sections(rings, radii, n=2):
    """Round a stack of equal-length rings lengthwise: each point column is filleted as an open
    polyline with radii[i] at ring i (the end rings stay as they are)."""
    cols = [fillet_poly([r[j] for r in rings], radii, n, closed=False) for j in range(len(rings[0]))]
    return [[cols[j][i] for j in range(len(cols))] for i in range(len(cols[0]))]


def rivets(g, pts, normal, color="steel_dark", r=0.025, mat="metal"):
    """Tiny four-sided rivet heads (pyramids) on a plate."""
    nrm = normalize(v3(normal))
    for p in pts:
        p = v3(p)
        g.cone(p, p + nrm * r * 0.8, r, color, 0, mat, sides=4)


# --- mouldings: a 2D profile swept along a path (cornices, string courses, architraves, sills) ---

def sweep(g, path, profile, color, mat="stone", axis=UP, closed=False, crease=40.0, colors=None, caps=True,
          bend=30.0):
    """Sweeps profile [(out, h), ...] along `path` (3D points in a plane perpendicular to `axis`).
    `out` runs along cross(tangent, axis) (away from the opening / the wall), `h` along `axis`.
    The profile is listed counter-clockwise in the (out, h) plane like a lathe profile: from the wall
    at the bottom outwards, up the face and back to the wall at the top. Corners are mitred; curved
    parts of the profile shade smooth (edges sharper than `crease` degrees stay crisp); gentle bends of
    the path (less than `bend` degrees per corner: arches, curves) shade smooth along the path too."""
    path = [v3(p) for p in path]
    ax = normalize(v3(axis))
    n = len(path)
    segs = n if closed else n - 1
    seg_out = []
    for i in range(segs):
        t = normalize(path[(i + 1) % n] - path[i])
        seg_out.append(normalize(np.cross(t, ax)))
    mit = []
    for i in range(n):
        if closed:
            a, b = seg_out[i - 1], seg_out[i % segs]
        else:
            a = seg_out[max(i - 1, 0)]
            b = seg_out[min(i, segs - 1)]
        m = normalize(a + b)
        mit.append(m / max(float(np.dot(m, a)), 0.2))
    np_ = len(profile)
    pn = []
    for i in range(np_ - 1):
        do = profile[i + 1][0] - profile[i][0]
        dh = profile[i + 1][1] - profile[i][1]
        ln = math.hypot(do, dh) or 1.0
        pn.append((dh / ln, -do / ln))
    cos_c = math.cos(math.radians(crease))

    def vn(i, seg):
        own = pn[seg]
        other = seg - 1 if i == seg else seg + 1
        if 0 <= other < len(pn):
            o = pn[other]
            if own[0] * o[0] + own[1] * o[1] >= cos_c:
                m = (own[0] + o[0], own[1] + o[1])
                ln = math.hypot(*m) or 1.0
                return (m[0] / ln, m[1] / ln)
        return own

    P = lambda i, k: path[i % n] + mit[i % n] * profile[k][0] + ax * profile[k][1]
    cos_b = math.cos(math.radians(bend))

    def vdir(i, s_):  # outward direction used for the normals at path vertex i of segment s_
        so = seg_out[s_]
        if not closed and (i == 0 or i == n - 1):
            return so
        a, b = seg_out[(i - 1) % segs], seg_out[i % segs]
        return normalize(a + b) if float(np.dot(a, b)) >= cos_b else so

    for s_ in range(segs):
        i0, i1 = s_, s_ + 1
        so = seg_out[s_]
        d0, d1 = vdir(i0 % n, s_), vdir(i1 % n, s_)
        for k in range(np_ - 1):
            col = colors[k] if colors else color
            n0, n1 = vn(k, k), vn(k + 1, k)
            pts = [P(i0, k), P(i1, k), P(i1, k + 1), P(i0, k + 1)]
            nr = [d0 * n0[0] + ax * n0[1], d1 * n0[0] + ax * n0[1], d1 * n1[0] + ax * n1[1], d0 * n1[0] + ax * n1[1]]
            outward = so * pn[k][0] + ax * pn[k][1]
            g._oriented(pts, outward, col, 0, mat, normals=nr)
    if caps and not closed:
        lo = min(p_[0] for p_ in profile)
        hm = (min(p_[1] for p_ in profile) + max(p_[1] for p_ in profile)) / 2
        for i, sgn in ((0, -1), (n - 1, 1)):
            t = normalize(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]) * sgn
            c = path[i] + mit[i] * lo + ax * hm
            ring = [P(i, k) for k in range(np_)]
            for k in range(np_ - 1):
                g._oriented([c, ring[k], ring[k + 1]], t, colors[k] if colors else color, 0, mat)


def ring_moulding(g, w, d, y, profile, color, mat="stone", cx=0.0, cz=0.0, colors=None, crease=40.0):
    """A moulding round a w x d footprint at height y (string course, cornice, plinth cap)."""
    path = [v3(cx - w / 2, y, cz + d / 2), v3(cx + w / 2, y, cz + d / 2), v3(cx + w / 2, y, cz - d / 2),
            v3(cx - w / 2, y, cz - d / 2)]
    sweep(g, path, profile, color, mat, axis=UP, closed=True, colors=colors, crease=crease)


def arc_pts(c, r, a0, a1, n):
    """n+1 points of a 2D arc (degrees), as (x, y) tuples."""
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def prof_cornice(out, hgt, steps=4):
    """Crowning cornice: a fillet, a hollow cove up to the soffit, the corona with rounded arrises and
    a convex ovolo running back to the wall on top. Fits in [0, out] x [0, hgt]."""
    o, H = out, hgt
    o1, h1 = 0.08 * o, 0.08 * H
    r1 = min(0.35 * o, 0.28 * H)
    hs = h1 + r1
    r2 = min(0.1 * o, 0.08 * H)
    hc = hs + 0.3 * H
    p = [(0.0, 0.0), (o1, 0.0), (o1, h1)]
    p += arc_pts((o1 + r1, h1), r1, 180, 90, steps)[1:]          # cove (centre in the air: hollow)
    p += arc_pts((o - r2, hs + r2), r2, -90, 0, 2)                # rounded nosing of the corona
    p += arc_pts((o - r2, hc - r2), r2, 0, 90, 2)
    o2 = 0.78 * o
    r3 = min(H - hc, o2 * 0.8)
    p += arc_pts((o2 - r3, hc), r3, 0, 90, steps)                 # ovolo (centre in the stone: convex)
    if H - (hc + r3) > 1e-3:
        p.append((o2 - r3, H))
    p.append((0.0, max(H, hc + r3)))
    return p


def prof_base(out, hgt, steps=3):
    """Base moulding (plinth to wall): a torus on the plinth, a small fillet and a hollow cove running
    up into the wall face. Fits in [0, out] x [0, hgt]."""
    rt = min(0.32 * out, 0.36 * hgt)
    p = [(out * 0.96, 0.0)] + arc_pts((out - rt, rt), rt, -75, 90, steps + 1)[1:]
    x1, y1 = (out - rt) * 0.72, 2 * rt
    p.append((x1, y1))
    for k in range(1, steps + 2):
        a = math.radians(90.0 * k / (steps + 1))
        p.append((x1 * (1 - math.sin(a)), hgt - (hgt - y1) * math.cos(a)))
    return p


def prof_cove(out, hgt, n=4):
    """Cavetto under a cornice: a hollow quarter rising steeply from the wall and flattening out at the
    top. Fits in [0, out] x [0, hgt]."""
    o0 = out * 0.06
    p = [(0.0, 0.0)]
    for k in range(n + 1):
        t = math.radians(90.0 * k / n)
        p.append((o0 + (out - o0) * (1 - math.cos(t)), hgt * math.sin(t)))
    p.append((0.0, hgt))
    return p


def prof_hood(out, hgt):
    """Window hood: a small cornice (fillet, cove, a corona with a rounded nose, a weathered top)."""
    r1 = min(out * 0.4, hgt * 0.35)
    p = [(0.0, 0.0), (out * 0.15, 0.0)] + arc_pts((out * 0.15 + r1, 0.0), r1, 180, 90, 2)[1:]
    r2 = min(out * 0.15, hgt * 0.2)
    p += arc_pts((out - r2, r1 + r2), r2, -90, 90, 2)
    p.append((0.0, hgt))
    return p


def prof_band(out, hgt, r=None):
    """String course / floor band: a flat band with rounded upper and lower arrises and a sloped top."""
    r = min(out * 0.45, hgt * 0.3) if r is None else r
    p = [(0.0, 0.0)]
    p += arc_pts((out - r, r), r, -90, 0, 3)
    p += arc_pts((out - r, hgt - r), r, 0, 70, 2)
    p.append((0.0, hgt + out * 0.25))
    return p


def prof_course(o0, out, hgt):
    """String course resting on a projecting plinth (starts at o0 on the plinth top): a band with
    rounded arrises and a convex ovolo running back up to the wall."""
    r = min((out - o0) * 0.45, hgt * 0.22)
    hb = hgt * 0.5
    p = [(o0, 0.0)] + arc_pts((out - r, r), r, -90, 0, 2) + arc_pts((out - r, hb - r), r, 0, 90, 2)
    r3 = min(out - r, hgt - hb)
    p += arc_pts((out - r - r3, hb), r3, 0, 90, 3)[1:]
    if out - r - r3 > 1e-3:
        p.append((0.0, hb + r3))
    return p


def prof_architrave(width, depth):
    """Window / door surround: outer quarter-round, a flat fascia, a small step and the inner reveal.
    Fits in [0, width] x [0, depth] (0 = the opening edge)."""
    r = min(depth * 0.45, width * 0.3)
    p = [(width, 0.0), (width, depth - r)]
    p += arc_pts((width - r, depth - r), r, 0, 90, 2)[1:]
    p += [(width * 0.25, depth), (0.0, 0.0)]
    return p


def prof_sill(out, hgt):
    """Window sill: underside with a drip, a rounded nose and a top sloping down away from the wall."""
    r = min(hgt * 0.45, out * 0.25)
    r2 = r * 0.6
    p = [(0.0, -hgt)]
    p += arc_pts((out - r, -hgt + r), r, -90, 0, 2)
    p += arc_pts((out - r2, -r2), r2, 0, 90, 1)
    p.append((0.0, hgt * 0.22))
    return p


def bbox(g, c, size, color, mat="stone", bevel=0.03, faces="xXyYzZ", rot=None, colors=None, rounded=True):
    """Bevelled box that only emits the listed faces (like qbox): edges between two listed faces get a
    rounded bevel, edges against a skipped face stay square so the box still meets the wall cleanly."""
    c = v3(c)
    h = v3(size) / 2
    bv = min(bevel, *(h * 0.45))
    if bv <= 1e-5:
        qbox(g, c, size, color, mat, faces, rot, colors)
        return
    R = np.eye(3) if rot is None else np.array(rot)
    have = {(ax, sg) for f in faces for ax, sg in [_QF[f]]}
    key = {v: k for k, v in _QF.items()}

    def ext(ax, sg):  # how far a face spans along axis `ax` towards side sg
        return h[ax] - (bv if (ax, sg) in have else 0.0)

    def pt(ax, sg, a1, s1, a2, s2, inset=True):
        p = [0.0, 0.0, 0.0]
        p[ax] = sg * h[ax]
        p[a1] = s1 * (ext(a1, s1) if inset else h[a1])
        p[a2] = s2 * (ext(a2, s2) if inset else h[a2])
        return R @ v3(p) + c

    fnorm = lambda ax, sg: R @ v3([sg if i == ax else 0 for i in range(3)])
    for ax, sg in have:
        o = [i for i in range(3) if i != ax]
        pts = [pt(ax, sg, o[0], s1, o[1], s2) for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        g._oriented(pts, fnorm(ax, sg), (colors or {}).get(key[(ax, sg)], color), 0, mat)
    # edges between two emitted faces
    for a in range(3):
        for b in range(a + 1, 3):
            cax = 3 - a - b
            for sa in (-1, 1):
                for sb in (-1, 1):
                    if (a, sa) not in have or (b, sb) not in have:
                        continue
                    pts, nrm = [], []
                    for sc in (-1, 1):
                        # point on face a (inset along b) and on face b (inset along a)
                        pa = [0.0, 0.0, 0.0]
                        pa[a] = sa * h[a]
                        pa[b] = sb * (h[b] - bv)
                        pa[cax] = sc * ext(cax, sc)
                        pb = [0.0, 0.0, 0.0]
                        pb[b] = sb * h[b]
                        pb[a] = sa * (h[a] - bv)
                        pb[cax] = sc * ext(cax, sc)
                        pts += [R @ v3(pa) + c, R @ v3(pb) + c]
                        nrm += [fnorm(a, sa), fnorm(b, sb)]
                    q = [pts[0], pts[1], pts[3], pts[2]]
                    qn = [nrm[0], nrm[1], nrm[3], nrm[2]]
                    out = fnorm(a, sa) + fnorm(b, sb)
                    g._oriented(q, out, color, 0, mat, normals=qn if rounded else None)
    # corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                sg = (sx, sy, sz)
                if not all((i, sg[i]) in have for i in range(3)):
                    continue
                pts, nrm = [], []
                for i in range(3):
                    p = [sg[j] * (h[j] - bv) for j in range(3)]
                    p[i] = sg[i] * h[i]
                    pts.append(R @ v3(p) + c)
                    nrm.append(fnorm(i, sg[i]))
                g._oriented(pts, R @ v3(sg), color, 0, mat, normals=nrm if rounded else None)


def sbox(g, c, size, color, mat="stone", faces="xXyYzZ", rot=None, colors=None, bevel=None):
    """qbox with softened arrises: masonry blocks, plinths, copings. The bevel scales with the block
    (at most 5 cm); thin slabs and single faces stay plain quads."""
    m = min(size)
    if bevel is None:
        bevel = min(0.05, 0.15 * m)
    if len(faces) < 2 or m < 0.04 or bevel < 0.006:
        qbox(g, c, size, color, mat, faces, rot, colors)
    else:
        bbox(g, c, size, color, mat, bevel, faces, rot, colors)


def stone(g, c, r, color, rng, mat="stone", flat=0.6, segs=9, rings=5, crease=38.0, rough=0.16):
    """Smooth field stone / chunk of concrete: a lumpy flattened sphere with low-frequency bumps,
    shaded smooth except for a few sharper fracture edges."""
    c = v3(c)
    lobes = [(v3(rng.uniform(-1, 1), rng.uniform(-0.6, 0.6), rng.uniform(-1, 1)), rng.uniform(-rough, rough))
             for _ in range(4)]
    rows = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        row = []
        for j in range(segs):
            th = 2 * math.pi * (j + 0.5 * (i % 2)) / segs
            d = v3(math.sin(phi) * math.cos(th), math.cos(phi), math.sin(phi) * math.sin(th))
            k = 1.0 + sum(a * float(np.dot(d, normalize(l))) ** 2 * (1 if a > 0 else 1) for l, a in lobes)
            k *= rng.uniform(0.96, 1.04) if 0 < i < rings else 1.0
            y = math.cos(phi) * flat
            if i == rings:
                y *= 0.55  # flat-ish underside resting on the ground
            row.append(c + v3(d[0] * r * k, y * r * k, d[2] * r * k))
        rows.append(row)
    rows[0] = [sum(rows[0], v3(0, 0, 0)) / segs] * segs
    rows[-1] = [sum(rows[-1], v3(0, 0, 0)) / segs] * segs
    loft(g, rows, color, mat, smooth=True, center=c, crease=crease)


def rock_smooth(g, c, r, color, rng, mat="stone", flat=0.6, segs=6, rings=3, crease=38.0):
    """Drop-in for rock(): a smooth, lumpy stone() that draws exactly as many numbers from `rng` as
    rock() would, so the layout of everything placed after it stays the same."""
    sub = random.Random(rng.random())
    for _ in range(segs * (rings - 1) - 1):
        rng.random()
    stone(g, c, r, color, sub, mat, flat=flat, segs=max(segs, 8), rings=max(rings, 4), crease=crease)


# ---------------------------------------------------------------------------
# Buildings
# ---------------------------------------------------------------------------

_HOLES = None  # openings of the facade being built (see facade_holes / holed_wall)


@contextmanager
def facade_holes():
    """While active, windows are set back into the wall: each registers its opening here and gets
    reveals; the caller then builds the wall face around the openings with holed_wall()."""
    global _HOLES
    prev, _HOLES = _HOLES, []
    try:
        yield _HOLES
    finally:
        _HOLES = prev


def holed_wall(g, x0, x1, y0, y1, holes, color, mat="stone", z=0.0):
    """Flat wall face (wall frame, facing +z) over x0..x1, y0..y1 with rectangular holes
    [(hx0, hy0, hx1, hy1), ...]: horizontal bands split around the holes, merged where they repeat."""
    hs = [(max(a, x0), max(b, y0), min(c, x1), min(d, y1)) for a, b, c, d in holes
          if c > x0 and a < x1 and d > y0 and b < y1]
    ys = sorted({y0, y1} | {b for _, b, _, _ in hs} | {d for _, _, _, d in hs})
    merged = []
    for ya, yb in zip(ys[:-1], ys[1:]):
        if yb - ya < 1e-6:
            continue
        ym = (ya + yb) / 2
        xs, cur = [], x0
        for a, c in sorted((a, c) for a, b, c, d in hs if b < ym < d):
            if a > cur + 1e-6:
                xs.append((cur, a))
            cur = max(cur, c)
        if x1 > cur + 1e-6:
            xs.append((cur, x1))
        if merged and merged[-1][2] == xs and abs(merged[-1][1] - ya) < 1e-6:
            merged[-1] = (merged[-1][0], yb, xs)
        else:
            merged.append((ya, yb, xs))
    for ya, yb, xs in merged:
        for a, c in xs:
            g._oriented([v3(a, ya, z), v3(c, ya, z), v3(c, yb, z), v3(a, yb, z)], v3(0, 0, 1), color, 0, mat)


def round_corners(g, W, D, y0, y1, b, color, mat="stone", cx=0.0, cz=0.0):
    """Rounded vertical arrises for a W x D block whose four faces were built inset by b at each end
    (holed_wall from b to width - b): one fillet-shaded strip per corner."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            A = lambda y: v3(cx + sx * W / 2, y, cz + sz * (D / 2 - b))
            B = lambda y: v3(cx + sx * (W / 2 - b), y, cz + sz * D / 2)
            na, nb = v3(sx, 0, 0), v3(0, 0, sz)
            g._oriented([A(y0), B(y0), B(y1), A(y1)], na + nb, color, 0, mat, normals=[na, nb, nb, na])


def pane_target(g, dark, rng, lit_chance):
    """Lit-at-start windows are glow geometry in the main mesh; the dark ones go to win_a (~62%, lit
    by the game when the district is liberated) or win_b. Curfew: most windows are dark."""
    if rng.random() < lit_chance * 0.45:
        return g, "glow_window", "glow"
    if dark is None:
        return g, "window", "metal"
    return (dark[0] if rng.random() < 0.62 else dark[1]), "window", "metal"


def opening(x, yb, w, h, arch=0.0, n=8, z=0.0):
    """Outline of a window / door opening in a wall frame, counter-clockwise from the bottom right.
    arch: rise of a segmental head (w / 2 gives a round head)."""
    pts = [v3(x + w / 2, yb, z)]
    if arch > 1e-3:
        ys = yb + h - arch
        R = (arch ** 2 + (w / 2) ** 2) / (2 * arch)
        cy = ys + arch - R
        a0 = math.atan2(ys - cy, w / 2)
        for k in range(n + 1):
            a = a0 + (math.pi - 2 * a0) * k / n
            pts.append(v3(x + R * math.cos(a), cy + R * math.sin(a), z))
    else:
        pts += [v3(x + w / 2, yb + h, z), v3(x - w / 2, yb + h, z)]
    pts.append(v3(x - w / 2, yb, z))
    return pts


def console(g, x, ytop, depth, col, mat="stone", hgt=0.34, wid=0.1):
    """Small bracket under a hood or a balcony (wall frame): a block with a swelling quarter-round front."""
    prof = [(0.0, -hgt)]
    for k in range(4):
        a = math.radians(-90 + 90 * k / 3)
        prof.append((depth * 0.4 + depth * 0.6 * math.cos(a), -hgt * 0.3 + hgt * 0.7 * math.sin(a)))
    prof += [(depth, 0.0), (0.0, 0.0)]
    sweep(g, [v3(x - wid / 2, ytop, 0), v3(x + wid / 2, ytop, 0)], prof, col, mat, axis=(0, 1, 0), crease=50)


def window(g, dark, rng, x, yb, w, h, lit, sur=0.13, sur_col="concrete_dark", sur_d=0.1, sash="white",
           sill=True, hood=False, transom=0.7, curtains=0.3, shutters=None, mullion=True, keystone=False,
           arch=0.0, recess=0.2, wear=0.0, streak=None):
    """Framed window in a wall frame (x right, y up, z out of the wall surface at z=0).
    x: centre, yb: bottom of the opening. Moulded architrave, a sill with a rounded nose, a mitred sash
    with mullion and transom, one glass pane (lit / dark node), optional hood cornice on consoles,
    keystone, curtains and shutters. arch: rise of a segmental / round head.
    wear: chance of a lived-in / war-worn state (a roller blind down, an outer casement standing open,
    a broken pane, boards nailed across, a flower box, shutters closed). streak: colour of a dirt streak
    washed down the wall from the sill."""
    tgt, col, mat = pane_target(g, dark, rng, lit)
    rev = recess if (_HOLES is not None and not arch) else 0.0
    state = None
    if wear and rng.random() < wear:
        state = rng.choice(["blind", "blind", "open", "open", "broken", "boarded", "box"])
        if state == "open" and (arch or not mullion or w < 0.7):
            state = "blind"
    if rev:  # set back into the wall: register the hole, line it with reveals
        _HOLES.append((x - w / 2, yb, x + w / 2, yb + h))
        sweep(g, opening(x, yb, w, h), [(0.0, 0.0), (0.0, -rev)], sur_col if sur > 0 else "concrete_dark", "stone",
              axis=(0, 0, 1), closed=True, caps=False)
    z = 0.012 - rev
    outline = opening(x, yb, w, h, arch, z=z)
    tgt.poly(outline, col, 0, mat)
    g.push(None, (0, 0, -rev))
    # sash: a mitred frame inside the opening (swept clockwise so the profile points inwards), bars
    s = 0.06
    sd = 0.035
    if arch > 1e-3:
        sweep(g, list(reversed(opening(x, yb, w, h, arch))), [(s, 0.0), (s, sd), (0.0, sd)], sash, "cloth",
              axis=(0, 0, 1), closed=True, crease=50)
    else:
        qbox(g, (x - w / 2 + s / 2, yb + h / 2, sd / 2), (s, h, sd), sash, "cloth", "ZX")
        qbox(g, (x + w / 2 - s / 2, yb + h / 2, sd / 2), (s, h, sd), sash, "cloth", "Zx")
        qbox(g, (x, yb + h - s / 2, sd / 2), (w - 2 * s, s, sd), sash, "cloth", "Zy")
        qbox(g, (x, yb + s / 2, sd / 2), (w - 2 * s, s, sd), sash, "cloth", "ZY")
    top = yb + h - (arch if arch > 1e-3 else 0.0)
    ty = yb + h * transom if (transom and not arch) else top
    if transom:
        qbox(g, (x, ty, sd / 2), (w - 2 * s, s * 0.9, sd), sash, "cloth", "ZyY")
        if mullion:
            qbox(g, (x, yb + (ty - yb) / 2, sd / 2), (s * 0.8, ty - yb - s / 2, sd), sash, "cloth", "ZxX")
    elif mullion:
        qbox(g, (x, yb + (top - yb) / 2, sd / 2), (s * 0.8, top - yb - s, sd), sash, "cloth", "ZxX")
    if curtains and rng.random() < curtains:
        cw = w * rng.uniform(0.22, 0.4)
        cx = x - w / 2 + s + cw / 2 if rng.random() < 0.5 else x + w / 2 - s - cw / 2
        ccol = rng.choice(["cream", "plaster", "white", "khaki", "grey_light", "brown"])
        quad(g, [(cx - cw / 2, yb + s, 0.02), (cx + cw / 2, yb + s, 0.02), (cx + cw / 2, top - s, 0.02),
                 (cx - cw / 2, top - s, 0.02)], ccol, "cloth")
    if state == "blind":  # roller blind pulled part way down, a dark bottom rail
        bh = (top - yb - 2 * s) * rng.uniform(0.25, 0.75)
        bcol = rng.choice(["cream", "khaki", "grey_light", "plaster", "sandbag", "stucco_green"])
        quad(g, [(x - w / 2 + s, top - s - bh, 0.016), (x + w / 2 - s, top - s - bh, 0.016),
                 (x + w / 2 - s, top - s, 0.016), (x - w / 2 + s, top - s, 0.016)], bcol, "cloth")
        qbox(g, (x, top - s - bh, 0.02), (w - 2 * s, 0.03, 0.012), "brown_dark", "cloth", "ZyY")
    elif state == "broken":  # a star of black where the glass has gone, splinters left in the frame
        cy = yb + (ty - yb) * rng.uniform(0.35, 0.65)
        cx = x + rng.choice([-1, 1]) * w * 0.22
        r0 = min(w * 0.22, (ty - yb) * 0.3)
        pts = []
        for k in range(9):
            a = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / 9
            rr = r0 * (rng.uniform(0.95, 1.4) if k % 2 == 0 else rng.uniform(0.35, 0.6))
            pts.append(v3(cx + math.cos(a) * rr, cy + math.sin(a) * rr, 0.015))
        c0 = v3(cx, cy, 0.015)
        for k in range(9):
            g._oriented([c0, pts[k], pts[(k + 1) % 9]], v3(0, 0, 1), "black", 0, "stone")
    g.pop()
    if state == "open" and not arch:  # the outer casement of a box window, swung out on its hinges
        side = rng.choice([-1, 1])
        lw = w / 2 - 0.02
        lh = (ty - yb) - 0.04
        hx = x + side * (w / 2 - 0.02)
        ang = math.radians(rng.uniform(55, 110))
        R = euler_deg(0, -side * math.degrees(ang), 0)
        g.push(R, (hx, yb + 0.02, 0.0))
        g2 = g
        fx = -side * lw / 2  # leaf centre, measured from the hinge in the leaf's frame
        for xx, ww_ in ((0.0, 0.05), (-side * lw, 0.05)):
            qbox(g2, (xx + side * 0.025 * (1 if xx else -1) * -1, lh / 2, 0.0), (ww_, lh, 0.04), sash, "cloth",
                 "zZxX")
        for yy in (0.025, lh - 0.025):
            qbox(g2, (fx, yy, 0.0), (lw - 0.1, 0.05, 0.04), sash, "cloth", "zZyY")
        quad(g2, [(fx - lw / 2 + 0.05, 0.05, 0.0), (fx + lw / 2 - 0.05, 0.05, 0.0), (fx + lw / 2 - 0.05, lh - 0.05, 0.0),
                  (fx - lw / 2 + 0.05, lh - 0.05, 0.0)], "window", "metal", double=True)
        g.pop()
    if sur > 0:
        sweep(g, opening(x, yb, w, h, arch), prof_architrave(sur, sur_d), sur_col, "stone", axis=(0, 0, 1),
              closed=not sill, caps=False)
    if sill:
        sx0 = w / 2 + sur + 0.07
        sweep(g, [v3(x - sx0, yb, 0), v3(x + sx0, yb, 0)], prof_sill(0.18, 0.1), sur_col, "stone", axis=(0, 1, 0))
        if streak and rng.random() < 0.6:  # rain washes dirt off the sill: a few thin drips
            for _ in range(rng.randint(1, 3)):
                dx = x + rng.uniform(-w / 2, w / 2)
                L = rng.uniform(0.4, 1.3)
                dw = rng.uniform(0.04, 0.11)
                quad(g, [(dx - dw * 0.15, yb - 0.1 - L, 0.004), (dx + dw * 0.15, yb - 0.1 - L, 0.004),
                         (dx + dw / 2, yb - 0.1, 0.004), (dx - dw / 2, yb - 0.1, 0.004)], streak, "stone")
    if state == "box" and sill:  # flower box on the sill
        bw = w + 0.1
        bbox(g, (x, yb + 0.1, 0.16), (bw, 0.2, 0.2), rng.choice(["wood_dark", "brown_dark", "dark_green"]), "cloth",
             0.015, "ZxXyY")
        for k in range(4):
            px = x - bw / 2 + bw * (k + 0.5) / 4
            g.sphere((px, yb + 0.26, 0.16), (0.12, 0.09, 0.1), "green" if k % 2 else "olive", 0, "cloth", rings=2,
                     segs=5)
            if rng.random() < 0.6:
                g.sphere((px + 0.05, yb + 0.33, 0.2), (0.035, 0.035, 0.035), rng.choice(["red", "red_bright", "cream"]),
                         0, "cloth", rings=2, segs=4)
    if state == "boarded":  # planks nailed across the opening
        zb = (sur_d if sur > 0 else 0.0) + 0.02
        for k in range(rng.randint(2, 3)):
            py = yb + h * (0.2 + 0.3 * k) + rng.uniform(-0.08, 0.08)
            a = rng.uniform(-9, 9)
            qbox(g, (x, py, zb), (w + 2 * sur + 0.12, rng.uniform(0.16, 0.24), 0.03),
                 rng.choice(["wood", "wood_dark", "brown_dark", "wood"]), "cloth", "ZxXyY", rot=euler_deg(0, 0, a))
    if hood and not arch:
        hy = yb + h + sur
        hx = w / 2 + sur + 0.15
        sweep(g, [v3(x - hx, hy, 0), v3(x + hx, hy, 0)], prof_hood(0.2, 0.24), sur_col, "stone", axis=(0, 1, 0))
        for sx in (-1, 1):
            console(g, x + sx * (w / 2 + sur + 0.06), hy, 0.15, sur_col)
    if keystone:
        bbox(g, (x, yb + h + sur * 0.5, sur_d / 2 + 0.03), (0.22, sur * 1.6, sur_d + 0.06), sur_col, "stone", 0.02,
             "ZyYxX")
    if shutters:
        sw = w / 2
        closed = rng.random() < 0.18
        for sx in (-1, 1):
            cx = x + sx * (w / 2 + sur + sw / 2 + 0.02) if not closed else x + sx * sw / 2
            zz = 0.03 if not closed else (sur_d if sur > 0 else 0.0) + 0.03
            bbox(g, (cx, yb + h / 2, zz), (sw, h, 0.05), shutters, "cloth", 0.015, "ZxX")
            for k in (1, 2):
                qbox(g, (cx, yb + h * k / 3, zz + 0.026), (sw * 0.86, 0.035, 0.012), "black" if shutters != "black"
                     else "charcoal", "cloth", "Z")


def door(g, x, w, h, col="wood_dark", sur=0.16, sur_col="concrete_dark", glass="window", double=True,
         transom_h=0.0, frame_d=0.12, panels=True):
    """Framed entrance door (wall frame, wall surface at z=0, door at y=0): leaves with bevelled
    raised panels, round knobs and a moulded architrave."""
    leaves = 2 if double else 1
    lw = w / leaves
    for i in range(leaves):
        cx = x - w / 2 + lw * (i + 0.5)
        bbox(g, (cx, h / 2, 0.02), (lw - 0.02, h, 0.04), col, "cloth", 0.012, "ZxXy" + ("Y" if not transom_h else ""))
        # upper glazing and a raised lower panel
        if glass:
            quad(g, [(cx - lw * 0.32, h * 0.52, 0.042), (cx + lw * 0.32, h * 0.52, 0.042),
                     (cx + lw * 0.32, h * 0.9, 0.042), (cx - lw * 0.32, h * 0.9, 0.042)], glass, "metal")
            sweep(g, list(reversed(opening(cx, h * 0.52, lw * 0.64, h * 0.38, z=0.04))),
                  [(0.035, 0.0), (0.025, 0.018), (0.0, 0.018)], col, "cloth", axis=(0, 0, 1), closed=True)
        if panels:
            bbox(g, (cx, h * 0.25, 0.05), (lw * 0.64, h * 0.3, 0.02), col, "cloth", 0.012, "ZyYxX")
        hx = cx + (lw * 0.36 if (i == 0 and leaves == 2) else -lw * 0.36) * (1 if leaves == 2 else -1)
        g.rbox((hx, h * 0.48, 0.055), (0.035, 0.16, 0.02), "steel", 0, "metal", bevel=0.008)
        g.sphere((hx, h * 0.48, 0.085), 0.03, "steel", 0, "metal", rings=3, segs=6)
    if transom_h:
        quad(g, [(x - w / 2, h + 0.06, 0.02), (x + w / 2, h + 0.06, 0.02), (x + w / 2, h + transom_h, 0.02),
                 (x - w / 2, h + transom_h, 0.02)], glass or "window", "metal")
        bbox(g, (x, h + 0.03, 0.04), (w, 0.06, 0.06), col, "cloth", 0.015, "ZyY")
        for k in (-1, 1):
            qbox(g, (x + k * w / 6, h + transom_h / 2, 0.03), (0.04, transom_h, 0.04), col, "cloth", "ZxX")
    th = h + transom_h
    if sur > 0:
        sweep(g, opening(x, 0.0, w, th), prof_architrave(sur, frame_d), sur_col, "stone", axis=(0, 0, 1),
              caps=False)


@tessellation(0.05, 10)
def drainpipe(g, x, z, y0, y1, col="steel_dark"):
    """Round downpipe with a hopper head, a shoe and brackets (world/frame coords; pipe along y)."""
    g.tube((x, y0 + 0.15, z), (x, y1 - 0.25, z), 0.065, 0.065, col, 0, "metal", sides=6, caps=False, smooth=True)
    g.lathe((x, y1 - 0.25, z), (0, 1, 0), [(0.07, 0.0), (0.12, 0.16), (0.13, 0.25)], col, 0, "metal",
            sides=8, caps=False, crease=40)  # hopper head
    g.tube((x, y0 + 0.15, z), (x, y0 + 0.02, z + 0.12), 0.065, 0.07, col, 0, "metal", sides=6, smooth=True)
    for k in range(1, 4):
        y = y0 + (y1 - y0) * k / 4
        g.tube((x, y - 0.025, z), (x, y + 0.025, z), 0.08, 0.08, "black", 0, "metal", sides=8, caps=False)  # clips


def antenna(g, x, y, z, rng, h=None):
    """Period TV antenna: mast with a fishbone of crossbars."""
    h = h or rng.uniform(2.0, 3.2)
    g.tube((x, y, z), (x, y + h, z), 0.035, 0.025, "steel_dark", 0, "metal", sides=5)
    yaw = rng.uniform(0, 180)
    R = euler_deg(0, yaw, 0)
    boom = R @ v3(0, 0, 1)
    side = R @ v3(1, 0, 0)
    top = v3(x, y + h - 0.1, z)
    g.tube(top - boom * 0.7, top + boom * 0.7, 0.015, 0.015, "steel_dark", 0, "metal", sides=4, caps=False)
    for k in range(5):
        p = top + boom * (-0.6 + 0.3 * k)
        L = 0.55 - 0.07 * k
        g.tube(p - side * L, p + side * L, 0.01, 0.01, "steel", 0, "metal", sides=3, caps=False)
    g.tube(v3(x, y + h * 0.6, z) - side * 0.35, v3(x, y + h * 0.6, z) + side * 0.35, 0.01, 0.01, "steel", 0,
           "metal", sides=3, caps=False)


def chimney(g, x, y, z, w=0.7, d=0.5, hh=1.3, col="brick_dark", pots=2):
    """Brick stack with rounded arrises, a corbelled band, a moulded cap and round clay pots."""
    bbox(g, (x, y + hh / 2, z), (w, hh, d), col, "stone", 0.03, "xXzZ")
    ring_moulding(g, w, d, y + hh - 0.02, prof_hood(0.08, 0.14), "concrete_dark", cx=x, cz=z)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * (w / max(pots, 1)) * 0.9
        g.lathe((px, y + hh + 0.1, z), (0, 1, 0), [(0.1, 0), (0.08, 0.28), (0.1, 0.31), (0.1, 0.36), (0.07, 0.36)],
                "brick", 0, "stone", sides=8, caps=False, crease=60)


def water_tank(g, x, y, z):
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(g, (x + sx * 0.6, y, z + sz * 0.6), (x + sx * 0.6, y + 1.0, z + sz * 0.6), 0.1, 0.1, "steel_dark",
                 "metal", faces="xXzZ")
    g.box((x, y + 1.0, z), (1.5, 0.08, 1.5), "steel_dark", 0, "metal")
    g.lathe((x, y + 1.04, z), (0, 1, 0), [(0.82, 0), (0.85, 0.06), (0.85, 1.4), (0.82, 1.45), (0.12, 1.75), (0.0, 1.78)],
            "rust", 0, "metal", sides=10, caps=True, crease=40,
            colors=["rust", "steel_dark", "rust", "rust", "steel_dark"])
    for k in (0.45, 0.95):
        g.lathe((x, y + 1.04 + k, z), (0, 1, 0), [(0.86, 0), (0.86, 0.05)], "steel_dark", 0, "metal", sides=10,
                caps=False)


def roof_box(g, x, z, y, w, d, h, col, rng, with_door=True):
    """Stair / lift housing on a flat roof: a small block with a steel door and a slab roof."""
    bbox(g, (x, y + h / 2, z), (w, h, d), col, "stone", 0.04, "xXzZ")
    g.rbox((x, y + h + 0.08, z), (w + 0.3, 0.16, d + 0.3), "concrete_dark", 0, "stone", bevel=0.05)
    if not with_door:
        return
    with frame(g, (x, y, z + d / 2), (1, 0, 0), (0, 0, 1)):
        door(g, 0, 0.9, 1.95, col="steel_dark", sur=0.08, sur_col="concrete_dark", glass=None, double=False,
             panels=False)


def balcony(g, x, y, w, depth, rail="steel_dark", panel=None, slab="concrete_dark", rng=None, laundry=False):
    """Cantilevered balcony in a wall frame: slab, steel railing (or a solid parapet panel)."""
    g.rbox((x, y - 0.09, depth / 2), (w, 0.18, depth), slab, 0, "stone", bevel=0.05)
    for sx in (-1, 1):  # consoles carrying the slab
        console(g, x + sx * (w / 2 - 0.2), y - 0.18, depth * 0.75, slab, hgt=0.32, wid=0.12)
    hr = 1.0
    if panel:
        qbox(g, (x, y + hr / 2, depth - 0.04), (w, hr, 0.08), panel, "stone", "zZyYxX")
        for sx in (-1, 1):
            qbox(g, (x + sx * (w / 2 - 0.04), y + hr / 2, depth / 2 - 0.02), (0.08, hr, depth - 0.12), panel, "stone",
                 "xXY")
        g.rbox((x, y + hr + 0.03, depth - 0.04), (w + 0.04, 0.06, 0.14), "concrete", 0, "stone", bevel=0.02)
    else:
        # bottom rail and a round handrail bent round the corners
        qbox(g, (x, y + 0.1, depth - 0.03), (w, 0.05, 0.05), rail, "metal", "zZyYxX")
        for sx in (-1, 1):
            qbox(g, (x + sx * (w / 2 - 0.025), y + 0.1, depth / 2), (0.05, 0.05, depth - 0.06), rail, "metal",
                 "xXyY")
        hx, hz = w / 2 - 0.025, depth - 0.03
        curve_tube(g, [(x - hx, y + hr, 0.0), (x - hx, y + hr, hz - 0.1), (x - hx + 0.03, y + hr, hz - 0.02),
                       (x - hx + 0.1, y + hr, hz), (x + hx - 0.1, y + hr, hz), (x + hx - 0.03, y + hr, hz - 0.02),
                       (x + hx, y + hr, hz - 0.1), (x + hx, y + hr, 0.0)], 0.028, rail, "metal", caps=False,
                   max_turn=45.0)
        n = max(4, int(w / 0.3))
        for i in range(n + 1):
            bx = x - w / 2 + 0.025 + (w - 0.05) * i / n
            qbox(g, (bx, y + 0.55, depth - 0.03), (0.022, 0.9, 0.022), rail, "metal", "zZxX")
        for sx in (-1, 1):
            for k in (0.33, 0.66):
                qbox(g, (x + sx * (w / 2 - 0.025), y + 0.55, depth * k), (0.022, 0.9, 0.022), rail, "metal",
                     "zZxX")
    if laundry and rng is not None:
        ly = y + hr + 0.35
        g.tube((x - w / 2 + 0.05, ly, depth * 0.6), (x + w / 2 - 0.05, ly, depth * 0.6), 0.008, 0.008, "grey", 0,
               "cloth", sides=3, caps=False)
        cx = x - w / 2 + 0.3
        while cx < x + w / 2 - 0.35:
            cw = rng.uniform(0.3, 0.6)
            ch = rng.uniform(0.35, 0.7)
            col = rng.choice(["white", "cream", "denim", "red", "grey_light", "khaki"])
            quad(g, [(cx, ly - ch, depth * 0.6), (cx + cw, ly - ch, depth * 0.6), (cx + cw, ly, depth * 0.6),
                     (cx, ly, depth * 0.6)], col, "cloth", double=True)
            cx += cw + rng.uniform(0.08, 0.3)


def faces(w, d):
    """(origin, right, normal, width) for the 4 walls of a w x d footprint centred at 0.
    Order: front (+z), back (-z), right (+x), left (-x)."""
    return [
        ((-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1), w),
        ((w / 2, 0, -d / 2), (-1, 0, 0), (0, 0, -1), w),
        ((w / 2, 0, d / 2), (0, 0, -1), (1, 0, 0), d),
        ((-w / 2, 0, -d / 2), (0, 0, 1), (-1, 0, 0), d),
    ]


def with_windows(g, dark):
    """Main mesh plus the two dark-window groups as separate nodes (skipped when empty)."""
    parts = [("mesh", g)]
    for n, geo in zip(("win_a", "win_b"), dark):
        if geo.mats:
            parts.append((n, geo))
    return parts


def shopfront(g, dark, rng, x, w, h, lit, sign_col, frame_col="steel_dark", shutter=False):
    """Ground-floor shop window: stall riser, framed display glass, a fascia sign board."""
    riser = 0.6
    qbox(g, (x, riser / 2, 0.06), (w, riser, 0.12), "concrete_dark", "stone", "ZYxX")
    gh = h - riser - 0.55
    tgt, col, mat = pane_target(g, dark, rng, lit)
    tgt.poly([v3(x - w / 2, riser, 0.015), v3(x + w / 2, riser, 0.015), v3(x + w / 2, riser + gh, 0.015),
              v3(x - w / 2, riser + gh, 0.015)], col, 0, mat)
    if shutter:  # roller shutter half down
        sh = gh * rng.uniform(0.45, 1.0)
        top = riser + gh
        qbox(g, (x, top - sh / 2, 0.05), (w, sh, 0.04), "steel_dark", "metal", "ZxXy")
        for k in range(1, int(sh / 0.28) + 1):
            qbox(g, (x, top - k * 0.28, 0.075), (w, 0.03, 0.012), "gunmetal", "metal", "Zy")
    # frame and glazing bars
    for sx in (-1, 1):
        qbox(g, (x + sx * (w / 2 - 0.04), riser + gh / 2, 0.05), (0.08, gh, 0.1), frame_col, "metal", "ZxX")
    qbox(g, (x, riser + 0.04, 0.05), (w, 0.08, 0.1), frame_col, "metal", "ZY")
    qbox(g, (x, riser + gh - 0.04, 0.05), (w, 0.08, 0.1), frame_col, "metal", "Zy")
    qbox(g, (x, riser + gh * 0.5, 0.04), (0.05, gh, 0.06), frame_col, "metal", "ZxX")
    # fascia sign with "lettering"
    fy = riser + gh + 0.27
    g.rbox((x, fy, 0.08), (w + 0.2, 0.46, 0.16), sign_col, 0, "cloth", bevel=0.02)
    lc = "cream" if sign_col in ("black", "red_dark", "dark_green", "uniform_dark", "brown_dark") else "black"
    sign_text(g, rng, x, fy, 0.16, w * 0.8, 0.26, lc, rng.randint(4, 7))


GLYPHS = [  # block letters from strokes: (x0, y0, x1, y1) in a unit cell
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .42, 1, .58)],                     # H
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .8, 1, 1)],                        # P (pi)
    [(0, .8, 1, 1), (.38, 0, .62, 1)],                                      # T
    [(0, 0, .25, 1), (0, .8, 1, 1), (0, .42, .8, .58), (0, 0, 1, .2)],      # E
    [(0, 0, .25, 1), (.75, 0, 1, 1), (0, .8, 1, 1), (0, 0, 1, .2)],         # O
    [(0, 0, .25, 1), (0, .8, 1, 1)],                                        # G (gamma)
    [(0, 0, .22, 1), (.39, 0, .61, 1), (.78, 0, 1, 1), (0, 0, 1, .2)],      # SH
    [(0, 0, .25, 1), (0, 0, 1, .2), (0, .42, 1, .58), (.75, 0, 1, .5)],     # soft sign
    [(.38, 0, .62, 1)],                                                     # I
]


def sign_text(g, rng, x, y, z, width, height, col, n):
    """A row of n block letters (axis-aligned strokes) centred at (x, y) on a sign at depth z."""
    cell = width / n
    lw = min(cell * 0.72, height * 0.75)
    for i in range(n):
        cx = x - width / 2 + cell * (i + 0.5)
        for x0, y0, x1, y1 in rng.choice(GLYPHS):
            qbox(g, (cx - lw / 2 + lw * (x0 + x1) / 2, y - height / 2 + height * (y0 + y1) / 2, z + 0.006),
                 (lw * (x1 - x0), height * (y1 - y0), 0.012), col, "cloth", "Z")


STREAK = {"brick": "brick_dark", "brick_dark": "soot", "concrete": "concrete_dark", "concrete_light": "concrete",
          "concrete_dark": "charcoal", "plaster": "plaster_dark", "stucco_grey": "stucco_grey_dk",
          "stucco_ochre": "stucco_ochre_dk", "stucco_green": "stucco_green_dk"}  # dirt washed down the walls


def dormer(g, dark, rng, cx, zf, ys, yt, slope_z, ww, wh, col, cap_col, sash, lit, gable=False):
    """Dormer on a roof slope, in the frame of the facade below (x right, y up, z out of the wall): a front
    face at z=zf from the slope (height ys) up to yt with a window, cheeks back to the roof (slope_z(y): z of
    the roof surface at height y) and a cap: a flat lead-covered top with a small cornice, or a little gable."""
    dw = ww + 0.56
    zb = slope_z(yt)
    wy0 = ys + 0.22
    wy1 = min(wy0 + wh, yt - 0.14)
    with frame([g, dark[0], dark[1]], (0, 0, zf), (1, 0, 0), (0, 0, 1)):
        for x0, x1, y0, y1 in ((cx - dw / 2, cx - ww / 2, ys, yt), (cx + ww / 2, cx + dw / 2, ys, yt),
                               (cx - ww / 2, cx + ww / 2, ys, wy0), (cx - ww / 2, cx + ww / 2, wy1, yt)):
            quad(g, [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], col, "stone")
        window(g, dark, rng, cx, wy0, ww, wy1 - wy0, lit, sur=0.0, sash=sash, sill=False, transom=0,
               curtains=0.25, recess=0.0, wear=0.15)
        qbox(g, (cx, wy0 - 0.03, 0.06), (ww + 0.16, 0.06, 0.12), cap_col, "stone", "ZyYxX")  # sill board
    for sx in (-1, 1):  # cheeks
        xx = cx + sx * dw / 2
        g._oriented([v3(xx, ys - 0.05, zf), v3(xx, yt, zf), v3(xx, yt, zb)], v3(sx, 0, 0), col, 0, "stone")
    if gable:
        yr = yt + dw * 0.42
        zr = slope_z(yr) + 0.05
        for sx in (-1, 1):
            g._oriented([v3(cx + sx * (dw / 2 + 0.1), yt - 0.06, zf + 0.18), v3(cx, yr, zf + 0.18), v3(cx, yr, zr),
                         v3(cx + sx * (dw / 2 + 0.1), yt - 0.06, slope_z(yt - 0.06))],
                        v3(sx, 1.2, 0), cap_col, 0, "stone")
        g._oriented([v3(cx - dw / 2, yt, zf), v3(cx + dw / 2, yt, zf), v3(cx, yr - 0.08, zf)], v3(0, 0, 1), col, 0,
                    "stone")
        for sx in (-1, 1):  # barge boards
            beam(g, (cx + sx * (dw / 2 + 0.1), yt - 0.1, zf + 0.2), (cx, yr - 0.02, zf + 0.2), 0.16, 0.05, "wood_dark",
                 "cloth", up=(0, 0, 1))
    else:
        sbox(g, (cx, yt + 0.06, (zf + zb) / 2 + 0.06), (dw + 0.2, 0.12, zf - zb + 0.3), cap_col, "stone", "xXzZY")
        sweep(g, [v3(cx - dw / 2 - 0.1, yt, zf + 0.21), v3(cx + dw / 2 + 0.1, yt, zf + 0.21)], prof_hood(0.08, 0.1),
              cap_col, "stone", axis=(0, 1, 0))


def hip_roof(g, W, D, y0, rh, col, ridge_col=None):
    """Hipped roof over a W x D rectangle (W >= D) from the eave line at y0: two trapezoids and two hip
    triangles meeting at a ridge along x, a ridge roll and hip rolls. Returns slope_z(y) for the long sides
    (distance in from the eave at height y) and the ridge half length."""
    E, F = W / 2, D / 2
    rl = max(E - F, 0.0)
    yr = y0 + rh
    c = [v3(-E, y0, F), v3(E, y0, F), v3(E, y0, -F), v3(-E, y0, -F)]
    r0, r1 = v3(-rl, yr, 0), v3(rl, yr, 0)
    g._oriented([c[0], c[1], r1, r0], v3(0, F, rh), col, 0, "stone")
    g._oriented([c[2], c[3], r0, r1], v3(0, F, -rh), col, 0, "stone")
    g._oriented([c[1], c[2], r1], v3(E, rh, 0), col, 0, "stone")
    g._oriented([c[3], c[0], r0], v3(-E, rh, 0), col, 0, "stone")
    rc = ridge_col or col
    g.tube(r0 - v3(0.05, -0.06, 0), r1 + v3(0.05, 0.06, 0), 0.11, 0.11, rc, 0, "stone", sides=4, phase=math.pi / 4)
    for p, q in ((c[0], r0), (c[1], r1), (c[2], r1), (c[3], r0)):
        g.tube(p + v3(0, 0.07, 0), q + v3(0, 0.07, 0), 0.08, 0.08, rc, 0, "stone", sides=4, phase=math.pi / 4)
    return (lambda y: -(y - y0) / rh * F), rl


def mansard(g, W, D, y0, lh, a, th, col, top_col):
    """Mansard roof over a W x D rectangle: steep lower slopes (rise lh, run a), a curb roll at the break,
    a shallow hipped top (rise th). Returns the height of the break."""
    E, F = W / 2, D / 2
    b = [v3(-E, y0, F), v3(E, y0, F), v3(E, y0, -F), v3(-E, y0, -F)]
    m = [v3(-E + a, y0 + lh, F - a), v3(E - a, y0 + lh, F - a), v3(E - a, y0 + lh, -F + a), v3(-E + a, y0 + lh, -F + a)]
    ctr = v3(0, y0, 0)
    for i in range(4):
        j = (i + 1) % 4
        mid = (b[i] + b[j]) / 2
        g._oriented([b[i], b[j], m[j], m[i]], mid - ctr + v3(0, 0.3, 0), col, 0, "stone")
    for i in range(4):  # curb roll (zinc) along the break
        j = (i + 1) % 4
        g.tube(m[i] + v3(0, 0.03, 0), m[j] + v3(0, 0.03, 0), 0.06, 0.06, "steel_dark", 0, "metal", sides=4,
               phase=math.pi / 4)
    hip_roof(g, W - 2 * a, D - 2 * a, y0 + lh, th, top_col, "steel_dark")
    return y0 + lh


@tessellation(0.06, 24)
def oriel(g, dark, rng, x, y0, y1, floors, fw, proj, wall, trim, sash, lit):
    """Three-sided bay window over several storeys on a facade (wall frame, surface at z=0): a corbelled
    base, angled side faces, a window per face and storey, floor bands, a cap with a cornice."""
    side = proj  # the sides run out at 45 degrees
    P = [v3(x - fw / 2 - side, 0, 0), v3(x - fw / 2, 0, proj), v3(x + fw / 2, 0, proj), v3(x + fw / 2 + side, 0, 0)]
    for i in range(3):
        p, q = P[i], P[i + 1]
        dvec = q - p
        L = float(np.linalg.norm(dvec))
        rr = dvec / L
        nn = v3(-rr[2], 0, rr[0])
        g._oriented([p + v3(0, y0, 0), q + v3(0, y0, 0), q + v3(0, y1, 0), p + v3(0, y1, 0)], nn, wall, 0, "stone")
        with frame([g, dark[0], dark[1]], p, rr, nn):
            for k, fy in enumerate(floors):
                wwid = min(L - 0.5, 1.15)
                window(g, dark, rng, L / 2, max(fy + 0.85, y0 + 0.35), wwid, 1.4, lit, sur=0.1, sur_col=trim, sash=sash,
                       transom=0.72 if wwid > 0.8 else 0, mullion=wwid > 0.8, curtains=0.4, recess=0.0, wear=0.15)
    # corbelled base: a sloping soffit from the plan at y0 down to the wall
    yb = y0 - 1.0
    W1, W2_ = v3(P[1][0], yb, 0), v3(P[2][0], yb, 0)
    up = lambda p: p + v3(0, y0, 0)
    g._oriented([up(P[0]), up(P[1]), W1], v3(-0.5, -1, 0.5), trim, 0, "stone")
    g._oriented([up(P[1]), up(P[2]), W2_, W1], v3(0, -1, 1), trim, 0, "stone")
    g._oriented([up(P[2]), up(P[3]), W2_], v3(0.5, -1, 0.5), trim, 0, "stone")
    pth = [v3(P[0][0] - 0.05, 0, -0.02)] + [p for p in P[1:3]] + [v3(P[3][0] + 0.05, 0, -0.02)]
    for fy in [y0 + 0.08] + list(floors[1:]):
        sweep(g, [p + v3(0, fy - 0.08, 0) for p in pth], prof_band(0.06, 0.16), trim, "stone", axis=(0, 1, 0))
    # cap: cornice and a lead-covered top
    sweep(g, [p + v3(0, y1 - 0.02, 0) for p in pth], prof_cornice(0.2, 0.24, 2), trim, "stone", axis=(0, 1, 0))
    top = [v3(P[0][0] - 0.1, y1 + 0.22, 0), v3(P[1][0] - 0.06, y1 + 0.22, proj + 0.2),
           v3(P[2][0] + 0.06, y1 + 0.22, proj + 0.2), v3(P[3][0] + 0.1, y1 + 0.22, 0)]
    g._oriented(top, v3(0, 1, 0), "verdigris", 0, "stone")


def cellar_grate(g, x, w=0.7, y0=0.1, h=0.3, z=0.0):
    """A low cellar window in the socle (wall frame): a dark opening behind a grille."""
    quad(g, [(x - w / 2, y0, z), (x + w / 2, y0, z), (x + w / 2, y0 + h, z), (x - w / 2, y0 + h, z)], "black", "stone")
    for k in range(5):
        qbox(g, (x - w / 2 + w * (k + 0.5) / 5, y0 + h / 2, z + 0.015), (0.025, h, 0.025), "iron", "metal", "ZxX")
    qbox(g, (x, y0 - 0.02, z + 0.04), (w + 0.12, 0.05, 0.1), "concrete", "stone", "ZYxX")


@tessellation(0.06, 24)
def building_block(name, w, d, h, floors, wall, trim, seed, style, ground_col="concrete_dark", lit=0.18,
                   sash="white"):
    """Apartment block. style: dict with the facade options (balconies, lesenes, hoods, water tank, roof:
    flat / mansard / hipped, oriel, wear ...)."""
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    gf = 3.5  # ground floor (plinth) height
    fh = h / floors
    roof = style.get("roof", "flat")
    wear = style.get("wear", 0.14)
    streak = STREAK.get(wall, "grime")
    # --- volume
    # (the wall faces are built per facade around the window openings, see below)
    # rusticated ground floor: courses of stone with rounded arrises (the V-joints catch the light)
    ch = (gf - 0.5) / 6
    joint = "black" if ground_col != "concrete_dark" else "charcoal"
    qbox(g, (0, (gf + 0.5) / 2, 0), (w + 0.24, gf - 0.5, d + 0.24), joint, "stone", "xXzZ")  # joint shadow
    for k in range(6):
        bbox(g, (0, 0.5 + (k + 0.5) * ch, 0), (w + 0.3, ch - 0.012, d + 0.3), ground_col, "stone", 0.035,
             "xXzZyY")
    bbox(g, (0, 0.25, 0), (w + 0.44, 0.5, d + 0.44), "granite", "stone", 0.05, "xXzZY")  # socle
    # string course above the ground floor: rounded band and an ovolo back to the wall
    ring_moulding(g, w, d, gf, prof_course(0.13, 0.2, 0.2), trim)
    # floor bands
    for i in range(2, floors):
        if style.get("bands", True):
            ring_moulding(g, w, d, i * fh - 0.07, prof_band(0.05, 0.14), trim)
    # corner lesenes
    for sx in (-1, 1):
        for sz in (-1, 1):
            bbox(g, (sx * (w / 2 - 0.24), gf + (h - gf) / 2, sz * (d / 2 - 0.24)), (0.64, h - gf, 0.64), trim,
                 "stone", 0.05, "xXzZ")
    # --- roof line: frieze, then a moulded cornice (cove, corona, ovolo)
    qbox(g, (0, h - 0.3, 0), (w + 0.12, 0.6, d + 0.12), trim, "stone", "xXzZy")
    ring_moulding(g, w + 0.12, d + 0.12, h, prof_cornice(0.34, 0.36), trim)
    ry = h + 0.36
    if roof == "flat":  # parapet ring with coping, a felt roof
        pt = 0.28
        for o, r, n, width in faces(w, d):
            o, r, n = v3(o), v3(r), v3(n)
            mid = o + r * width / 2 - n * pt / 2
            with frame(g, mid, r, n):
                qbox(g, (0, h + 0.34 + 0.35, 0), (width - pt, 0.7, pt), wall, "stone", "zZ")
                g.rbox((0, h + 1.09, 0.02), (width + 0.02, 0.1, pt + 0.12), "concrete", 0, "stone", bevel=0.025)
        quad(g, [(-w / 2, ry, d / 2), (w / 2, ry, d / 2), (w / 2, ry, -d / 2), (-w / 2, ry, -d / 2)], "asphalt", "stone")
    # --- facades
    ocol = style.get("oriel_col")
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 2.6))
        cw = width / cols
        bal = style.get("balconies", {}) if fi == 0 else ({} if fi > 1 else style.get("back_balconies", {}))
        with frame([g, dark[0], dark[1]], o, r, n), facade_holes() as holes:
            for f in range(1, floors):
                for c in range(cols):
                    cx = (c + 0.5) * cw
                    y0 = f * fh
                    if fi == 0 and c == ocol:
                        continue  # behind the oriel
                    if c in bal.get("cols", ()) and f in bal.get("floors", ()):
                        bw = style.get("win_w", 1.1) + 1.2
                        balcony(g, cx, y0 + 0.02, bw, bal.get("depth", 1.0), panel=bal.get("panel"), rng=rng,
                                laundry=rng.random() < 0.3)
                        window(g, dark, rng, cx - 0.25, y0 + 0.08, 0.8, 2.2, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0.78, curtains=0.4)
                        window(g, dark, rng, cx + 0.45, y0 + 0.95, 0.5, 1.33, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0, mullion=False, curtains=0, wear=wear)
                        continue
                    ww, wh = style.get("win_w", 1.1), style.get("win_h", 1.45)
                    window(g, dark, rng, cx, y0 + 0.9, ww, wh, lit, sur=0.13, sur_col=trim, sash=sash,
                           hood=(f == 1 and style.get("hoods")) or style.get("all_hoods", False),
                           keystone=style.get("keystones", False) and f == 1, wear=wear, streak=streak)
            if style.get("lesenes") and fi < 2:
                for c in range(1, cols):
                    bbox(g, (c * cw, gf + (h - gf) / 2 - 0.1, 0.05), (0.36, h - gf - 0.2, 0.1), trim, "stone", 0.03,
                         "ZxX")
            holed_wall(g, 0, width, gf - 0.1, h, holes, wall)
            # soot and rain under the cornice, between the windows
            grime(g, rng, 0.8, width - 0.8, h - 3.2, h - 0.62, max(2, int(width / 3)), (streak,), z=0.005,
                  w=(0.3, 0.9), h=(0.8, 2.6), top=True)
        # ground floor in the plinth's frame
        with frame([g, dark[0], dark[1]], o + n * 0.15 - r * 0.15, r, n):
            W = width + 0.3
            if fi == 0:  # front: entrance in the middle, shops either side
                door(g, W / 2, 1.7, 2.35, col=rng.choice(["wood_dark", "brown_dark", "steel_dark"]), sur=0.2,
                     sur_col=trim, transom_h=0.45)
                for k in range(2):  # two steps up to the door
                    bbox(g, (W / 2, 0.075 + k * 0.15, 0.32 - k * 0.15), (2.6 - k * 0.3, 0.15, 0.64 - k * 0.3 + 0.02),
                         "granite", "stone", 0.02, "ZYxX")
                if ocol is None:  # canopy (an oriel over the door shelters it otherwise)
                    g.rbox((W / 2, 3.05, 0.45), (2.8, 0.14, 0.9), "concrete_dark", 0, "stone", bevel=0.03)
                    for sx in (-1, 1):
                        g.tube((W / 2 + sx * 1.25, 3.1, 0.85), (W / 2 + sx * 1.25, 3.4, 0.02), 0.015, 0.015,
                               "steel_dark", 0, "metal", sides=4)
                qbox(g, (W / 2 + 1.35, 2.2, 0.02), (0.28, 0.2, 0.04), "white", "cloth", "ZxXyY")  # house number
                qbox(g, (W / 2 + 1.35, 2.2, 0.042), (0.14, 0.1, 0.005), "charcoal", "cloth", "Z")
                g.box((W / 2 - 1.35, 2.25, 0.1), (0.14, 0.2, 0.14), "glow_window" if rng.random() < 0.6 else "grey",
                      0, "glow", taper=(0.7, 0.7))
                qbox(g, (W / 2 - 1.35, 2.39, 0.09), (0.2, 0.06, 0.18), "black", "metal")
                bays = [b for b in range(max(1, int(W / 3.0)))]
                bw = W / len(bays)
                for b in bays:
                    bx = (b + 0.5) * bw
                    if abs(bx - W / 2) < 1.9:
                        continue
                    sw = min(2.3, bw - 0.6)
                    shopfront(g, dark, rng, bx, sw, 3.1, lit * 1.6,
                              rng.choice(["black", "red_dark", "dark_green", "cream", "uniform_dark"]),
                              shutter=rng.random() < 0.4)
            elif fi == 1:  # back: service door and small windows
                door(g, W * 0.3, 1.0, 2.2, col="steel_dark", sur=0.12, sur_col=trim, glass=None, double=False)
                bbox(g, (W * 0.3, 0.075, 0.25), (1.4, 0.15, 0.5), "concrete", "stone", 0.02, "ZYxX")
                for k in range(max(1, int(W / 3.5))):
                    wx = W * 0.3 + 1.6 + k * 2.6
                    if wx < W - 1.0:
                        window(g, dark, rng, wx, 1.6, 0.9, 0.9, lit, sur=0.1, sur_col=trim, sash=sash, transom=0,
                               curtains=0, wear=wear)
                        cellar_grate(g, wx, z=0.075)
            else:  # sides: garage / workshop doors
                for k in range(max(1, int(W / 5.5))):
                    gx = (k + 0.5) * W / max(1, int(W / 5.5))
                    col = rng.choice(["steel_dark", "rust", "wood_dark", "army", "dark_green"])
                    qbox(g, (gx, 1.3, 0.04), (2.6, 2.6, 0.08), col, "metal", "ZxXY")
                    for j in range(1, 5):
                        qbox(g, (gx, j * 0.52, 0.085), (2.5, 0.04, 0.012), "black", "metal", "Zy")
                    qbox(g, (gx, 2.72, 0.06), (2.9, 0.24, 0.12), trim, "stone", "ZyYxX")
                    for sx in (-1, 1):  # wheel-guard stones
                        g.lathe((gx + sx * 1.42, 0, 0.18), (0, 1, 0), [(0.14, 0.0), (0.13, 0.4), (0.0, 0.48)],
                                "granite", 0, "stone", sides=6)
        # drainpipes on the corners of the long faces
        if fi < 2:
            with frame(g, o, r, n):
                for px in (0.55, width - 0.55):
                    drainpipe(g, px, 0.12, 0.0, h + 0.3)
    if ocol is not None:  # bay window over the upper floors of the front
        cwf = w / max(1, int(w / 2.6))
        with frame([g, dark[0], dark[1]], (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
            oriel(g, dark, rng, (ocol + 0.5) * cwf, gf + 0.25, h - 0.62, [f * fh for f in range(1, floors)], 2.0, 0.7, wall,
                  trim, sash, lit)
    # --- roof furniture
    if roof == "flat":
        roof_box(g, rng.uniform(-w / 4, w / 4), -d / 4, ry, 2.4, 2.6, 2.3, wall, rng)
        for _ in range(style.get("chimneys", 2)):
            chimney(g, rng.uniform(-w / 2 + 1.2, w / 2 - 1.2), ry, rng.choice([-1, 1]) * rng.uniform(1.0, d / 2 - 1.0),
                    pots=rng.randint(1, 3))
        for _ in range(2):
            vx, vz = rng.uniform(-w / 2 + 1, w / 2 - 1), rng.uniform(-d / 2 + 1, d / 2 - 1)
            g.tube((vx, ry, vz), (vx, ry + 0.9, vz), 0.08, 0.08, "steel_dark", 0, "metal", sides=6, smooth=True)
            g.cone((vx, ry + 0.9, vz), (vx, ry + 1.1, vz), 0.15, "steel_dark", 0, "metal", sides=6)
        if style.get("water_tank"):
            water_tank(g, w / 4, ry, d / 5)
        for _ in range(style.get("antennas", 2)):
            antenna(g, rng.uniform(-w / 3, w / 3), ry, rng.uniform(-d / 3, d / 3), rng)
    else:
        rcol = style.get("roof_col", "slate")
        W2, D2 = w + 0.24, d + 0.24
        if roof == "mansard":
            lh, a, th = 2.9, 0.95, 1.0
            yb = mansard(g, W2, D2, ry, lh, a, th, rcol, rcol)
            slope = lambda y: 0.12 - (y - ry) / lh * a
            hE, hF, hy0, hrh = W2 / 2 - a, D2 / 2 - a, yb, th
            dyt = ry + 2.45
        else:
            rh = style.get("pitch", 3.6)
            sl, _ = hip_roof(g, W2, D2, ry, rh, rcol)
            slope = lambda y: 0.12 + sl(y)
            hE, hF, hy0, hrh = W2 / 2, D2 / 2, ry, rh
            dyt = ry + 2.0
        rl = hE - hF
        top_y = hy0 + hrh
        hy = lambda x, z: hy0 + hrh * min(1 - abs(z) / hF, 1 - max(abs(x) - rl, 0.0) / hF)
        for fi, (o, r, n, width) in enumerate(faces(w, d)):  # dormers
            o, r, n = v3(o), v3(r), v3(n)
            cols = max(1, int(width / 2.6))
            cw = width / cols
            if roof != "mansard" and fi > 1:
                continue  # hip ends stay plain
            with frame([g, dark[0], dark[1]], o, r, n):
                for c in range(cols):
                    cx = (c + 0.5) * cw
                    edge = min(cx, width - cx)
                    if roof == "mansard":
                        if edge < 1.9:
                            continue
                        dormer(g, dark, rng, cx, slope(ry + 0.45), ry + 0.45, dyt, slope, 0.85, 1.35, wall, trim,
                               sash, lit)
                    else:
                        if edge < -slope(dyt) + 0.9 or (fi == 0 and c == ocol) or (fi == 1 and c % 2 == 0):
                            continue
                        dormer(g, dark, rng, cx, slope(ry + 0.7), ry + 0.7, dyt, slope, 0.8, 1.1, wall, rcol, sash,
                               lit, gable=True)
        nch = style.get("chimneys", 2)
        for k in range(nch):  # chimneys near the ridge
            cxp = (-1 + 2 * (k + 0.5) / max(1, nch)) * (w / 2 - 2.2) + rng.uniform(-0.6, 0.6)
            czp = rng.uniform(-0.8, 0.8)
            base = hy(cxp, czp) - 0.4
            chimney(g, cxp, base, czp, w=0.8, d=0.6, hh=top_y + 1.1 - base, pots=rng.randint(1, 3))
        for _ in range(style.get("antennas", 2)):
            ax = rng.uniform(-rl, rl) * 0.9
            antenna(g, ax, hy(ax, 0.0) - 0.05, 0.0, rng)
        if roof == "mansard":  # roof hatch on the top
            hx, hz = w * 0.12, -d / 6
            yy = hy(hx, hz + 0.5)
            sbox(g, (hx, yy - 0.1, hz), (0.9, 0.6, 0.9), "concrete_dark", "stone", "xXzZ")
            qbox(g, (hx, yy + 0.22, hz), (1.0, 0.06, 1.0), "steel_dark", "metal", "xXzZY")
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def pitched_roof(g, w, d, y0, rh, roof, wall, eave=0.45, verge=0.3, courses=9):
    """Gabled roof with the ridge along x: slabs with tile courses, ridge cap, gables, barge boards and
    gutters. Returns a function giving the roof surface height at z."""
    run = d / 2 + eave
    L = math.hypot(run, rh)
    for s in (1, -1):
        dz = v3(0, -rh, s * run) / L
        ex = v3(1, 0, 0)
        ny = np.cross(dz, ex)
        R = np.column_stack([ex, ny, dz])
        ridge = v3(0, y0 + rh, 0)
        g.push(R, ridge)
        wx = w + 2 * verge
        qbox(g, (0, 0.06, L / 2), (wx, 0.12, L), roof, "stone", "yYzZxX")  # tiles come from the surface detail
        qbox(g, (0, 0.1, L - 0.08), (wx, 0.1, 0.16), roof, "stone", "YZxX")  # doubled eave course
        if courses:  # a few courses of replaced, darker tiles
            rngc = random.Random(int(w * 100 + d * 10 + rh))
            for _ in range(max(1, courses // 4)):
                z0 = rngc.uniform(0.1, 0.8) * L
                x0 = rngc.uniform(-wx / 2 + 0.5, wx / 2 - 2.0)
                qbox(g, (x0 + 0.9, 0.125, z0), (rngc.uniform(0.4, 1.0), 0.01, rngc.uniform(0.17, 0.34)),
                     "roof" if roof != "roof" else "roof_dark", "stone", "Y")
        # barge boards along the verges
        for sx in (-1, 1):
            qbox(g, (sx * (wx / 2 + 0.03), 0.04, L / 2), (0.06, 0.26, L), "wood_dark", "cloth", "xXyYzZ")
        g.pop()
        # gutter along the eave
        gz = s * (run + 0.06)
        gy = y0 - 0.02
        g.tube((-w / 2 - verge, gy, gz), (w / 2 + verge, gy, gz), 0.08, 0.08, "steel_dark", 0, "metal", sides=6,
               caps=True, smooth=True)
    # ridge cap
    g.tube((-w / 2 - verge - 0.05, y0 + rh + 0.12, 0), (w / 2 + verge + 0.05, y0 + rh + 0.12, 0), 0.14, 0.14,
           "roof_dark", 0, "stone", sides=4, phase=math.pi / 4)
    yz = lambda z: y0 + rh * (1 - abs(z) / run)
    for sx in (-1, 1):  # gables
        x = sx * w / 2
        g._oriented([v3(x, y0, -d / 2), v3(x, y0, d / 2), v3(x, yz(d / 2), d / 2), v3(x, y0 + rh, 0),
                     v3(x, yz(d / 2), -d / 2)], v3(sx, 0, 0), wall, 0, "stone")
    return yz


@tessellation(0.06, 24)
def townhouse(name, w, d, h, floors, wall, roof, seed, lit=0.2, quoin="plaster", trim="plaster_dark", sash="white",
              shutters=None, dormer=True, wear=0.16):
    """Two / three-storey town house: socle, quoins, floor band, eaves cornice, a gabled tile roof with
    chimneys and a dormer, attic windows in the gables, framed windows (some lived-in or war-worn), a front
    door up two steps under a hood, a back door, drainpipes; iron wall anchors on brick gables."""
    rng = random.Random(seed)
    streak = STREAK.get(wall, "grime")
    g = Geo()
    dark = (Geo(), Geo())
    fh = h / floors
    # (the wall faces are built per facade around the window openings, see below)
    bbox(g, (0, 0.45, 0), (w + 0.2, 0.9, d + 0.2), "concrete_dark", "stone", 0.04, "xXzZ")  # socle
    ring_moulding(g, w, d, 0.9, prof_course(0.1, 0.12, 0.14), "concrete_dark")
    # quoins: alternating long and short stones on the corners
    k = 0
    y = 1.0
    while y < h - 0.6:
        ln = 0.75 if k % 2 == 0 else 0.45
        for sx in (-1, 1):
            for sz in (-1, 1):
                if k % 2 == 0:
                    sz_ = (ln, 0.52, 0.45)
                    c = (sx * (w / 2 - ln / 2 + 0.03), y + 0.26, sz * (d / 2 - 0.45 / 2 + 0.03))
                else:
                    sz_ = (0.45, 0.52, ln)
                    c = (sx * (w / 2 - 0.45 / 2 + 0.03), y + 0.26, sz * (d / 2 - ln / 2 + 0.03))
                # only the faces that stand proud of the wall, with rounded arrises between them
                bbox(g, c, sz_, quoin, "stone", 0.035, ("X" if sx > 0 else "x") + ("Z" if sz > 0 else "z") + "yY")
        y += 0.6
        k += 1
    # floor band above the ground floor and the eaves cornice
    ring_moulding(g, w, d, fh - 0.08, prof_band(0.06, 0.16), trim)
    qbox(g, (0, h - 0.2, 0), (w + 0.1, 0.4, d + 0.1), trim, "stone", "xXzZ")
    ring_moulding(g, w + 0.1, d + 0.1, h, prof_cornice(0.26, 0.28), trim)
    # pitched roof, chimney, dormer
    rh = 2.6
    y0 = h + 0.28
    yz = pitched_roof(g, w, d, y0, rh, roof, wall)
    for sx in (-1, 1):  # attic windows in the gables
        with frame([g, dark[0], dark[1]], (sx * w / 2, 0, sx * 0.0), (0, 0, -sx), (sx, 0, 0)):
            window(g, dark, rng, 0.0, y0 + 0.35, 0.6, 0.85, lit, sur=0.1, sur_col=trim, sash=sash, transom=0,
                   mullion=False, curtains=0.3, sill=True, recess=0.0, wear=wear)
    chimney(g, w * 0.25, y0 + rh - 1.0, 0.55, w=0.8, d=0.6, hh=2.0, pots=2)
    if floors >= 3:
        chimney(g, -w * 0.3, y0 + rh - 1.0, -0.6, w=0.6, d=0.5, hh=1.8, pots=1)
    if dormer:
        dx = -w * 0.18
        zf = d / 2 - 0.55
        yf = yz(zf)
        hd = 1.35
        run = d / 2 + 0.45
        zb = run * (1 - (yf + hd + 0.12 - y0) / rh)
        dw = 1.5
        for sx in (-1, 1):
            g._oriented([v3(dx + sx * dw / 2, yf, zf), v3(dx + sx * dw / 2, yf + hd, zf),
                         v3(dx + sx * dw / 2, yz(zb) + 0.02, zb)], v3(sx, 0, 0), wall, 0, "stone")
        quad(g, [(dx - dw / 2, yf, zf), (dx + dw / 2, yf, zf), (dx + dw / 2, yf + hd, zf), (dx - dw / 2, yf + hd, zf)],
             wall, "stone")
        top0, top1 = v3(0, yf + hd, zf + 0.2), v3(0, yz(zb) + 0.06, zb)
        dirv = normalize(top1 - top0)
        R = np.column_stack([v3(1, 0, 0), np.cross(dirv, v3(1, 0, 0)), -dirv])
        g.rbox((dx, 0, 0) + (top0 + top1) / 2 + np.cross(dirv, v3(1, 0, 0)) * 0.06,
               (dw + 0.3, 0.1, float(np.linalg.norm(top1 - top0))), roof, 0, "stone", bevel=0.02, rot=R)
        with frame([g, dark[0], dark[1]], (dx, yf, zf), (1, 0, 0), (0, 0, 1)):
            window(g, dark, rng, 0, 0.25, 0.9, 0.9, lit, sur=0.08, sur_col=trim, sash=sash, sill=True, transom=0,
                   curtains=0.3)
    # facades
    ww = 1.0
    wh = min(1.9, fh - 1.4)
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 2.4))
        cw = width / cols
        with frame([g, dark[0], dark[1]], o, r, n), facade_holes() as holes:
            for f in range(floors):
                for c in range(cols):
                    cx = (c + 0.5) * cw
                    if fi == 0 and f == 0 and abs(cx - width / 2) < 1.2:
                        continue  # the front door
                    if fi == 1 and f == 0 and abs(cx - width * 0.7) < 1.0:
                        continue  # the back door
                    if fi == 1 and f == 2 and c == cols // 2:
                        balcony(g, cx, f * fh + 0.02, 2.4, 1.0, rng=rng, laundry=rng.random() < 0.5)
                        window(g, dark, rng, cx, f * fh + 0.08, 0.9, 2.2, lit, sur=0.1, sur_col=trim, sash=sash,
                               sill=False, transom=0.78)
                        continue
                    sh = shutters if (shutters and fi < 2 and rng.random() < 0.75) else None
                    window(g, dark, rng, cx, f * fh + 0.9, ww, wh, lit, sur=0.12, sur_col=trim, sash=sash,
                           hood=(f == 1), keystone=(f == 0 and fi == 0), shutters=sh, wear=wear, streak=streak)
            if fi == 0:  # front door with steps and a hood on brackets
                door(g, width / 2, 1.15, 2.3, col=rng.choice(["wood_dark", "brown", "dark_green"]), double=False,
                     sur=0.16, sur_col=trim, transom_h=0.4)
                for k in range(2):  # two steps
                    bbox(g, (width / 2, 0.075 + 0.15 * k, 0.34 - 0.15 * k), (1.9 - 0.2 * k, 0.15, 0.68 - 0.3 * k),
                         "granite", "stone", 0.02, "ZYxX")
                sweep(g, [v3(width / 2 - 0.95, 3.04, 0), v3(width / 2 + 0.95, 3.04, 0)], prof_cornice(0.6, 0.2, 2),
                      trim, "stone", axis=(0, 1, 0))
                for sx in (-1, 1):
                    console(g, width / 2 + sx * 0.8, 3.04, 0.45, trim, hgt=0.4, wid=0.1)
                g.box((width / 2 + 0.95, 2.3, 0.1), (0.12, 0.18, 0.12), "glow_window" if rng.random() < 0.5 else "grey",
                      0, "glow", taper=(0.7, 0.7))
                qbox(g, (width / 2 - 0.95, 2.2, 0.02), (0.26, 0.18, 0.04), "white", "cloth", "ZxXyY")
            if fi == 1:  # back door
                door(g, width * 0.7, 1.0, 2.2, col="wood_dark", double=False, sur=0.12, sur_col=trim, glass=None)
                bbox(g, (width * 0.7, 0.075, 0.15), (1.4, 0.15, 0.3), "concrete", "stone", 0.03, "ZYxX")
            if fi == 1:
                drainpipe(g, 0.35, 0.12, 0, y0)
            if fi == 0:
                drainpipe(g, width - 0.35, 0.12, 0, y0)
            if fi == 2:  # utility box
                bbox(g, (width * 0.3, 1.4, 0.1), (0.5, 0.7, 0.2), "grey", "metal", 0.03, "ZxXyY")
            if fi >= 2 and wall.startswith("brick"):  # iron tie-rod anchors at the floor lines
                for f in range(1, floors):
                    for ax in (width * 0.22, width * 0.78):
                        for ang in (45, -45):
                            qbox(g, (ax, f * fh - 0.05, 0.03), (0.5, 0.05, 0.04), "iron", "metal", "ZxXyY",
                                 rot=euler_deg(0, 0, ang))
                        g.sphere((ax, f * fh - 0.05, 0.06), (0.05, 0.05, 0.04), "iron", 0, "metal", rings=2, segs=6)
            grime(g, rng, 0.6, width - 0.6, h - 2.4, h - 0.4, max(1, int(width / 3)), (streak,), z=0.005,
                  w=(0.25, 0.8), h=(0.6, 2.0), top=True)
            holed_wall(g, 0, width, 0.85, h, holes, wall)
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


def canvas_awning(g, x0, x1, top_y, out, drop, col_a, col_b="cream", n=4, valance=0.3, z0=0.05):
    """Striped canvas awning in a wall frame: a curved roll-out canopy (flat at the wall, curling down
    at the front) and a scalloped valance, both double-sided."""
    sw = (x1 - x0) / n
    K = 6
    curve = [(z0 + (out - z0) * k / K, top_y - drop * (1 - math.cos(math.pi / 2 * k / K))) for k in range(K + 1)]
    ze, ye = curve[-1]
    for i in range(n):
        xa, xb = x0 + i * sw, x0 + (i + 1) * sw
        col = col_a if i % 2 == 0 else col_b
        rows = [[v3(xa, y, z), v3(xb, y, z)] for z, y in curve]
        loft(g, rows, col, "cloth", smooth=True, close=False)
        loft(g, rows, col, "cloth", smooth=True, close=False, flip=True)
        pts = [v3(xa, ye, ze), v3(xb, ye, ze)]
        for k in range(5):
            xx = xb - sw * k / 4
            pts.append(v3(xx, ye - valance * 0.7 - valance * 0.3 * math.sin(math.pi * k / 4), ze + 0.015))
        quad(g, pts, col, "cloth", double=True)


@tessellation(0.06, 24)
def shop(name, w, d, h, wall, awning, seed):
    rng = random.Random(seed)
    g = Geo()
    dark = (Geo(), Geo())
    qbox(g, (0, h / 2, 0), (w, h, d), wall, "stone", "Z")  # front; the other walls are built round their windows
    bbox(g, (0, 0.2, 0), (w + 0.16, 0.4, d + 0.16), "concrete_dark", "stone", 0.04, "xXzZY")
    # flat roof: moulded cornice, parapet with coping
    ring_moulding(g, w, d, h - 0.1, prof_cornice(0.15, 0.3), "concrete_dark")
    qbox(g, (0, h + 0.45, 0), (w + 0.1, 0.5, d + 0.1), wall, "stone", "xXzZ")
    for o, r, n, width in faces(w, d):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o + r * width / 2 + n * 0.05, r, n):
            bbox(g, (0, h + 0.74, -0.1), (width + 0.3, 0.08, 0.36), "concrete", "stone", 0.025, "ZYxX")
    quad(g, [(-w / 2, h + 0.5, d / 2), (w / 2, h + 0.5, d / 2), (w / 2, h + 0.5, -d / 2), (-w / 2, h + 0.5, -d / 2)],
         "asphalt", "stone")
    # raised centre of the front parapet: a stepped name panel with coping
    pw = w * 0.46
    sbox(g, (0, h + 1.15, d / 2 - 0.12), (pw, 0.9, 0.34), wall, "stone", "xXzZ")
    g.rbox((0, h + 1.64, d / 2 - 0.1), (pw + 0.16, 0.1, 0.5), "concrete", 0, "stone", bevel=0.025)
    for sx in (-1, 1):
        sbox(g, (sx * (pw / 2 + 0.35), h + 0.85, d / 2 - 0.12), (0.7, 0.3, 0.3), wall, "stone", "xXzZ")
        g.rbox((sx * (pw / 2 + 0.35), h + 1.04, d / 2 - 0.1), (0.8, 0.08, 0.44), "concrete", 0, "stone", bevel=0.02)
    qbox(g, (0, h + 1.1, d / 2 + 0.055), (pw - 0.6, 0.5, 0.02), "plaster_dark", "stone", "ZxXyY")
    sign_text(g, rng, 0, h + 1.1, d / 2 + 0.065, pw - 1.0, 0.3, "brown_dark", 6)
    for o, r, n, width in faces(w - 0.4, d - 0.4):  # inner face of the parapet
        o, r, n = v3(o), v3(r), v3(n)
        quad(g, [o + v3(0, h + 0.5, 0), o + r * width + v3(0, h + 0.5, 0), o + r * width + v3(0, h + 0.7, 0),
                 o + v3(0, h + 0.7, 0)][::-1], wall, "stone")
    # shopfront (+z): pilasters, two display windows either side of a glazed door, fascia sign, awning
    with frame([g, dark[0], dark[1]], (-w / 2, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        lit_display = rng.random() < 0.5
        for sx in (-1, 1):
            bbox(g, (w / 2 + sx * (w / 2 - 0.3), 1.9, 0.08), (0.5, 3.8, 0.16), "concrete_dark", "stone", 0.04, "ZxX")
            sweep(g, [v3(w / 2 + sx * (w / 2 - 0.3) - 0.3, 3.8, 0.0), v3(w / 2 + sx * (w / 2 - 0.3) + 0.3, 3.8, 0.0)],
                  prof_hood(0.22, 0.2), "concrete_dark", "stone", axis=(0, 1, 0))  # pilaster capital
        for cx in (w * 0.25, w * 0.75):
            bbox(g, (cx, 0.3, 0.05), (w * 0.4 - 0.4, 0.6, 0.1), "concrete_dark", "stone", 0.03, "ZYxX")
            pts = [v3(cx - w * 0.2 + 0.2, 0.6, 0.02), v3(cx + w * 0.2 - 0.2, 0.6, 0.02),
                   v3(cx + w * 0.2 - 0.2, 3.0, 0.02), v3(cx - w * 0.2 + 0.2, 3.0, 0.02)]
            if lit_display:
                g.poly(pts, "glow_window", 0, "glow")
            else:
                dark[0].poly(pts, "window", 0, "metal")
            for xx in (cx - w * 0.2 + 0.2, cx + w * 0.2 - 0.2):
                qbox(g, (xx, 1.8, 0.06), (0.08, 2.4, 0.08), "steel_dark", "metal", "ZxX")
            qbox(g, (cx, 3.0, 0.06), (w * 0.4 - 0.4, 0.08, 0.08), "steel_dark", "metal", "Zy")
            qbox(g, (cx, 2.45, 0.05), (w * 0.4 - 0.4, 0.05, 0.06), "steel_dark", "metal", "ZyY")
            qbox(g, (cx, 1.55, 0.05), (0.05, 1.85, 0.06), "steel_dark", "metal", "ZxX")
        door(g, w / 2, 1.1, 2.4, col="steel_dark", sur=0.1, sur_col="steel_dark", double=False, transom_h=0.5)
        bbox(g, (w / 2, 0.06, 0.2), (1.6, 0.12, 0.4), "concrete", "stone", 0.03, "ZYxX")
        # fascia sign board with raised letters
        g.rbox((w / 2, h - 0.8, 0.12), (w * 0.72, 0.75, 0.2), "black", 0, "cloth", bevel=0.03)
        qbox(g, (w / 2, h - 0.8, 0.2), (w * 0.68, 0.6, 0.04), "red_dark", "cloth", "ZyYxX")
        sign_text(g, rng, w / 2, h - 0.8, 0.22, w * 0.6, 0.36, "cream", 7)
        # awning: striped canvas on two steel arms with a scalloped valance
        top_y, out = 3.55, 1.8
        drop = out * math.tan(math.radians(18))
        canvas_awning(g, 0.2, w - 0.2, top_y, out, drop, awning, n=int(w / 0.75))
        g.tube((0.2, top_y + 0.02, 0.1), (w - 0.2, top_y + 0.02, 0.1), 0.07, 0.07, "steel_dark", 0, "metal", sides=6,
               smooth=True)
        for xx in (0.25, w - 0.25):
            g.tube((xx, top_y - drop, out), (xx, 2.6, 0.05), 0.025, 0.025, "steel_dark", 0, "metal", sides=6)
    # back and sides: small windows, service door, pipes and clutter so no side reads as a blank wall
    for o, r, n, width in faces(w, d)[1:]:
        o, r, n = v3(o), v3(r), v3(n)
        cols = max(1, int(width / 3.2))
        with frame([g, dark[0], dark[1]], o, r, n), facade_holes() as holes:
            for c in range(cols):
                cx = (c + 0.5) * width / cols
                if n[2] < -0.5 and abs(cx - (width / 2 - w * 0.22)) < 1.2:
                    continue
                window(g, dark, rng, cx, 2.3, 0.9, 1.0, 0.3, sur=0.1, sur_col="plaster_dark", sash="white",
                       transom=0, curtains=0.2, wear=0.3, streak=STREAK.get(wall, "grime"))
            holed_wall(g, 0, width, 0.35, h, holes, wall)
    with frame(g, (w / 2, 0, -d / 2), (-1, 0, 0), (0, 0, -1)):
        x = w / 2 - w * 0.22
        door(g, x, 1.1, 2.2, col="steel_dark", sur=0.1, sur_col="concrete_dark", glass=None, double=False,
             panels=False)
        g.rbox((x, 2.55, 0.3), (1.6, 0.12, 0.6), "concrete_dark", 0, "stone", bevel=0.03)  # door canopy
        g.box((x, 2.38, 0.1), (0.16, 0.12, 0.14), "glow_window", 0, "glow", taper=(0.7, 0.7))  # door lamp
        for px in (0.3, w - 0.3):
            drainpipe(g, px, 0.12, 0, h + 0.2)
        # dumpster with lid and castors
        dx = w / 2 + w * 0.2
        g.rbox((dx, 0.62, 0.55), (1.6, 1.0, 0.85), "army", 0, "metal", bevel=0.05, taper=(1.06, 1.1))
        g.rbox((dx, 1.16, 0.55), (1.75, 0.07, 0.98), "steel_dark", 0, "metal", bevel=0.025, rot=euler_deg(-6, 0, 0))
        for sx in (-1, 1):
            for sz in (-1, 1):
                g.tube((dx + sx * 0.6 - 0.03, 0.06, 0.55 + sz * 0.3), (dx + sx * 0.6 + 0.03, 0.06, 0.55 + sz * 0.3),
                       0.06, 0.06, "black", 0, "metal", sides=10)
    with frame(g, (w / 2, 0, d / 2), (0, 0, -1), (1, 0, 0)):
        bbox(g, (d * 0.35, 3.3, 0.25), (0.9, 0.6, 0.5), "grey", "metal", 0.04, "ZyYxX")  # wall vent unit
        for k in range(4):
            qbox(g, (d * 0.35, 3.12 + k * 0.12, 0.505), (0.8, 0.03, 0.01), "charcoal", "metal", "Z")
        bbox(g, (d * 0.7, 1.3, 0.1), (0.5, 0.7, 0.2), "grey", "metal", 0.03, "ZxXyY")
    # hanging bracket sign at the front corner, seen from along the street
    with frame(g, (w / 2 - 0.4, 0, d / 2), (1, 0, 0), (0, 0, 1)):
        curve_tube(g, [(0.0, 4.55, 0.02), (0.0, 4.6, 0.5), (0.0, 4.6, 1.05)], 0.02, "iron", sides=4)
        beam(g, (0.0, 4.2, 0.02), (0.0, 4.58, 0.7), 0.03, 0.03, "iron", "metal")
        bbox(g, (0.0, 4.2, 0.62), (0.06, 0.6, 0.8), "red_dark", "cloth", 0.015, "xXyYzZ")
        for sxx in (-1, 1):
            qbox(g, (sxx * 0.035, 4.2, 0.62), (0.01, 0.42, 0.62), "cream", "cloth", "X" if sxx > 0 else "x")
        for k in (0.4, 0.84):
            g.tube((0.0, 4.6, k), (0.0, 4.5, k), 0.008, 0.008, "iron", 0, "metal", sides=3, caps=False)
    roof_box(g, 0, -d * 0.2, h + 0.5, 1.6, 1.2, 0.7, "concrete_dark", rng, with_door=False)
    chimney(g, w * 0.3, h + 0.5, d * 0.25, w=0.6, d=0.5, hh=1.1, pots=1)
    write_static(os.path.join(OUT, f"{name}.glb"), with_windows(g, dark))
    collide(name, ((0, h / 2, 0), (w + 0.3, h, d + 0.3)))


# ---------------------------------------------------------------------------
# The Ministry, walls, gate, statue
# ---------------------------------------------------------------------------

def fluted_shaft(g, base, height, r0, r1, color, flutes=16, mat="stone"):
    """Column shaft with flat-shaded flutes and a slight entasis."""
    base = v3(base)
    rings = []
    for t, rr in ((0.0, r0), (0.35, r0 * 1.015), (1.0, r1)):
        ring = []
        for i in range(flutes * 2):
            a = math.pi * i / flutes
            k = rr if i % 2 == 0 else rr * 0.9
            ring.append(base + v3(math.cos(a) * k, height * t, math.sin(a) * k))
        rings.append(ring)
    loft(g, rings, color, mat, smooth=False)


def column(g, x, y0, y1, z, r, color="marble", base_col="concrete", flutes=16):
    """Classical column: square plinth, Attic base (torus-scotia-torus), fluted shaft, Doric capital."""
    sbox(g, (x, y0 + 0.15, z), (r * 2.5, 0.3, r * 2.5), base_col, "stone", "xXzZY")
    g.lathe((x, y0 + 0.3, z), (0, 1, 0), [(r * 1.18, 0), (r * 1.22, 0.08), (r * 1.15, 0.16), (r * 1.02, 0.2),
                                          (r * 1.0, 0.26), (r * 1.08, 0.31), (r * 1.0, 0.37)],
            base_col, 0, "stone", sides=12, caps=False, crease=60)
    cap_h = 0.85
    fluted_shaft(g, (x, y0 + 0.67, z), y1 - y0 - 0.67 - cap_h, r, r * 0.86, color, flutes)
    yc = y1 - cap_h
    g.lathe((x, yc, z), (0, 1, 0), [(r * 0.88, 0), (r * 0.92, 0.06), (r * 0.88, 0.12), (r * 0.9, 0.3),
                                    (r * 1.15, 0.55), (r * 1.2, 0.6)], color, 0, "stone", sides=12, caps=False,
            crease=60)
    sbox(g, (x, y1 - 0.125, z), (r * 2.6, 0.25, r * 2.6), color, "stone", "xXzZyY")


def emblem(g, center, scale, depth_dir=(0, 0, 1), lit=True):
    """The Directorate's emblem in relief: white disc, black cog wheel, white field, black eye, red iris."""
    c = v3(center)
    with frame(g, c, (1, 0, 0), (0, -1, 0), up=depth_dir):
        # local: x right, y = out of the wall, z = -up
        g.lathe((0, 0, 0), (0, 1, 0), [(1.0 * scale, 0), (1.0 * scale, 0.12 * scale), (0.93 * scale, 0.16 * scale)],
                "white", 0, "stone", sides=24, caps=True, crease=40)
        teeth = 12
        outline = []
        for i in range(teeth * 4):
            a = 2 * math.pi * (i + 0.5) / (teeth * 4)
            rr = 0.82 if (i % 4) in (0, 1) else 0.68
            outline.append((math.cos(a) * rr * scale, math.sin(a) * rr * scale))
        extrude(g, outline, 0.16 * scale, 0.24 * scale, "black")
        g.lathe((0, 0.24 * scale, 0), (0, 1, 0), [(0.52 * scale, 0), (0.52 * scale, 0.02 * scale)], "white", 0, "stone",
                sides=20, caps=True)
        eye = []
        for i in range(16):
            t = i / 16
            eye.append((-0.44 + 0.88 * t, -0.25 * math.sin(math.pi * t)))
        for i in range(16):
            t = i / 16
            eye.append((0.44 - 0.88 * t, 0.25 * math.sin(math.pi * t)))
        extrude(g, [(px * scale, pz * scale) for px, pz in eye], 0.26 * scale, 0.3 * scale, "black")
        g.lathe((0, 0.3 * scale, 0), (0, 1, 0), [(0.21 * scale, 0), (0.2 * scale, 0.03 * scale)],
                "glow_red" if lit else "red", 0, "glow" if lit else "stone", sides=14, caps=True)
        g.lathe((0, 0.33 * scale, 0), (0, 1, 0), [(0.085 * scale, 0), (0.08 * scale, 0.02 * scale)], "black", 0,
                "stone", sides=10, caps=True)


@tessellation(0.06, 16)
def brazier(g, x, z, y0=0.0):
    """Ceremonial fire bowl on a stepped granite pedestal: a bronze bowl of glowing coals with flame tongues."""
    sbox(g, (x, y0 + 0.12, z), (1.1, 0.24, 1.1), "granite", "stone", "xXzZY")
    sbox(g, (x, y0 + 0.62, z), (0.72, 0.76, 0.72), "granite", "stone", "xXzZ")
    g.box((x, y0 + 1.06, z), (0.72, 0.12, 0.72), "granite", 0, "stone", taper=(1.3, 1.3))
    g.lathe((x, y0 + 1.12, z), (0, 1, 0), [(0.1, 0.0), (0.16, 0.08), (0.3, 0.12), (0.52, 0.26), (0.66, 0.46),
                                         (0.7, 0.5), (0.62, 0.5), (0.56, 0.38)], "bronze_dark", 0, "metal", sides=10,
            caps=False, crease=50)
    for k in range(4):  # rim lugs
        a = math.pi / 4 + k * math.pi / 2
        g.box((x + math.cos(a) * 0.68, y0 + 1.56, z + math.sin(a) * 0.68), (0.12, 0.14, 0.12), "bronze", 0, "metal")
    g.lathe((x, y0 + 1.5, z), (0, 1, 0), [(0.57, 0.0), (0.0, 0.1)], "glow_red", 0, "glow", sides=8, caps=False)
    for a, r, hh, rr in ((0.3, 0.24, 0.7, 0.2), (2.4, 0.2, 0.5, 0.18), (4.3, 0.22, 0.6, 0.19), (1.4, 0.0, 0.95, 0.26)):
        px, pz = x + math.cos(a) * r, z + math.sin(a) * r
        g.cone((px, y0 + 1.53, pz), (px + 0.04, y0 + 1.53 + hh, pz - 0.03), rr, "glow_orange", 0, "glow", sides=5)


def tower_clock(g, c, r):
    """Round clock face in a bronze ring (frame coords: wall surface at z=0, face towards +z)."""
    x, y = c
    g.lathe((x, y, 0.0), (0, 0, 1), [(r + 0.16, 0.0), (r + 0.16, 0.1), (r + 0.05, 0.16), (r, 0.12)], "bronze_dark", 0,
            "metal", sides=20, caps=False, crease=50)
    g.lathe((x, y, 0.12), (0, 0, 1), [(r, 0.0), (0.0, 0.0)], "cream", 0, "stone", sides=20, caps=False)
    for k in range(12):
        a = k * math.pi / 6
        L = 0.2 if k % 3 == 0 else 0.1
        qbox(g, (x + math.sin(a) * (r - 0.06 - L / 2), y + math.cos(a) * (r - 0.06 - L / 2), 0.13),
             (0.05 if k % 3 else 0.08, L, 0.01), "black", "stone", "Z", rot=rot_y_z(a))
    for a, L, t in ((-0.9, r * 0.55, 0.07), (2.3, r * 0.8, 0.045)):  # hands
        qbox(g, (x + math.sin(a) * L / 2, y + math.cos(a) * L / 2, 0.15), (t, L, 0.015), "black", "metal", "Z",
             rot=rot_y_z(a))
    g.box((x, y, 0.16), (0.08, 0.08, 0.03), "bronze", 0, "metal")


def rot_y_z(a):
    """Rotation about the z axis turning +y clockwise by a (for things laid flat on a wall frame)."""
    c, s = math.cos(a), math.sin(a)
    return [[c, s, 0], [-s, c, 0], [0, 0, 1]]


def ministry():
    """The Directorate's Ministry of Order: final objective building. A white stone palace on a channelled
    granite ground floor; a giant pilaster order with recessed windows, the ten-column portico on the great
    stair flanked by fire bowls, an attic with the motto, and a stepped tower carrying the emblem, a clock,
    radio masts and a needle with the red beacon. Weathered: soot washed down under the cornices."""
    g = Geo()
    w, d, h = 40, 18, 18
    fh = 3.6
    rng = random.Random(77)
    # channelled granite ground floor on a dark socle
    sbox(g, (0, fh / 2, 0), (w + 0.3, fh, d + 0.3), "granite", "stone", "xXzZY")
    sbox(g, (0, 0.35, 0), (w + 0.5, 0.7, d + 0.5), "concrete_dark", "stone", "xXzZY")
    g.box((0, 0.75, 0), (w + 0.5, 0.1, d + 0.5), "concrete_dark", 0, "stone", taper=((w + 0.3) / (w + 0.5),
                                                                                    (d + 0.3) / (d + 0.5)))
    ch = (fh - 0.8) / 6
    for k in range(1, 6):
        sbox(g, (0, 0.8 + k * ch, 0), (w + 0.34, 0.07, d + 0.34), "concrete_dark", "stone", "xXzZ")
    sbox(g, (0, fh + 0.1, 0), (w + 0.5, 0.2, d + 0.5), "concrete", "stone", "xXzZyY")
    g.box((0, fh + 0.28, 0), (w + 0.5, 0.16, d + 0.5), "concrete", 0, "stone", taper=((w + 0.1) / (w + 0.5),
                                                                                    (d + 0.1) / (d + 0.5)))
    sbox(g, (0, 4 * fh - 0.1, 0), (w + 0.16, 0.2, d + 0.16), "concrete", "stone", "xXzZyY")  # attic band
    # crowning entablature: architrave, frieze, dentils, corona; the attic is a parapet round a tarred roof
    sbox(g, (0, h - 0.35, 0), (w + 0.2, 0.7, d + 0.2), "concrete", "stone", "xXzZy")
    ring_moulding(g, w + 0.2, d + 0.2, h, prof_cove(0.5, 0.2), "concrete")
    sbox(g, (0, h + 0.4, 0), (w + 1.4, 0.4, d + 1.4), "concrete", "stone", "xXzZyY")
    for i in range(int((w + 0.8) / 0.55)):
        x = -(w + 0.8) / 2 + 0.3 + i * 0.55
        for zs in (1, -1):
            qbox(g, (x, h + 0.08, zs * (d / 2 + 0.38)), (0.26, 0.2, 0.3), "concrete", "stone", "yxX" + ("Z" if zs > 0 else "z"))
    for sz in (1, -1):
        sbox(g, (0, h + 1.2, sz * (d / 2 - 0.2)), (w + 0.4, 1.2, 0.8), "concrete_light", "stone", "xXzZ")
        sbox(g, (0, h + 1.86, sz * (d / 2 - 0.175)), (w + 0.7, 0.12, 1.05), "concrete", "stone", "xXzZyY")
    for sx in (1, -1):
        sbox(g, (sx * (w / 2 - 0.2), h + 1.2, 0), (0.8, 1.2, d - 1.2), "concrete_light", "stone", "xXzZ")
        sbox(g, (sx * (w / 2 - 0.175), h + 1.86, 0), (1.05, 0.12, d - 1.4), "concrete", "stone", "xXzZyY")
    qbox(g, (0, h + 1.2, 0), (w - 1.2, 0.0, d - 1.2), "asphalt", "stone", "Y")
    # roof: stair houses, vents and two glazed lantern lights over the wings
    for sx in (1, -1):
        roof_box(g, sx * 13.5, -5.5, h + 1.2, 2.6, 2.2, 2.4, "concrete_light", rng)
        x = sx * 13.0
        sbox(g, (x, h + 1.4, 2.0), (6.4, 0.4, 2.6), "concrete_dark", "stone", "xXzZY")
        for sz in (1, -1):
            quad(g, [(x - 3.1, h + 1.6, 2.0 + sz * 1.2), (x + 3.1, h + 1.6, 2.0 + sz * 1.2),
                     (x + 3.1, h + 2.4, 2.0), (x - 3.1, h + 2.4, 2.0)][::sz], "window", "metal")
            for k in range(7):
                xx = x - 3.0 + k * 1.0
                beam(g, (xx, h + 1.62, 2.0 + sz * 1.2), (xx, h + 2.42, 2.0), 0.05, 0.05, "steel_dark", "metal",
                     faces="xXY")
        for sxx in (1, -1):
            quad(g, [(x + sxx * 3.1, h + 1.6, 2.0 + 1.2 * sxx), (x + sxx * 3.1, h + 1.6, 2.0 - 1.2 * sxx),
                     (x + sxx * 3.1, h + 2.4, 2.0)], "steel_dark", "metal")
        g.tube((x, h + 2.4, 0.8), (x, h + 2.4, 3.2), 0.06, 0.06, "steel_dark", 0, "metal", sides=4)
        for k in range(2):
            vx = sx * (8.6 + k * 2.2)
            sbox(g, (vx, h + 1.65, -6.0), (0.9, 0.9, 0.9), "steel_dark", "metal", "xXzZ")
            g.box((vx, h + 2.18, -6.0), (1.1, 0.16, 1.1), "steel_dark", 0, "metal", taper=(0.4, 0.4))
    # walls: recessed windows between giant pilasters
    for fi, (o, r, n, width) in enumerate(faces(w, d)):
        o, r, n = v3(o), v3(r), v3(n)
        bays = 10 if width > 30 else 4
        bw = width / bays
        with frame(g, o, r, n), facade_holes() as holes:
            for b in range(bays + 1):
                px = b * bw
                if b in (0, bays):
                    px = 0.5 if b == 0 else width - 0.5
                qbox(g, (px, fh + 0.4 + (h - 0.7 - fh - 0.4) / 2, 0.14), (0.8, h - 0.7 - fh - 0.4, 0.28), "concrete",
                     "stone", "ZxX")
                sbox(g, (px, fh + 0.5, 0.2), (1.0, 0.3, 0.4), "concrete", "stone", "ZYxX")
                sbox(g, (px, h - 0.85, 0.2), (1.0, 0.3, 0.4), "concrete", "stone", "ZyYxX")
            for b in range(bays):
                cx = (b + 0.5) * bw
                for f in range(1, 5):
                    if f == 4:
                        window(g, None, rng, cx, f * fh + 0.7, 1.4, 1.4, 0.35, sur=0.14, sur_col="concrete",
                               sash="charcoal", transom=0, curtains=0.2, recess=0.3, streak="concrete")
                    else:
                        window(g, None, rng, cx, f * fh + 0.75, 1.4, 2.3, 0.35, sur=0.16, sur_col="concrete",
                               sash="charcoal", hood=(f == 1), curtains=0.35, recess=0.3,
                               streak="concrete" if f > 1 else None)
                        if f == 1:  # panel under the piano nobile windows
                            sbox(g, (cx, f * fh + 0.35, 0.04), (1.6, 0.55, 0.08), "concrete", "stone", "ZyYxX")
            holed_wall(g, 0.0, width, fh, h - 0.7, holes, "concrete_light")
            grime(g, rng, 0.9, width - 0.9, h - 3.2, h - 0.7, int(width * 0.6), cols=("concrete", "grime"),
                  w=(0.5, 1.6), h=(0.8, 2.6), top=True)
    # ground floor: round-headed windows with keystones and channelled joints, in the granite face
    for fi, (o, r, n, width) in enumerate(faces(w + 0.3, d + 0.3)):
        o, r, n = v3(o), v3(r), v3(n)
        bays = 10 if width > 30 else 4
        bw = (width - 0.3) / bays
        with frame(g, o, r, n):
            wins = []
            for b in range(bays):
                cx = 0.15 + (b + 0.5) * bw
                if fi == 0 and abs(cx - width / 2) < 4:
                    continue  # the great door
                if fi == 1 and b in (2, 7):  # service doors at the back, up two steps
                    with frame(g, (0, 0.8, 0.1), (1, 0, 0), (0, 0, 1)):
                        door(g, cx, 1.6, 2.4, col="steel_dark", sur=0.16, sur_col="concrete_dark", glass=None,
                             panels=False)
                    sbox(g, (cx, 0.2, 0.55), (2.2, 0.4, 0.9), "concrete_dark", "stone", "xXZY")
                    sbox(g, (cx, 0.6, 0.3), (2.2, 0.4, 0.4), "concrete_dark", "stone", "xXZY")
                    wins.append(cx)
                    continue
                window(g, None, rng, cx, 1.05, 1.3, 2.05, 0.35, sur=0.16, sur_col="concrete_dark", sash="charcoal",
                       keystone=True, curtains=0.2, arch=0.65)
                wins.append(cx)
            for k in range(6):
                y0 = 0.8 + k * ch
                x = 0.8 * (k % 2) + 1.2
                while x < width - 0.5:
                    if all(abs(x - c) > 1.0 for c in wins) and not (fi == 0 and abs(x - width / 2) < 3.3):
                        quad(g, [(x - 0.03, y0 + 0.035, 0.012), (x + 0.03, y0 + 0.035, 0.012),
                                 (x + 0.03, y0 + ch - 0.035, 0.012), (x - 0.03, y0 + ch - 0.035, 0.012)],
                             "concrete_dark")
                    x += 1.6
    for sx in (1, -1):  # downpipes at the back
        drainpipe(g, sx * (w / 2 - 1.1), -(d / 2 + 0.25), 0.7, h - 0.2)
    # the great door
    with frame(g, (0, 0, d / 2 + 0.15), (1, 0, 0), (0, 0, 1)):
        sbox(g, (0, 2.6, -0.1), (5.4, 5.2, 0.2), "black", "stone", "Z")
        for sx in (-1, 1):
            cx = sx * 1.25
            qbox(g, (cx, 2.3, 0.04), (2.44, 4.6, 0.08), "bronze_dark", "metal", "ZxXY")
            for row in range(3):
                qbox(g, (cx, 0.75 + row * 1.45, 0.1), (1.8, 1.15, 0.05), "bronze", "metal", "ZyYxX")
            qbox(g, (sx * 0.15, 2.3, 0.15), (0.06, 0.5, 0.06), "gold", "metal", "ZyYxX")
        quad(g, [(-2.5, 4.65, 0.02), (2.5, 4.65, 0.02), (2.5, 5.2, 0.02), (-2.5, 5.2, 0.02)], "glow_window", "glow")
        for k in range(-3, 4):
            qbox(g, (k * 0.7, 4.92, 0.05), (0.06, 0.55, 0.06), "bronze_dark", "metal", "ZxX")
        for sx in (-1, 1):
            sbox(g, (sx * 2.85, 2.8, 0.15), (0.5, 5.6, 0.3), "marble", "stone", "ZxXY")
            g.box((sx * 3.6, 3.4, 0.25), (0.3, 0.5, 0.3), "black", 0, "metal", taper=(1.3, 1.3))  # lanterns
            g.box((sx * 3.6, 3.75, 0.25), (0.32, 0.25, 0.32), "glow_window", 0, "glow")
            g.cone((sx * 3.6, 3.88, 0.25), (sx * 3.6, 4.15, 0.25), 0.24, "black", 0, "metal", sides=4)
        sbox(g, (0, 5.75, 0.2), (6.3, 0.5, 0.4), "marble", "stone", "ZyYxX")
        g.box((0, 6.15, 0.25), (6.7, 0.3, 0.5), "marble", 0, "stone", taper=(0.92, 0.5))
    # portico: ten fluted columns on the top step, entablature with dentils, an attic with the motto
    zc = d / 2 + 3.2
    for i in range(10):
        column(g, -13.5 + i * 3, 1.6, h - 2.2, zc, 0.72)
    sbox(g, (0, h - 1.85, zc), (31.4, 0.7, 2.6), "concrete_light", "stone", "xXzZyY")  # architrave
    sbox(g, (0, h - 1.5 + 0.02, zc + 0.02), (31.5, 0.05, 2.62), "concrete", "stone", "xXzZ")
    sbox(g, (0, h - 1.15, zc), (31.4, 0.7, 2.6), "concrete_light", "stone", "xXzZ")  # frieze
    for i in range(18):
        x = -15.3 + i * 1.8
        sbox(g, (x, h - 1.15, zc + 1.32), (0.55, 0.62, 0.06), "concrete", "stone", "ZxXyY")  # triglyphs
    sbox(g, (0, h - 1.15, zc + 1.32), (7.0, 0.5, 0.06), "black", "stone", "ZxXyY")  # inscription panel
    sign_text(g, rng, 0, h - 1.15, zc + 1.36, 6.2, 0.32, "gold", 9)
    g.box((0, h - 0.7, zc), (31.4, 0.2, 2.6), "concrete", 0, "stone", taper=(32.6 / 31.4, 3.8 / 2.6))
    for i in range(54):
        x = -16.0 + 0.6 * i + 0.3
        qbox(g, (x, h - 0.7, zc + 1.6), (0.28, 0.2, 0.3), "concrete", "stone", "yxXZ")
    sbox(g, (0, h - 0.35, zc), (33, 0.5, 3.8), "concrete", "stone", "xXzZyY")
    g.box((0, h - 0.05, zc - 0.2), (33, 0.15, 3.4), "concrete_light", 0, "stone", taper=(1, 0.6))
    sbox(g, (0, h + 0.55, zc - 0.3), (22.0, 1.2, 1.6), "concrete_light", "stone", "xXzZ")  # portico attic
    sbox(g, (0, h + 1.2, zc - 0.3), (22.4, 0.14, 2.0), "concrete", "stone", "xXzZyY")
    for sx in (-1, 1):
        sbox(g, (sx * 10.3, h + 0.85, zc - 0.3), (1.4, 1.8, 1.8), "concrete_light", "stone", "xXzZ")
        sbox(g, (sx * 10.3, h + 1.8, zc - 0.3), (1.6, 0.14, 2.0), "concrete", "stone", "xXzZyY")
        brazier(g, sx * 10.3, zc - 0.3, h + 1.87)
    sbox(g, (0, h + 0.62, zc + 0.52), (16.0, 0.8, 0.06), "bronze_dark", "metal", "ZxXyY")
    sign_text(g, rng, 0, h + 0.62, zc + 0.55, 15.0, 0.5, "bronze", 18)
    for i in range(4):  # steps (Level.step_lift relies on them: do not change)
        g.box((0, 0.2 + i * 0.4, d / 2 + 3.9 + (3 - i) * 0.8 - 0.8), (34 - i * 0.6, 0.4, 1.6 + (3 - i) * 1.6),
              "concrete", 0, "stone")
    for sx in (-1, 1):  # fire bowls on pedestals flanking the stair
        brazier(g, sx * 18.0, 16.6)
    # central tower: stage one with the emblem, a set-back stage with tall slots, a belvedere with
    # clocks, and a needle with the red beacon
    ty = h + 1.2
    tz = -2.0
    sbox(g, (0, ty + 2.15, tz), (14, 4.3, 10), "concrete_light", "stone", "xXzZ")
    for sx in (-1, 1):
        for sz in (-1, 1):
            sbox(g, (sx * 6.7, ty + 2.15, tz + sz * 4.7), (0.9, 4.3, 0.9), "concrete", "stone", "xXzZ")
    for sx in (-1, 1):  # tall slit windows on the tower sides
        with frame(g, (sx * 7, ty + 0.3, tz), (0, 0, -sx), (sx, 0, 0)):
            for k in (-2.5, 0, 2.5):
                window(g, None, rng, k, 0.8, 0.7, 2.4, 0.5, sur=0.12, sur_col="concrete", sash="charcoal", transom=0,
                       curtains=0)
    y1 = ty + 4.3
    sbox(g, (0, y1 + 0.1, tz), (14.4, 0.2, 10.4), "concrete", "stone", "xXzZy")
    ring_moulding(g, 14.4, 10.4, y1 + 0.2, prof_cove(0.4, 0.2), "concrete", cz=tz)
    sbox(g, (0, y1 + 0.6, tz), (15.2, 0.4, 11.2), "concrete", "stone", "xXzZyY")
    y2 = y1 + 0.8
    W2, D2, H2 = 9.0, 6.6, 6.2
    sbox(g, (0, y2 + H2 / 2, tz), (W2, H2, D2), "concrete_light", "stone", "xXzZ")
    for o, r, n, width in faces(W2, D2):
        o, r, n = v3(o) + v3(0, y2, tz), v3(r), v3(n)
        nwin = 4 if width > 8 else 3
        sp = width / nwin
        with frame(g, o, r, n):
            for k in range(nwin):
                window(g, None, rng, (k + 0.5) * sp, 0.9, 0.8, 4.4, 0.3, sur=0.0, sash="charcoal", transom=0.82,
                       curtains=0, sill=False)
            for k in range(1, nwin):
                sbox(g, (k * sp, H2 / 2 + 0.1, 0.15), (0.36, H2 + 0.2, 0.3), "concrete", "stone", "ZxXY")
            sbox(g, (width / 2, 0.45, 0.06), (width - 0.6, 0.9, 0.12), "concrete", "stone", "ZYxX")
    for sx in (-1, 1):
        for sz in (-1, 1):
            sbox(g, (sx * W2 / 2, y2 + (H2 + 0.5) / 2, tz + sz * D2 / 2), (0.9, H2 + 0.5, 0.9), "concrete", "stone",
                 "xXzZY")
    sbox(g, (0, y2 + H2 + 0.15, tz), (W2 + 0.4, 0.3, D2 + 0.4), "concrete", "stone", "xXzZyY")
    sbox(g, (0, y2 + H2 + 0.5, tz), (W2 - 1.2, 0.4, D2 - 1.2), "concrete_light", "stone", "xXzZY")
    y3 = y2 + H2 + 0.7
    W3, D3, H3 = 5.2, 4.2, 3.6
    sbox(g, (0, y3 + H3 / 2, tz), (W3, H3, D3), "concrete_light", "stone", "xXzZ")
    for fi, (o, r, n, width) in enumerate(faces(W3, D3)):
        o, r, n = v3(o) + v3(0, y3, tz), v3(r), v3(n)
        with frame(g, o, r, n):
            if fi < 2:
                tower_clock(g, (width / 2, H3 / 2 + 0.1), 1.25)
            else:
                sbox(g, (width / 2, H3 / 2, 0.005), (1.4, 2.6, 0.01), "black", "stone", "Z")
                for k in range(7):
                    qbox(g, (width / 2, H3 / 2 - 1.15 + k * 0.38, 0.06), (1.3, 0.05, 0.14), "concrete_dark", "stone",
                         "ZyY", rot=None)
                sweep(g, opening(width / 2, H3 / 2 - 1.3, 1.4, 2.6), prof_architrave(0.12, 0.08), "concrete",
                      "stone", axis=(0, 0, 1), caps=False)
    for sx in (-1, 1):
        for sz in (-1, 1):
            sbox(g, (sx * W3 / 2, y3 + H3 / 2, tz + sz * D3 / 2), (0.6, H3, 0.6), "concrete", "stone", "xXzZ")
    sbox(g, (0, y3 + H3 + 0.15, tz), (W3 + 0.5, 0.3, D3 + 0.5), "concrete", "stone", "xXzZyY")
    ring_moulding(g, W3 + 0.5, D3 + 0.5, y3 + H3 + 0.3, prof_cove(0.25, 0.15), "concrete", cz=tz)
    sbox(g, (0, y3 + H3 + 0.6, tz), (W3 + 0.9, 0.3, D3 + 0.9), "concrete", "stone", "xXzZyY")
    y4 = y3 + H3 + 0.75
    sbox(g, (0, y4 + 0.4, tz), (2.2, 0.8, 2.2), "concrete_light", "stone", "xXzZY")
    g.tube((0, y4 + 0.8, tz), (0, y4 + 7.2, tz), 1.2, 0.05, "concrete_light", 0, "stone", sides=4,
           phase=math.pi / 4, smooth=False, caps=False)
    sbox(g, (0, y4 + 0.98, tz), (1.9, 0.36, 1.9), "bronze_dark", "metal", "xXzZY")
    g.tube((0, y4 + 6.6, tz), (0, y4 + 8.4, tz), 0.04, 0.03, "steel_dark", 0, "metal", sides=4)
    for k in (-1, 1):  # the beacon: a red lantern on the needle
        g.cone((0, y4 + 7.45, tz), (0, y4 + 7.45 + k * 0.32, tz), 0.24, "glow_red", 0, "glow", sides=6, smooth=False)
    for sx in (-1, 1):  # radio masts on the first terrace
        mx, mz = sx * 5.9, tz - 4.0
        g.tube((mx, y2, mz), (mx, y2 + 6.2, mz), 0.09, 0.05, "steel_dark", 0, "metal", sides=5)
        for k in range(3):
            y = y2 + 2.2 + k * 1.4
            g.tube((mx - 0.9 + k * 0.2, y, mz), (mx + 0.9 - k * 0.2, y, mz), 0.025, 0.025, "steel_dark", 0,
                   "metal", sides=3)
        g.box((mx, y2 + 6.3, mz), (0.16, 0.16, 0.16), "glow_red", 0, "glow")
        for k in (-1, 1):  # guy wires
            g.tube((mx, y2 + 4.6, mz), (mx + k * 1.2, y2, mz + 0.9), 0.012, 0.012, "steel", 0, "metal", sides=3,
                   caps=False)
    for sx in (-1, 1):  # floodlights on the terrace aimed at the emblem
        fx, fz = sx * 5.6, tz + 4.7
        g.tube((fx, y2, fz), (fx, y2 + 0.45, fz), 0.05, 0.05, "steel_dark", 0, "metal", sides=4)
        dv = normalize(v3(-sx * 0.35, -0.45, 0.8))
        p0 = v3(fx, y2 + 0.55, fz)
        g.tube(p0 - dv * 0.25, p0 + dv * 0.2, 0.16, 0.22, "black", 0, "metal", sides=8)
        g.tube(p0 + dv * 0.2, p0 + dv * 0.22, 0.2, 0.2, "glow_white", 0, "glow", sides=8)
    emblem(g, (0, h + 3.2, 3.0), 3.0)
    write_static(os.path.join(OUT, "ministry.glb"), g)
    collide("ministry", ((0, h / 2, 0), (w, h, d)), ((0, h / 2, d / 2 + 3.2), (32, h, 2.4)),
            ((-18.0, 0.8, 16.6), (1.1, 1.6, 1.1)), ((18.0, 0.8, 16.6), (1.1, 1.6, 1.1)))


def rain_streaks(g, rng, x0, x1, ytop, n, cols, length=(0.8, 3.5), width=(0.05, 0.2), z=0.005, mat="stone",
                 holes=()):
    """Dirt washed down a wall from a coping or ledge (wall frame, surface at z=0): n wavering strips that
    narrow as they run down, each a few quads. A streak stops short of any opening in `holes`."""
    for _ in range(n):
        L, w0 = rng.uniform(*length), rng.uniform(*width)
        x = rng.uniform(x0 + w0, x1 - w0)
        ph, col = rng.uniform(0, 6.3), rng.choice(cols)
        for hx0, hy0, hx1, hy1 in holes:
            if hx0 < x + w0 and hx1 > x - w0 and hy1 > ytop - L and hy0 < ytop:
                L = min(L, ytop - hy1 - 0.03)
        if L < 0.25:
            continue
        seg = 4
        pts = []
        for i in range(seg + 1):
            t = i / seg
            hw = max(0.01, w0 / 2 * (1 - t ** 2.2) * (1 + 0.25 * math.sin(ph + t * 5.0)))
            cx = x + 0.04 * math.sin(ph * 2 + t * 4.0)
            pts.append((cx - hw, cx + hw, ytop - L * t))
        for (a0, b0, y0), (a1, b1, y1) in zip(pts[:-1], pts[1:]):
            quad(g, [(a1, y1, z), (b1, y1, z), (b0, y0, z), (a0, y0, z)], col, mat)


def wall_segment():
    """Concrete perimeter wall of the Ministry district: footing, panels with pilasters, coping,
    Y-outriggers with barbed wire strands and a concertina coil."""
    g = Geo()
    rng = random.Random(21)
    sbox(g, (0, 0.25, 0), (10, 0.5, 1.3), "concrete_dark", "stone", "zZY")
    g.box((0, 0.55, 0), (10, 0.1, 1.3), "concrete_dark", 0, "stone", taper=(1, 1.0 / 1.3))
    sbox(g, (0, 2.8, 0), (10, 4.5, 0.9), "concrete", "stone", "zZ")
    for i in range(6):
        x = -5 + i * 2
        sbox(g, (x, 2.75, 0), (0.42, 4.5, 1.12), "concrete_light", "stone", "xXzZ")
        sbox(g, (x, 0.75, 0), (0.52, 0.3, 1.22), "concrete_dark", "stone", "xXzZY")
    for zs in (1, -1):  # rain streaks under the coping, damp at the foot
        with frame(g, (-5 * zs, 0, zs * 0.45), (zs, 0, 0), (0, 0, zs)):
            for i in range(5):
                rain_streaks(g, rng, i * 2 + 0.25, i * 2 + 1.75, 5.0, 3, ("concrete_stain", "concrete_stain",
                                                                          "concrete_dark"), length=(0.6, 3.2))
            grime(g, rng, 0.0, 10.0, 0.6, 1.2, 4, cols=("concrete_stain",), z=0.004, w=(1.2, 2.6), h=(0.15, 0.4))
    g.rbox((0, 5.11, 0), (10.1, 0.22, 1.3), "concrete_dark", 0, "stone", bevel=0.04, taper=(1, 0.8))
    # outriggers and wire
    for i in range(6):
        x = -5 + i * 2
        beam(g, (x, 5.15, 0), (x, 5.85, 0), 0.05, 0.05, "steel_dark", "metal", faces="xXzZY")
        for zs in (1, -1):
            beam(g, (x, 5.55, 0), (x, 6.0, zs * 0.42), 0.04, 0.04, "steel_dark", "metal", faces="xXzZY")
    for k in range(3):
        for zs in (1, -1):
            t = 0.33 + 0.33 * k
            g.tube((-5, 5.55 + 0.45 * t, zs * 0.42 * t), (5, 5.55 + 0.45 * t, zs * 0.42 * t), 0.012, 0.012, "steel", 0,
                   "metal", sides=3, caps=False)
    g.tube((-5, 5.84, 0), (5, 5.84, 0), 0.012, 0.012, "steel", 0, "metal", sides=3, caps=False)
    pts = []
    loops, seg = 14, 6
    for i in range(loops * seg + 1):
        a = 2 * math.pi * i / seg
        pts.append((-5 + 10 * i / (loops * seg), 6.1 + math.sin(a) * 0.27, math.cos(a) * 0.27))
    curve_tube(g, pts, 0.012, "steel", sides=3, smooth=False)
    write_static(os.path.join(OUT, "wall.glb"), g)
    collide("wall", ((0, 2.5, 0), (10, 5, 1.0)))


def ashlar(g, width, y0, y1, course, rng, col, joint_d=0.05, start=0):
    """Chamfered ashlar blocks in courses on a wall frame (x 0..width, surface at z=0)."""
    k = start
    y = y0
    while y < y1 - 0.05:
        yh = min(course, y1 - y)
        n = max(1, int(round(width / 1.6)))
        off = 0.5 if k % 2 else 0.0
        edges = sorted({0.0, width} | {min(width, max(0.0, (i + off) * width / n)) for i in range(n + 1)})
        for a, b in zip(edges[:-1], edges[1:]):
            if b - a < 0.2:
                continue
            r = rng.random()
            c = col if r < 0.8 else ("asbestos" if r < 0.91 else "concrete_light")
            bv = joint_d
            x0, x1, ya, yb = a, b, y, y + yh
            f = [v3(x0 + bv, ya + bv, bv), v3(x1 - bv, ya + bv, bv), v3(x1 - bv, yb - bv, bv), v3(x0 + bv, yb - bv, bv)]
            e = [v3(x0, ya, 0), v3(x1, ya, 0), v3(x1, yb, 0), v3(x0, yb, 0)]
            g._oriented(f, v3(0, 0, 1), c, 0, "stone")
            for i in range(4):
                j = (i + 1) % 4
                mid = (f[i] + f[j]) / 2 - (f[0] + f[2]) / 2
                g._oriented([e[i], e[j], f[j], f[i]], normalize(mid) + v3(0, 0, 1), c, 0, "stone")
        y += yh
        k += 1


def gate():
    """Fortified gate: two ashlar towers with a machicolated parapet, a lintel with the emblem and two
    riveted steel doors (separate nodes: the game sinks them into the ground to open the gate)."""
    tw = Geo()
    rng = random.Random(31)
    for sx in (-1, 1):
        x = sx * 7
        sbox(tw, (x, 5, 0), (3.9, 10, 3.9), "concrete_dark", "stone", "xXzZ")  # core (joints)
        g0 = tw
        sbox(g0, (x, 0.4, 0), (4.4, 0.8, 4.4), "concrete_dark", "stone", "xXzZY")  # battered plinth
        g0.box((x, 0.95, 0), (4.4, 0.3, 4.4), "concrete_dark", 0, "stone", taper=(4.0 / 4.4, 4.0 / 4.4))
        for o, r, n, width in faces(4.0, 4.0):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            inner = (n[0] * sx < -0.5)
            y1 = 8.0 if inner else 10.0
            with frame(tw, o, r, n):
                ashlar(tw, width, 1.1, y1, 0.75, rng, "concrete")
                rain_streaks(tw, rng, 0.2, width - 0.2, y1 - 0.15, 4, ("concrete_stain", "concrete_dark"),
                             length=(1.0, 3.6), width=(0.06, 0.2), z=0.056)  # weathering under the corbels
                if not inner and abs(n[2]) > 0.5:  # embrasures
                    for yy in (4.2, 7.0):
                        sbox(tw, (2.0, yy, 0.01), (0.22, 1.0, 0.02), "black", "stone", "Z")
                        sbox(tw, (2.0, yy - 0.58, 0.08), (0.5, 0.12, 0.16), "concrete_dark", "stone", "ZYxX")
        # corbels, parapet band and merlons
        for o, r, n, width in faces(4.0, 4.0):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            with frame(tw, o, r, n):
                for i in range(5):
                    tw.box((0.4 + i * 0.8, 9.85, 0.15), (0.3, 0.3, 0.3), "concrete_dark", 0, "stone", taper=(1, 1.8))
        sbox(tw, (x, 10.4, 0), (4.6, 0.8, 4.6), "concrete", "stone", "xXzZyY")
        for o, r, n, width in faces(4.6, 4.6):
            o, r, n = v3(o) + v3(x, 0, 0), v3(r), v3(n)
            with frame(tw, o, r, n):
                for i in range(4):
                    sbox(tw, (0.45 + i * 1.23, 11.2, -0.2), (0.7, 0.8, 0.4), "concrete", "stone", "xXyzZ")
                    tw.rbox((0.45 + i * 1.23, 11.64, -0.2), (0.8, 0.08, 0.5), "concrete_dark", 0, "stone", bevel=0.02)
        # warning lamp and a floodlight on the roof
        tw.rbox((x, 7.5, 2.1), (1.3, 0.5, 0.2), "black", 0, "metal", bevel=0.04)
        qbox(tw, (x, 7.5, 2.2), (1.1, 0.32, 0.05), "glow_red", "glow", "ZyYxX")
        tw.tube((x + sx * 1.2, 10.8, 1.6), (x + sx * 1.2, 11.6, 1.6), 0.06, 0.06, "steel_dark", 0, "metal", sides=5)
        tw.lathe((x + sx * 1.2, 11.75, 1.55), (0, -0.3, 1), [(0.0, -0.3), (0.18, -0.28), (0.22, 0.0), (0.24, 0.12)],
                 "gunmetal", 0, "metal", sides=10, caps=False)
        tw.lathe((x + sx * 1.2, 11.75, 1.55), (0, -0.3, 1), [(0.22, 0.12), (0.0, 0.14)], "glow_white", 0, "glow",
                 sides=10, caps=False)
        # guard door on the inner (Ministry) side, set in a projecting concrete portal over the plinth
        lx = 2.0 - sx * 0.9
        with frame(tw, (x + 2.0, 0, -2.0), (-1, 0, 0), (0, 0, -1)):
            sbox(tw, (lx, 1.4, 0.13), (1.7, 2.8, 0.26), "concrete_dark", "stone", "ZxXy")
            sbox(tw, (lx, 0.08, 0.36), (1.4, 0.16, 0.2), "concrete", "stone", "ZxXy")
        with frame(tw, (x + 2.0, 0, -2.26), (-1, 0, 0), (0, 0, -1)):
            door(tw, lx, 1.0, 2.1, col="steel_dark", sur=0.1, sur_col="steel_dark", glass=None,
                 double=False, panels=False, frame_d=0.06)
            qbox(tw, (lx, 2.45, 0.1), (0.3, 0.14, 0.2), "black", "metal", "ZxXyY")
            qbox(tw, (lx, 2.37, 0.12), (0.22, 0.04, 0.14), "glow_window", "glow", "y")
    # lintel: ashlar front and back, soffit, emblem
    sbox(tw, (0, 9, 0), (10, 2, 2.9), "concrete_dark", "stone", "yY")
    for zs in (1, -1):
        with frame(tw, (-5 * zs, 8, zs * 1.5), (zs, 0, 0), (0, 0, zs)):
            ashlar(tw, 10, 0, 2.0, 1.0, rng, "concrete", start=1)
    sbox(tw, (0, 10.1, 0), (10.4, 0.2, 3.2), "concrete", "stone", "xXzZyY")
    tw.rbox((0, 9, 1.6), (4.2, 1.7, 0.12), "white", 0, "stone", bevel=0.03)
    emblem(tw, (0, 9, 1.62), 0.78)
    dl, dr = Geo(), Geo()
    for dg, sx in ((dl, -1), (dr, 1)):
        cx = sx * 2.5
        qbox(dg, (cx, 4, 0), (4.96, 8, 0.4), "steel_dark", "metal", "xXyYzZ")
        for zs in (1, -1):
            zf = zs * 0.2
            # frame channels, stiffeners and a diagonal brace
            for xx in (cx - 2.35, cx + 2.35):
                qbox(dg, (xx, 4, zf + zs * 0.06), (0.25, 7.9, 0.12), "gunmetal", "metal", "xXyY" + ("Z" if zs > 0 else "z"))
            for yy in (0.2, 2.7, 5.3, 7.8):
                qbox(dg, (cx, yy, zf + zs * 0.06), (4.45, 0.25, 0.12), "gunmetal", "metal", "xXyY" + ("Z" if zs > 0 else "z"))
            for y0, y1 in ((0.32, 2.58), (2.82, 5.18), (5.42, 7.68)):
                a = v3(cx - sx * 2.1, y0, zf + zs * 0.05)
                b = v3(cx + sx * 2.1, y1, zf + zs * 0.05)
                beam(dg, a, b, 0.2, 0.1, "gunmetal", "metal", up=(0, 0, zs), faces="xXzZ")
            if zs > 0:
                rv = []
                for yy in (0.2, 2.7, 5.3, 7.8):
                    for k in range(8):
                        rv.append((cx - 2.0 + k * 0.57, yy, zf + 0.12))
                for xx in (cx - 2.35, cx + 2.35):
                    for k in range(1, 9):
                        rv.append((xx, k * 0.9 - 0.15, zf + 0.12))
                rivets(dg, rv, (0, 0, 1), "steel_dark", 0.03)
        # massive locking bar bracket on the meeting edge
        for yy in (2.0, 6.0):
            qbox(dg, (sx * 0.25, yy, 0.32), (0.4, 0.3, 0.24), "black", "metal", "xXyYZ")
    write_static(os.path.join(OUT, "gate.glb"), [("towers", tw), ("door_L", dl), ("door_R", dr)])
    collide("gate", ((-7, 5, 0), (4, 10, 4)), ((7, 5, 0), (4, 10, 4)))


def sring(c, rx, rz, n, p=2.0, phase=0.0):
    """Superellipse ring around the y axis (p=2: ellipse, larger p: squarer)."""
    c = v3(c)
    out = []
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        x = rx * math.copysign(abs(ca) ** (2 / p), ca)
        z = rz * math.copysign(abs(sa) ** (2 / p), sa)
        out.append(c + v3(x, 0, z))
    return out


def statue():
    """Statue of the Supreme Director: a stepped marble pedestal and a bronze figure in greatcoat,
    peaked cap and riding boots, right arm raised and pointing ahead. The figure is a separate node so
    the game can topple it (pivot at its feet, y = 3.25; ropes are tied round its chest)."""
    base = Geo()
    base.rbox((0, 0.15, 0), (6.4, 0.3, 6.4), "concrete", 0, "stone", bevel=0.04)
    base.rbox((0, 0.45, 0), (5.9, 0.3, 5.9), "concrete", 0, "stone", bevel=0.04)
    bbox(base, (0, 0.72, 0), (5.2, 0.24, 5.2), "marble", "stone", 0.04, "xXzZY")
    ring_moulding(base, 4.8, 4.8, 0.84, prof_base(0.2, 0.2), "marble")
    bbox(base, (0, 1.85, 0), (4.8, 1.9, 4.8), "marble", "stone", 0.05, "xXzZ")
    ring_moulding(base, 4.8, 4.8, 2.8, prof_cornice(0.35, 0.2, 3), "marble")
    base.rbox((0, 3.12, 0), (5.6, 0.26, 5.6), "concrete", 0, "stone", bevel=0.04)
    for zs in (1, -1):  # dedication plaque and a bronze emblem
        with frame(base, (0, 0, zs * 2.4), (zs, 0, 0), (0, 0, zs)):
            base.rbox((0, 1.45, 0.03), (3.0, 0.8, 0.06), "bronze_dark", 0, "metal", bevel=0.02)
            sign_text(base, random.Random(9), 0, 1.55, 0.06, 2.4, 0.22, "gold", 8)
            sign_text(base, random.Random(10), 0, 1.25, 0.06, 1.6, 0.14, "gold", 7)
    emblem(base, (0, 2.35, 2.41), 0.42, lit=False)
    # --- figure
    fig = Geo()
    s = 3.0  # 3x human scale
    B, D = "bronze", "bronze_dark"
    y0 = 3.25
    P = lambda x, y, z: v3(x * s, y0 + y * s, z * s)
    with frame(fig, (0, y0, 0), (s, 0, 0), (0, 0, s), up=(0, s, 0)):
        # boots and feet
        for sx, fz in ((1, 0.05), (-1, -0.04)):
            fx = 0.12 * sx
            fig.capsule((fx, 0.1, fz), (fx, 0.47, fz - 0.01), 0.062, 0.074, B, 0, "metal", sides=10, rings=2)
            fig.lathe((fx, 0.44, fz - 0.01), (0, 1, 0), [(0.08, 0), (0.082, 0.05), (0.07, 0.06)], D, 0, "metal",
                      sides=10, caps=False)
            fig.rbox((fx, 0.045, fz + 0.06), (0.11, 0.09, 0.27), B, 0, "metal", bevel=0.03, taper=(0.9, 0.8))
            fig.rbox((fx, 0.012, fz + 0.06), (0.12, 0.024, 0.29), D, 0, "metal", bevel=0.008)
        # greatcoat: superellipse rings from the flared hem up to the collar
        rings = []
        spec = [(0.38, 0.27, 0.21, 0.0, 2.0), (0.6, 0.235, 0.17, 0.0, 2.1), (0.85, 0.2, 0.135, 0.0, 2.2),
                (1.0, 0.172, 0.118, 0.0, 2.3), (1.17, 0.19, 0.125, 0.01, 2.4), (1.31, 0.215, 0.12, 0.005, 2.8),
                (1.41, 0.225, 0.105, -0.01, 3.2), (1.465, 0.15, 0.085, -0.01, 2.6), (1.5, 0.07, 0.065, 0.0, 2.0)]
        for y, rx, rz, cz, p in spec:
            rings.append(sring((0, y, cz), rx, rz, 24, p))
        loft(fig, rings, B, "metal", smooth=True, cap0=True, colors=[B] * 8)
        fig._oriented(sring((0, 0.381, 0), 0.268, 0.208, 24), v3(0, -1, 0), D, 0, "metal")
        # coat skirt split at the front and the hem seam
        quad(fig, [(-0.012, 0.38, 0.212), (0.012, 0.38, 0.212), (0.012, 0.98, 0.122), (-0.012, 0.98, 0.122)], D, "metal")
        # belt with buckle, cross strap
        loft(fig, [sring((0, 0.975, 0.0), 0.178, 0.124, 24, 2.3), sring((0, 1.03, 0.0), 0.18, 0.126, 24, 2.3)], D,
             "metal", smooth=True)
        fig.rbox((0, 1.0, 0.128), (0.06, 0.05, 0.02), B, 0, "metal", bevel=0.006)
        curve_tube(fig, [(-0.17, 1.0, 0.06), (-0.1, 1.15, 0.12), (0.0, 1.3, 0.128), (0.12, 1.42, 0.1)], 0.008, D,
                   sides=4)
        # double row of buttons, pocket flaps, shoulder boards
        for row in range(4):
            for sx in (-1, 1):
                fig.sphere((sx * 0.06, 0.62 + row * 0.12 if row < 2 else 1.08 + (row - 2) * 0.12,
                            0.17 - row * 0.012 if row < 2 else 0.128), 0.012, D, 0, "metal", rings=3, segs=5)
        for sx in (-1, 1):
            fig.rbox((sx * 0.12, 0.83, 0.13), (0.1, 0.035, 0.03), D, 0, "metal", bevel=0.008,
                     rot=euler_deg(-20, sx * -25, 0))
            fig.rbox((sx * 0.17, 1.445, -0.005), (0.11, 0.02, 0.07), D, 0, "metal", bevel=0.006,
                     rot=euler_deg(0, 0, sx * -12))
        # medals
        for k in range(3):
            fig.lathe((0.08 + k * 0.035, 1.25 - k * 0.005, 0.124), (0, 0.1, 1), [(0.014, 0), (0.014, 0.01)], "gold", 0,
                      "metal", sides=6)
        # turned-down collar
        loft(fig, [sring((0, 1.46, -0.005), 0.1, 0.085, 16), sring((0, 1.535, -0.005), 0.078, 0.07, 16),
                   sring((0, 1.5, -0.01), 0.11, 0.09, 16)], D, "metal", smooth=True, crease=60)
        # neck and head
        fig.capsule((0, 1.5, 0.0), (0, 1.6, 0.01), 0.05, 0.05, B, 0, "metal", sides=8, rings=1)
        fig.sphere((0, 1.68, 0.012), (0.092, 0.112, 0.103), B, 0, "metal", rings=7, segs=10, smooth=True)
        fig.sphere((0, 1.62, 0.035), (0.075, 0.06, 0.078), B, 0, "metal", rings=4, segs=8, smooth=True)  # jaw
        fig.rbox((0, 1.672, 0.112), (0.032, 0.06, 0.035), B, 0, "metal", bevel=0.008, taper=(0.6, 0.3))  # nose
        fig.rbox((0, 1.712, 0.095), (0.12, 0.022, 0.03), D, 0, "metal", bevel=0.008)  # brow
        for sx in (-1, 1):
            fig.sphere((sx * 0.094, 1.68, 0.0), (0.016, 0.032, 0.022), B, 0, "metal", rings=3, segs=6, smooth=True)
        # peaked cap: band, raised crown, visor, badge
        loft(fig, [sring((0, 1.735, 0.005), 0.1, 0.11, 14), sring((0, 1.785, 0.008), 0.106, 0.117, 14),
                   sring((0, 1.83, 0.02), 0.135, 0.15, 14), sring((0, 1.852, 0.018), 0.126, 0.14, 14)], D, "metal",
             smooth=True, cap1=True, colors=[D, B, B])
        vis = [v3(0, 1.738, 0.1)]
        for i in range(9):
            a = math.pi * i / 8
            vis.append(v3(math.cos(a) * 0.1, 1.735 - math.sin(a) * 0.035, 0.1 + math.sin(a) * 0.09))
        for i in range(8):
            fig._oriented([vis[0], vis[i + 1], vis[i + 2]], v3(0, 1, 0.3), D, 0, "metal")
            fig._oriented([vis[0], vis[i + 1], vis[i + 2]], v3(0, -1, -0.3), D, 0, "metal")
        fig.lathe((0, 1.8, 0.125), (0, 0.2, 1), [(0.022, 0), (0.022, 0.012)], "gold", 0, "metal", sides=8)
        # right arm raised, pointing forward-up (the figure's right is -x)
        sh = v3(-0.2, 1.4, 0.0)
        el = v3(-0.28, 1.6, 0.21)
        wr = v3(-0.32, 1.76, 0.43)
        fig.capsule(sh, el, 0.068, 0.06, B, 0, "metal", sides=10, rings=2)
        fig.capsule(el, wr, 0.058, 0.05, B, 0, "metal", sides=10, rings=2)
        fig.lathe(wr - normalize(wr - el) * 0.06, wr - el, [(0.062, 0), (0.064, 0.05), (0.056, 0.06)], D, 0, "metal",
                  sides=10, caps=False)
        hd = normalize(wr - el)
        fig.rbox(wr + hd * 0.05, (0.07, 0.085, 0.06), B, 0, "metal", bevel=0.018, rot=rot_between((0, 1, 0), hd))
        fig.capsule(wr + hd * 0.08 + v3(0.01, 0.01, 0.0), wr + hd * 0.17 + v3(0.012, 0.012, 0.0), 0.013, 0.011, B, 0,
                    "metal", sides=6, rings=1)  # pointing index finger
        fig.capsule(wr + hd * 0.05 + v3(0.035, -0.01, 0.0), wr + hd * 0.09 + v3(0.03, 0.02, 0.0), 0.012, 0.011, B, 0,
                    "metal", sides=6, rings=1)  # thumb
        # left arm akimbo, fist on the hip
        sh = v3(0.2, 1.4, 0.0)
        el = v3(0.32, 1.18, -0.06)
        wr = v3(0.21, 1.03, 0.04)
        fig.capsule(sh, el, 0.068, 0.06, B, 0, "metal", sides=10, rings=2)
        fig.capsule(el, wr, 0.058, 0.05, B, 0, "metal", sides=10, rings=2)
        fig.lathe(wr - normalize(wr - el) * 0.06, wr - el, [(0.062, 0), (0.064, 0.05), (0.056, 0.06)], D, 0, "metal",
                  sides=10, caps=False)
        fig.sphere(wr + normalize(wr - el) * 0.04, (0.045, 0.05, 0.05), B, 0, "metal", rings=4, segs=7, smooth=True)
    write_static(os.path.join(OUT, "statue.glb"), [("pedestal", base), ("figure", fig)])
    collide("statue", ((0, 1.5, 0), (6.4, 3, 6.4)))


# ---------------------------------------------------------------------------
# Fortifications and street furniture
# ---------------------------------------------------------------------------

def sack(g, c, length, hgt, dep, color, rng, rot=None, mat="cloth", sides=8, tied=1):
    """Filled sandbag lying along local x: a lofted pillow, flattened top and bottom (pressed by the
    course above), bellied in the middle, sewn flat at one end and gathered and tied at the other
    (tied = +1 / -1 picks the end). A gentle random sag along its length."""
    L = length / 2
    sag = rng.uniform(0.0, 0.025)
    bul = rng.uniform(0.96, 1.05)
    t = tied
    secs = [
        ((-L * t * 1.0, 0.01, 0.0), hgt * 0.22, dep * 0.22, 2.0),
        ((-L * t * 0.93, 0.005, 0.0), hgt * 0.42, dep * 0.4, 2.2),
        ((-L * t * 0.8, 0.0, 0.0), hgt * 0.47, dep * 0.47 * bul, 2.9),
        ((0.0, -sag, 0.0), hgt * 0.5, dep * 0.5 * bul, 3.4),
        ((L * t * 0.8, 0.0, 0.0), hgt * 0.46, dep * 0.48, 3.0),
        ((L * t * 0.96, 0.0, 0.0), hgt * 0.36, dep * 0.44, 2.6),
        ((L * t * 1.0, 0.0, 0.0), hgt * 0.12, dep * 0.3, 2.0),
    ]
    g.push(np.eye(3) if rot is None else np.array(rot), c)
    g.loft([(v3(p_), rx, rz, pw) for p_, rx, rz, pw in secs], color, 0, mat, sides=sides, caps="flat",
           side=(0, 1, 0), subdiv=0)
    # the tie: a twisted tuft of sacking past the gathered end
    e = v3(-L * t * 1.0, 0.01, 0.0)
    g.cone(e, e + v3(-0.07 * t, 0.015, 0.0), hgt * 0.16, color, 0, mat, sides=6)
    g.pop()


@tessellation(0.09, 8)
def sandbags():
    """Curved sandbag emplacement: four courses of individual filled sacks in running bond."""
    g = Geo()
    rng = random.Random(3)
    r = 3.0
    for row in range(4):
        n = 7 - (row % 2)
        span = 70 if row < 3 else 62
        for i in range(n):
            a = math.radians(-span / 2 + span * (i + 0.5 + 0.5 * (row % 2) - 0.25 * (row % 2) * 2) / 7)
            x, z = math.sin(a) * r, math.cos(a) * r - r
            col = "sandbag" if rng.random() < 0.6 else "sandbag_dark"
            yaw = math.degrees(a) + rng.uniform(-4, 4)
            R = euler_deg(rng.uniform(-3, 3), yaw, rng.uniform(-3, 3))
            sack(g, (x + rng.uniform(-0.02, 0.02), 0.13 + row * 0.245, z + rng.uniform(-0.03, 0.03)),
                 0.84, 0.28, 0.5, col, rng, rot=R, tied=1 if i % 2 else -1)
    write_static(os.path.join(OUT, "sandbags.glb"), g)
    collide("sandbags", ((0, 0.5, -0.4), (3.4, 1.0, 1.2)))


def plank(g, p0, p1, w, t, color, rng=None, up=(0, 0, 1)):
    beam(g, p0, p1, w, t, color, "cloth", up=up)


def barricade():
    """Makeshift street barricade: two timber trestles, nailed planks, a broken striped road barrier,
    an upturned table, a door, a chair and a tyre."""
    g = Geo()
    rng = random.Random(12)
    for sx in (-1, 1):  # X-trestles
        x = sx * 1.55
        for zs in (-1, 1):
            beam(g, (x, 0.0, zs * 0.45), (x, 1.15, -zs * 0.15), 0.1, 0.1, "wood_dark", "cloth", up=(1, 0, 0))
        beam(g, (x - 0.08, 0.55, -0.35), (x - 0.08, 0.55, 0.35), 0.06, 0.12, "wood", "cloth")
    # planks across the trestles
    for k, (y, tilt, col) in enumerate(((0.3, 2, "wood"), (0.62, -3, "wood_dark"), (0.98, 4, "wood"))):
        dy = math.tan(math.radians(tilt)) * 1.9
        plank(g, (-1.85, y - dy, 0.16), (1.85, y + dy, 0.16), 0.22, 0.04, col, up=(0, 0, 1))
    # striped road barrier plank (red / white), fixed slanted
    pts = [v3(-1.8, 0.72, 0.24), v3(1.7, 1.05, 0.24)]
    n = 7
    for i in range(n):
        a = pts[0] + (pts[1] - pts[0]) * i / n
        b = pts[0] + (pts[1] - pts[0]) * (i + 1) / n
        beam(g, a, b, 0.2, 0.06, "red" if i % 2 == 0 else "white", "cloth", up=(0, 0, 1))
    # upturned table behind: top vertical, legs pointing back
    g.rbox((-0.6, 0.55, -0.18), (1.2, 0.9, 0.05), "wood_dark", 0, "cloth", bevel=0.015, rot=euler_deg(-8, 0, 0))
    for sx in (-1, 1):
        for sy in (0.2, 0.92):
            beam(g, (-0.6 + sx * 0.5, sy, -0.2), (-0.6 + sx * 0.5, sy + 0.03, -0.75), 0.055, 0.055, "wood", "cloth",
                 up=(0, 1, 0))
    # an old panelled door leaning against the planks
    R = euler_deg(14, 8, 0)
    g.rbox(v3(0.9, 0.95, 0.3), (0.8, 1.9, 0.05), "dark_green", 0, "cloth", bevel=0.015, rot=R)
    for py in (0.55, 1.35):
        g.rbox(v3(0.9, 0.0, 0.3) + R @ v3(0, py, 0.03), (0.55, 0.55, 0.02), "olive_dark", 0, "cloth", bevel=0.008,
               rot=R)
    g.rbox(v3(0.9, 0.0, 0.3) + R @ v3(0.3, 0.95, 0.04), (0.04, 0.12, 0.04), "steel", 0, "metal", bevel=0.01, rot=R)
    # a chair on top, a tyre at the foot
    Rc = euler_deg(0, 25, 70)
    cpos = v3(-1.05, 1.32, -0.05)
    g.rbox(cpos, (0.42, 0.04, 0.42), "wood", 0, "cloth", bevel=0.012, rot=Rc)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = cpos + Rc @ v3(sx * 0.18, 0.0, sz * 0.18)
            beam(g, p, p + Rc @ v3(sx * 0.015, -0.44, sz * 0.015), 0.035, 0.035, "wood_dark", "cloth",
                 up=Rc @ v3(0, 0, 1))
    g.rbox(cpos + Rc @ v3(0, 0.25, -0.19), (0.4, 0.5, 0.03), "wood", 0, "cloth", bevel=0.01, rot=Rc)
    g.lathe((1.45, 0.12, -0.25), (0.15, 1, 0.1), [(0.2, -0.1), (0.3, -0.12), (0.34, -0.05), (0.34, 0.05), (0.3, 0.12),
                                                 (0.2, 0.1)], "tire", 0, "cloth", sides=10, caps=False, crease=70)
    # barbed wire draped along the top
    pts = [(-1.8, 1.12 + 0.05 * math.sin(i), 0.2 + 0.08 * math.cos(i * 1.7)) for i in range(0, 1)]
    pts = [(-1.8 + 3.6 * i / 12, 1.12 + 0.06 * math.sin(i * 1.3), 0.18 + 0.07 * math.cos(i * 1.9)) for i in range(13)]
    curve_tube(g, pts, 0.012, "steel", sides=3, smooth=False)
    write_static(os.path.join(OUT, "barricade.glb"), g)
    collide("barricade", ((0, 0.6, 0), (3.6, 1.2, 0.6)))


def ibeam(g, p0, p1, h, b, tf, tw, color, up, mat="metal"):
    """Steel I-beam from p0 to p1: web height h (along `up`), flange width b."""
    p0, p1 = v3(p0), v3(p1)
    a = normalize(p1 - p0)
    upv = normalize(v3(up) - a * np.dot(v3(up), a))
    side = np.cross(a, upv)
    for s in (1, -1):  # flanges
        o = upv * s * (h / 2 - tf / 2)
        beam(g, p0 + o, p1 + o, b, tf, color, mat, up=upv)
    beam(g, p0, p1, tw, h - 2 * tf, color, mat, up=upv, faces="xXzZ")


def hedgehog():
    """Czech hedgehog: three riveted steel I-beams crossing at right angles, gusset plates in the middle."""
    g = Geo()
    L = 2.0
    R = rot_between(v3(1, 1, 1), v3(0, 1, 0))
    c = v3(0, 0.6, 0)
    axes = [R @ v3(1, 0, 0), R @ v3(0, 1, 0), R @ v3(0, 0, 1)]
    cols = ["rust", "iron", "rust"]
    rng = random.Random(4)
    for i, a in enumerate(axes):
        up = axes[(i + 1) % 3]
        ibeam(g, c - a * L / 2, c + a * L / 2, 0.16, 0.12, 0.022, 0.014, cols[i], up)
        for t in (-0.75, 0.75):  # rivet rows near the ends
            p = c + a * t * L / 2
            sd = np.cross(a, up)
            rivets(g, [p + up * 0.081 + sd * 0.035, p + up * 0.081 - sd * 0.035,
                       p - up * 0.081 + sd * 0.035, p - up * 0.081 - sd * 0.035], up, "iron", 0.018)
        # rust streaks: a few darker plates on the webs
        sd = np.cross(a, up)
        for _ in range(2):
            t = rng.uniform(-0.8, 0.8)
            p = c + a * t * L / 2 + sd * 0.009
            beam(g, p - a * 0.15, p + a * 0.15, 0.002, 0.09, "brown_dark", "metal", up=up, faces="xX")
    # gusset plates bolted where the beams cross
    for i, a in enumerate(axes):
        g.box(c + a * 0.09, (0.22, 0.22, 0.03), "iron", 0, "metal", rot=rot_between(v3(0, 0, 1), a))
    rivets(g, [c + a * 0.105 + axes[(i + 1) % 3] * 0.06 for i, a in enumerate(axes)], (0, 1, 0), "iron", 0.02)
    write_static(os.path.join(OUT, "hedgehog.glb"), g)
    collide("hedgehog", ((0, 0.6, 0), (1.2, 1.2, 1.2)))


def crate():
    """Wooden supply crate: planked faces, edge battens, a diagonal brace, steel corners and a stencil."""
    g = Geo()
    s = 1.0
    h = s / 2
    qbox(g, (0, h, 0), (0.96, 0.96, 0.96), "brown_dark", "cloth")  # dark core shows in the plank gaps
    rng = random.Random(6)
    for o, r, n, width in faces(s, s):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o + n * -0.02, r, n):
            for k in range(4):  # vertical planks with gaps
                col = "wood" if rng.random() < 0.7 else "wood_dark"
                bbox(g, (0.125 + k * 0.25, h, 0.01), (0.235, 0.98, 0.02), col, "cloth", 0.008, "ZxX")
            for y in (0.07, 0.93):  # battens
                g.rbox((0.5, y, 0.04), (0.98, 0.12, 0.04), "wood_dark", 0, "cloth", bevel=0.008)
            beam(g, (0.12, 0.13, 0.035), (0.88, 0.87, 0.035), 0.1, 0.03, "wood_dark", "cloth", up=(0, 0, 1),
                 bevel=0.01)
            if n[2] > 0.5:  # stencil plate on the front
                qbox(g, (0.5, 0.5, 0.054), (0.42, 0.18, 0.005), "black", "cloth", "Z")
                sign_text(g, rng, 0.5, 0.5, 0.056, 0.36, 0.1, "cream", 4)
    # lid planks
    for k in range(4):
        bbox(g, (-0.375 + k * 0.25, s + 0.01, 0), (0.235, 0.02, 0.98), "wood" if k % 2 else "wood_dark", "cloth", 0.008,
             "YxX")
    for z in (-0.43, 0.43):
        g.rbox((0, s + 0.035, z), (1.0, 0.03, 0.12), "wood_dark", 0, "cloth", bevel=0.008)
    # steel corner brackets (L-plates on the battens)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                cy = 0.5 + sy * 0.5 - sy * 0.075
                g.rbox((sx * 0.547, cy, sz * 0.47), (0.012, 0.15, 0.15), "steel_dark", 0, "metal", bevel=0.005)
                g.rbox((sx * 0.47, cy, sz * 0.547), (0.15, 0.15, 0.012), "steel_dark", 0, "metal", bevel=0.005)
                if sy > 0:
                    g.rbox((sx * 0.47, 1.056, sz * 0.47), (0.15, 0.012, 0.15), "steel_dark", 0, "metal", bevel=0.005)
    write_static(os.path.join(OUT, "crate.glb"), g)
    collide("crate", ((0, 0.5, 0), (1, 1, 1)))


def barrel():
    """200-litre oil drum: chimes, two rolling hoops, a recessed lid with bungs, hazard label, scuffs."""
    g = Geo()
    R0 = 0.37
    prof = [(R0 - 0.01, 0.0), (R0 + 0.012, 0.01), (R0 + 0.012, 0.035), (R0, 0.05), (R0, 0.33), (R0 + 0.016, 0.345),
            (R0 + 0.016, 0.37), (R0, 0.385), (R0, 0.71), (R0 + 0.016, 0.725), (R0 + 0.016, 0.75), (R0, 0.765),
            (R0, 1.05), (R0 + 0.012, 1.065), (R0 + 0.012, 1.09), (R0 - 0.005, 1.1), (R0 - 0.02, 1.08), (0.0, 1.08)]
    cols = []
    for i in range(len(prof) - 1):
        cols.append("barrel_red")
    g.lathe((0, 0, 0), (0, 1, 0), prof, "barrel_red", 0, "metal", sides=16, caps=True, crease=35, colors=cols)
    # bungs on the lid
    g.lathe((0.2, 1.08, 0.05), (0, 1, 0), [(0.045, 0), (0.045, 0.02), (0.03, 0.025)], "steel_dark", 0, "metal",
            sides=8)
    g.lathe((-0.22, 1.08, -0.08), (0, 1, 0), [(0.03, 0), (0.03, 0.015)], "steel_dark", 0, "metal", sides=6)
    # hazard label (wrapped on the drum) and a white band
    cyl = lambda ang, y, rr=R0 + 0.003: v3(math.sin(ang) * rr, y, math.cos(ang) * rr)
    dlt = 0.13
    ca = dlt / R0
    corners = [cyl(-ca, 0.56), cyl(0, 0.56 - dlt), cyl(ca, 0.56), cyl(0, 0.56 + dlt)]
    for i in range(4):
        g._oriented([cyl(0, 0.56), corners[i], corners[(i + 1) % 4]], v3(0, 0, 1), "yellow", 0, "cloth")
    quad(g, [cyl(-0.09, 0.51, R0 + 0.005), cyl(0.09, 0.51, R0 + 0.005), cyl(0.09, 0.6, R0 + 0.005),
             cyl(-0.09, 0.6, R0 + 0.005)], "black", "cloth")
    g.lathe((0, 0.86, 0), (0, 1, 0), [(R0 + 0.002, 0), (R0 + 0.002, 0.06)], "white", 0, "metal", sides=16, caps=False)
    # rust / scuff patches
    rng = random.Random(2)
    for _ in range(5):
        a = rng.uniform(0, 2 * math.pi)
        y = rng.uniform(0.08, 1.0)
        n = v3(math.sin(a), 0, math.cos(a))
        r = n.copy()
        r = v3(math.cos(a), 0, -math.sin(a))
        c = n * (R0 + 0.003) + v3(0, y, 0)
        sz = rng.uniform(0.04, 0.09)
        quad(g, [c - r * sz - v3(0, sz * 0.7, 0), c + r * sz - v3(0, sz, 0), c + r * sz * 0.8 + v3(0, sz * 0.8, 0),
                 c - r * sz * 0.6 + v3(0, sz * 0.6, 0)], rng.choice(["rust", "brown_dark"]), "metal")
    write_static(os.path.join(OUT, "barrel.glb"), g)
    collide("barrel", ((0, 0.55, 0), (0.76, 1.1, 0.76)))


def lamp():
    """Cast-iron street lamp: moulded base, fluted lower shaft, collars, a swan-neck arm with a scroll
    and a bell shade with a glowing glass bowl (head at ~5 m, 0.9 m out over the street, +z)."""
    g = Geo()
    C = "black"
    g.lathe((0, 0, 0), (0, 1, 0), [(0.22, 0.0), (0.22, 0.08), (0.19, 0.12), (0.17, 0.3), (0.2, 0.36), (0.13, 0.48),
                                   (0.11, 0.62), (0.14, 0.68), (0.1, 0.74)], C, 0, "metal", sides=10, caps=False,
            crease=45)
    fluted_shaft(g, (0, 0.74, 0), 1.3, 0.09, 0.08, C, flutes=8, mat="metal")
    g.lathe((0, 2.02, 0), (0, 1, 0), [(0.08, 0), (0.115, 0.04), (0.115, 0.08), (0.075, 0.13)], C, 0, "metal", sides=8,
            caps=False)
    g.lathe((0, 2.15, 0), (0, 1, 0), [(0.072, 0), (0.055, 2.9)], C, 0, "metal", sides=8, caps=False)
    g.lathe((0, 3.6, 0), (0, 1, 0), [(0.065, 0), (0.09, 0.04), (0.065, 0.08)], C, 0, "metal", sides=8, caps=False)
    g.lathe((0, 5.05, 0), (0, 1, 0), [(0.055, 0), (0.085, 0.05), (0.06, 0.12), (0.04, 0.22), (0.0, 0.32)], C, 0,
            "metal", sides=8, caps=False)  # finial
    # swan neck to the head
    pts = []
    for i in range(9):
        t = i / 8
        a = math.pi * t
        pts.append((0, 4.9 + math.sin(a) * 0.32 + t * 0.1, (1 - math.cos(a)) * 0.45))
    curve_tube(g, pts, 0.04, C, sides=6, r_end=0.035)
    # decorative scroll under the arm
    sc = []
    for i in range(13):
        t = i / 12
        a = math.pi * 1.6 * t
        rr = 0.16 * (1 - 0.6 * t)
        sc.append((0, 4.75 + 0.12 * t + math.sin(a) * rr, 0.06 + t * 0.35 + (1 - math.cos(a)) * rr * 0.6))
    curve_tube(g, sc, 0.017, C, sides=4)
    # head: bell shade with a glowing bowl underneath
    hx, hz = 0.0, 0.9
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.06, 0.38), (0.06, 0.32), (0.1, 0.28), (0.24, 0.12), (0.3, 0.04), (0.31, 0.0),
                                       (0.28, -0.01)], C, 0, "metal", sides=12, caps=False, crease=50)
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.27, -0.005), (0.22, 0.1), (0.0, 0.14)], "charcoal", 0, "metal", sides=12,
            caps=False)  # inside of the shade
    g.lathe((hx, 5.0, hz), (0, 1, 0), [(0.0, -0.17), (0.12, -0.15), (0.2, -0.08), (0.22, 0.0)], "glow_window", 0,
            "glow", sides=12, caps=False)
    g.lathe((hx, 5.38, hz), (0, 1, 0), [(0.03, 0), (0.0, 0.08)], C, 0, "metal", sides=6, caps=False)
    write_static(os.path.join(OUT, "lamp.glb"), g)
    collide("lamp", ((0, 2.5, 0), (0.3, 5, 0.3)))


def horn_speaker(g, base, direction, length, mouth, col="army"):
    """Re-entrant horn loudspeaker: driver housing at the back, flared bell, hollow mouth with a lip."""
    d = normalize(v3(direction))
    base = v3(base)
    prof = [(0.07, -0.22), (0.1, -0.2), (0.11, -0.12), (0.09, -0.05), (0.075, 0.0)]
    g.lathe(base, d, prof, "gunmetal", 0, "metal", sides=10, caps=True, crease=60)
    out = []
    for i in range(7):
        t = i / 6
        out.append((0.075 + (mouth - 0.075) * t ** 2.2, length * t))
    out.append((mouth + 0.02, length + 0.01))
    out.append((mouth - 0.01, length + 0.005))
    g.lathe(base, d, out, col, 0, "metal", sides=12, caps=False, crease=60)
    inner = [(mouth - 0.01, length + 0.005)]
    for i in range(6, -1, -1):
        t = i / 6
        inner.append((max(0.04, 0.06 + (mouth - 0.075) * t ** 2.2 - 0.012), length * t - 0.01))
    g.lathe(base, d, inner, "olive_dark", 0, "metal", sides=12, caps=False, crease=60)


def loudspeaker():
    """Propaganda loudspeaker pole: flanged steel pole, a yoke with two horn speakers at ~6 m,
    a junction box with conduit and the regime's plate."""
    g = Geo()
    g.lathe((0, 0, 0), (0, 1, 0), [(0.26, 0.0), (0.26, 0.04), (0.16, 0.06), (0.14, 0.4), (0.1, 0.46)], "steel_dark",
            0, "metal", sides=10, caps=False, crease=45)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        g.lathe((math.cos(a) * 0.2, 0.04, math.sin(a) * 0.2), (0, 1, 0), [(0.025, 0), (0.025, 0.03), (0.0, 0.04)],
                "gunmetal", 0, "metal", sides=6, caps=False)
    g.lathe((0, 0.46, 0), (0, 1, 0), [(0.09, 0), (0.07, 6.1), (0.0, 6.12)], "steel_dark", 0, "metal", sides=8,
            caps=False, crease=60)
    for y in (2.6, 4.2):
        g.lathe((0, y, 0), (0, 1, 0), [(0.09, 0), (0.1, 0.03), (0.1, 0.09), (0.085, 0.12)], "gunmetal", 0, "metal",
                sides=8, caps=False)
    # yoke and the horns
    beam(g, (-0.55, 5.86, 0), (0.55, 5.86, 0), 0.07, 0.07, "steel_dark", "metal", up=(0, 0, 1))
    for sx in (-1, 1):
        x = sx * 0.45
        beam(g, (x, 5.86, 0), (x, 6.08, 0), 0.04, 0.04, "steel_dark", "metal", up=(0, 0, 1))
        horn_speaker(g, (x, 5.96, -0.02), (sx * 0.12, 0.05, 1.0), 0.75, 0.33)
    # junction box with conduit up the pole
    g.rbox((0, 2.2, 0.15), (0.36, 0.48, 0.18), "army", 0, "metal", bevel=0.02)
    qbox(g, (0, 2.2, 0.241), (0.3, 0.42, 0.005), "olive_dark", "metal", "Z")
    qbox(g, (0.12, 2.2, 0.25), (0.03, 0.08, 0.02), "steel", "metal")
    g.box((0, 2.32, 0.244), (0.12, 0.12, 0.004), "yellow", 0, "cloth", rot=euler_deg(0, 0, 45))
    g.tube((0.06, 2.44, 0.12), (0.06, 5.82, 0.09), 0.018, 0.018, "black", 0, "metal", sides=4)
    for sx in (-1, 1):
        curve_tube(g, [(0.06, 5.82, 0.09), (sx * 0.2, 5.92, 0.0), (sx * 0.4, 5.92, -0.2)], 0.014, "black", sides=4)
    # the regime plate
    g.rbox((0, 4.75, 0.11), (0.62, 0.62, 0.04), "red", 0, "metal", bevel=0.015)
    emblem(g, (0, 4.75, 0.13), 0.24)
    for sy in (-1, 1):
        beam(g, (0, 4.75 + sy * 0.2, 0.0), (0, 4.75 + sy * 0.2, 0.1), 0.05, 0.03, "steel_dark", "metal")
    write_static(os.path.join(OUT, "loudspeaker.glb"), g)
    collide("loudspeaker", ((0, 3.0, 0), (0.3, 6, 0.3)))


def watchtower():
    """Timber guard tower. Two nodes at the model origin for the collapse effect: "base" (footings, legs,
    cross-bracing, ladder: everything below the platform) and "top" (deck, parapet, roof posts, roof,
    searchlight). The deck is at 7.225 m (a sniper stands on it)."""
    b = Geo()
    rng = random.Random(14)
    legs = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            p0, p1 = v3(sx * 1.6, 0.3, sz * 1.6), v3(sx * 1.22, 7.0, sz * 1.22)
            legs.append((p0, p1))
            b.rbox((sx * 1.6, 0.18, sz * 1.6), (0.55, 0.36, 0.55), "concrete", 0, "stone", bevel=0.04,
                   taper=(0.8, 0.8))
            beam(b, p0 - v3(0, 0.25, 0), p1, 0.2, 0.2, "wood_dark", "cloth")
            for y in (0.5, 0.62):  # steel shoe bolts
                p = p0 + (p1 - p0) * ((y - 0.3) / 6.7)
                b.tube(p - v3(0.13 * sx, 0, 0), p + v3(0.13 * sx, 0, 0), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
    lp = lambda i, y: legs[i][0] + (legs[i][1] - legs[i][0]) * ((y - 0.3) / 6.7)
    sides = [(0, 1), (1, 3), (3, 2), (2, 0)]
    tiers = [0.9, 3.0, 5.0, 6.9]
    for ia, ib in sides:  # girts and X-bracing per tier
        for t, y in enumerate(tiers):
            pa, pb = lp(ia, y), lp(ib, y)
            out = normalize((pa + pb) / 2 * v3(1, 0, 1)) * 0.13
            beam(b, pa + out, pb + out, 0.16, 0.09, "wood", "cloth", up=(0, 1, 0))
            if t < 3:
                y2 = tiers[t + 1]
                for p, q in ((lp(ia, y), lp(ib, y2)), (lp(ib, y), lp(ia, y2))):
                    beam(b, p + out * 1.6, q + out * 1.6, 0.13, 0.06, "wood_dark" if t % 2 else "wood", "cloth",
                         up=(0, 1, 0))
    # ladder on the -z side, up to a hatch in the deck
    lz = -1.0
    for sx in (-0.25, 0.25):
        beam(b, (sx, 0.0, lz - 0.55), (sx, 7.0, lz + 0.35), 0.07, 0.09, "wood", "cloth")
    for k in range(1, 21):
        t = k / 21
        beam(b, (-0.25, 7.0 * t, lz - 0.55 + 0.9 * t), (0.25, 7.0 * t, lz - 0.55 + 0.9 * t), 0.045, 0.045, "wood_dark",
             "cloth", up=(0, 1, 0))
    t = Geo()
    # deck: joists, planks with gaps, trap door
    for k in (-1.4, 0.0, 1.4):
        beam(t, (-1.75, 6.98, k), (1.75, 6.98, k), 0.12, 0.2, "wood_dark", "cloth", up=(0, 1, 0))
    n = 12
    for i in range(n):
        x = -1.8 + 3.6 * (i + 0.5) / n
        col = "wood" if rng.random() < 0.7 else "wood_dark"
        bbox(t, (x, 7.15, 0), (3.6 / n - 0.03, 0.15, 3.6), col, "cloth", 0.02, "YyxXzZ")
    qbox(t, (0, 7.12, 0), (3.6, 0.12, 3.6), "brown_dark", "cloth", "y")
    qbox(t, (0, 7.228, -0.85), (0.8, 0.01, 0.7), "wood_dark", "cloth", "Y")  # hatch
    # parapet: posts, rails and horizontal boards (low, so the sniper stays visible)
    for o, r, nn, width in faces(3.6, 3.6):
        o, r, nn = v3(o), v3(r), v3(nn)
        with frame(t, o + v3(0, 7.225, 0), r, nn):
            for k in range(3):
                beam(t, (0.0, 0.12 + k * 0.2, -0.04), (3.6, 0.12 + k * 0.2, -0.04), 0.05, 0.17,
                     "wood_dark" if k % 2 else "wood", up=(0, 0, 1))
            beam(t, (-0.05, 0.7, -0.03), (3.65, 0.7, -0.03), 0.14, 0.08, "wood", up=(0, 1, 0))
            bbox(t, (1.2, 0.3, 0.0), (0.12, 0.6, 0.03), "wood_dark", "cloth", 0.01, "ZxX")
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam(t, (sx * 1.72, 7.0, sz * 1.72), (sx * 1.72, 9.75, sz * 1.72), 0.13, 0.13, "wood_dark", "cloth")
            for d in ((1, 0), (0, 1)):  # knee braces under the roof
                p = v3(sx * 1.72, 9.2, sz * 1.72)
                q = v3(sx * 1.72 - d[0] * sx * 0.55, 9.72, sz * 1.72 - d[1] * sz * 0.55)
                beam(t, p, q, 0.08, 0.08, "wood", "cloth")
    for o, r, nn, width in faces(3.44, 3.44):  # roof plates
        o, r, nn = v3(o), v3(r), v3(nn)
        mid = o + r * width / 2 + v3(0, 9.78, 0)
        beam(t, mid - r * 1.78, mid + r * 1.78, 0.12, 0.16, "wood_dark", "cloth", up=(0, 1, 0))
    # pyramid roof of corrugated sheet with overhang
    apex = v3(0, 10.75, 0)
    eav = 2.35
    cs = [v3(-eav, 9.82, -eav), v3(eav, 9.82, -eav), v3(eav, 9.82, eav), v3(-eav, 9.82, eav)]
    for i in range(4):
        a, c2 = cs[i], cs[(i + 1) % 4]
        nn = normalize(np.cross(c2 - a, apex - a))
        if nn[1] < 0:
            nn = -nn
        for k in range(8):  # corrugation ridges
            t0, t1 = k / 8, (k + 1) / 8
            pa, pb = a + (c2 - a) * t0, a + (c2 - a) * t1
            pm = (pa + pb) / 2 + nn * 0.04
            col = "roof_dark" if k % 2 else "iron"
            for p, q in ((pa, pm), (pm, pb)):
                tp = apex + (p - apex) * 0.02
                tq = apex + (q - apex) * 0.02
                t._oriented([p, q, tq, tp], nn, col, 0, "metal")
        t._oriented([a, apex, c2], -nn, "brown_dark", 0, "cloth")  # underside
    t.lathe((0, 10.72, 0), (0, 1, 0), [(0.09, 0), (0.0, 0.12)], "iron", 0, "metal", sides=6, caps=True)
    # searchlight on a yoke at the front corner
    sp = v3(1.25, 7.95, 1.25)
    beam(t, (1.25, 7.0, 1.72), (1.25, 7.85, 1.72), 0.1, 0.1, "steel_dark", "metal")
    t.lathe(sp + v3(0, -0.1, 0), (0, 1, 0), [(0.12, 0), (0.12, 0.08)], "steel_dark", 0, "metal", sides=8)
    for sx in (-1, 1):
        beam(t, sp + v3(sx * 0.3, -0.05, 0), sp + v3(sx * 0.3, 0.35, 0), 0.05, 0.05, "steel_dark", "metal")
    lc = sp + v3(0, 0.3, 0)
    ld = normalize(v3(0.6, -0.25, 1.0))
    t.lathe(lc - ld * 0.3, ld, [(0.0, -0.02), (0.15, 0.0), (0.24, 0.12), (0.27, 0.45), (0.29, 0.5), (0.28, 0.53)],
            "gunmetal", 0, "metal", sides=12, caps=False, crease=50)
    t.lathe(lc - ld * 0.3, ld, [(0.26, 0.515), (0.0, 0.5)], "glow_white", 0, "glow", sides=12, caps=False)
    t.tube(lc - ld * 0.3 + v3(0, 0.0, 0), lc - ld * 0.3 + v3(0, -0.12, 0) - ld * 0.1, 0.04, 0.03, "steel_dark", 0,
           "metal", sides=5)
    write_static(os.path.join(OUT, "watchtower.glb"), [("base", b), ("top", t)])
    collide("watchtower", ((0, 3.5, 0), (3.0, 7, 3.0)))


def booth():
    """Guard booth with a boom barrier: plinth, banded walls with framed windows, a door, a flat roof with a
    drip edge and a lamp; striped boom on a post with counterweight and a fork rest."""
    g = Geo()
    rng = random.Random(15)
    sbox(g, (0, 0.1, 0), (2.4, 0.2, 2.4), "concrete_dark", "stone", "xXzZY")
    round_corners(g, 2.2, 2.2, 0.2, 2.6, 0.05, "white")
    for y in (0.65, 1.0):
        sbox(g, (0, y, 0), (2.24, 0.18, 2.24), "red", "stone", "xXzZyY")
    for i, (o, r, n, width) in enumerate(faces(2.2, 2.2)):
        o, r, n = v3(o), v3(r), v3(n)
        with frame(g, o, r, n), facade_holes() as holes:
            if i == 1:
                door(g, 1.1, 0.8, 2.0, col="steel_dark", sur=0.06, sur_col="black", double=False, glass="window",
                     panels=False, frame_d=0.06)
            else:
                window(g, None, rng, 1.1, 1.35, 1.5, 0.85, 0.5, sur=0.06, sur_col="black", sash="black", sill=True,
                       transom=0, curtains=0, recess=0.12)
            holed_wall(g, 0.05, width - 0.05, 0.2, 2.6, holes, "white")
    g.rbox((0, 2.68, 0), (2.9, 0.16, 2.9), "black", 0, "stone", bevel=0.03)
    sbox(g, (0, 2.79, 0), (2.5, 0.08, 2.5), "charcoal", "stone", "xXzZY")
    g.lathe((0.9, 2.39, 1.32), (0, 1, 0), [(0.0, 0.0), (0.07, 0.01), (0.1, 0.12)], "glow_window", 0, "glow", sides=10,
            caps=False)
    g.lathe((0.9, 2.5, 1.32), (0, 1, 0), [(0.16, 0.0), (0.15, 0.03), (0.06, 0.08), (0.0, 0.09)], "black", 0, "metal",
            sides=10, caps=False, crease=50)
    g.tube((0.9, 2.55, 1.15), (0.9, 2.56, 1.32), 0.02, 0.02, "black", 0, "metal", sides=6)
    # boom barrier
    g.rbox((1.4, 0.55, 1.5), (0.3, 1.1, 0.3), "black", 0, "metal", bevel=0.03)
    g.tube((1.4, 1.0, 1.32), (1.4, 1.0, 1.68), 0.07, 0.07, "steel_dark", 0, "metal", sides=8)
    g.rbox((1.0, 1.0, 1.5), (0.6, 0.3, 0.2), "black", 0, "metal", bevel=0.03)  # counterweight
    for i in range(6):
        x0 = 1.55 + i * 0.68
        g.tube((x0, 1.0, 1.5), (x0 + 0.68, 1.0, 1.5), 0.06, 0.055, "red" if i % 2 == 0 else "white", 0, "cloth",
               sides=8, smooth=True, caps=(i == 5))
    beam(g, (5.6, 0.0, 1.5), (5.6, 0.88, 1.5), 0.08, 0.08, "black", "metal", bevel=0.015)
    for sz in (-1, 1):
        g.tube((5.6, 0.86, 1.5 + sz * 0.06), (5.6, 1.06, 1.5 + sz * 0.1), 0.016, 0.016, "black", 0, "metal", sides=6)
    write_static(os.path.join(OUT, "booth.glb"), g)
    collide("booth", ((0, 1.3, 0), (2.3, 2.6, 2.3)))


# ---------------------------------------------------------------------------
# Vehicles
# ---------------------------------------------------------------------------

def hull_ring(z, yb, xb, y1, x1, yf, xf, yt, xt):
    """Armoured hull cross-section at z (12 points, chamfered sponson and roof edges)."""
    half = [(xb, yb), (x1, y1), (xf, yf - 0.03), (xf - 0.03, yf + 0.04), (xt + 0.05, yt - 0.05), (xt, yt)]
    pts = half + [(-x, y) for x, y in reversed(half)]
    return [v3(x, y, z) for x, y in pts]


def wheel(g, c, side, r=0.55, w=0.36, tyre="tire", hub="army", rim_r=0.33, sides=10, flat=False, tread=None,
          nuts=None):
    """Tyre round the axle with bulging sidewalls and rounded shoulders, a dished rim with a hub boss and
    wheel nuts; `side` = +1 / -1 is the outward x direction. tread "lug": staggered off-road lugs
    (default for big wheels), "rib": grooved road tyre."""
    ax = v3(side, 0, 0)
    c = v3(c)
    k = 0.92 if flat else 1.0
    tread = tread or ("lug" if r >= 0.45 else "rib")
    depth = min(0.035, r * 0.07) if tread == "lug" else 0.0
    ro = r * k - depth  # carcass radius under the lugs
    hw = w / 2
    side_r = rim_r + (ro - rim_r) * 0.55
    prof = [(rim_r, -hw + 0.01), (side_r, -hw - 0.005), (ro * 0.95, -hw * 0.9), (ro, -hw * 0.68)]
    if tread == "rib":  # two circumferential grooves
        gd = min(0.012, r * 0.04)
        for y0 in (-0.2, 0.2):
            prof += [(ro, (y0 - 0.06) * w), (ro - gd, (y0 - 0.04) * w), (ro - gd, (y0 + 0.04) * w),
                     (ro, (y0 + 0.06) * w)]
    prof += [(ro, hw * 0.68), (ro * 0.95, hw * 0.9), (side_r, hw + 0.005), (rim_r, hw - 0.01)]
    g.lathe(c, ax, prof, tyre, 0, "cloth", sides=sides, caps=False, crease=55)
    if tread == "lug":
        u, wv, a = basis_from_axis(ax)
        n = max(12, int(round(2 * math.pi * r / 0.2)))
        lw, lh = hw * 0.82, depth + 0.012
        for row in (-1, 1):
            for i in range(n):
                th = 2 * math.pi * (i + (0.5 if row > 0 else 0.0)) / n
                rad = u * math.cos(th) + wv * math.sin(th)
                tan = np.cross(a, rad)
                R = np.column_stack([a, rad, tan]) @ euler_deg(0, row * 18, 0)
                cen = c + a * (row * lw * 0.52) + rad * (ro + lh / 2 - 0.012)
                qbox(g, cen, (lw, lh, 2 * math.pi * ro / n * 0.5), tyre, "cloth", "xXYzZ", rot=R)
    # rim: lip, dish, hub boss with a cap; a dark disc closes the inner side
    rp = [(rim_r, hw - 0.01), (rim_r * 0.92, hw + 0.016), (rim_r * 0.8, hw - 0.02), (rim_r * 0.46, hw - 0.012),
          (rim_r * 0.34, hw + 0.05), (0.0, hw + 0.07)]
    g.lathe(c, ax, rp, hub, 0, "metal", sides=sides, caps=False, crease=40)
    g.lathe(c, ax, [(rim_r, -hw + 0.01), (0.0, -hw + 0.03)], "black", 0, "metal", sides=sides, caps=False)
    nuts = (8 if r >= 0.45 else 5) if nuts is None else nuts
    u, wv, a = basis_from_axis(ax)
    for i in range(nuts):
        th = 2 * math.pi * i / nuts
        p = c + (u * math.cos(th) + wv * math.sin(th)) * rim_r * 0.62 + a * (hw - 0.016)
        g.tube(p, p + a * 0.035, rim_r * 0.06, rim_r * 0.05, "steel_dark", 0, "metal", sides=6, smooth=False)


@tessellation(0.05, 24)
def apc():
    """Eight-wheeled armoured car of the Directorate (cover / wreck / the "Iron Fist" mid-boss):
    sloped and chamfered armour plates, vision blocks, hatches, headlights, tools, exhaust, jerry cans.
    The turret is a separate node centred on x = z = 0 so the game can rotate it."""
    g = Geo()
    A = "army"
    secs = [
        hull_ring(-2.95, 0.78, 0.78, 1.02, 1.0, 1.3, 1.28, 2.02, 0.96),
        hull_ring(-2.72, 0.52, 0.85, 0.96, 1.15, 1.33, 1.4, 2.3, 1.08),
        hull_ring(1.25, 0.52, 0.85, 0.96, 1.15, 1.33, 1.4, 2.3, 1.08),
        hull_ring(2.25, 0.56, 0.85, 0.98, 1.13, 1.32, 1.38, 1.76, 1.04),
        hull_ring(2.92, 0.98, 0.78, 1.1, 1.02, 1.3, 1.2, 1.46, 0.92),
    ]
    # rounded armour: every plate edge gets a small fillet across the hull and a broader one along it
    rad = [0.05, 0.09, 0.03, 0.03, 0.06, 0.05]
    secs = [fillet_poly(s, rad + rad[::-1], 2) for s in secs]
    secs = fillet_sections(secs, [0.0, 0.14, 0.3, 0.18, 0.0], 3)
    loft(g, secs, A, "metal", smooth=True, crease=35, cap0=True, cap1=True)
    # wheels
    for sx in (-1, 1):
        for z in (-2.05, -0.95, 0.75, 1.85):
            wheel(g, (sx * 1.2, 0.55, z), sx)
        # mudflaps behind each axle pair and a side door between the axle pairs
        for z in (-2.62, 0.18):
            qbox(g, (sx * 1.25, 0.72, z), (0.3, 0.38, 0.03), "rubber", "cloth", "xXyzZ")
        with frame(g, (sx * 1.38, 0, -0.1), (0, 0, -sx), (sx, 0, 0)):
            g._oriented([v3(-0.45, 1.36, 0.0), v3(0.45, 1.36, 0.0), v3(0.4, 2.05, -0.08), v3(-0.4, 2.05, -0.08)],
                        v3(0, 0.1, 1), A, 0, "metal")
            qbox(g, (0.3, 1.6, 0.02), (0.08, 0.1, 0.04), "steel_dark", "metal", "ZxXyY")
        # firing ports and vision blocks along the upper side
        for z in (-1.9, -1.1, 0.7):
            p = v3(sx * 1.235, 1.82, z)
            g.box(p, (0.06, 0.13, 0.13), "gunmetal", 0, "metal", rot=euler_deg(0, 0, sx * 17), taper=(0.6, 0.7))
        # tools: shovel and crowbar on the side
        beam(g, (sx * 1.3, 1.52, -1.6), (sx * 1.3, 1.52, -0.3), 0.04, 0.04, "wood", "cloth", up=(sx, 0, 0))
        g.box((sx * 1.31, 1.52, -1.75), (0.02, 0.18, 0.3), "steel_dark", 0, "metal")
        beam(g, (sx * 1.3, 1.62, 0.2), (sx * 1.3, 1.62, 1.3), 0.035, 0.035, "steel_dark", "metal", up=(sx, 0, 0))
        # tactical number
        with frame(g, (sx * 1.255, 0, 1.6), (0, 0, -sx), (sx, 0, 0)):
            sign_text(g, random.Random(40 + sx), 0.0, 1.95, -0.04, 0.6, 0.16, "white", 3)
    # front: vision blocks with armoured covers, headlights with guards, tow hooks, marker light
    for sx in (-1, 1):
        p = v3(sx * 0.45, 1.95, 2.55)
        qbox(g, p, (0.42, 0.12, 0.1), "black", "metal", "xXyYZ", rot=euler_deg(-45, 0, 0))
        qbox(g, p + v3(0, 0.09, -0.06), (0.5, 0.05, 0.22), A, "metal", "xXyYzZ", rot=euler_deg(-30, 0, 0))
        hl = v3(sx * 0.82, 1.42, 2.84)
        g.lathe(hl, (0, -0.1, 1), [(0.0, -0.1), (0.1, -0.09), (0.12, 0.0)], "gunmetal", 0, "metal", sides=8)
        g.lathe(hl, (0, -0.1, 1), [(0.11, 0.0), (0.0, 0.01)], "glow_white", 0, "glow", sides=8, caps=False)
        g.tube(hl + v3(-0.14, 0.1, 0.0), hl + v3(-0.14, -0.1, 0.06), 0.012, 0.012, "steel_dark", 0, "metal", sides=4)
        g.tube(hl + v3(0.14, 0.1, 0.0), hl + v3(0.14, -0.1, 0.06), 0.012, 0.012, "steel_dark", 0, "metal", sides=4)
        qbox(g, (sx * 0.55, 0.95, 2.93), (0.12, 0.14, 0.1), "black", "metal", "xXyYZ")
        qbox(g, (sx * 0.6, 0.85, -2.98), (0.12, 0.14, 0.1), "black", "metal", "xXyYz")
    g.box((-0.95, 1.36, 2.85), (0.1, 0.07, 0.06), "glow_red", 0, "glow")  # convoy marker light
    # roof: driver and commander hatches, troop hatches, intake grille, antenna mount
    for x, z, r in ((-0.45, 1.75, 0.26), (0.45, 1.75, 0.26), (-0.5, -1.4, 0.3), (0.5, -1.4, 0.3)):
        g.lathe((x, 2.3 if z < 1.3 else 2.3 - (z - 1.25) * 0.54, z), (0, 1, 0.0 if z < 1.3 else 0.5),
                [(r, 0), (r - 0.03, 0.06), (0.0, 0.07)], A, 0, "metal", sides=8, caps=False, crease=45)
    for k in range(6):
        qbox(g, (0, 2.31, -2.1 + k * 0.12), (1.2, 0.03, 0.05), "black", "metal", "YzZ")
    # rear: exhaust, jerry cans, spare wheel holder
    g.tube((1.0, 1.5, -2.86), (1.0, 2.0, -2.9), 0.09, 0.09, "rust", 0, "metal", sides=8, smooth=True)
    g.tube((1.0, 2.0, -2.9), (1.0, 2.2, -2.9), 0.06, 0.05, "black", 0, "metal", sides=6)
    for x in (-0.75, -0.35):
        g.rbox((x, 1.45, -2.98), (0.34, 0.46, 0.15), "olive_dark", 0, "metal", bevel=0.03)
    beam(g, (-0.9, 1.72, -2.98), (-0.2, 1.72, -2.98), 0.04, 0.04, "steel_dark", "metal")
    g.tube((-0.7, 2.0, -2.5), (-0.7, 3.8, -2.55), 0.015, 0.01, "steel_dark", 0, "metal", sides=4)
    # turret: separate node centred on x = z = 0
    t = Geo()
    tp = fillet_poly([(0.86, 0.0), (0.86, 0.06), (0.8, 0.1), (0.62, 0.6), (0.52, 0.7), (0.0, 0.72)],
                     [0, 0.02, 0.03, 0.08, 0.12, 0], 2, closed=False)
    t.lathe((0, 2.28, 0), (0, 1, 0), [tuple(p) for p in tp], A, 0, "metal", sides=12, caps=False, crease=35)
    t.lathe((0.15, 2.96, -0.25), (0, 1, 0), [(0.36, 0), (0.36, 0.13), (0.32, 0.16), (0.3, 0.2), (0.0, 0.21)],
            "steel_dark", 0, "metal", sides=10, caps=False, crease=45)  # commander's cupola and hatch
    t.box((0.15, 3.2, -0.55), (0.1, 0.12, 0.08), "steel_dark", 0, "metal")
    for a in (-0.5, 0.0, 0.5):
        pp = v3(math.sin(a) * 0.48, 2.93, math.cos(a) * 0.48)
        t.box(pp, (0.12, 0.1, 0.08), "black", 0, "metal", rot=euler_deg(0, math.degrees(a), 0))
    # mantlet, heavy machine gun with a perforated jacket, coaxial gun
    t.rbox((0, 2.68, 0.62), (0.5, 0.36, 0.3), A, 0, "metal", bevel=0.05)
    t.lathe((0.0, 2.68, 0.75), (0, 0, 1), [(0.1, 0), (0.09, 0.1), (0.07, 0.12), (0.07, 0.75), (0.055, 0.78),
                                          (0.045, 1.65), (0.06, 1.68), (0.06, 1.78), (0.03, 1.8)], "gunmetal", 0,
            "metal", sides=6, caps=True, crease=45)
    for k in range(3):
        t.lathe((0.0, 2.68, 0.98 + k * 0.18), (0, 0, 1), [(0.075, 0), (0.075, 0.05)], "black", 0, "metal", sides=6,
                caps=False)
    t.tube((0.18, 2.62, 0.7), (0.18, 2.62, 1.45), 0.03, 0.025, "gunmetal", 0, "metal", sides=6)
    # smoke dischargers and a turret searchlight
    for sx in (-1, 1):
        for k in range(2):
            a = sx * (1.2 + k * 0.18)
            p = v3(math.sin(a) * 0.68, 2.7, math.cos(a) * 0.68)
            t.tube(p, p + v3(math.sin(a) * 0.18, 0.12, math.cos(a) * 0.18), 0.045, 0.045, "steel_dark", 0, "metal",
                   sides=5)
    t.lathe((-0.55, 2.86, 0.32), (0, 0, 1), [(0.0, -0.12), (0.1, -0.1), (0.12, 0.05)], "gunmetal", 0, "metal",
            sides=8)
    t.lathe((-0.55, 2.86, 0.32), (0, 0, 1), [(0.11, 0.05), (0.0, 0.06)], "glow_white", 0, "glow", sides=8,
            caps=False)
    t.box((0, 3.0, -0.6), (0.08, 0.12, 0.08), "steel_dark", 0, "metal")  # antenna base
    t.tube((0.3, 2.95, -0.55), (0.3, 4.6, -0.62), 0.015, 0.008, "steel_dark", 0, "metal", sides=4)
    write_static(os.path.join(OUT, "apc.glb"), [("body", g), ("turret", t)])
    collide("apc", ((0, 1.4, 0), (3.2, 2.8, 6.2)))


def car_ring(z, yb, xs, ysh, xsh, yt, xt):
    """Saloon body cross-section: sill, bulging side, shoulder (belt line) and the top."""
    half = [(xs * 0.92, yb), (xs, yb + 0.12), (xs * 1.0, (yb + ysh) * 0.5 + 0.04), (xsh, ysh), (xt, yt)]
    pts = [(0.0, yb - 0.02)] + half + [(0.0, yt + 0.02)] + [(-x, y) for x, y in reversed(half)]
    return [v3(x, y, z) for x, y in pts]


@tessellation(0.045, 20)
def car_wreck():
    """Burnt-out 1950s saloon: pontoon body with rounded wings, a glassless greenhouse with pillars,
    chrome bumpers and grille, round headlights, a missing wheel (it lists to one side)."""
    g = Geo()
    rng = random.Random(23)
    g.push(euler_deg(1.8, 0, -3.2), (0, 0.0, 0))
    body = "rust"
    rings = [
        car_ring(-2.12, 0.42, 0.78, 0.86, 0.72, 0.92, 0.5),
        car_ring(-1.95, 0.36, 0.86, 0.9, 0.84, 0.98, 0.62),
        car_ring(-1.2, 0.33, 0.9, 0.96, 0.87, 1.0, 0.66),
        car_ring(0.6, 0.33, 0.9, 0.96, 0.87, 1.0, 0.66),
        car_ring(1.55, 0.33, 0.9, 0.94, 0.86, 0.98, 0.64),
        car_ring(1.98, 0.38, 0.86, 0.86, 0.82, 0.9, 0.58),
        car_ring(2.14, 0.45, 0.76, 0.78, 0.7, 0.8, 0.45),
    ]
    rad = [0.0, 0.04, 0.05, 0.0, 0.03, 0.09]
    rings = [fillet_poly(r, rad + [0.0] + rad[:0:-1], 2) for r in rings]
    loft(g, rings, body, "metal", smooth=True, cap0=True, cap1=True, crease=50,
         colors=[body, body, "brown_dark", body, body, body])
    # greenhouse: dark void (the glass is gone), roof panel and pillars in body colour
    cab = []
    for z, yb, ytop, wb, wt in ((-1.2, 0.99, 1.0, 0.8, 0.8), (-0.75, 0.99, 1.47, 0.8, 0.64),
                                (0.3, 0.99, 1.47, 0.8, 0.64), (0.82, 0.99, 1.0, 0.8, 0.8)):
        cab.append([v3(wb, yb, z), v3(wt, ytop - 0.03, z), v3(0, ytop, z), v3(-wt, ytop - 0.03, z), v3(-wb, yb, z)])
    loft(g, cab, "black", "metal", smooth=True, close=False, crease=40)
    roof = []
    for z, y in ((-0.82, 1.475), (-0.7, 1.5), (0.25, 1.5), (0.38, 1.475)):
        roof.append([v3(0.67, y - 0.04, z), v3(0.4, y, z), v3(0, y + 0.01, z), v3(-0.4, y, z), v3(-0.67, y - 0.04, z)])
    loft(g, roof, body, "metal", smooth=True, close=False)
    for sx in (-1, 1):  # pillars
        for a, b in (((0.8, 0.99, 0.82), (0.64, 1.45, 0.32)), ((0.8, 0.99, -0.2), (0.65, 1.47, -0.2)),
                     ((0.8, 0.99, -1.2), (0.64, 1.45, -0.74))):
            beam(g, (sx * a[0], a[1], a[2]), (sx * b[0], b[1], b[2]), 0.09, 0.06, body, "metal", up=(sx, 0.3, 0),
                 bevel=0.02)
    # wheel arches (dark), wheels (front left one missing, hub on the ground)
    for sx in (-1, 1):
        for z in (-1.32, 1.3):
            c = v3(sx * 0.905, 0.42, z)
            pts = [c + v3(0, 0.0, 0)]
            for i in range(9):
                a = math.pi * i / 8
                pts.append(c + v3(sx * 0.0, math.sin(a) * 0.4 - 0.02, math.cos(a) * 0.42))
            for i in range(8):
                g._oriented([pts[0], pts[i + 1], pts[i + 2]], v3(sx, 0, 0), "black", 0, "metal")
            if sx < 0 and z > 0:
                continue
            wheel(g, (sx * 0.78, 0.33, z), sx, r=0.33, w=0.2, hub="steel" if rng.random() < 0.6 else "rust",
                  rim_r=0.2, sides=10, flat=(sx > 0 and z < 0))
    g.lathe((-0.6, 0.02, 1.0), (0.1, 1, 0.2), [(0.22, 0), (0.2, 0.06), (0.0, 0.08)], "rust", 0, "metal", sides=8)
    # bumpers, grille, headlights, tail lights
    for zs, y in ((1, 0.48), (-1, 0.5)):
        z = zs * 2.2
        g.capsule((-0.82, y, z - zs * 0.05), (0.82, y, z - zs * 0.05), 0.07, 0.07, "steel", 0, "metal", sides=6,
                  rings=1)
        for sx in (-0.45, 0.45):
            g.capsule((sx, y, z - zs * 0.05), (sx, y + 0.12, z), 0.05, 0.035, "steel", 0, "metal", sides=6, rings=1)
    g.rbox((0, 0.68, 2.12), (0.95, 0.22, 0.08), "black", 0, "metal", bevel=0.02)
    for k in range(7):
        qbox(g, (-0.39 + k * 0.13, 0.68, 2.165), (0.025, 0.2, 0.02), "steel", "metal", "ZxX")
    for sx in (-1, 1):
        g.lathe((sx * 0.6, 0.74, 2.06), (0, 0, 1), [(0.13, 0), (0.13, 0.05), (0.1, 0.08)], "steel", 0, "metal",
                sides=10, caps=False)
        g.lathe((sx * 0.6, 0.74, 2.12), (0, 0, 1), [(0.1, 0.0), (0.0, 0.0)], "black", 0, "metal", sides=10, caps=False)
        g.rbox((sx * 0.65, 0.72, -2.14), (0.14, 0.2, 0.06), "red_dark", 0, "metal", bevel=0.02)
    # bonnet sprung open a little
    g.rbox((0, 1.04, 1.35), (1.2, 0.03, 1.1), "brown_dark", 0, "metal", bevel=0.012, rot=euler_deg(-6, 0, 2))
    g.pop()
    write_static(os.path.join(OUT, "car_wreck.glb"), g)
    collide("car_wreck", ((0, 0.8, 0), (1.9, 1.6, 4.3)))


# ---------------------------------------------------------------------------
# Debris, camp and park
# ---------------------------------------------------------------------------

def rubble():
    """Pile of collapsed masonry: a low mound, broken slabs with bent rebar, chunks and loose bricks."""
    g = Geo()
    rng = random.Random(5)
    # mound: jittered rings
    rings = []
    for i, (rx, rz, y) in enumerate(((1.55, 1.2, 0.0), (1.3, 1.0, 0.22), (0.9, 0.7, 0.45), (0.4, 0.3, 0.62))):
        ring = []
        for j in range(10):
            a = 2 * math.pi * j / 10
            k = rng.uniform(0.85, 1.12) if i else 1.0
            ring.append(v3(math.cos(a) * rx * k, y + (rng.uniform(-0.04, 0.05) if i else 0), math.sin(a) * rz * k))
        rings.append(ring)
    loft(g, rings, "concrete_dark", "stone", smooth=True, crease=50, cap1=True,
         colors=["concrete_dark", "asbestos_dark", "concrete_dark"])
    # broken slabs with rebar sticking out
    for k in range(3):
        x, z = rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6)
        R = euler_deg(rng.uniform(-25, 25), rng.uniform(0, 180), rng.uniform(-30, 30))
        sz = (rng.uniform(0.8, 1.3), 0.14, rng.uniform(0.5, 0.8))
        c = v3(x, 0.35 + k * 0.05, z)
        g.rbox(c, sz, "concrete", 0, "stone", bevel=0.03, rot=R)
        for j in range(2):
            p = c + R @ v3(sz[0] / 2 - 0.02, 0, (j - 0.5) * sz[2] * 0.6)
            d = R @ v3(1, 0, 0)
            q = p + d * rng.uniform(0.25, 0.45)
            curve_tube(g, [p, q, q + v3(rng.uniform(-0.2, 0.2), rng.uniform(0.05, 0.3), rng.uniform(-0.2, 0.2))],
                       0.012, "rust", sides=4, smooth=False)
    # chunks
    for _ in range(12):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.2, 1.4)
        x, z = math.cos(a) * rr, math.sin(a) * rr * 0.8
        h = 0.6 * (1 - rr / 1.6)
        rock_smooth(g, (x, h + 0.05, z), rng.uniform(0.14, 0.32), rng.choice(["concrete", "concrete_dark", "asbestos",
                                                                              "plaster_dark"]), rng, flat=0.65,
                    crease=32)
    # loose bricks, some still mortared in pairs
    for _ in range(16):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.2, 1.55)
        x, z = math.cos(a) * rr, math.sin(a) * rr * 0.8
        h = max(0.04, 0.52 * (1 - rr / 1.6))
        R = euler_deg(rng.uniform(-30, 30), rng.uniform(0, 180), rng.uniform(-30, 30))
        col = rng.choice(["brick", "brick", "brick_dark"])
        bbox(g, (x, h + 0.03, z), (0.25, 0.065, 0.12), col, "stone", 0.012, rot=R)
        if rng.random() < 0.3:
            bbox(g, v3(x, h + 0.03, z) + R @ v3(0, 0.075, 0.0), (0.25, 0.065, 0.12), col, "stone", 0.012, rot=R)
    # a twisted steel window frame
    curve_tube(g, [(-1.2, 0.05, 0.6), (-0.8, 0.3, 0.5), (-0.5, 0.32, 0.1), (-0.6, 0.6, -0.2)], 0.018, "steel_dark",
               sides=4, smooth=False)
    write_static(os.path.join(OUT, "rubble.glb"), g)
    collide("rubble", ((0, 0.35, 0), (3.0, 0.7, 2.4)))


def tent():
    """Military wall tent: sagging canvas over a ridge pole, side walls, end poles, the front door
    flaps rolled and tied back, guy ropes to pegs."""
    g = Geo()
    w, d, h = 3.2, 4.0, 2.2
    wall_h = 0.55
    zs = [-d / 2 + d * k / 8 for k in range(9)]
    outer, inner = [], []
    for z in zs:
        s = 0.08 * math.sin(math.pi * (z / d + 0.5)) ** 0.7  # canvas sags between the poles
        drape = 0.015 + s * 0.6  # and between eave and ridge
        half = [v3(-w / 2, 0.0, z), v3(-w / 2 - 0.035, wall_h * 0.5, z), v3(-w / 2 - 0.02, wall_h - s * 0.5, z)]
        for u in (0.25, 0.5, 0.75):
            half.append(v3(-w / 2 * (1 - u), wall_h + (h - wall_h) * u - s * (0.5 + 0.9 * u) - drape * math.sin(
                math.pi * u), z))
        ring = half + [v3(0, h - s, z)] + [v3(-p[0], p[1], p[2]) for p in reversed(half)]
        outer.append(ring)
    loft(g, outer, "olive", "cloth", smooth=True, close=False, flip=True,
         colors=["olive", "olive", "olive_dark", "olive_dark"] * 2)
    loft(g, outer, "olive_dark", "cloth", smooth=True, close=False)
    # back wall (both sides) and the front gable around the door opening
    back = outer[0]
    for side in (1, -1):
        g._oriented(back, v3(0, 0, -side), "olive_dark", 0, "cloth")
    fr = outer[-1]
    for sx in (-1, 1):
        door_x = 0.35
        pts = [p for p in (fr if sx < 0 else fr[::-1]) if p[0] * sx > door_x + 0.02]
        pts += [v3(sx * door_x, h - 0.35, d / 2), v3(sx * door_x, 0, d / 2)]
        g._oriented(pts, v3(0, 0, 1), "olive", 0, "cloth")
        g._oriented(pts, v3(0, 0, -1), "olive_dark", 0, "cloth")
        # rolled flap tied at the door side
        g.capsule((sx * (door_x + 0.08), 0.15, d / 2 + 0.06), (sx * (door_x + 0.03), h - 0.4, d / 2 + 0.06), 0.07,
                  0.05, "olive_dark", 0, "cloth", sides=6, rings=1)
        g.tube((sx * (door_x + 0.04), 1.2, d / 2 + 0.12), (sx * (door_x + 0.12), 1.2, d / 2 + 0.12), 0.015, 0.015,
               "rope", 0, "cloth", sides=6)
    g._oriented([v3(-door_x, h - 0.35, d / 2), v3(door_x, h - 0.35, d / 2), v3(0, h, d / 2)], v3(0, 0, 1), "olive", 0,
                "cloth")
    g._oriented([v3(-door_x, h - 0.35, d / 2), v3(door_x, h - 0.35, d / 2), v3(0, h, d / 2)], v3(0, 0, -1),
                "olive_dark", 0, "cloth")
    # dark interior floor
    g._oriented([v3(-w / 2, 0.02, -d / 2), v3(w / 2, 0.02, -d / 2), v3(w / 2, 0.02, d / 2), v3(-w / 2, 0.02, d / 2)],
                v3(0, 1, 0), "brown_dark", 0, "cloth")
    # poles: end poles and the ridge pole
    for z in (-d / 2 - 0.04, d / 2 + 0.04):
        g.tube((0, 0, z), (0, h + 0.28, z), 0.04, 0.035, "wood_dark", 0, "cloth", sides=6)
        g.sphere((0, h + 0.3, z), 0.05, "wood_dark", 0, "cloth", rings=3, segs=6)
    g.tube((0, h + 0.03, -d / 2 - 0.1), (0, h + 0.03, d / 2 + 0.1), 0.035, 0.035, "wood_dark", 0, "cloth", sides=6)
    # guy ropes and pegs
    ropes = [((0, h + 0.25, d / 2 + 0.04), (0.0, 0, d / 2 + 1.5)), ((0, h + 0.25, -d / 2 - 0.04), (0, 0, -d / 2 - 1.5))]
    for z in (-d / 2 + 0.2, 0.0, d / 2 - 0.2):
        for sx in (-1, 1):
            ropes.append(((sx * (w / 2 + 0.02), wall_h, z), (sx * (w / 2 + 0.9), 0, z)))
    for a, b in ropes:
        a, b = v3(a), v3(b)
        g.tube(a, b + v3(0, 0.08, 0), 0.01, 0.01, "rope", 0, "cloth", sides=3, caps=False)
        g.rbox(b + v3(0, 0.08, 0), (0.04, 0.2, 0.04), "wood", 0, "cloth", bevel=0.008,
               rot=rot_between((0, 1, 0), a - b))
    write_static(os.path.join(OUT, "tent.glb"), g)
    collide("tent", ((0, 1.0, 0), (w, 2.0, d)))


def campfire():
    """Camp fire: a ring of field stones, charred logs in a teepee over glowing embers and ash, flames,
    and a cooking tripod with a hanging pot."""
    g = Geo()
    rng = random.Random(9)
    for i in range(11):
        a = 2 * math.pi * i / 11 + rng.uniform(-0.1, 0.1)
        rr = 0.55 + rng.uniform(-0.03, 0.05)
        rock_smooth(g, (math.cos(a) * rr, 0.07, math.sin(a) * rr), rng.uniform(0.11, 0.16),
                    rng.choice(["concrete_dark", "grey", "concrete", "charcoal"]), rng, flat=0.7)
    g.lathe((0, 0.0, 0), (0, 1, 0), [(0.48, 0.0), (0.4, 0.03), (0.2, 0.05), (0.0, 0.055)], "charcoal", 0, "stone",
            sides=10, caps=False, colors=["charcoal", "black", "black"])
    for _ in range(7):  # embers
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.0, 0.3)
        rock(g, (math.cos(a) * rr, 0.06, math.sin(a) * rr), rng.uniform(0.04, 0.07),
             rng.choice(["glow_orange", "glow_red"]), rng, mat="glow", flat=0.6, segs=5, rings=2)
    for i in range(5):  # logs leaning together
        a = 2 * math.pi * i / 5 + 0.3
        p0 = v3(math.cos(a) * 0.42, 0.06, math.sin(a) * 0.42)
        p1 = v3(math.cos(a) * 0.06, 0.48, math.sin(a) * 0.06)
        g.tube(p0, p1, 0.055, 0.045, "wood_dark", 0, "cloth", sides=6, smooth=True, caps=False)
        g.lathe(p0, p0 - p1, [(0.055, 0), (0.0, 0.005)], "wood", 0, "cloth", sides=6, caps=False)
        g.lathe(p1, p1 - p0, [(0.045, 0), (0.03, 0.03), (0.0, 0.04)], "black", 0, "cloth", sides=6, caps=False)
    # flames
    for k, (dx, dz, hgt, r, col) in enumerate(((0.0, 0.0, 0.85, 0.22, "glow_orange"), (0.1, 0.05, 0.6, 0.14, "glow_orange"),
                                               (-0.08, -0.06, 0.55, 0.13, "glow_red"),
                                               (0.0, 0.0, 0.5, 0.1, "glow_white"))):
        g.lathe((dx, 0.05, dz), (rng.uniform(-0.1, 0.1), 1, rng.uniform(-0.1, 0.1)),
                [(r * 0.6, 0.0), (r, hgt * 0.25), (r * 0.6, hgt * 0.6), (0.0, hgt)], col, 0, "glow", sides=6,
                caps=False, phase=k * 0.5)
    # cooking tripod with a pot
    top = v3(0.0, 1.25, 0.0)
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.5
        foot = v3(math.cos(a) * 0.62, 0.0, math.sin(a) * 0.62)
        g.tube(foot, top + (top - foot) * 0.08, 0.025, 0.02, "wood_dark", 0, "cloth", sides=6)
    g.tube(top, top - v3(0, 0.45, 0), 0.006, 0.006, "iron", 0, "metal", sides=3)
    g.lathe(top - v3(0, 0.75, 0), (0, 1, 0), [(0.0, 0.0), (0.12, 0.01), (0.16, 0.08), (0.16, 0.22), (0.17, 0.23),
                                              (0.14, 0.23), (0.14, 0.12)], "iron", 0, "metal", sides=10, caps=False,
            colors=["black", "iron", "iron", "iron", "iron", "black"])
    g.lathe(top - v3(0, 0.75 - 0.2, 0), (0, 1, 0), [(0.14, 0), (0.0, 0.0)], "dark_green", 0, "metal", sides=10,
            caps=False)
    curve_tube(g, [top - v3(0.16, 0.53, 0), top - v3(0.1, 0.45, 0), top - v3(0, 0.45, 0), top - v3(-0.1, 0.45, 0),
                   top - v3(-0.16, 0.53, 0)], 0.008, "iron", sides=3)
    write_static(os.path.join(OUT, "campfire.glb"), g)
    collide("campfire", ((0, 0.2, 0), (1.3, 0.4, 1.3)))


@tessellation(0.1, 12)
def tree_dead():
    """Dead tree: flared trunk with roots and recursively forking, tapering branches."""
    g = Geo()
    rng = random.Random(8)
    col = "brown_dark"  # weathered bark (rough, not metallic)
    # roots
    for i in range(5):
        a = 2 * math.pi * i / 5 + rng.uniform(-0.3, 0.3)
        L = rng.uniform(0.5, 0.8)
        curve_tube(g, [(math.cos(a) * 0.1, 0.35, math.sin(a) * 0.1), (math.cos(a) * L * 0.5, 0.12, math.sin(a) * L * 0.5),
                       (math.cos(a) * L, -0.03, math.sin(a) * L)], 0.11, col, "cloth", sides=6, r_end=0.03)

    def branch(p0, d, L, r, depth):
        d = normalize(d)
        pts = [v3(p0)]
        p = v3(p0)
        for k in range(3):
            d = normalize(d + v3(rng.uniform(-0.25, 0.25), rng.uniform(-0.05, 0.15), rng.uniform(-0.25, 0.25)))
            p = p + d * L / 3
            pts.append(p)
        r_end = r * 0.62
        curve_tube(g, pts, r, col, "cloth", sides=6, r_end=r_end if depth < 3 else r * 0.2, max_turn=20.0)
        if depth >= 3:
            return
        n = 2 if depth > 0 else 3
        for i in range(n):
            ax = np.cross(d, v3(0, 1, 0))
            if np.linalg.norm(ax) < 1e-3:
                ax = v3(1, 0, 0)
            yaw = rng.uniform(0, 2 * math.pi) if depth == 0 else (i * math.pi + rng.uniform(-0.6, 0.6))
            spread = rng.uniform(0.45, 0.8)
            side = normalize(np.cross(d, ax)) * math.cos(yaw) + normalize(ax) * math.sin(yaw)
            nd = normalize(d * math.cos(spread) + side * math.sin(spread) + v3(0, 0.15, 0))
            start = pts[-1] if i == 0 else pts[-2] + (pts[-1] - pts[-2]) * rng.uniform(0.3, 0.8)
            branch(start, nd, L * rng.uniform(0.55, 0.75), r_end * rng.uniform(0.75, 0.95), depth + 1)

    branch((0, 0, 0), (0.05, 1, 0.0), 3.0, 0.22, 0)
    # flared, buttressed foot of the trunk
    foot = []
    for y, r in ((-0.04, 0.34), (0.12, 0.29), (0.3, 0.245), (0.5, 0.225)):
        foot.append([v3(math.cos(a) * r * (1 + 0.16 * math.cos(5 * a + 0.4) * (0.5 - y) * 2), y,
                        math.sin(a) * r * (1 + 0.16 * math.cos(5 * a + 0.4) * (0.5 - y) * 2))
                     for a in (2 * math.pi * i / 15 for i in range(15))])
    loft(g, foot, col, "cloth", smooth=True)
    write_static(os.path.join(OUT, "tree_dead.glb"), g)
    collide("tree_dead", ((0, 1.5, 0), (0.5, 3, 0.5)))


@tessellation(0.09, 32)
def fountain():
    """Plaza fountain: a moulded round basin with stagnant water, a baluster pedestal carrying a fluted
    upper bowl and a bronze finial."""
    g = Geo()
    # outer basin: plinth, wall, rolled coping, inner wall down to the water
    g.lathe((0, 0, 0), (0, 1, 0), [(5.05, 0.0), (5.05, 0.1), (4.95, 0.16), (4.95, 0.58), (5.12, 0.64), (5.14, 0.74),
                                   (5.04, 0.82), (4.62, 0.84), (4.52, 0.78), (4.5, 0.55)], "concrete", 0, "stone",
            sides=64, caps=False, crease=40,
            colors=["concrete_dark", "concrete_dark", "concrete", "concrete", "concrete_light", "concrete_light",
                    "concrete_light", "concrete", "dark_green"])
    g.lathe((0, 0, 0), (0, 1, 0), [(4.5, 0.55), (0.0, 0.55)], "dark_green", 0, "metal", sides=64, caps=False)
    # pedestal
    ped = fillet_poly([(0.75, 0.0), (0.75, 0.22), (0.55, 0.3), (0.45, 0.65), (0.58, 1.0), (0.42, 1.38), (0.5, 1.5),
                       (0.36, 1.65)], [0, 0.04, 0.05, 0.25, 0.25, 0.1, 0.04, 0], 2, closed=False)
    g.lathe((0, 0.55, 0), (0, 1, 0), [tuple(p) for p in ped], "concrete", 0, "stone", sides=32, caps=False,
            crease=45)
    # upper bowl (underside with flutes suggested by facets, rim, inner wall, water)
    bowl = fillet_poly([(0.36, 0.0), (1.1, 0.08), (1.7, 0.28), (1.86, 0.38), (1.84, 0.46), (1.7, 0.47), (1.62, 0.42),
                        (1.6, 0.34)], [0, 0.3, 0.2, 0.05, 0.04, 0.04, 0.03, 0], 2, closed=False)
    g.lathe((0, 2.2, 0), (0, 1, 0), [tuple(p) for p in bowl], "concrete_light", 0, "stone", sides=48, caps=False,
            crease=50)
    g.lathe((0, 2.12, 0), (0, 1, 0), [(0.36, 0.0), (0.46, 0.02), (0.48, 0.07), (0.42, 0.12), (0.36, 0.12)],
            "concrete", 0, "stone", sides=32, caps=False, crease=60)  # astragal under the bowl
    g.lathe((0, 2.54, 0), (0, 1, 0), [(1.6, 0.0), (0.0, 0.0)], "dark_green", 0, "metal", sides=48, caps=False)
    # finial: small bowl and a bronze pine cone spout
    g.lathe((0, 2.54, 0), (0, 1, 0), [(0.2, 0.0), (0.16, 0.3), (0.42, 0.42), (0.46, 0.48), (0.38, 0.5), (0.2, 0.46),
                                      (0.0, 0.46)], "concrete", 0, "stone", sides=12, caps=False, crease=40)
    cone = [(0.12, 0.0), (0.155, 0.07)]  # pine cone: tiers of overlapping scales
    for k, r in enumerate((0.165, 0.16, 0.14, 0.11, 0.075)):
        y = 0.1 + k * 0.085
        cone += [(r, y), (r * 0.8, y + 0.02)]
    cone += [(0.0, 0.55)]
    g.lathe((0, 3.0, 0), (0, 1, 0), cone, "bronze_dark", 0, "metal", sides=12, caps=False, crease=40)
    # small spouts round the pedestal
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        p = v3(math.cos(a) * 0.55, 1.55, math.sin(a) * 0.55)
        g.tube(p, p + v3(math.cos(a) * 0.25, -0.08, math.sin(a) * 0.25), 0.05, 0.035, "bronze_dark", 0, "metal",
               sides=6)
    write_static(os.path.join(OUT, "fountain.glb"), g)
    collide("fountain", ((0, 0.7, 0), (9.0, 1.4, 9.0)))


@tessellation(0.04, 12)
def bench():
    """Park bench: cast-iron side frames with scrolled arms, slatted seat and back."""
    g = Geo()
    C = "black"
    for sx in (-0.78, 0.78):
        curve_tube(g, [(sx, 0.02, 0.25), (sx, 0.2, 0.21), (sx, 0.42, 0.2)], 0.026, C, sides=6,
                   r_end=0.022)  # cabriole front leg
        curve_tube(g, [(sx, 0.02, -0.31), (sx, 0.25, -0.24), (sx, 0.42, -0.2), (sx, 0.62, -0.27), (sx, 0.88, -0.34)],
                   0.025, C, sides=6, r_end=0.02)  # rear leg and back support
        bbox(g, (sx, 0.4, 0.01), (0.04, 0.05, 0.47), C, "metal", 0.012)  # seat rail
        curve_tube(g, [(sx, 0.4, 0.2), (sx, 0.62, 0.22), (sx, 0.66, 0.1), (sx, 0.64, -0.12), (sx, 0.62, -0.26)], 0.02,
                   C, sides=6)  # arm rest
        curve_tube(g, [(sx, 0.62, 0.22), (sx, 0.58, 0.28), (sx, 0.53, 0.24), (sx, 0.56, 0.2)], 0.015, C, sides=6,
                   max_turn=25.0)  # scroll
        for z in (0.25, -0.31):  # round feet
            g.lathe((sx, 0.0, z), (0, 1, 0), [(0.05, 0.0), (0.05, 0.015), (0.03, 0.035), (0.0, 0.04)], C, 0, "metal",
                    sides=8, caps=False, crease=60)
    curve_tube(g, [(-0.78, 0.15, 0.0), (0.78, 0.15, 0.0)], 0.015, C, sides=6)  # stretcher
    for k in range(4):  # seat slats
        z = 0.2 - k * 0.13
        g.rbox((0, 0.44, z), (1.8, 0.035, 0.1), "wood", 0, "cloth", bevel=0.014)
    for k in range(3):  # back slats
        y = 0.56 + k * 0.12
        z = -0.24 - (y - 0.5) * 0.3
        g.rbox((0, y, z), (1.8, 0.1, 0.03), "wood", 0, "cloth", bevel=0.012, rot=euler_deg(-17, 0, 0))
    write_static(os.path.join(OUT, "bench.glb"), g)
    collide("bench", ((0, 0.4, 0), (1.8, 0.8, 0.6)))


# ---------------------------------------------------------------------------
# Campaign stages (Foundry, Blackwater Prison, Radio Kaldor): shared helpers
# ---------------------------------------------------------------------------

def local_geo(pivot):
    """A Geo that takes model-space coordinates but stores them relative to `pivot` (see write_nodes)."""
    g = Geo()
    g.push(None, -v3(pivot))
    return g


def write_nodes(name, nodes, textures=None):
    """Static model with a node hierarchy: nodes = [(name, geo, pivot, children), ...]. pivot is the node's
    origin in model space (its glTF translation is relative to the parent's pivot); geo is a local_geo(pivot)
    (or a plain Geo for pivot (0, 0, 0)). Nodes without triangles stay empty."""
    gl = GLTF()
    root = gl.node(name)

    def add(parent, parent_pivot, spec):
        nm, geo, pivot, kids = spec
        pivot = v3(pivot)
        mesh = gl.mesh(nm, geo, textures=textures) if geo is not None and geo.arrays() else None
        idx = gl.node(nm, parent, translation=pivot - parent_pivot, mesh=mesh)
        for k in kids:
            add(idx, pivot, k)

    for spec in nodes:
        add(root, v3(0, 0, 0), spec)
    gl.save(os.path.join(OUT, f"{name}.glb"))


def torus(g, c, axis, R, r, color, mat="metal", seg=16, sides=4, smooth=True):
    """Ring (hoop, rail, pipe ring) of radius R and tube radius r around `axis` through c."""
    prof = [(R + r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides + 1)]
    g.lathe(c, axis, prof, color, 0, mat, sides=seg, caps=False, smooth=smooth, crease=89)


def pipe_run(g, pts, r, color, mat="metal", bend=None, sides=8):
    """Pipe along a polyline with rounded bends (bend radius ~2.5 r)."""
    pts = [v3(p) for p in pts]
    bend = bend or r * 2.5
    path = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d0, d1 = normalize(b - a), normalize(c - b)
        ang = math.acos(max(-1.0, min(1.0, float(np.dot(d0, d1)))))
        if ang < 1e-3:
            path.append(b)
            continue
        t = min(bend * math.tan(ang / 2), float(np.linalg.norm(b - a)) * 0.45, float(np.linalg.norm(c - b)) * 0.45)
        p0, p1 = b - d0 * t, b + d1 * t
        for k in range(5):
            s = k / 4
            path.append((1 - s) ** 2 * p0 + 2 * (1 - s) * s * b + s * s * p1)
    path.append(pts[-1])
    curve_tube(g, path, r, color, mat, sides=sides)


def flange(g, p, d, r, col="steel_dark", t=0.05, sides=10):
    d = normalize(v3(d))
    g.tube(v3(p) - d * t / 2, v3(p) + d * t / 2, r, r, col, 0, "metal", sides=sides)


def handwheel(g, c, axis, r, col="red_dark", spokes=3):
    """Valve / brake hand wheel: rim, spokes and a hub."""
    c, a = v3(c), normalize(v3(axis))
    torus(g, c, a, r, r * 0.09, col, seg=12, sides=4)
    u = normalize(np.cross(a, v3(0, 1, 0) if abs(a[1]) < 0.9 else v3(1, 0, 0)))
    w = np.cross(a, u)
    for k in range(spokes):
        ang = 2 * math.pi * k / spokes
        g.tube(c, c + (u * math.cos(ang) + w * math.sin(ang)) * r, r * 0.06, r * 0.06, col, 0, "metal", sides=3,
               caps=False)
    g.tube(c - a * r * 0.12, c + a * r * 0.12, r * 0.14, r * 0.14, col, 0, "metal", sides=6)


def ladder(g, x, z, y0, y1, nrm, w=0.44, col="steel_dark", cage_from=None, standoff=0.2, rung=0.3):
    """Steel wall ladder: flat-bar stiles, round rungs, wall brackets, optional safety cage from `cage_from`.
    (x, z): foot of the ladder on the wall surface; nrm: horizontal direction out of the wall."""
    n = normalize(v3(nrm[0], 0, nrm[2]))
    side = np.cross(v3(0, 1, 0), n)
    base = v3(x, 0, z) + n * standoff
    for s in (-1, 1):
        p = base + side * s * w / 2
        beam(g, p + v3(0, y0, 0), p + v3(0, y1, 0), 0.014, 0.065, col, "metal", up=n)
        yy = y0 + 0.4
        while yy < y1:
            beam(g, p + v3(0, yy, 0) - n * standoff, p + v3(0, yy, 0), 0.04, 0.01, col, "metal", up=(0, 1, 0),
                 faces="xXzZ")
            yy += 2.2
    k = 1
    while y0 + k * rung < y1 - 0.05:
        y = y0 + k * rung
        g.tube(base - side * w / 2 + v3(0, y, 0), base + side * w / 2 + v3(0, y, 0), 0.013, 0.013, col, 0, "metal",
               sides=4, caps=False)
        k += 1
    if cage_from is not None:
        y = cage_from
        hoops = []
        while y < y1 + 0.5:
            pts = []
            for i in range(7):
                a = math.pi * i / 6
                pts.append(base + side * math.cos(a) * 0.36 + n * (0.36 + math.sin(a) * 0.36) + v3(0, y, 0))
            curve_tube(g, pts, 0.012, col, sides=3, smooth=False)
            hoops.append(y)
            y += 0.9
        for a in (0.4, math.pi / 2, math.pi - 0.4):
            p = base + side * math.cos(a) * 0.36 + n * (0.36 + math.sin(a) * 0.36)
            beam(g, p + v3(0, hoops[0], 0), p + v3(0, hoops[-1], 0), 0.04, 0.008, col, "metal",
                 up=n * math.sin(a) + side * math.cos(a), faces="xXzZ")


def railing(g, pts, h=1.05, col="yellow", post_step=1.5, closed=False, toe=True):
    """Hand railing along a polyline of deck-level points: posts, top and knee rails, toe board."""
    pts = [v3(p) for p in pts]
    segs = list(zip(pts[:-1], pts[1:])) + ([(pts[-1], pts[0])] if closed else [])
    for si, (a, b) in enumerate(segs):
        L = float(np.linalg.norm(b - a))
        n = max(1, int(math.ceil(L / post_step)))
        last = si == len(segs) - 1 and not closed
        for i in range(n + (1 if last else 0)):
            p = a + (b - a) * i / n
            beam(g, p, p + v3(0, h, 0), 0.045, 0.045, col, "metal", faces="xXzZY")
        beam(g, a + v3(0, h, 0), b + v3(0, h, 0), 0.05, 0.05, col, "metal")
        beam(g, a + v3(0, h * 0.5, 0), b + v3(0, h * 0.5, 0), 0.035, 0.035, col, "metal", faces="xXzZ")
        if toe:
            beam(g, a + v3(0, 0.06, 0), b + v3(0, 0.06, 0), 0.012, 0.1, col, "metal", up=(0, 1, 0), faces="xXzZ")


def ring_railing(g, c, r, h=1.05, col="yellow", posts=16):
    """Circular railing round a gallery of radius r at deck level c."""
    c = v3(c)
    for i in range(posts):
        a = 2 * math.pi * (i + 0.5) / posts
        p = c + v3(math.cos(a) * r, 0, math.sin(a) * r)
        beam(g, p, p + v3(0, h, 0), 0.045, 0.045, col, "metal", faces="xXzZY")
    torus(g, c + v3(0, h, 0), (0, 1, 0), r, 0.028, col, seg=posts * 2, sides=4)
    torus(g, c + v3(0, h * 0.5, 0), (0, 1, 0), r, 0.02, col, seg=posts * 2, sides=3)


def grime(g, rng, x0, x1, y0, y1, n, cols=("brick_dark",), z=0.006, w=(0.4, 1.5), h=(0.6, 2.4), top=False,
          mat="stone"):
    """Tapered streaks / patches of darker colours on a wall frame (x right, y up, surface at z=0)."""
    draw_grime(g, grime_items(rng, x0, x1, y0, y1, n, cols, w, h, top), z, mat)


def grime_items(rng, x0, x1, y0, y1, n, cols=("brick_dark",), w=(0.4, 1.5), h=(0.6, 2.4), top=False):
    """The random streaks of grime(), drawn later with draw_grime() (after the windows cut their holes)."""
    out = []
    for _ in range(n):
        ww, hh = rng.uniform(*w), rng.uniform(*h)
        x = rng.uniform(x0 + ww / 2, x1 - ww / 2)
        y = y1 - hh if top else rng.uniform(y0, max(y0, y1 - hh))
        k = rng.uniform(0.15, 0.6) if top else rng.uniform(0.7, 1.0)
        out.append((x, y, ww, hh, k, rng.choice(cols), top))
    return out


def draw_grime(g, items, z=0.006, mat="stone"):
    for x, y, ww, hh, k, col, top in items:
        if _HOLES:  # recessed windows: a streak stops above the opening it runs into, a patch is left out
            hit = [hy1 for hx0, hy0, hx1, hy1 in _HOLES if hx0 < x + ww / 2 and hx1 > x - ww / 2 and
                   hy0 < y + hh and hy1 > y]
            if hit and not top:
                continue
            if hit:
                yn = max(hit) + 0.03
                if y + hh - yn < 0.12:
                    continue
                k = k + (1 - k) * (yn - y) / hh
                hh, y = y + hh - yn, yn
        quad(g, [(x - ww * k / 2, y, z), (x + ww * k / 2, y, z), (x + ww / 2, y + hh, z), (x - ww / 2, y + hh, z)],
             col, mat)


def steel_window(g, dark, rng, x, yb, w, h, lit, bar="steel_dark", sill_col="concrete_dark", pane=0.6, broken=0.06,
                 boarded=0.03, vent=0.5, lintel=True):
    """Industrial steel window on a wall frame (surface at z=0): one pane (lit / dark node) behind a grid of
    glazing bars and a heavier frame, a top-hung vent pushed open, broken or boarded panes, sill and lintel."""
    tgt, col, mat = pane_target(g, dark, rng, lit)
    tgt.poly([v3(x - w / 2, yb, 0.01), v3(x + w / 2, yb, 0.01), v3(x + w / 2, yb + h, 0.01), v3(x - w / 2, yb + h, 0.01)],
             col, 0, mat)
    nc, nr = max(2, int(round(w / pane))), max(2, int(round(h / (pane * 0.8))))
    cw, rh = w / nc, h / nr
    for i in range(nc):
        for j in range(nr):
            r = rng.random()
            cx, cy = x - w / 2 + (i + 0.5) * cw, yb + (j + 0.5) * rh
            if r < broken:
                k = rng.uniform(0.5, 1.0)
                quad(g, [(cx - cw * 0.45, cy - rh * 0.45, 0.014), (cx + cw * 0.45, cy - rh * 0.45 * k, 0.014),
                         (cx + cw * 0.45 * k, cy + rh * 0.45, 0.014), (cx - cw * 0.45, cy + rh * 0.45, 0.014)],
                     "black", "stone")
            elif r < broken + boarded:
                qbox(g, (cx, cy, 0.05), (cw * 0.96, rh * 0.96, 0.025), rng.choice(["wood_dark", "wood", "brown_dark"]),
                     "cloth", "ZxXyY")
    for i in range(1, nc):
        qbox(g, (x - w / 2 + i * cw, yb + h / 2, 0.02), (0.035, h, 0.03), bar, "metal", "Z")
    for j in range(1, nr):
        qbox(g, (x, yb + j * rh, 0.02), (w, 0.035, 0.03), bar, "metal", "Z")
    for sx in (-1, 1):
        qbox(g, (x + sx * (w / 2 + 0.03), yb + h / 2, 0.03), (0.07, h + 0.12, 0.06), bar, "metal", "ZxX")
    for sy in (0, 1):
        qbox(g, (x, yb + sy * h, 0.03), (w, 0.07, 0.06), bar, "metal", "ZyY")
    if rng.random() < vent:  # a top-hung vent pushed open
        i = rng.randrange(nc)
        j = nr - 1 - rng.randrange(min(2, nr))
        x0, x1 = x - w / 2 + i * cw + 0.02, x - w / 2 + (i + 1) * cw - 0.02
        y1 = yb + (j + 1) * rh - 0.02
        k = rh - 0.04
        a = math.radians(rng.uniform(18, 35))
        quad(g, [(x0, y1, 0.035), (x1, y1, 0.035), (x1, y1 - k * math.cos(a), 0.035 + k * math.sin(a)),
                 (x0, y1 - k * math.cos(a), 0.035 + k * math.sin(a))], "window", "metal", double=True)
        quad(g, [(x0, y1 - k, 0.013), (x1, y1 - k, 0.013), (x1, y1, 0.013), (x0, y1, 0.013)], "black", "stone")
    sbox(g, (x, yb - 0.07, 0.09), (w + 0.34, 0.12, 0.18), sill_col, "stone", "ZYyxX")
    if lintel:
        sbox(g, (x, yb + h + 0.14, 0.04), (w + 0.5, 0.24, 0.08), sill_col, "stone", "ZYyxX")


@tessellation(0.035, 12)
def wall_lamp(g, x, y, reach=0.55, shade="dark_green", lit=True):
    """Enamelled industrial lamp on a gooseneck arm, in a wall frame (surface at z=0)."""
    curve_tube(g, [(x, y - 0.3, 0.03), (x, y - 0.02, 0.05), (x, y + 0.1, reach * 0.45), (x, y + 0.02, reach)], 0.022,
               "steel_dark", sides=4)
    g.box((x, y - 0.32, 0.03), (0.12, 0.16, 0.06), "steel_dark", 0, "metal")
    c = v3(x, y - 0.04, reach)
    g.lathe(c, (0, 1, 0), [(0.3, -0.16), (0.28, -0.12), (0.12, -0.02), (0.06, 0.04), (0.0, 0.06)], shade, 0, "metal",
            sides=10, caps=False, crease=50)
    g.lathe(c, (0, 1, 0), [(0.07, 0.03), (0.13, -0.03), (0.27, -0.13), (0.285, -0.15)], "white", 0, "metal",
            sides=10, caps=False)
    g.lathe(c + v3(0, -0.06, 0), (0, 1, 0), [(0.0, -0.1), (0.06, -0.085), (0.075, -0.02), (0.03, 0.02)],
            "glow_window" if lit else "grey_light", 0, "glow" if lit else "metal", sides=8, caps=False)


def concertina(g, x0, x1, y, z, r=0.27, loops=None, col="steel"):
    """Coil of barbed wire along x."""
    loops = loops or int(round((x1 - x0) * 1.4))
    seg = 6
    pts = []
    for i in range(loops * seg + 1):
        a = 2 * math.pi * i / seg
        pts.append((x0 + (x1 - x0) * i / (loops * seg), y + math.sin(a) * r, z + math.cos(a) * r))
    curve_tube(g, pts, 0.011, col, sides=3, smooth=False)


def wire(g, p0, p1, col="steel", r=0.009, sag=0.0, n=1):
    """A straight (or slightly sagging) wire strand."""
    p0, p1 = v3(p0), v3(p1)
    if sag <= 0 or n < 2:
        g.tube(p0, p1, r, r, col, 0, "metal", sides=3, caps=False)
        return
    pts = [p0 + (p1 - p0) * (i / n) - v3(0, sag * 4 * (i / n) * (1 - i / n), 0) for i in range(n + 1)]
    curve_tube(g, pts, r, col, sides=3, smooth=False)


def chain_link(g, x0, x1, y0, y1, z, mesh=0.2, col="steel", t=0.012):
    """Chain-link mesh in the plane z (x0..x1, y0..y1): diagonal wires both ways, double sided."""
    H = y1 - y0
    step = mesh * 1.414
    for sgn in (1, -1):
        k = -H
        while k < x1 - x0:
            xa = x0 + k if sgn > 0 else x1 - k
            xb = xa + sgn * H
            ta, tb = (x0 - xa) / (xb - xa), (x1 - xa) / (xb - xa)
            t0, t1 = max(0.0, min(ta, tb)), min(1.0, max(ta, tb))
            if t1 - t0 > 1e-3:
                pa = v3(xa + (xb - xa) * t0, y0 + H * t0, z)
                pb = v3(xa + (xb - xa) * t1, y0 + H * t1, z)
                d = normalize(pb - pa)
                o = v3(-d[1], d[0], 0) * t / 2
                quad(g, [pa - o, pb - o, pb + o, pa + o], col, "metal", double=True)
            k += step


def sheet_rows(g, p0, p1, p2, rows, cols_cycle, rng, lift=0.035, patch_cols=(), patches=0, mat="metal"):
    """Lapped roof sheeting on the parallelogram p0 (top left), p1 (top right), p2 (bottom left): `rows` courses
    down the slope, each standing a little proud at its lower edge, plus a few replaced sheets."""
    p0, p1, p2 = v3(p0), v3(p1), v3(p2)
    ex, ed = p1 - p0, p2 - p0
    n = normalize(np.cross(ex, ed))
    if n[1] < 0:
        n = -n
    for k in range(rows):
        a, b = p0 + ed * k / rows, p0 + ed * (k + 1) / rows
        col = cols_cycle[k % len(cols_cycle)]
        g._oriented([a, a + ex, b + ex + n * lift, b + n * lift], n, col, 0, mat)
        g._oriented([b + n * lift, b + ex + n * lift, b + ex, b], normalize(ed), "roof_dark", 0, mat)
    for _ in range(patches):
        k = rng.randrange(rows)
        u0 = rng.uniform(0, 0.92)
        du = rng.uniform(0.03, 0.08)
        a = p0 + ed * k / rows + ex * u0
        b = p0 + ed * (k + 1) / rows + ex * u0
        o0, o1 = n * 0.006, n * (lift + 0.006)
        g._oriented([a + o0, a + ex * du + o0, b + ex * du + o1, b + o1], n, rng.choice(patch_cols), 0, mat)


# ---------------------------------------------------------------------------
# Foundry district
# ---------------------------------------------------------------------------

@tessellation(0.06, 16)
def factory_hall():
    """Foundry hall, 30 x 18 m: brick infill in an exposed steel frame on a concrete plinth, industrial steel
    windows in a low row and a high band, a big two-leaf sliding door on a top track at the front, a sawtooth
    roof of three teeth (glazed faces towards +z, lapped asbestos sheeting on the slopes), box gutters with
    downpipes on the gables, ventilators and two guyed flue stacks, a valve pit with pipes into the back wall,
    a hoist beam over the loading door; soot, rust and rain streaks. Dark panes: win_a / win_b."""
    rng = random.Random(101)
    g = Geo()
    dark = (Geo(), Geo())
    W, D, H = 30.0, 18.0, 12.0
    qbox(g, (0, H / 2, 0), (W, H, D), "brick", "stone", "xXzZ")
    qbox(g, (0, 0.45, 0), (W + 0.24, 0.9, D + 0.24), "concrete_dark", "stone", "xXzZ")
    g.box((0, 0.96, 0), (W + 0.24, 0.12, D + 0.24), "concrete", 0, "stone", taper=(W / (W + 0.24), D / (D + 0.24)))
    for sx in (-1, 1):  # corner columns
        for sz in (-1, 1):
            qbox(g, (sx * (W / 2 + 0.06), H / 2 + 0.45, sz * (D / 2 + 0.06)), (0.46, H - 0.9, 0.46), "gunmetal",
                 "metal", "xXzZ")
    cols = {0: [5, 10, 20, 25], 1: [5, 10, 15, 20, 25], 2: [4.5, 9, 13.5], 3: [4.5, 9, 13.5]}
    for fi, (o, r, n, width) in enumerate(faces(W, D)):
        o, r, n = v3(o), v3(r), v3(n)
        with frame([g, dark[0], dark[1]], o, r, n):
            # soot from the eaves, damp and repairs low down, before anything is put on the wall
            grime(g, rng, 0.5, width - 0.5, H - 4.5, H - 0.3, int(width / 2.5), ("brick_dark", "charcoal"), top=True,
                  w=(0.6, 2.2), h=(1.0, 4.0))
            grime(g, rng, 0.5, width - 0.5, 1.0, 5.5, int(width / 4), ("brick_dark",), w=(0.8, 2.5), h=(0.5, 1.6))
            for px in cols[fi]:  # steel columns with base plates
                ibeam(g, (px, 0.9, 0.16), (px, H - 0.45, 0.16), 0.3, 0.3, 0.025, 0.014, "gunmetal", (0, 0, 1))
                qbox(g, (px, 0.95, 0.17), (0.5, 0.1, 0.34), "steel_dark", "metal", "ZYxX")
                if rng.random() < 0.6:  # rust run down a column
                    rain_streaks(g, rng, px - 0.12, px + 0.12, 6.3, 1, ("rust",), length=(1.6, 3.3),
                                 width=(0.08, 0.16), z=0.312, mat="metal")
            qbox(g, (width / 2, 6.55, 0.07), (width, 0.32, 0.14), "steel_dark", "metal", "ZyY")  # band rail
            qbox(g, (width / 2, H - 0.25, 0.09), (width, 0.5, 0.18), "gunmetal", "metal", "ZyY")  # eave channel
            rivets(g, [(x + 0.3, H - 0.25, 0.18) for x in np.arange(0.2, width - 0.4, 1.25)], (0, 0, 1), "steel_dark",
                   0.02)
            edges = [0.0] + cols[fi] + [width]
            for b, (a0, a1) in enumerate(zip(edges[:-1], edges[1:])):
                cx, bw = (a0 + a1) / 2, a1 - a0
                if fi == 0 and abs(cx - width / 2) < 1:
                    continue  # the main door bay
                hw = bw - 1.0
                steel_window(g, dark, rng, cx, 7.15, hw, 3.7, 0.1)
                low = True
                if fi == 0 and b == 1:  # personnel door with a canopy and a lamp
                    door(g, cx, 1.1, 2.3, col="steel_dark", sur=0.12, sur_col="concrete_dark", glass=None,
                         double=False, panels=False)
                    g.rbox((cx, 2.78, 0.45), (1.9, 0.1, 0.9), "steel_dark", 0, "metal", bevel=0.02)
                    for sx in (-1, 1):
                        g.tube((cx + sx * 0.85, 2.8, 0.85), (cx + sx * 0.85, 3.4, 0.02), 0.014, 0.014, "steel_dark",
                               0, "metal", sides=4)
                    wall_lamp(g, cx, 3.75)
                    low = False
                elif fi == 0 and b == 3:  # fire hose cabinet, notice board, fuse box
                    g.rbox((cx - 1.2, 1.7, 0.12), (0.8, 1.0, 0.24), "red_dark", 0, "metal", bevel=0.02)
                    qbox(g, (cx - 1.2, 1.7, 0.245), (0.6, 0.8, 0.01), "red", "metal", "Z")
                    g.rbox((cx + 0.4, 2.0, 0.04), (1.6, 1.1, 0.08), "wood_dark", 0, "cloth", bevel=0.015)
                    for k in range(5):
                        quad(g, [(cx - 0.25 + k * 0.28, 1.6 + (k % 2) * 0.35, 0.085),
                                 (cx - 0.02 + k * 0.28, 1.6 + (k % 2) * 0.35, 0.085),
                                 (cx - 0.02 + k * 0.28, 1.92 + (k % 2) * 0.35, 0.085),
                                 (cx - 0.25 + k * 0.28, 1.92 + (k % 2) * 0.35, 0.085)], "cream", "cloth")
                    g.rbox((cx + 1.6, 1.8, 0.1), (0.5, 0.7, 0.2), "grey", 0, "metal", bevel=0.02)
                    g.box((cx + 1.6, 1.95, 0.205), (0.16, 0.16, 0.005), "yellow", 0, "cloth", rot=euler_deg(0, 0, 45))
                    g.tube((cx + 1.6, 2.15, 0.1), (cx + 1.6, 6.4, 0.1), 0.025, 0.025, "black", 0, "metal", sides=4)
                    low = False
                elif fi == 1 and b == 4:  # back door
                    door(g, cx, 1.2, 2.4, col="steel_dark", sur=0.12, sur_col="concrete_dark", glass=None,
                         double=False, panels=False)
                    wall_lamp(g, cx, 3.6, shade="grey")
                    low = False
                elif fi == 2 and b == 1:  # roller-shutter loading door with bollards
                    qbox(g, (cx, 2.3, 0.05), (3.4, 4.6, 0.1), "steel_dark", "metal", "ZxX")
                    for k in range(1, 18):
                        qbox(g, (cx, k * 0.26, 0.105), (3.36, 0.035, 0.012), "gunmetal", "metal", "Zy")
                    g.rbox((cx, 4.85, 0.25), (3.9, 0.5, 0.5), "gunmetal", 0, "metal", bevel=0.04)
                    for sx in (-1, 1):
                        qbox(g, (cx + sx * 1.77, 2.3, 0.1), (0.14, 4.6, 0.2), "gunmetal", "metal", "ZxX")
                        g.lathe((cx + sx * 2.3, 0, 0.6), (0, 1, 0), [(0.13, 0), (0.13, 0.9), (0.1, 1.0), (0.0, 1.02)],
                                "yellow", 0, "metal", sides=8, caps=False, colors=["yellow", "black", "black"])
                        for k in range(2):
                            g.lathe((cx + sx * 2.3, 0.25 + k * 0.4, 0.6), (0, 1, 0), [(0.132, 0), (0.132, 0.16)],
                                    "black", 0, "metal", sides=8, caps=False)
                    wall_lamp(g, cx, 5.7, shade="grey")
                    hb = cx + 1.2  # hoist beam with a chain block over the loading bay
                    ibeam(g, (hb, 6.2, 0.15), (hb, 6.2, 2.6), 0.3, 0.16, 0.02, 0.012, "gunmetal", (0, 1, 0))
                    qbox(g, (hb, 6.2, 0.1), (0.5, 0.6, 0.2), "steel_dark", "metal", "ZxXyY")
                    g.tube((hb, 6.36, 2.45), (hb, 6.9, 0.05), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
                    qbox(g, (hb, 5.92, 2.2), (0.24, 0.26, 0.36), "yellow", "metal")
                    g.tube((hb, 5.8, 2.2), (hb, 3.7, 2.2), 0.018, 0.018, "steel_dark", 0, "metal", sides=4)
                    torus(g, (hb, 3.6, 2.2), (1, 0, 0), 0.09, 0.025, "steel_dark", seg=8, sides=4)
                    low = False
                elif fi == 3 and b == 1:  # side door
                    door(g, cx, 1.1, 2.3, col="dark_green", sur=0.12, sur_col="concrete_dark", glass=None,
                         double=False, panels=True)
                    wall_lamp(g, cx, 3.6)
                    low = False
                if low:
                    steel_window(g, dark, rng, cx, 1.7, bw - 1.4, 3.1, 0.08, lintel=True)
                    rain_streaks(g, rng, cx - bw / 3, cx + bw / 3, 1.6, 2, ("brick_dark", "rust"), length=(0.4, 0.7),
                                 width=(0.06, 0.16), z=0.007)  # rust from the sill
            if fi == 0:
                c = width / 2
                # sliding door: steel jambs and header, top track on brackets, two boarded leaves
                for sx in (-1, 1):
                    qbox(g, (c + sx * 3.65, 3.1, 0.12), (0.3, 6.2, 0.24), "gunmetal", "metal", "ZxX")
                qbox(g, (c, 6.3, 0.14), (7.6, 0.4, 0.28), "gunmetal", "metal", "ZyYxX")
                rivets(g, [(c - 3.6 + k * 0.4, 6.3, 0.28) for k in range(19)], (0, 0, 1), "steel_dark", 0.022)
                qbox(g, (c, 6.62, 0.56), (15.2, 0.2, 0.14), "steel_dark", "metal", "ZyYxX")
                for k in range(-3, 4):
                    beam(g, (c + k * 2.4, 6.62, 0.0), (c + k * 2.4, 6.62, 0.5), 0.1, 0.08, "steel_dark", "metal")
                for sx in (-1, 1):
                    qbox(g, (c + sx * 7.55, 6.55, 0.6), (0.1, 0.32, 0.2), "black", "metal")  # end stops
                for lx in (-1, 1):
                    x0, x1 = c + (-3.55 if lx < 0 else 0.0), c + (0.0 if lx < 0 else 3.55)
                    lc = (x0 + x1) / 2
                    qbox(g, (lc, 3.0, 0.42), (x1 - x0, 5.9, 0.08), "brown_dark", "cloth", "ZxXyY")
                    nb = 12
                    for k in range(nb):  # vertical boards
                        bx = x0 + (k + 0.5) * (x1 - x0) / nb
                        qbox(g, (bx, 3.0, 0.465), ((x1 - x0) / nb - 0.025, 5.7, 0.01),
                             rng.choice(["wood_dark", "wood_dark", "brown_dark", "wood"]), "cloth", "Z")
                    for yy in (0.15, 3.0, 5.85):
                        qbox(g, (lc, yy, 0.48), (x1 - x0, 0.16, 0.04), "gunmetal", "metal", "ZyY")
                    for xx in (x0 + 0.08, x1 - 0.08):
                        qbox(g, (xx, 3.0, 0.48), (0.16, 5.86, 0.04), "gunmetal", "metal", "ZxX")
                    hx, fx = (x1, x0) if lx < 0 else (x0, x1)
                    beam(g, (fx, 0.25, 0.49), (hx, 2.9, 0.49), 0.12, 0.02, "gunmetal", "metal", up=(0, 0, 1))
                    beam(g, (fx, 3.1, 0.49), (hx, 5.75, 0.49), 0.12, 0.02, "gunmetal", "metal", up=(0, 0, 1))
                    for tx in (x0 + 0.5, x1 - 0.5):  # hanger trolleys
                        qbox(g, (tx, 6.2, 0.5), (0.18, 0.5, 0.06), "black", "metal")
                        g.tube((tx, 6.62, 0.5), (tx, 6.62, 0.66), 0.09, 0.09, "black", 0, "metal", sides=8)
                    qbox(g, (hx - lx * 0.25, 1.4, 0.52), (0.04, 0.6, 0.06), "steel", "metal")  # handle
                    if lx < 0:  # wicket door outline in the left leaf
                        for yy in (0.25, 2.25):
                            qbox(g, (x0 + 1.6, yy, 0.472), (1.0, 0.03, 0.01), "black", "metal", "Z")
                        for xx in (x0 + 1.1, x0 + 2.1):
                            qbox(g, (xx, 1.25, 0.472), (0.03, 2.0, 0.01), "black", "metal", "Z")
                        qbox(g, (x0 + 2.0, 1.2, 0.49), (0.03, 0.12, 0.04), "steel", "metal")
                    grime(g, rng, x0 + 0.2, x1 - 0.2, 0.2, 1.6, 3, ("brown_dark", "rust"), z=0.472, w=(0.4, 1.0),
                          h=(0.3, 1.0))
                # sign board with the Directorate emblem, two high windows above
                g.rbox((c, 7.1, 0.08), (9.4, 0.9, 0.16), "black", 0, "metal", bevel=0.03)
                sign_text(g, rng, c - 2.8, 7.1, 0.16, 3.8, 0.46, "cream", 5)
                sign_text(g, rng, c + 2.8, 7.1, 0.16, 3.8, 0.46, "cream", 5)
                g.lathe((c, 7.1, 0.16), (0, 0, 1), [(0.58, 0), (0.58, 0.04)], "red", 0, "metal", sides=20)
                emblem(g, (c, 7.1, 0.2), 0.5, lit=False)
                for sx in (-1, 1):
                    steel_window(g, dark, rng, c + sx * 2.5, 8.1, 4.0, 2.8, 0.16)
            if fi == 1:  # pipes out of the back wall into a valve pit
                px = 12.5
                g.rbox((px, 0.25, 1.6), (2.6, 0.5, 1.4), "concrete", 0, "stone", bevel=0.04)
                qbox(g, (px, 0.505, 1.6), (2.3, 0.01, 1.1), "charcoal", "stone", "Y")
                for k, (r_, col, dx) in enumerate(((0.26, "asbestos", -0.6), (0.16, "rust", 0.6))):
                    y = 5.0 + k * 0.4
                    pipe_run(g, [(px + dx, y, 0.0), (px + dx, y, 1.6), (px + dx, 0.45, 1.6)], r_, col, sides=10)
                    flange(g, (px + dx, y, 0.06), (0, 0, 1), r_ * 1.3, t=0.06)
                    flange(g, (px + dx, 1.1, 1.6), (0, 1, 0), r_ * 1.3, t=0.06)
                    if col == "asbestos":
                        for yy in np.arange(1.5, y - 0.6, 0.9):
                            torus(g, (px + dx, yy, 1.6), (0, 1, 0), r_ + 0.005, 0.012, "steel", seg=10, sides=3)
                    g.tube((px + dx, 0.75, 1.6), (px + dx + 0.45, 0.75, 1.6), 0.03, 0.03, "steel_dark", 0, "metal",
                           sides=4)
                    handwheel(g, (px + dx + 0.48, 0.75, 1.6), (1, 0, 0), 0.22, "red_dark")
                for y in (2.5, 4.0):
                    beam(g, (px - 0.6, y, 0.0), (px - 0.6, y, 1.33), 0.08, 0.08, "steel_dark", "metal")
    # parapets with coping at the front and back (the roof gutters run behind them)
    for sz in (1, -1):
        qbox(g, (0, H + 0.45, sz * (D / 2 - 0.18)), (W, 0.9, 0.36), "brick", "stone", "zZxX")
        g.rbox((0, H + 0.95, sz * (D / 2 - 0.15)), (W + 0.12, 0.12, 0.5), "concrete", 0, "stone", bevel=0.02)
        qbox(g, (0, H + 0.1, sz * (D / 2 - 0.6)), (W, 0.2, 0.5), "iron", "metal", "Y")
    # sawtooth roof: slopes rise towards -z, the north-light glazing faces -z
    Yb, Yt = H + 0.1, H + 2.2
    zf, zb = D / 2 - 0.36, -D / 2 + 0.6
    T = 3
    td = (zf - zb) / T
    for i in range(T):
        zl, zg = zf - i * td, zf - (i + 1) * td  # low (front) edge of the slope, glazing line
        for k in range(6):  # glazed face
            x0 = -W / 2 + k * 5
            tgt, col, mat = pane_target(g, dark, rng, 0.1)
            tgt._oriented([v3(x0, Yb, zg), v3(x0 + 5, Yb, zg), v3(x0 + 5, Yt, zg), v3(x0, Yt, zg)], v3(0, 0, -1), col,
                          0, mat)
        for k in range(1, 24):
            qbox(g, (-W / 2 + k * 1.25, (Yb + Yt) / 2, zg - 0.03), (0.06, Yt - Yb, 0.06), "steel_dark", "metal", "zxX")
        qbox(g, (0, Yb + 1.1, zg - 0.03), (W, 0.05, 0.05), "steel_dark", "metal", "zyY")
        qbox(g, (0, Yt + 0.04, zg - 0.08), (W + 0.12, 0.1, 0.24), "iron", "metal", "zyYxX")  # flashing
        if i < T - 1:
            qbox(g, (0, Yb + 0.05, zg - 0.25), (W, 0.25, 0.5), "iron", "metal", "zYxX")  # box gutter
        p0, p1 = v3(-W / 2 - 0.1, Yt + 0.1, zg - 0.1), v3(W / 2 + 0.1, Yt + 0.1, zg - 0.1)
        p2 = v3(-W / 2 - 0.1, Yb + 0.12, zl - (0.5 if i else 0.0))
        sheet_rows(g, p0, p1, p2, 5, ["asbestos", "asbestos"], rng, lift=0.04,
                   patch_cols=("asbestos_dark", "iron", "concrete_dark", "asbestos_dark"), patches=10)
        down = normalize(p2 - p0)
        nrm = normalize(np.cross(p1 - p0, p2 - p0))
        if nrm[1] < 0:
            nrm = -nrm
        for sx in (-1, 1):  # gables with a coping along the slope
            g._oriented([v3(sx * W / 2, H, zl), v3(sx * W / 2, Yb, zl), v3(sx * W / 2, Yt, zg), v3(sx * W / 2, H, zg)],
                        v3(sx, 0, 0), "brick", 0, "stone")
            beam(g, (sx * (W / 2 + 0.02), Yt + 0.05, zg - 0.1), (sx * (W / 2 + 0.02), Yb + 0.07, zl), 0.36, 0.14,
                 "concrete_dark", "stone", up=(0, 1, 0))
            drainpipe(g, sx * (W / 2 + 0.2), zg - 0.25, 0.0, Yb + 0.1)  # from the box gutter
        for vx in (-9.0, 1.5, 10.0):  # roof ventilators with soot streaks down the sheeting
            s = 0.4 + 0.1 * (i % 2)
            p = p0 + (p1 - p0) * ((vx + W / 2) / W) + (p2 - p0) * s
            g.tube(p - v3(0, 0.3, 0), p + v3(0, 0.9, 0), 0.22, 0.22, "iron", 0, "metal", sides=8, smooth=True,
                   caps=False)
            g.lathe(p + v3(0, 0.9, 0), (0, 1, 0), [(0.3, 0.0), (0.42, 0.18), (0.42, 0.32), (0.18, 0.5), (0.0, 0.55)],
                    "iron", 0, "metal", sides=8, caps=False, crease=40, colors=["iron", "rust", "iron", "iron"])
            side = v3(1, 0, 0)
            q0 = p + nrm * 0.05
            quad(g, [q0 - side * 0.3, q0 + side * 0.3, q0 + side * 0.45 + down * 2.6, q0 - side * 0.45 + down * 2.6],
                 "charcoal", "metal")
    for px in (4.0, -4.0):  # back downpipes from parapet outlets
        drainpipe(g, px, -D / 2 - 0.12, 0.0, H + 0.3)
    zg0 = zf - td  # flue stacks standing in the first box gutter, guyed to the slope behind
    for fx, fh_ in ((-4.5, 6.0), (6.0, 4.6)):
        fz = zg0 - 0.25
        top = Yt + fh_
        g.tube((fx, Yb, fz), (fx, top, fz), 0.3, 0.3, "rust", 0, "metal", sides=10, caps=False)
        for yy in np.arange(Yb + 1.5, top - 0.3, 1.6):
            torus(g, (fx, yy, fz), (0, 1, 0), 0.305, 0.025, "iron", seg=10, sides=3)
        g.tube((fx, top, fz), (fx, top + 0.25, fz), 0.32, 0.32, "soot", 0, "metal", sides=10, caps=False)
        for k in range(3):
            a = k * 2 * math.pi / 3 + 0.4
            g.tube((fx + math.cos(a) * 0.3, top + 0.25, fz + math.sin(a) * 0.3),
                   (fx + math.cos(a) * 0.3, top + 0.5, fz + math.sin(a) * 0.3), 0.02, 0.02, "iron", 0, "metal", sides=3)
        g.cone((fx, top + 0.45, fz), (fx, top + 0.85, fz), 0.55, "iron", 0, "metal", sides=10)
        for dx in (-2.2, 2.2):
            g.tube((fx, top - 1.4, fz), (fx + dx, Yb + 1.1, fz - 3.0), 0.01, 0.01, "steel", 0, "metal", sides=3,
                   caps=False)
        g.tube((fx, top - 1.4, fz), (fx, Yt + 0.1, zg0 + 0.05), 0.01, 0.01, "steel", 0, "metal", sides=3, caps=False)
    write_static(os.path.join(OUT, "factory_hall.glb"), with_windows(g, dark))
    collide("factory_hall", ((0, H / 2, 0), (W, H, D)), ((2.5, 1.0, -10.15), (2.8, 2.0, 2.3)))


def smokestack():
    """Brick factory chimney, 28 m: battered square pedestal with panels, a cornice and a cleaning door, a
    tapering round shaft with steel bands, climbing irons and a lightning conductor, a corbelled crown
    blackened by soot."""
    g = Geo()
    g.rbox((0, 0.3, 0), (3.5, 0.6, 3.5), "concrete_dark", 0, "stone", bevel=0.05)
    g.box((0, 2.6, 0), (3.2, 4.0, 3.2), "brick_dark", 0, "stone", taper=(2.95 / 3.2, 2.95 / 3.2))
    for o, r, n, width in faces(3.2, 3.2):
        o, r, n = v3(o), v3(r), v3(n)
        R = rot_between(v3(0, 0, 1), v3(0, 0.125, 4.0))  # follow the batter
        with frame(g, o + v3(0, 0.6, 0), r, n):
            g.push(R, (0, 0, 0))
            for y0, y1 in ((0.2, 0.3), (3.65, 3.75)):
                sbox(g, (width / 2, (y0 + y1) / 2, 0.03), (width - 0.6, y1 - y0, 0.06), "brick", "stone", "ZyY")
            for xx in (0.3, width - 0.3):
                sbox(g, (xx, 1.98, 0.03), (0.1, 3.55, 0.06), "brick", "stone", "ZxX")
            g.pop()
    sbox(g, (0, 4.72, 0), (3.3, 0.24, 3.3), "brick", "stone", "xXzZy")
    g.box((0, 4.94, 0), (3.3, 0.2, 3.3), "brick", 0, "stone", taper=(2.75 / 3.3, 2.75 / 3.3))
    # cleaning door in an arched recess
    with frame(g, (0, 0, 1.58), (1, 0, 0), (0, 0, 1)):
        sbox(g, (0, 1.45, 0.02), (1.3, 1.7, 0.04), "concrete", "stone", "ZxXY")
        g.rbox((0, 1.35, 0.08), (0.9, 1.3, 0.08), "rust", 0, "metal", bevel=0.02)
        for yy in (0.95, 1.75):
            qbox(g, (0.0, yy, 0.13), (0.8, 0.08, 0.03), "iron", "metal")
        qbox(g, (0.3, 1.35, 0.14), (0.08, 0.2, 0.06), "iron", "metal")
    # shaft
    prof = [(1.32, 0.0), (1.27, 3.0), (1.19, 7.0), (1.11, 11.0), (1.03, 15.0), (0.96, 18.5), (0.92, 20.6), (0.9, 21.6),
            (1.0, 21.85), (1.05, 22.3), (1.05, 22.75), (0.97, 22.95), (0.78, 22.95), (0.78, 22.2), (0.0, 22.2)]
    cols = ["brick", "brick", "brick", "brick_dark", "brick_dark", "charcoal", "charcoal", "black", "black", "black",
            "black", "black", "black", "black"]
    y_sh = 5.04
    g.lathe((0, y_sh, 0), (0, 1, 0), prof, "brick", 0, "stone", sides=14, crease=40, colors=cols)

    def rad(y):
        h = y - y_sh
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            if h0 <= h <= h1:
                return r0 + (r1 - r0) * (h - h0) / max(h1 - h0, 1e-6)
        return prof[0][0]
    for k in range(9):  # steel bands with their tension lugs
        y = y_sh + 1.4 + k * 2.3
        rr = rad(y) + 0.02
        g.lathe((0, y, 0), (0, 1, 0), [(rr, 0), (rr, 0.12)], "iron", 0, "metal", sides=14, caps=False)
        g.box((rr * math.cos(0.6), y + 0.06, rr * math.sin(0.6)), (0.1, 0.14, 0.1), "iron", 0, "metal")
    # climbing irons on the +x side, from the pedestal top to the crown; lightning conductor beside them
    y = 0.9
    while y < y_sh + 21.5:
        if y < 4.6:
            xo = 1.6 - (y - 0.6) * 0.03125 + 0.12
        elif y < 5.2:
            y += 0.35
            continue
        else:
            xo = rad(y) + 0.13
        g.tube((xo, y, -0.22), (xo, y, 0.22), 0.016, 0.016, "iron", 0, "metal", sides=3, caps=False)
        for sz in (-1, 1):
            g.tube((xo, y, sz * 0.22), (xo - 0.15, y + 0.02, sz * 0.22), 0.014, 0.014, "iron", 0, "metal", sides=3,
                   caps=False)
        y += 0.35
    pts = []
    for yy in [0.6, 2.6, 4.55, 4.75, 4.95, 5.1] + list(np.linspace(6.5, y_sh + 22.3, 10)):
        if yy < 4.6:
            pts.append((1.6 - (yy - 0.6) * 0.03125 + 0.04, yy, 0.62))
        elif yy < 5.0:
            pts.append((1.7, yy, 0.62))
        else:
            rr = rad(yy) + 0.04
            pts.append((math.sqrt(max(rr * rr - 0.3844, 0.01)), yy, 0.62))
    curve_tube(g, pts, 0.012, "bronze_dark", sides=3, smooth=False)
    g.tube((0.85 * math.cos(0.45), y_sh + 22.9, 0.85 * math.sin(0.45)),
           (0.85 * math.cos(0.45), y_sh + 23.9, 0.85 * math.sin(0.45)), 0.02, 0.008, "bronze_dark", 0, "metal",
           sides=4)
    write_static(os.path.join(OUT, "smokestack.glb"), g)
    collide("smokestack", ((0, 3, 0), (3.2, 6, 3.2)))


def pipe_rack():
    """Elevated pipe bridge segment, 12 m along x: two steel portal frames on concrete footings (people walk
    underneath), cross beams in two tiers, stringers and plan bracing; a lagged steam main with cladding bands,
    bare process pipes with flanged joints and a gate valve, a yellow gas line, a water line, a small line with
    an expansion loop and a cable tray. Pipes end in flanges at x = +-6 so segments join up."""
    g = Geo()
    Y1, Y2 = 4.35, 5.15  # centre lines of the lower / upper cross beams (tops at 4.5 / 5.3)
    for x in (-5.5, 5.5):
        for z in (-0.8, 0.8):
            g.rbox((x, 0.12, z), (0.75, 0.24, 0.75), "concrete", 0, "stone", bevel=0.04)
            qbox(g, (x, 0.255, z), (0.5, 0.03, 0.5), "steel_dark", "metal", "YxXzZ")
            for bx in (-1, 1):
                for bz in (-1, 1):
                    g.tube((x + bx * 0.19, 0.27, z + bz * 0.19), (x + bx * 0.19, 0.34, z + bz * 0.19), 0.02, 0.02,
                           "iron", 0, "metal", sides=6)
            ibeam(g, (x, 0.27, z), (x, 5.3, z), 0.3, 0.28, 0.022, 0.014, "steel_dark", (0, 0, 1))
            beam(g, (x, 3.35, z * 0.8), (x, Y1 - 0.16, z * 0.3), 0.08, 0.08, "steel_dark", "metal", up=(1, 0, 0))
        for y in (Y1, Y2):
            ibeam(g, (x, y, -1.05), (x, y, 1.05), 0.3, 0.2, 0.02, 0.012, "steel_dark", (0, 1, 0))
    for z in (-0.8, 0.8):  # stringers
        qbox(g, (0, Y2 - 0.02, z), (12.0, 0.26, 0.09), "steel_dark", "metal", "yYzZ")
        qbox(g, (0, Y1 - 0.05, z), (12.0, 0.2, 0.08), "steel_dark", "metal", "yYzZ")
    for x0, x1, z0 in ((-5.5, -2.75, 0.75), (-2.75, 0.0, -0.75), (0.0, 2.75, 0.75), (2.75, 5.5, -0.75)):
        beam(g, (x0, Y2 - 0.2, z0), (x1, Y2 - 0.2, -z0), 0.07, 0.07, "steel_dark", "metal", faces="xXzZ")
    # --- upper tier
    yt = Y2 + 0.15
    rs = 0.34
    ys = yt + rs
    lag = [(-5.82, -3.1, "stripe_white"), (-3.1, -0.9, "grey_light"), (-0.9, 2.2, "stripe_white"),
           (2.2, 4.0, "asbestos"), (4.0, 5.82, "stripe_white")]  # lagging, patched over the years
    for xa, xb, col in lag:
        g.tube((xa, ys, -0.5), (xb, ys, -0.5), rs, rs, col, 0, "stone", sides=12, smooth=True, caps=False)
    for k in range(13):
        x = -5.8 + k * 0.96
        g.lathe((x, ys, -0.5), (1, 0, 0), [(rs + 0.006, 0), (rs + 0.006, 0.04)], "steel" if k % 4 else "rust", 0,
                "metal", sides=12, caps=False)
    for sx in (-1, 1):
        g.tube((sx * 5.82, ys, -0.5), (sx * 6.0, ys, -0.5), 0.2, 0.2, "rust", 0, "metal", sides=10, smooth=True,
               caps=False)
        g.lathe((sx * 5.82, ys, -0.5), (sx, 0, 0), [(rs, 0.0), (0.2, 0.04)], "steel", 0, "metal", sides=12)
        flange(g, (sx * 5.965, ys, -0.5), (1, 0, 0), 0.3, t=0.06, sides=12)
    rp = 0.2
    yp = yt + rp
    for sx, col in ((-1, "rust"), (1, "iron")):
        g.tube((0, yp, 0.15), (sx * 6.0, yp, 0.15), rp, rp, col, 0, "metal", sides=10, smooth=True, caps=False)
        flange(g, (sx * 5.97, yp, 0.15), (1, 0, 0), 0.3, t=0.06, sides=10)
        flange(g, (sx * 0.035, yp, 0.15), (1, 0, 0), 0.3, t=0.07, sides=10)
    for k in range(8):  # flange bolts at the mid joint
        a = 2 * math.pi * (k + 0.5) / 8
        g.tube((-0.09, yp + math.cos(a) * 0.255, 0.15 + math.sin(a) * 0.255),
               (0.09, yp + math.cos(a) * 0.255, 0.15 + math.sin(a) * 0.255), 0.018, 0.018, "black", 0, "metal",
               sides=4)
    # gate valve on the bare line
    vx = 2.8
    flange(g, (vx - 0.3, yp, 0.15), (1, 0, 0), 0.3, t=0.06)
    flange(g, (vx + 0.3, yp, 0.15), (1, 0, 0), 0.3, t=0.06)
    g.lathe((vx, yp, 0.15), (1, 0, 0), [(0.0, -0.28), (0.24, -0.27), (0.31, -0.1), (0.31, 0.1), (0.24, 0.27), (0.0, 0.28)],
            "black", 0, "metal", sides=10, caps=False)
    g.tube((vx, yp + 0.25, 0.15), (vx, yp + 0.75, 0.15), 0.12, 0.09, "black", 0, "metal", sides=8)
    g.tube((vx, yp + 0.75, 0.15), (vx, yp + 1.05, 0.15), 0.025, 0.025, "steel", 0, "metal", sides=4)
    handwheel(g, (vx, yp + 0.95, 0.15), (0, 1, 0), 0.3, "red_dark", spokes=4)
    # small line with an expansion loop
    r3 = 0.07
    y3 = yt + r3
    pipe_run(g, [(-6.0, y3, 0.66), (-1.3, y3, 0.66), (-1.3, y3 + 1.2, 0.66), (1.3, y3 + 1.2, 0.66), (1.3, y3, 0.66),
                 (6.0, y3, 0.66)], r3, "steel_dark", bend=0.35, sides=6)
    for sx in (-1, 1):
        flange(g, (sx * 5.975, y3, 0.66), (1, 0, 0), 0.12, t=0.05, sides=8)
    # --- lower tier
    yl = Y1 + 0.15
    for z, r, col in ((-0.45, 0.16, "yellow"), (0.08, 0.13, "dark_green")):
        g.tube((-6.0, yl + r, z), (6.0, yl + r, z), r, r, col, 0, "metal", sides=10, smooth=True, caps=False)
        for sx in (-1, 1):
            flange(g, (sx * 5.97, yl + r, z), (1, 0, 0), r * 1.55, t=0.05, sides=10)
        flange(g, (-0.8, yl + r, z), (1, 0, 0), r * 1.45, t=0.08, sides=10)
    for xx in (-4.2, -1.6, 1.6, 4.2):  # red bands on the gas line
        g.lathe((xx, yl + 0.16, -0.45), (1, 0, 0), [(0.163, 0), (0.163, 0.12)], "red", 0, "metal", sides=10, caps=False)
    # cable tray with cables
    qbox(g, (0, yl + 0.02, 0.6), (12.0, 0.02, 0.46), "steel", "metal", "yY")
    for sz in (-1, 1):
        qbox(g, (0, yl + 0.06, 0.6 + sz * 0.23), (12.0, 0.1, 0.015), "steel", "metal", "zZY")
    for k, (dz, col) in enumerate(((-0.12, "black"), (0.0, "rubber"), (0.11, "black"), (0.05, "charcoal"))):
        pts = [(-6.0, yl + 0.06 + (0.05 if k == 3 else 0), 0.6 + dz)]
        for xx in (-3.0, 0.0, 3.0):
            pts.append((xx, yl + 0.06 + (0.05 if k == 3 else 0), 0.6 + dz + 0.015 * math.sin(xx + k)))
        pts.append((6.0, yl + 0.06 + (0.05 if k == 3 else 0), 0.6 + dz))
        curve_tube(g, pts, 0.03, col, sides=4, smooth=True)
    # saddles under the pipes on every cross beam
    for x in (-5.5, 5.5):
        for z, y, r in ((-0.5, yt, rs), (0.15, yt, rp), (0.66, yt, r3), (-0.45, yl, 0.16), (0.08, yl, 0.13)):
            qbox(g, (x, y + 0.04, z), (0.3, 0.08, r * 1.3), "steel_dark", "metal", "xXzZY")
            curve_tube(g, [(x, y + 0.02, z - r * 1.05), (x, y + r * 1.2, z - r * 1.03),
                           (x, y + r * 2.04, z), (x, y + r * 1.2, z + r * 1.03), (x, y + 0.02, z + r * 1.05)],
                       0.012, "steel_dark", sides=3, smooth=False)
    write_static(os.path.join(OUT, "pipe_rack.glb"), g)
    collide("pipe_rack", *[((x, 2.75, z), (0.5, 5.5, 0.5)) for x in (-5.5, 5.5) for z in (-0.8, 0.8)])


RAIL_Z = 0.75     # rail centre lines of rail_track (1.435 m gauge + the rail head)
RAIL_TOP = 0.24   # top of the rail heads above the ground

_RAIL_HALF = [(0.0625, 0.0), (0.0625, 0.012), (0.012, 0.027), (0.008, 0.045), (0.008, 0.086), (0.031, 0.094),
              (0.033, 0.122), (0.027, 0.13)]


def extrude_x(g, outline, x0, x1, color, mat="metal", colors=None):
    """Prism along x from a closed 2D cross-section [(z, y), ...] (sides only). colors: one per edge."""
    n = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n))
    for i in range(n):
        (za, ya), (zb, yb) = outline[i], outline[(i + 1) % n]
        ez, ey = zb - za, yb - ya
        nz, ny = (ey, -ez) if area > 0 else (-ey, ez)
        g._oriented([v3(x0, ya, za), v3(x1, ya, za), v3(x1, yb, zb), v3(x0, yb, zb)], v3(0, ny, nz),
                    colors[i] if colors else color, 0, mat)


def rail(g, x0, x1, z, y0, col="rust", head="steel"):
    """Flat-bottom rail along x (foot on y0, head top at y0 + 0.13), with end caps."""
    half = _RAIL_HALF
    out = [(z + dz, y0 + dy) for dz, dy in half] + [(z - dz, y0 + dy) for dz, dy in reversed(half)]
    cols = [col] * len(out)
    cols[len(half) - 1] = head                   # top of the head
    cols[len(half) - 2] = head                   # gauge corner
    cols[len(half)] = head
    extrude_x(g, out, x0, x1, col, "metal", colors=cols)
    pieces = [[half[0], half[1], half[2]], [half[2], half[3], half[4]], [half[4], half[5], half[6], half[7]]]
    for x, s in ((x0, -1), (x1, 1)):
        for pc in pieces:
            pts = [v3(x, y0 + dy, z + dz) for dz, dy in pc] + [v3(x, y0 + dy, z - dz) for dz, dy in reversed(pc)]
            g._oriented(pts, v3(s, 0, 0), col, 0, "metal")


def rail_track():
    """12 m of straight track along x: ballast bed with sloped shoulders (0.25 m high with the rails), creosoted
    sleepers, tie plates with spikes, flat-bottom rails (rail tops at RAIL_TOP, centres at +-RAIL_Z) with
    fishplates at the joints, loose ballast and rusty brake dust between the rails. No collision."""
    g = Geo()
    rng = random.Random(105)
    yb = 0.045
    extrude_x(g, [(-1.4, 0.0), (1.4, 0.0), (1.15, yb), (-1.15, yb)], -6.0, 6.0, "concrete_dark", "stone",
              colors=["concrete_dark", "grey", "concrete_dark", "grey"])
    for sx in (-1, 1):
        g._oriented([v3(sx * 6.0, 0, -1.4), v3(sx * 6.0, 0, 1.4), v3(sx * 6.0, yb, 1.15), v3(sx * 6.0, yb, -1.15)],
                    v3(sx, 0, 0), "concrete_dark", 0, "stone")
    for zz, w, col in ((0.0, 1.1, "brown_dark"), (-0.75, 0.3, "concrete_dark"), (0.75, 0.3, "concrete_dark")):
        quad(g, [(-6.0, yb + 0.003, zz - w / 2), (-6.0, yb + 0.003, zz + w / 2), (6.0, yb + 0.003, zz + w / 2),
                 (6.0, yb + 0.003, zz - w / 2)][::-1], col, "stone")
    ytp = RAIL_TOP - 0.13  # rail foot / top of the tie plates
    for i in range(20):
        x = -5.7 + i * 0.6 + rng.uniform(-0.03, 0.03)
        col = rng.choice(["wood_dark", "wood_dark", "brown_dark", "charcoal", "wood_dark"])
        qbox(g, (x, (ytp - 0.012 - 0.06) / 2 + 0.0, 0), (0.25, ytp - 0.012 + 0.06, 2.6), col, "cloth", "YxXzZ",
             rot=euler_deg(0, rng.uniform(-1.5, 1.5), 0))
        if rng.random() < 0.3:  # a split in the timber
            qbox(g, (x + rng.uniform(-0.05, 0.05), ytp - 0.011, rng.uniform(-0.9, 0.9)), (0.015, 0.002, 0.7),
                 "black", "cloth", "Y")
        for z in (-RAIL_Z, RAIL_Z):
            qbox(g, (x, ytp - 0.006, z), (0.17, 0.012, 0.34), rng.choice(["iron", "rust"]), "metal", "YxXzZ")
            for dz in (-0.1, 0.1):
                qbox(g, (x + (0.04 if dz > 0 else -0.04), ytp + 0.008, z + dz), (0.035, 0.02, 0.035), "iron",
                     "metal", "YzZ")
    for z in (-RAIL_Z, RAIL_Z):
        rail(g, -6.0, 6.0, z, ytp)
        for sx in (-1, 1):  # fishplates at the joints (half at each end)
            for sz in (-1, 1):
                qbox(g, (sx * 5.86, ytp + 0.065, z + sz * 0.02), (0.28, 0.05, 0.016), "iron", "metal", "xXyY" + ("Z" if sz > 0 else "z"))
                for bx in (5.76, 5.92):
                    g.tube((sx * bx, ytp + 0.065, z + sz * 0.028), (sx * bx, ytp + 0.065, z + sz * 0.05), 0.016, 0.016,
                           "black", 0, "metal", sides=6)
    for _ in range(40):  # loose ballast
        z = rng.choice([-1, 1]) * rng.uniform(1.12, 1.42) if rng.random() < 0.6 else rng.uniform(-1.1, 1.1)
        x = rng.uniform(-5.9, 5.9)
        y = yb if abs(z) < 1.15 else yb * (1.4 - abs(z)) / 0.25
        rock(g, (x, y, z), rng.uniform(0.04, 0.08), rng.choice(["concrete_dark", "grey", "asbestos_dark", "grey"]),
             rng, flat=0.6, segs=4, rings=2)
    write_static(os.path.join(OUT, "rail_track.glb"), g)


def rail_wagon():
    """Four-axle open coal wagon (10 m over the buffers) on two bogies: riveted body with U-stanchions,
    diagonal braces, side doors, an end ladder and a hand-brake wheel, buffers and screw couplings, brake
    rigging and air reservoir underneath; heaped with coal. Sits on rail_track: wheel treads on the rail heads
    (y = RAIL_TOP, z = +-RAIL_Z)."""
    g = Geo()
    rng = random.Random(106)
    wr = 0.46
    ya = RAIL_TOP + wr  # axle centres
    body, dk, uf = "brown", "brown_dark", "black"
    for bx in (-3.4, 3.4):
        for ax in (bx - 0.9, bx + 0.9):
            for s in (-1, 1):
                prof = [(0.12, -0.09), (0.47, -0.07), (0.49, -0.055), (0.475, -0.035), (wr, -0.02), (wr - 0.006, 0.06),
                        (0.15, 0.06), (0.0, 0.085)]
                g.lathe((ax, ya, s * RAIL_Z), (0, 0, s), prof, "iron", 0, "metal", sides=10, crease=50,
                        colors=["black", "iron", "iron", "steel", "steel", "iron", "black"])
                qbox(g, (ax, ya, s * (RAIL_Z + 0.23)), (0.3, 0.32, 0.2), uf, "metal", "xXyYzZ")  # axle box
                g.lathe((ax, ya, s * (RAIL_Z + 0.33)), (0, 0, s), [(0.11, 0), (0.11, 0.03), (0.0, 0.04)], "black", 0,
                        "metal", sides=8, caps=False)
                sh = -1 if ax > bx else 1  # brake shoe on the inner side of the wheel
                qbox(g, (ax + sh * (wr + 0.04), ya, s * RAIL_Z), (0.07, 0.34, 0.1), "rust", "metal", "xXyYzZ")
            g.tube((ax, ya, -RAIL_Z + 0.05), (ax, ya, RAIL_Z - 0.05), 0.075, 0.075, "iron", 0, "metal", sides=6,
                   caps=False)
            sh = -1 if ax > bx else 1
            beam(g, (ax + sh * (wr + 0.09), ya, -RAIL_Z), (ax + sh * (wr + 0.09), ya, RAIL_Z), 0.08, 0.08, uf, "metal")
        for s in (-1, 1):  # cast side frames with spring nests
            z = s * (RAIL_Z + 0.25)
            for a, b in (((bx - 1.25, 0.98), (bx + 1.25, 0.98)), ((bx - 1.25, 0.98), (bx - 0.92, 0.55)),
                         ((bx + 1.25, 0.98), (bx + 0.92, 0.55)), ((bx - 0.92, 0.55), (bx - 0.42, 0.4)),
                         ((bx + 0.92, 0.55), (bx + 0.42, 0.4)), ((bx - 0.42, 0.4), (bx + 0.42, 0.4)),
                         ((bx - 0.42, 0.4), (bx - 0.42, 0.98)), ((bx + 0.42, 0.4), (bx + 0.42, 0.98))):
                beam(g, (a[0], a[1], z), (b[0], b[1], z), 0.12, 0.12, uf, "metal", up=(0, 0, 1))
            for dx in (-0.14, 0.14):
                g.lathe((bx + dx, 0.46, z), (0, 1, 0), [(0.07, 0.0), (0.085, 0.06), (0.07, 0.12), (0.085, 0.18),
                                                        (0.07, 0.24)], "rust", 0, "metal", sides=6, caps=False,
                        smooth=False)
        beam(g, (bx, 0.78, -1.15), (bx, 0.78, 1.15), 0.34, 0.22, uf, "metal", up=(1, 0, 0))  # bolster
        g.tube((bx, 0.9, 0), (bx, 1.1, 0), 0.25, 0.25, uf, 0, "metal", sides=8)  # centre plate
    # underframe
    yf = 1.42  # floor
    for z in (-1.42, 1.42):
        qbox(g, (0, yf - 0.16, z), (9.1, 0.32, 0.1), uf, "metal", "yYzZ")
    qbox(g, (0, yf - 0.2, 0), (9.1, 0.36, 0.3), uf, "metal", "yzZ")
    for x in (-3.4, 3.4, -1.2, 1.2):
        qbox(g, (x, yf - 0.12, 0), (0.18, 0.24, 2.8), uf, "metal", "yxX")
    g.tube((-1.6, 0.98, 0.5), (0.4, 0.98, 0.5), 0.22, 0.22, uf, 0, "metal", sides=10, smooth=True)  # reservoir
    g.tube((0.8, 0.98, -0.5), (1.5, 0.98, -0.5), 0.15, 0.15, uf, 0, "metal", sides=8, smooth=True)  # brake cylinder
    for z in (-0.3, 0.3):
        g.tube((-3.0, 1.0, z), (3.0, 1.0, z), 0.02, 0.02, "iron", 0, "metal", sides=4, caps=False)
    for sx in (-1, 1):
        x = sx * 4.6
        qbox(g, (x, 1.25, 0), (0.2, 0.42, 2.92), uf, "metal", "xXyYzZ")  # headstock
        for z in (-0.875, 0.875):  # side buffers
            qbox(g, (sx * 4.71, 1.25, z), (0.03, 0.38, 0.38), uf, "metal", "xXyYzZ")
            g.tube((sx * 4.72, 1.25, z), (sx * 4.87, 1.25, z), 0.14, 0.13, uf, 0, "metal", sides=10, smooth=True)
            g.tube((sx * 4.87, 1.25, z), (sx * 4.96, 1.25, z), 0.095, 0.095, "steel", 0, "metal", sides=8, smooth=True)
            g.tube((sx * 4.96, 1.25, z), (sx * 5.0, 1.25, z), 0.2, 0.2, "iron", 0, "metal", sides=12, scale_u=0.8)
        # draw hook and a hanging screw coupling
        qbox(g, (sx * 4.84, 1.25, 0), (0.28, 0.14, 0.07), "iron", "metal", "xXyYzZ")
        g.tube((sx * 4.97, 1.25, 0), (sx * 5.02, 1.33, 0), 0.03, 0.025, "iron", 0, "metal", sides=4)
        for z in (-0.06, 0.06):
            beam(g, (sx * 4.9, 1.22, z), (sx * 4.98, 0.95, z), 0.03, 0.03, "iron", "metal")
        g.tube((sx * 4.98, 0.95, -0.1), (sx * 4.98, 0.95, 0.1), 0.035, 0.035, "iron", 0, "metal", sides=6)
        beam(g, (sx * 4.98, 0.95, 0), (sx * 4.95, 0.72, 0), 0.05, 0.03, "iron", "metal")
        curve_tube(g, [(sx * 4.66, 1.05, 0.32), (sx * 4.85, 0.98, 0.34), (sx * 4.95, 0.82, 0.36)], 0.03, "rubber",
                   sides=5)
        g.tube((sx * 4.95, 0.82, 0.36), (sx * 4.95, 0.74, 0.36), 0.045, 0.04, "iron", 0, "metal", sides=6)
        for z in (-1.3, 1.3):  # shunter's steps and grab handles
            curve_tube(g, [(sx * 4.42, 1.05, z), (sx * 4.42, 0.6, z), (sx * 4.42, 0.6, z + (0.25 if z < 0 else -0.25)),
                           (sx * 4.42, 1.05, z + (0.25 if z < 0 else -0.25))], 0.018, "iron", sides=4, smooth=False)
    # body: sides, ends, top rail, stanchions, braces, doors
    yt = 3.3
    hb = yt - yf
    for s in (-1, 1):
        qbox(g, (0, (yf + yt) / 2, s * 1.45), (8.9, hb, 0.03), body, "metal", "zZ")
        qbox(g, (s * 4.45, (yf + yt) / 2, 0), (0.03, hb, 2.93), body, "metal", "xX")
    for s in (-1, 1):
        qbox(g, (0, yt - 0.04, s * 1.47), (9.0, 0.1, 0.1), dk, "metal", "xXyYzZ")
        qbox(g, (s * 4.47, yt - 0.04, 0), (0.1, 0.1, 3.0), dk, "metal", "xXyYzZ")
    st = [-4.32, -3.15, -2.0, -0.98, 0.98, 2.0, 3.15, 4.32]
    for s in (-1, 1):
        with frame(g, (0, 0, s * 1.465), (s, 0, 0), (0, 0, s)):
            for x in st:
                qbox(g, (s * x, (yf + yt) / 2 - 0.03, 0.04), (0.13, hb - 0.08, 0.08), dk, "metal", "ZxXy")
                rivets(g, [(s * x, yf + 0.15, 0.081), (s * x, yt - 0.25, 0.081), (s * x, (yf + yt) / 2, 0.081)],
                       (0, 0, 1), dk, 0.022)
            for a, b in ((-4.32, -3.15), (4.32, 3.15)):  # diagonal braces near the ends
                beam(g, (s * a, yf + 0.15, 0.03), (s * b, yt - 0.2, 0.03), 0.1, 0.05, dk, "metal", up=(0, 0, 1),
                     faces="xXzZ")
            for k in range(-9, 10):
                rivets(g, [(k * 0.46, yt - 0.04, 0.051), (k * 0.46, yf + 0.03, 0.02)], (0, 0, 1), dk, 0.018)
            # doors
            for x0, x1 in ((-0.92, 0.0), (0.0, 0.92)):
                for yy in (yf + 0.1, (yf + yt) / 2, yt - 0.25):
                    qbox(g, ((x0 + x1) / 2, yy, 0.02), (x1 - x0 - 0.06, 0.08, 0.04), dk, "metal", "ZyY")
                for hy in (yf + 0.4, yt - 0.5):  # hinges
                    qbox(g, (x0 + 0.08 if x0 < 0 else x1 - 0.08, hy, 0.05), (0.2, 0.06, 0.05), "iron", "metal",
                         "ZyYxX")
            qbox(g, (0, (yf + yt) / 2, 0.025), (0.02, hb - 0.1, 0.01), "black", "metal", "Z")
            beam(g, (-0.6, yf + 0.55, 0.07), (0.6, yf + 0.55, 0.07), 0.05, 0.05, "iron", "metal")
            # data panel and stencilled lettering
            qbox(g, (-2.55, yf + 0.55, 0.012), (0.9, 0.5, 0.004), "black", "metal", "Z")
            sign_text(g, rng, -2.55, yf + 0.66, 0.014, 0.75, 0.1, "white", 6)
            sign_text(g, rng, -2.55, yf + 0.44, 0.014, 0.6, 0.08, "white", 5)
            sign_text(g, rng, 2.6, yt - 0.55, 0.012, 1.4, 0.22, "white", 5)
            for _ in range(5):  # rust and scuffs
                x = rng.uniform(-4.2, 4.2)
                y = rng.uniform(yf + 0.1, yt - 0.6)
                w_, h_ = rng.uniform(0.15, 0.6), rng.uniform(0.15, 0.6)
                quad(g, [(x, y, 0.004), (x + w_, y, 0.004), (x + w_ * 0.8, y + h_, 0.004), (x + 0.1, y + h_, 0.004)],
                     rng.choice(["rust", "rust", "brown_dark"]), "metal")
    for sx in (-1, 1):  # end stanchions
        for z in (-0.75, 0.0, 0.75):
            qbox(g, (sx * 4.49, (yf + yt) / 2, z), (0.08, hb - 0.08, 0.13), dk, "metal", "xXzZy" if sx > 0 else "xXzZy")
    for k in range(1, 7):  # end ladder (-x)
        y = yf + 0.05 + k * 0.28
        g.tube((-4.56, y, 1.0), (-4.56, y, 1.38), 0.014, 0.014, "iron", 0, "metal", sides=4, caps=False)
    for z in (1.0, 1.38):
        beam(g, (-4.47, yf + 0.25, z), (-4.56, yf + 0.25, z), 0.03, 0.03, "iron", "metal")
        beam(g, (-4.47, yt - 0.2, z), (-4.56, yt - 0.2, z), 0.03, 0.03, "iron", "metal")
    handwheel(g, (4.62, 2.75, -0.75), (1, 0, 0), 0.26, "iron", spokes=4)  # hand brake
    g.tube((4.56, 2.75, -0.75), (4.56, 1.5, -0.75), 0.025, 0.025, "iron", 0, "metal", sides=4)
    g.rbox((4.56, 1.55, -0.75), (0.14, 0.22, 0.2), uf, 0, "metal", bevel=0.02)
    # coal load: lumpy heaps from the loading chute, below the rim at the edges
    nx, nz = 16, 6
    x0, x1, z0, z1 = -4.43, 4.43, -1.43, 1.43

    def hc(x, z):
        h = 0.0
        for cx, hh in ((-2.9, 0.62), (0.1, 0.72), (2.9, 0.6)):
            d = math.sqrt(((x - cx) / 2.0) ** 2 + (z / 1.75) ** 2)
            h = max(h, hh * max(0.0, 1 - d * d))
        return yt - 0.17 + h
    P = [[v3(x0 + (x1 - x0) * i / nx, hc(x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz)
             + (rng.uniform(-0.05, 0.05) if 0 < i < nx and 0 < j < nz else 0.0), z0 + (z1 - z0) * j / nz)
          for j in range(nz + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(nz):
            a, b, c, d = P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]
            for tri in ((a, b, c), (a, c, d)):
                g._oriented(list(tri), v3(0, 1, 0), rng.choice(["black", "charcoal", "black", "tire"]), 0, "stone")
    for _ in range(14):
        x, z = rng.uniform(-4.0, 4.0), rng.uniform(-1.2, 1.2)
        rock(g, (x, hc(x, z) + 0.02, z), rng.uniform(0.08, 0.16), rng.choice(["black", "charcoal", "tire"]), rng,
             flat=0.7, segs=5, rings=2)
    write_static(os.path.join(OUT, "rail_wagon.glb"), g)
    collide("rail_wagon", ((0, 1.9, 0), (10, 3.8, 3)))


def coal_pile():
    """Heap of coal and coke, 7 x 6 m, 2.6 m high: a rounded mound with a second shoulder, covered and ringed by
    lumps of coal and grey coke rolled down to the foot, and a shovel stuck in it."""
    g = Geo()
    rng = random.Random(107)
    nr, ns = 11, 28
    cx0 = -0.15

    def shape(rho, th):
        k = 1 + 0.09 * math.sin(2 * th + 1.0) + 0.06 * math.sin(3 * th + 0.4)
        x, z = 3.4 * min(1.0, rho * k) * math.cos(th) + cx0, 2.9 * min(1.0, rho * k) * math.sin(th)
        h = 2.45 * max(0.0, 1 - rho ** 1.6) * (1 - 0.16 * max(0.0, math.cos(th - 2.2)) * rho)
        return x, h, z
    rings = []
    for i in range(nr + 1):
        ring = []
        for j in range(ns):
            th = 2 * math.pi * j / ns
            x, h, z = shape(i / nr, th)
            if 0 < i < nr:
                h += rng.uniform(-0.04, 0.05)
            ring.append(v3(x, max(0.0, h), z))
        rings.append(ring)
    rings[0] = [v3(cx0, 2.45, 0)] * ns
    loft(g, rings, "black", "stone", smooth=True, center=(cx0, -2.0, 0))
    for _ in range(150):  # lumps all over the heap and rolled down round the foot
        th = rng.uniform(0, 2 * math.pi)
        rho = min(1.15, abs(rng.gauss(0.0, 0.62)))
        x, h, z = shape(min(rho, 1.0), th)
        if rho > 1.0:
            x, z = cx0 + (x - cx0) * rho, z * rho
            h = 0.0
        r = rng.uniform(0.06, 0.15) if rho < 1.0 else rng.uniform(0.04, 0.12)
        col = rng.choice(["black", "black", "charcoal", "rubber", "gunmetal" if rng.random() < 0.3 else "black"])
        rock(g, (x, h + r * 0.2, z), r, col, rng, flat=0.75, segs=5, rings=2)
    # shovel stuck in the heap
    p = v3(1.1, 1.45, 0.8)
    d = normalize(v3(0.35, 1.0, 0.25))
    g.tube(p, p + d * 1.15, 0.02, 0.02, "wood", 0, "cloth", sides=5)
    g.tube(p + d * 1.15, p + d * 1.27, 0.022, 0.022, "black", 0, "metal", sides=5)
    g.box(p - d * 0.12, (0.24, 0.3, 0.015), "steel_dark", 0, "metal", rot=rot_between((0, 1, 0), d) @ euler_deg(0, 30, 0))
    write_static(os.path.join(OUT, "coal_pile.glb"), g)
    collide("coal_pile", ((0, 0.8, 0), (6, 1.6, 5)))


def steel_beams():
    """Stack of rolled steel I-beams on timber bearers and spacers (6 x 2 x 1.2 m): three layers, mill-scale and
    rust, painted ends and chalk marks."""
    g = Geo()
    rng = random.Random(108)
    y = 0.0
    for x in (-2.3, 0.05, 2.35):
        qbox(g, (x, 0.07, 0), (0.2, 0.14, 2.0), "wood_dark", "cloth", "YxXzZ")
    y = 0.14
    layers = [(-0.8, -0.4, 0.0, 0.4, 0.8), (-0.8, -0.4, 0.0, 0.4, 0.8), (-0.6, -0.2, 0.2, 0.6)]
    for li, zs in enumerate(layers):
        for z in zs:
            L = rng.uniform(5.75, 6.0)
            dx = rng.uniform(-3.0 + L / 2, 3.0 - L / 2)
            col = rng.choice(["rust", "rust", "iron", "steel_dark", "brown_dark"])
            ibeam(g, (dx - L / 2, y + 0.15, z), (dx + L / 2, y + 0.15, z), 0.3, 0.16, 0.022, 0.012, col, (0, 1, 0))
            pc = rng.choice(["yellow", "white", "red", "dark_green"])
            for sx in (-1, 1):  # painted ends: web and flanges
                xe = dx + sx * (L / 2 + 0.002)
                for y0_, y1_, hw in ((0.0, 0.022, 0.08), (0.278, 0.3, 0.08), (0.022, 0.278, 0.007)):
                    g._oriented([v3(xe, y + y0_, z - hw), v3(xe, y + y0_, z + hw), v3(xe, y + y1_, z + hw),
                                 v3(xe, y + y1_, z - hw)], v3(sx, 0, 0), pc, 0, "metal")
            if z == zs[-1] or z == zs[0]:  # chalk marks on the outer webs
                sz = 1 if z == zs[-1] else -1
                with frame(g, (dx, y, z + sz * 0.0065), (sz, 0, 0), (0, 0, sz)):
                    sign_text(g, rng, rng.uniform(-1.5, 1.5), 0.15, 0.0, 0.5, 0.09, "white", 4)
        y += 0.3
        if li < 2:
            for x in (-2.3, 0.05, 2.35):
                qbox(g, (x + rng.uniform(-0.1, 0.1), y + 0.04, 0), (0.12, 0.08, 1.9), "wood", "cloth", "YyxXzZ")
            y += 0.08
    write_static(os.path.join(OUT, "steel_beams.glb"), g)
    collide("steel_beams", ((0, 0.6, 0), (6, 1.2, 2)))


def deck_ring(g, c, r0, r1, t, a0=0.0, a1=360.0, segs=28, col="steel_dark", gaps=()):
    """Flat ring-sector deck (gallery floor) at height c.y, angles in degrees (x towards z), thickness t;
    sectors inside `gaps` [(a0, a1), ...] are left open. Returns the outer-edge polylines (for railings)."""
    c = v3(c)
    P = lambda r, a, y=0.0: c + v3(math.cos(math.radians(a)) * r, y, math.sin(math.radians(a)) * r)
    runs, cur = [], []
    for i in range(segs):
        A, B = a0 + (a1 - a0) * i / segs, a0 + (a1 - a0) * (i + 1) / segs
        m = (A + B) / 2
        if any(g0 <= m % 360 <= g1 for g0, g1 in gaps):
            if cur:
                runs.append(cur)
                cur = []
            continue
        g._oriented([P(r0, A), P(r1, A), P(r1, B), P(r0, B)], v3(0, 1, 0), col, 0, "metal")
        g._oriented([P(r0, A, -t), P(r1, A, -t), P(r1, B, -t), P(r0, B, -t)], v3(0, -1, 0), col, 0, "metal")
        g._oriented([P(r1, A), P(r1, B), P(r1, B, -t), P(r1, A, -t)], P(1, m) - c, col, 0, "metal")
        if not cur:
            cur = [P(r1 - 0.05, A)]
        cur.append(P(r1 - 0.05, B))
    if cur:
        runs.append(cur)
    return runs


@tessellation(0.08, 20)
def blast_furnace():
    """The foundry's blast furnace (~26 m to the bleeder stack, within 14 x 14 m): a riveted round shell
    (hearth with cooling hoops, bosh, mantle ring on columns, tapering stack, top cone), a bustle pipe with
    tuyere downlegs, the hot-blast main, four gas uptakes joined into a downcomer to the dust catcher, a
    bleeder stack, a gallery and a top platform with railings and a caged ladder, the skip-hoist incline with
    its trestle, skip car and head sheaves, the charging hopper, and a cast house (lean-to shed over the
    sand-covered cast floor) with the tap hole, the iron runner pouring into a ladle, a slag runner into a slag
    pot, mud gun and tap-hole drill. Molten iron / slag / tap hole are the emissive node "glow"."""
    g = Geo()
    gl = Geo()
    rng = random.Random(103)
    yc = 2.5  # cast floor
    # --- cast floor: round base and the front platform (sand on top), ladder up the right side
    g.lathe((0, 0, 0), (0, 1, 0), [(4.8, 0.0), (4.8, yc), (3.0, yc)], "concrete", 0, "stone", sides=24, caps=False,
            colors=["concrete", "sandbag_dark"])
    sbox(g, (0, yc / 2, 2.5), (10.4, yc, 5.0), "concrete", "stone", "xXZ")
    quad(g, [(-5.2, yc + 0.005, 5.0), (5.2, yc + 0.005, 5.0), (5.2, yc + 0.005, 0.0), (-5.2, yc + 0.005, 0.0)],
         "sandbag_dark", "stone")
    for k in range(4):  # damp / burnt patches in the sand
        x, z = rng.uniform(-4.0, 4.0), rng.uniform(0.5, 4.6)
        if abs(x) < 0.6:
            continue
        w_, d_ = rng.uniform(0.6, 1.5), rng.uniform(0.4, 1.0)
        quad(g, [(x, yc + 0.008, z + d_), (x + w_, yc + 0.008, z + d_), (x + w_ * 0.8, yc + 0.008, z),
                 (x + 0.1, yc + 0.008, z)], rng.choice(["sandbag", "charcoal", "brown_dark"]), "stone")
    railing(g, [(-5.15, yc, 0.4), (-5.15, yc, 4.95), (-0.6, yc, 4.95)], col="yellow")
    railing(g, [(0.6, yc, 4.95), (2.4, yc, 4.95)], col="yellow")
    railing(g, [(3.6, yc, 4.95), (5.15, yc, 4.95), (5.15, yc, 2.4)], col="yellow")
    ladder(g, 5.2, 1.4, 0.0, yc + 1.0, (1, 0, 0), col="steel_dark", standoff=0.15)
    # --- furnace shell
    sh = [(3.02, yc), (3.02, 6.0), (3.7, 8.5), (3.66, 9.0), (3.5, 10.6), (3.34, 12.2), (3.18, 13.8), (3.02, 15.4),
          (2.86, 17.0), (2.7, 18.6), (2.5, 20.0), (1.5, 21.4), (1.25, 21.45)]
    cols = ["gunmetal", "iron", "iron", "iron", "gunmetal", "iron", "iron", "iron", "gunmetal", "iron", "iron", "iron"]
    g.lathe((0, 0, 0), (0, 1, 0), [(r, y) for r, y in sh], "iron", 0, "metal", sides=24, caps=False, crease=25,
            colors=cols)

    def rad(y):
        for (r0, y0), (r1, y1) in zip(sh, sh[1:]):
            if y0 <= y <= y1 and y1 > y0:
                return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
        return sh[-1][0]
    for y in np.arange(yc + 0.35, 6.0, 0.45):  # hearth cooling hoops
        g.lathe((0, y, 0), (0, 1, 0), [(3.05, 0), (3.05, 0.1)], "steel_dark", 0, "metal", sides=24, caps=False)
    for r, y in sh[3:11]:  # riveted plate seams
        g.lathe((0, y - 0.05, 0), (0, 1, 0), [(r + 0.025, 0), (r + 0.025, 0.1)], "steel_dark", 0, "metal", sides=24,
                caps=False)
    for th in (20, 80, 140, 200, 260, 320):  # vertical rivet seams
        a = math.radians(th)
        n = v3(math.cos(a), 0, math.sin(a))
        rivets(g, [n * (rad(y) + 0.005) + v3(0, y, 0) for y in np.arange(9.3, 19.8, 0.42)], n, "steel_dark", 0.03)
    for _ in range(16):  # rust runs down the stack
        th = rng.uniform(0, 2 * math.pi)
        y0 = rng.uniform(10, 18)
        hh = rng.uniform(1.5, 3.5)
        dw = rng.uniform(0.04, 0.12)
        n0, n1 = v3(math.cos(th), 0, math.sin(th)), v3(math.cos(th + dw), 0, math.sin(th + dw))
        nm = normalize(n0 + n1)
        g._oriented([nm * (rad(y0 - hh) + 0.03) + v3(0, y0 - hh, 0), n1 * (rad(y0) + 0.03) + v3(0, y0, 0),
                     n0 * (rad(y0) + 0.03) + v3(0, y0, 0)], nm, "rust", 0, "metal")
    # mantle ring on six columns
    g.lathe((0, 8.5, 0), (0, 1, 0), [(3.55, 0.0), (4.45, 0.0), (4.45, 0.5), (3.6, 0.5)], "steel_dark", 0, "metal",
            sides=24, caps=False, smooth=False)
    for th in (0, 50, 130, 180, 230, 310):
        a = math.radians(th)
        p = v3(math.cos(a) * 4.2, 0, math.sin(a) * 4.2)
        up = v3(math.cos(a), 0, math.sin(a))
        ibeam(g, p + v3(0, yc, 0), p + v3(0, 9.25, 0), 0.32, 0.3, 0.025, 0.015, "gunmetal", up)
        qbox(g, p + v3(0, yc + 0.05, 0), (0.55, 0.1, 0.55), "steel_dark", "metal", "YxXzZ")
    # bustle pipe on hangers, tuyere downlegs and blowpipes
    yb, Rb = 8.2, 5.0
    torus(g, (0, yb, 0), (0, 1, 0), Rb, 0.45, "brown_dark", seg=28, sides=8)
    for th in (25, 65, 115, 155, 205, 245, 295, 335):
        if th in (65, 115):
            th = 40 if th == 65 else 140
        a = math.radians(th)
        n = v3(math.cos(a), 0, math.sin(a))
        pipe_run(g, [n * Rb + v3(0, yb - 0.3, 0), n * Rb + v3(0, 6.5, 0), n * 3.1 + v3(0, 5.45, 0)], 0.15, "iron",
                 bend=0.5, sides=6)
        g.tube(n * 4.6 + v3(0, 5.9, 0), n * 4.6 + v3(0, 5.9, 0) + v3(0, 0.25, 0), 0.19, 0.19, "steel_dark", 0, "metal",
               sides=6)  # tuyere stock flange
        g.tube(n * 3.0 + v3(0, 5.42, 0), n * 3.18 + v3(0, 5.47, 0), 0.22, 0.22, "steel_dark", 0, "metal", sides=6)
        quad(gl, [n * 3.185 + v3(0, 5.47, 0) + np.cross(n, v3(0, 1, 0)) * 0.05 + v3(0, -0.05, 0),
                  n * 3.185 + v3(0, 5.47, 0) - np.cross(n, v3(0, 1, 0)) * 0.05 + v3(0, -0.05, 0),
                  n * 3.185 + v3(0, 5.47, 0) - np.cross(n, v3(0, 1, 0)) * 0.05 + v3(0, 0.05, 0),
                  n * 3.185 + v3(0, 5.47, 0) + np.cross(n, v3(0, 1, 0)) * 0.05 + v3(0, 0.05, 0)], "glow_white", "glow",
             double=True)  # peep sight
    for th in range(0, 360, 45):
        a = math.radians(th + 22.5)
        n = v3(math.cos(a), 0, math.sin(a))
        g.tube(n * Rb + v3(0, yb + 0.4, 0), n * Rb + v3(0, 9.18, 0), 0.03, 0.03, "steel_dark", 0, "metal", sides=4)
    # hot-blast main from the bustle pipe, down into its foundation, with the hot-blast valve
    a = math.radians(200)
    n = v3(math.cos(a), 0, math.sin(a))
    pipe_run(g, [n * (Rb + 0.3) + v3(0, yb, 0), n * 6.5 + v3(0, yb, 0), n * 6.5 + v3(0, 0.6, 0)], 0.55, "rust", bend=1.0,
             sides=12)
    g.rbox(n * 6.5 + v3(0, 0.35, 0), (1.6, 0.7, 1.6), "concrete", 0, "stone", bevel=0.05)
    g.rbox(n * 6.5 + v3(0, 4.2, 0), (1.5, 0.9, 1.5), "steel_dark", 0, "metal", bevel=0.06)
    g.tube(n * 6.5 + v3(0, 4.65, 0), n * 6.5 + v3(0, 5.6, 0), 0.08, 0.08, "steel", 0, "metal", sides=5)
    handwheel(g, n * 6.5 + v3(0, 5.6, 0), (0, 1, 0), 0.4, "red_dark", spokes=4)
    for y in (2.0, 6.5):
        flange(g, n * 6.5 + v3(0, y, 0), (0, 1, 0), 0.75, t=0.1, sides=12)
    # gallery on the mantle (open where the skip bridge passes), radial brackets
    for run in deck_ring(g, (0, 9.3, 0), 3.72, 5.3, 0.12, gaps=((208, 242),)):
        railing(g, run, col="yellow", post_step=1.4)
    for th in range(0, 360, 30):
        if 208 <= th <= 242:
            continue
        a = math.radians(th)
        n = v3(math.cos(a), 0, math.sin(a))
        beam(g, n * 3.66 + v3(0, 9.1, 0), n * 5.25 + v3(0, 9.1, 0), 0.12, 0.16, "steel_dark", "metal", up=(0, 1, 0))
    # top platform (open for the skip bridge and the downcomer), knee braces, caged ladder from the gallery
    yt = 21.4
    for run in deck_ring(g, (0, yt, 0), 1.45, 4.1, 0.12, gaps=((205, 248), (298, 338))):
        railing(g, run, col="yellow", post_step=1.4)
    for th in range(15, 360, 45):
        a = math.radians(th)
        n = v3(math.cos(a), 0, math.sin(a))
        beam(g, n * 2.6 + v3(0, 19.2, 0), n * 3.9 + v3(0, yt - 0.14, 0), 0.1, 0.1, "steel_dark", "metal")
        beam(g, n * 1.6 + v3(0, yt - 0.14, 0), n * 4.05 + v3(0, yt - 0.14, 0), 0.1, 0.14, "steel_dark", "metal",
             up=(0, 1, 0))
    a = math.radians(160)
    n = v3(math.cos(a), 0, math.sin(a))
    lp = n * 3.66
    ladder(g, lp[0], lp[2], 9.3, yt + 1.0, n, cage_from=11.6, standoff=0.25)
    # top: gas-seal housing and the receiving hopper
    g.lathe((0, yt, 0), (0, 1, 0), [(1.3, 0.0), (1.3, 1.1), (1.38, 1.15), (0.85, 1.2), (1.75, 2.2), (1.8, 2.3),
                                    (1.7, 2.3), (0.4, 1.5)], "steel_dark", 0, "metal", sides=14, caps=False, crease=40,
            colors=["steel_dark", "iron", "iron", "rust", "iron", "iron", "black"])
    for k in range(4):
        a = math.radians(45 + 90 * k)
        n = v3(math.cos(a), 0, math.sin(a))
        g.tube(n * 1.3 + v3(0, yt + 0.5, 0), n * 1.9 + v3(0, yt + 0.5, 0), 0.08, 0.08, "steel_dark", 0, "metal",
               sides=5)  # bell rod beams
    # uptakes, crossovers, bleeders and the downcomer to the dust catcher
    R_u, r_u = 1.95, 0.42
    J1, J2 = v3(0.97, 24.6, -0.97), v3(-0.97, 24.6, 0.97)
    for th, J in ((0, J1), (270, J1), (90, J2), (180, J2)):
        a = math.radians(th)
        n = v3(math.cos(a), 0, math.sin(a))
        pipe_run(g, [n * R_u + v3(0, 20.3, 0), n * R_u + v3(0, 23.9, 0), J], r_u, "iron", bend=0.9, sides=10)
        flange(g, n * R_u + v3(0, 22.4, 0), (0, 1, 0), r_u * 1.25, t=0.08, sides=10)
    for J in (J1, J2):
        g.sphere(J, 0.55, "iron", 0, "metal", rings=4, segs=10, smooth=True)
    g.tube(J1, J1 + v3(0, 0.9, 0), 0.3, 0.3, "steel_dark", 0, "metal", sides=8)  # bleeder valve
    g.lathe(J1 + v3(0, 0.9, 0), (0, 1, 0), [(0.45, 0), (0.45, 0.1), (0.2, 0.35), (0.0, 0.4)], "steel_dark", 0, "metal",
            sides=8, caps=True)
    g.tube(J2, J2 + v3(0, 2.0, 0), 0.32, 0.28, "iron", 0, "metal", sides=10, smooth=True)  # bleeder stack
    g.lathe(J2 + v3(0, 2.0, 0), (0, 1, 0), [(0.36, 0), (0.36, 0.12), (0.0, 0.14)], "black", 0, "metal", sides=10)
    DC = v3(5.0, 0, -5.0)
    D = DC + v3(0, 13.7, 0)
    dcd = normalize(D - J1)
    g.tube(J1, D, 0.6, 0.6, "iron", 0, "metal", sides=12, smooth=True, caps=False)
    for t in (0.25, 0.55, 0.85):
        p = J1 + (D - J1) * t
        g.tube(p - dcd * 0.08, p + dcd * 0.08, 0.68, 0.68, "steel_dark", 0, "metal", sides=12)
    # dust catcher on four legs with a ring girder, discharge valve, clean-gas pipe down to the ground
    g.lathe(DC, (0, 1, 0), [(0.3, 3.6), (0.35, 4.0), (1.6, 7.0), (1.6, 12.0), (0.75, 13.5), (0.7, 13.75), (0.0, 13.8)],
            "steel_dark", 0, "metal", sides=16, caps=True, crease=30,
            colors=["black", "rust", "steel_dark", "rust", "iron", "iron"])
    for y in (8.2, 9.8, 11.2):
        g.lathe(DC + v3(0, y, 0), (0, 1, 0), [(1.63, 0), (1.63, 0.1)], "iron", 0, "metal", sides=16, caps=False)
    g.lathe(DC + v3(0, 6.8, 0), (0, 1, 0), [(1.55, 0), (1.8, 0.0), (1.8, 0.35), (1.55, 0.35)], "gunmetal", 0, "metal",
            sides=16, caps=False, smooth=False)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p = DC + v3(math.cos(a) * 1.55, 0, math.sin(a) * 1.55)
        ibeam(g, p, p + v3(0, 7.15, 0), 0.26, 0.24, 0.02, 0.012, "gunmetal", v3(math.cos(a), 0, math.sin(a)))
        sbox(g, p + v3(0, 0.15, 0), (0.6, 0.3, 0.6), "concrete", "stone", "YxXzZ")
    g.box(DC + v3(0, 3.35, 0), (0.6, 0.5, 0.6), "black", 0, "metal")
    handwheel(g, DC + v3(0.45, 3.35, 0), (1, 0, 0), 0.22, "red_dark")
    pipe_run(g, [DC + v3(0, 9.6, 1.45), DC + v3(0, 9.6, 2.0), DC + v3(0, 0.5, 2.0)], 0.38, "iron", bend=0.8,
             sides=10)
    g.rbox(DC + v3(0, 0.3, 2.0), (1.1, 0.6, 1.1), "concrete", 0, "stone", bevel=0.04)
    # --- skip-hoist incline: two trussed girders with rails, a trestle, the skip car and the head sheaves
    B0, T = v3(-5.9, 0.3, -5.9), v3(-1.15, 23.5, -1.15)
    d = normalize(T - B0)
    s = normalize(np.cross(v3(0, 1, 0), d))
    nb = normalize(np.cross(s, d))
    if np.dot(nb, v3(-1, 0, -1)) < 0:
        nb = -nb
    L = float(np.linalg.norm(T - B0))
    hw = 0.8
    npan = 12
    for sg in (-1, 1):
        top0, top1 = B0 + s * sg * hw, T + s * sg * hw
        bot0, bot1 = top0 + nb * 1.0, top1 + nb * 1.0
        beam(g, top0, top1, 0.2, 0.22, "steel_dark", "metal", up=-nb)
        beam(g, bot0 + d * 1.0, bot1 - d * 0.6, 0.16, 0.16, "steel_dark", "metal", up=-nb)
        for k in range(npan):
            p0 = top0 + d * L * k / npan
            p1 = top0 + d * L * (k + 1) / npan
            q0 = p0 + nb * 1.0
            q1 = p1 + nb * 1.0
            if k:
                beam(g, p0, q0, 0.1, 0.1, "steel_dark", "metal", up=d, faces="xXzZ")
            beam(g, p0 if k % 2 else q0, q1 if k % 2 else p1, 0.09, 0.09, "steel_dark", "metal", up=s, faces="xXzZ")
    for k in range(npan + 1):  # cross ties and the skip rails
        p = B0 + d * L * k / npan
        beam(g, p - s * hw, p + s * hw, 0.12, 0.14, "steel_dark", "metal", up=-nb)
    for sg in (-1, 1):
        beam(g, B0 + s * sg * 0.45 - nb * 0.12, T + s * sg * 0.45 - nb * 0.12, 0.07, 0.1, "steel", "metal", up=-nb)
    Pm = B0 + (T - B0) * 0.4
    for sg in (-1, 1):  # trestle under the incline
        top = Pm + s * sg * hw + nb * 1.0
        foot = v3(top[0], 0.0, top[2]) + nb * v3(1, 0, 1) * 0.6
        ibeam(g, foot, top, 0.24, 0.22, 0.02, 0.012, "gunmetal", s)
        sbox(g, foot + v3(0, 0.15, 0), (0.6, 0.3, 0.6), "concrete", "stone", "YxXzZ")
    f0 = v3(Pm[0], 0, Pm[2]) + nb * v3(1, 0, 1) * 0.6
    for y0, y1 in ((0.6, 4.5), (4.5, 8.4)):
        for sg in (-1, 1):
            beam(g, f0 + s * sg * hw + v3(0, y0, 0), f0 - s * sg * hw + v3(0, y1, 0), 0.08, 0.08, "steel_dark", "metal",
                 faces="xXzZ")
    g.rbox(B0 + v3(0, -0.05, 0), (2.0, 0.7, 2.0), "concrete", 0, "stone", bevel=0.05)  # skip pit
    quad(g, [B0 + v3(-0.75, 0.31, -0.75), B0 + v3(0.75, 0.31, -0.75), B0 + v3(0.75, 0.31, 0.75), B0 + v3(-0.75, 0.31, 0.75)][::-1],
         "black", "stone")
    Rs = np.column_stack([s, -nb, d])
    if np.linalg.det(Rs) < 0:
        Rs = np.column_stack([-s, -nb, d])
    sk = B0 + (T - B0) * 0.63 - nb * 0.75
    g.box(sk, (1.0, 1.05, 1.5), "rust", 0, "metal", rot=Rs, taper=(1.15, 1.2))
    g.box(sk - nb * 0.55, (1.18, 0.06, 1.82), "black", 0, "metal", rot=Rs)
    for sg in (-1, 1):
        for dd in (-0.5, 0.5):
            g.tube(sk + s * sg * 0.45 + d * dd + nb * 0.45, sk + s * sg * 0.6 + d * dd + nb * 0.45, 0.14, 0.14, "black",
                   0, "metal", sides=8)
    hd = T + v3(0, 1.7, 0)
    for sg in (-1, 1):  # head frame and sheaves
        beam(g, T + s * sg * hw, hd + s * sg * hw, 0.16, 0.16, "steel_dark", "metal")
        beam(g, T + s * sg * hw - d * 2.0, hd + s * sg * hw, 0.12, 0.12, "steel_dark", "metal")
    beam(g, hd - s * hw, hd + s * hw, 0.16, 0.16, "steel_dark", "metal")
    for sg in (-1, 1):
        g.lathe(hd - nb * 0.1 + s * sg * 0.3, s, [(0.0, -0.06), (0.5, -0.05), (0.55, -0.03), (0.5, 0.0), (0.55, 0.03),
                                                 (0.5, 0.05), (0.0, 0.06)], "rust", 0, "metal", sides=12, caps=False)
        g.tube(hd - nb * 0.1 + s * sg * 0.3 - nb * 0.5, sk - nb * 0.6 + s * sg * 0.3, 0.015, 0.015, "black", 0,
               "metal", sides=3, caps=False)
    # --- cast house: lean-to shed over the cast floor
    for sx in (-1, 1):
        ibeam(g, (sx * 5.2, yc, 3.8), (sx * 5.2, 7.05, 3.8), 0.26, 0.24, 0.02, 0.012, "gunmetal", (1, 0, 0))
        ibeam(g, (sx * 5.2, 0.0, 6.65), (sx * 5.2, 6.0, 6.65), 0.26, 0.24, 0.02, 0.012, "gunmetal", (1, 0, 0))
        sbox(g, (sx * 5.2, 0.15, 6.65), (0.6, 0.3, 0.6), "concrete", "stone", "YxXzZ")
        g._oriented([v3(sx * 5.33, 4.4, 3.6), v3(sx * 5.33, 4.4, 6.8), v3(sx * 5.33, 5.95, 6.8), v3(sx * 5.33, 7.0, 3.6)],
                    v3(sx, 0, 0), "iron", 0, "metal")
        g._oriented([v3(sx * 5.32, 4.4, 3.6), v3(sx * 5.32, 4.4, 6.8), v3(sx * 5.32, 5.95, 6.8), v3(sx * 5.32, 7.0, 3.6)],
                    v3(-sx, 0, 0), "rust", 0, "metal")
        for k in range(1, 7):  # corrugation lines
            zz = 3.6 + k * 0.5
            yt_ = 7.0 - (zz - 3.6) / 3.2 * 1.1
            qbox(g, (sx * 5.345, (4.4 + yt_) / 2, zz), (0.02, yt_ - 4.4, 0.04), "steel_dark", "metal", "X" if sx > 0 else "x")
    for x in (-5.2, -1.75, 1.75, 5.2):  # rafters and purlins
        beam(g, (x, 7.05, 3.55), (x, 6.0, 6.75), 0.14, 0.22, "steel_dark", "metal", up=(0, 1, 0))
    for zz in (4.4, 5.5, 6.6):
        yy = 7.05 - (zz - 3.55) / 3.2 * 1.1 - 0.14
        qbox(g, (0, yy, zz), (10.5, 0.14, 0.1), "steel_dark", "metal", "yzZ")
    sheet_rows(g, (-5.45, 7.18, 3.45), (5.45, 7.18, 3.45), (-5.45, 6.02, 6.9), 3, ["asbestos", "asbestos_dark"], rng,
               lift=0.04, patch_cols=("iron", "rust", "asbestos"), patches=4)
    for xx in (-5.45, 5.45):
        g._oriented([v3(xx, 7.18, 3.45), v3(xx, 6.02, 6.9), v3(xx, 5.9, 6.9), v3(xx, 7.05, 3.45)], v3(np.sign(xx), 0, 0),
                    "iron", 0, "metal")
    quad(g, [(-5.45, 6.02, 6.9), (5.45, 6.02, 6.9), (5.45, 5.8, 6.9), (-5.45, 5.8, 6.9)][::-1], "iron", "metal")
    # tap hole frame, runner kerbs, spout, ladle; slag notch, slag runner and pot; mud gun and drill
    qbox(g, (0, 3.0, 3.12), (1.0, 1.0, 0.3), "black", "metal", "ZxXyY")
    qbox(g, (0, 3.0, 3.28), (0.42, 0.42, 0.04), "charcoal", "metal", "ZxXyY")
    for sx in (-1, 1):
        sbox(g, (sx * 0.32, yc + 0.08, 4.1), (0.16, 0.16, 1.9), "brick_dark", "stone", "YxXZ")
    beam(g, (0, yc + 0.02, 4.95), (0, yc - 0.18, 5.5), 0.6, 0.12, "iron", "metal", up=(0, 1, 0))
    for sx in (-1, 1):
        beam(g, (sx * 0.3, yc + 0.1, 4.95), (sx * 0.3, yc - 0.1, 5.5), 0.06, 0.18, "iron", "metal", up=(0, 1, 0))
    LC = v3(0, 0, 5.8)
    g.lathe(LC, (0, 1, 0), [(0.0, 0.25), (0.7, 0.28), (0.82, 0.45), (0.95, 1.75), (1.02, 1.82), (1.02, 1.9),
                            (0.9, 1.88)], "iron", 0, "metal", sides=16, caps=False, crease=40,
            colors=["black", "iron", "rust", "iron", "iron", "black"])
    for sx in (-1, 1):
        g.tube(LC + v3(sx * 0.95, 1.45, 0), LC + v3(sx * 1.2, 1.45, 0), 0.12, 0.12, "black", 0, "metal", sides=8)
    for dz in (-0.55, 0.55):
        sbox(g, LC + v3(0, 0.13, dz), (1.6, 0.26, 0.35), "concrete_dark", "stone", "YxXzZ")
    a = math.radians(55)
    ns = v3(math.cos(a), 0, math.sin(a))
    qbox(g, ns * 3.1 + v3(0, 3.0, 0), (0.6, 0.6, 0.6), "black", "metal", rot=euler_deg(0, -55 + 90, 0))
    SP = v3(3.0, 0, 5.85)
    g.lathe(SP, (0, 1, 0), [(0.0, 0.2), (0.45, 0.22), (0.75, 1.25), (0.8, 1.32), (0.7, 1.3)], "black", 0, "metal",
            sides=12, caps=False, colors=["black", "iron", "black", "black"])
    for sx in (-1, 1):
        qbox(g, SP + v3(sx * 0.55, 0.1, 0), (0.25, 0.2, 1.2), "black", "metal", "YxXzZ")
    for p0, p1 in (((1.95, yc + 0.08, 2.75), (3.0, yc + 0.08, 4.95)),):
        for o in (-0.22, 0.22):
            beam(g, v3(p0) + v3(o, 0, -o * 0.5), v3(p1) + v3(o, 0, -o * 0.5), 0.12, 0.16, "brick_dark", "stone",
                 up=(0, 1, 0))
    beam(g, (3.0, yc + 0.0, 4.95), (3.0, yc - 0.2, 5.35), 0.45, 0.1, "iron", "metal", up=(0, 1, 0))
    g.tube((-1.6, yc, 4.0), (-1.6, yc + 0.9, 4.0), 0.12, 0.12, "steel_dark", 0, "metal", sides=6)  # mud gun
    beam(g, (-1.6, yc + 0.95, 4.0), (-0.9, yc + 0.85, 3.6), 0.12, 0.12, "steel_dark", "metal")
    g.tube((-1.15, yc + 0.7, 3.95), (-0.55, yc + 0.55, 3.4), 0.22, 0.2, "dark_green", 0, "metal", sides=8, smooth=True)
    g.tube((-0.55, yc + 0.55, 3.4), (-0.42, yc + 0.52, 3.3), 0.08, 0.06, "black", 0, "metal", sides=6)
    beam(g, (1.6, yc + 1.2, 4.6), (0.5, yc + 0.6, 3.4), 0.16, 0.2, "steel_dark", "metal")  # tap-hole drill
    g.rbox((1.4, yc + 1.15, 4.35), (0.4, 0.4, 0.55), "dark_green", 0, "metal", bevel=0.04, rot=euler_deg(0, 42, 0))
    g.tube((1.9, yc, 4.9), (1.9, yc + 1.25, 4.9), 0.1, 0.1, "steel_dark", 0, "metal", sides=6)
    # glow: tap hole, iron runner, the falling stream, the ladle; slag notch, slag runner, slag pot
    gl.lathe((0, 3.0, 3.3), (0, 0, 1), [(0.13, 0.0), (0.0, 0.02)], "glow_white", 0, "glow", sides=8, caps=True)
    quad(gl, [(-0.12, 2.92, 3.32), (0.12, 2.92, 3.32), (0.18, yc + 0.03, 3.45), (-0.18, yc + 0.03, 3.45)][::-1],
         "glow_orange", "glow")
    quad(gl, [(-0.24, yc + 0.03, 3.4), (0.24, yc + 0.03, 3.4), (0.24, yc + 0.03, 4.98), (-0.24, yc + 0.03, 4.98)][::-1],
         "glow_orange", "glow")
    quad(gl, [(-0.2, yc + 0.08, 4.96), (0.2, yc + 0.08, 4.96), (0.2, yc - 0.1, 5.48), (-0.2, yc - 0.1, 5.48)][::-1],
         "glow_orange", "glow")
    curve_tube(gl, [(0, yc - 0.12, 5.5), (0, yc - 0.3, 5.62), (0, yc - 0.55, 5.72), (0, 1.86, 5.8)], 0.1, "glow_orange",
               "glow", sides=6, r_end=0.07)
    gl.lathe(LC + v3(0, 1.8, 0), (0, 1, 0), [(0.9, 0.0), (0.0, 0.02)], "glow_orange", 0, "glow", sides=16, caps=False)
    gl.lathe(ns * 3.42 + v3(0, 3.0, 0), ns, [(0.12, 0.0), (0.0, 0.02)], "glow_red", 0, "glow", sides=8)
    quad(gl, [(1.8, yc + 0.04, 2.9), (2.15, yc + 0.04, 2.6), (3.2, yc + 0.04, 4.9), (2.8, yc + 0.04, 4.95)], "glow_red",
         "glow")
    curve_tube(gl, [(3.0, yc - 0.1, 5.38), (3.0, yc - 0.4, 5.55), (3.0, 1.35, 5.75)], 0.07, "glow_red", "glow", sides=5)
    gl.lathe(SP + v3(0, 1.22, 0), (0, 1, 0), [(0.72, 0.0), (0.0, 0.02)], "glow_red", 0, "glow", sides=12, caps=False)
    for _ in range(3):  # slag crust floating on the iron
        a0 = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.3, 0.7)
        c = LC + v3(math.cos(a0) * rr, 1.83, math.sin(a0) * rr)
        quad(g, [c + v3(-0.15, 0, -0.1), c + v3(0.12, 0, -0.14), c + v3(0.16, 0, 0.12), c + v3(-0.1, 0, 0.15)][::-1],
             "charcoal", "stone")
    write_static(os.path.join(OUT, "blast_furnace.glb"), [("mesh", g), ("glow", gl)])
    collide("blast_furnace", ((0, 6, 0), (10, 12, 10)), ((0, 2.0, 5.9), (10.6, 4.0, 1.9)),
            ((-5.8, 1.5, -5.8), (2.2, 3.0, 2.2)), ((5.0, 3.5, -4.55), (3.4, 7.0, 4.3)),
            ((-6.1, 2.0, -2.2), (1.7, 4.0, 1.7)))


# ---------------------------------------------------------------------------
# Prison
# ---------------------------------------------------------------------------

def barbed(g, p0, p1, step=0.5, col="steel", sag=0.0):
    """Barbed-wire strand: a wire with a small barb every `step` metres."""
    p0, p1 = v3(p0), v3(p1)
    wire(g, p0, p1, col, r=0.008, sag=sag, n=6 if sag else 1)
    d = p1 - p0
    L = float(np.linalg.norm(d))
    d = d / L
    s = normalize(np.cross(d, v3(0, 1, 0))) if abs(d[1]) < 0.9 else v3(1, 0, 0)
    u = np.cross(s, d)
    n = max(2, int(L / step))
    for i in range(1, n):
        t = i / n
        p = p0 + (p1 - p0) * t - v3(0, sag * 4 * t * (1 - t), 0)
        a = (s + u if i % 2 else s - u) * 0.05
        quad(g, [p - a - d * 0.007, p - a + d * 0.007, p + a + d * 0.007, p + a - d * 0.007], col, "metal",
             double=True)


def barred_window(g, dark, rng, x, yb, w, h, lit=0.0, bars=None, sur_col="concrete_dark", bar_col="steel_dark",
                  sur=0.12, depth=0.12, sill=True, rust=0.5):
    """Small barred window (cell, guard room) on a wall frame (surface at z=0): a dark pane (win_a / win_b, or
    lit) set back behind vertical bars and a flat cross bar, a deep concrete surround, a sill and maybe a
    rust streak running down from the bars."""
    tgt, col, mat = pane_target(g, dark, rng, lit)
    rev = 0.2 if _HOLES is not None else 0.0
    if rev:  # set back into the wall (see facade_holes): register the hole, line it with reveals
        _HOLES.append((x - w / 2, yb, x + w / 2, yb + h))
        sweep(g, opening(x, yb, w, h), [(0.0, 0.0), (0.0, -rev)], sur_col, "stone", axis=(0, 0, 1), closed=True,
              caps=False)
    tgt.poly([v3(x - w / 2, yb, 0.008 - rev), v3(x + w / 2, yb, 0.008 - rev), v3(x + w / 2, yb + h, 0.008 - rev),
              v3(x - w / 2, yb + h, 0.008 - rev)], col, 0, mat)
    nb = bars or max(2, int(round(w / 0.15)) - 1)
    for i in range(nb):
        bx = x - w / 2 + w * (i + 1) / (nb + 1)
        g.tube((bx, yb, depth * 0.45), (bx, yb + h, depth * 0.45), 0.017, 0.017, bar_col, 0, "metal", sides=6,
               caps=False)
    qbox(g, (x, yb + h * 0.55, depth * 0.45 + 0.025), (w, 0.045, 0.014), bar_col, "metal", "ZyY")
    b = min(0.03, sur * 0.3)  # deep surround with a rounded outer arris, swept round the opening
    sweep(g, opening(x, yb, w, h), [(sur, 0.0), (sur, depth - b), (sur - b * 0.3, depth - b * 0.3), (sur - b, depth),
                                    (0.0, depth), (0.0, 0.0)], sur_col, "stone", axis=(0, 0, 1), closed=not sill,
          caps=False)
    if sill:
        sx0 = w / 2 + sur + 0.05
        sweep(g, [v3(x - sx0, yb, 0), v3(x + sx0, yb, 0)], prof_sill(depth + 0.08, 0.1), sur_col, "stone",
              axis=(0, 1, 0))
    if rng.random() < rust:
        k = rng.uniform(0.4, 1.3)
        quad(g, [(x - w * 0.08, yb - 0.1 - k, 0.004), (x + w * 0.02, yb - 0.1 - k, 0.004), (x + w * 0.18, yb - 0.1, 0.004),
                 (x - w * 0.18, yb - 0.1, 0.004)], rng.choice(["rust", "brown_dark"]), "stone")


def prison_wall():
    """Perimeter wall, 10 m along x (tiles end to end), 0.8 m thick: board-formed concrete with lift lines and
    tie holes on a footing, an anti-climb roll on top (7.0 m), Y-shaped angle-iron brackets carrying barbed
    strands and a concertina coil (to ~7.95 m), battered buttresses on the inner (-z) face, rain and rust
    streaks; on the outer (+z) face a floodlight with its conduit and a warning plate."""
    g = Geo()
    rng = random.Random(121)
    L, T, Hb = 10.0, 0.8, 6.6
    hl = L / 2
    sbox(g, (0, 0.15, 0), (L, 0.3, T + 0.24), "concrete_dark", "stone", "xXzZY")
    sbox(g, (0, Hb / 2, 0), (L, Hb, T), "concrete", "stone", "xXzZ")
    g.tube((-hl, Hb, 0), (hl, Hb, 0), 0.44, 0.44, "concrete", 0, "stone", sides=12, smooth=True)
    for zs in (1, -1):
        with frame(g, (-hl * zs, 0, zs * T / 2), (zs, 0, 0), (0, 0, zs)):
            for y in (1.2, 2.4, 3.6, 4.8, 6.0):  # formwork lift lines
                sbox(g, (L / 2, y, 0.003), (L, 0.035, 0.006), "concrete_dark", "stone", "Z")
            for x in (0.03, 5.0, L - 0.03):  # joints
                sbox(g, (x, Hb / 2 + 0.15, 0.003), (0.05, Hb - 0.3, 0.006), "concrete_dark", "stone", "Z")
            for i in range(12):  # tie holes
                for y in (0.6, 1.8, 3.0, 4.2, 5.4):
                    sbox(g, (0.42 + i * 0.83, y, 0.003), (0.05, 0.05, 0.006), "charcoal", "stone", "Z")
            rain_streaks(g, rng, 0.2, L - 0.2, Hb - 0.25, 14, ("concrete_stain", "concrete_stain", "concrete_dark"),
                         length=(1.0, 4.2), width=(0.06, 0.24))
            grime(g, rng, 0.0, L, 0.3, 0.9, 4, cols=("concrete_stain",), z=0.005, w=(1.5, 3.0), h=(0.2, 0.45))
            x, y = rng.uniform(1.0, L - 1.0), rng.uniform(0.8, 4.5)  # a repair patch
            sbox(g, (x, y, 0.008), (rng.uniform(0.5, 1.1), rng.uniform(0.3, 0.7), 0.016), "concrete_dark", "stone",
                 "ZxXyY")
    # buttresses on the inner face
    out = [(-0.4, 0.3), (-0.4, 5.4), (-0.5, 5.05), (-0.85, 0.3)]
    for bx in (-2.5, 2.5):
        extrude_x(g, out, bx - 0.3, bx + 0.3, "concrete", "stone")
        for x, sg in ((bx - 0.3, -1), (bx + 0.3, 1)):
            g._oriented([v3(x, y, z) for z, y in out], v3(sg, 0, 0), "concrete", 0, "stone")
        sbox(g, (bx, 0.15, -0.68), (0.8, 0.3, 0.42), "concrete_dark", "stone", "xXzY")
    # Y brackets, strands and the concertina
    for bx in (-3.75, -1.25, 1.25, 3.75):
        g.rbox((bx, Hb + 0.44, 0), (0.12, 0.05, 0.3), "rust", 0, "metal", bevel=0.01)
        for zs in (1, -1):
            beam(g, (bx, Hb + 0.42, zs * 0.08), (bx, Hb + 1.34, zs * 0.62), 0.05, 0.05, "rust", "metal",
                 up=(1, 0, 0), faces="xXzZY")
        beam(g, (bx, Hb + 0.85, -0.33), (bx, Hb + 0.85, 0.33), 0.04, 0.04, "rust", "metal", faces="xXzZ")
        for zs in (1, -1):  # rust weeping from the bracket bolts
            with frame(g, (-hl * zs, 0, zs * T / 2), (zs, 0, 0), (0, 0, zs)):
                lx = (bx + hl) if zs > 0 else (hl - bx)
                rain_streaks(g, rng, lx - 0.12, lx + 0.12, Hb - 0.05, 1, ("rust",), length=(0.6, 1.3),
                             width=(0.06, 0.12), z=0.007)
    for zs in (1, -1):
        for t in (0.42, 0.7, 1.0):
            y, z = Hb + 0.42 + 0.92 * t, zs * (0.08 + 0.54 * t)
            barbed(g, (-hl, y, z), (hl, y, z), step=0.55)
    concertina(g, -hl, hl, Hb + 0.98, 0.0, r=0.3, loops=13)
    # outer face: floodlight on a conduit, junction box, warning plate
    with frame(g, (-hl, 0, T / 2), (1, 0, 0), (0, 0, 1)):
        g.tube((0, 5.45, 0.05), (L, 5.45, 0.05), 0.025, 0.025, "steel_dark", 0, "metal", sides=5, caps=False)
        for x in np.arange(0.6, L, 1.6):
            qbox(g, (x, 5.45, 0.04), (0.06, 0.1, 0.08), "black", "metal", "ZxXyY")
        g.rbox((5.0, 5.45, 0.08), (0.22, 0.26, 0.14), "dark_green", 0, "metal", bevel=0.02)
        g.tube((5.0, 5.58, 0.08), (5.0, 5.85, 0.06), 0.025, 0.025, "steel_dark", 0, "metal", sides=5)
        wall_lamp(g, 5.0, 6.2, reach=0.6, shade="dark_green", lit=True)
        qbox(g, (7.6, 2.3, 0.012), (0.8, 0.5, 0.024), "red_dark", "metal", "ZxXyY")
        sign_text(g, rng, 7.6, 2.42, 0.024, 0.6, 0.12, "white", 6)
        sign_text(g, rng, 7.6, 2.2, 0.024, 0.5, 0.08, "white", 7)
        rivets(g, [(7.25, 2.5, 0.025), (7.95, 2.5, 0.025), (7.25, 2.1, 0.025), (7.95, 2.1, 0.025)], (0, 0, 1),
               "steel", 0.012)
    write_static(os.path.join(OUT, "prison_wall.glb"), g)
    collide("prison_wall", ((0, 4, 0), (10, 8, 1)), ((-2.5, 1.5, -0.675), (0.6, 3.0, 0.35)),
            ((2.5, 1.5, -0.675), (0.6, 3.0, 0.35)))


def _door_leaf(dg, x0, x1, y0, y1, zc, t, front, rng, braces=True, rivet_rows=None):
    """Riveted steel door leaf (x0..x1, y0..y1, centre plane zc, thickness t): plate, edge channels, rails,
    diagonal braces on the back, rivet rows on the front, rust streaks. front: +1 / -1 (the +z or -z face)."""
    cx, w, h = (x0 + x1) / 2, x1 - x0, y1 - y0
    qbox(dg, (cx, (y0 + y1) / 2, zc), (w, h, t), "steel_dark", "metal")
    rows = rivet_rows or [y0 + 0.15, y0 + h * 0.36, y0 + h * 0.66, y1 - 0.15]
    for zs in (1, -1):
        zf = zc + zs * t / 2
        fz = "Z" if zs > 0 else "z"
        for xx in (x0 + 0.12, x1 - 0.12):
            qbox(dg, (xx, (y0 + y1) / 2, zf + zs * 0.05), (0.24, h - 0.02, 0.1), "gunmetal", "metal", "xXyY" + fz)
        for yy in rows:
            qbox(dg, (cx, yy, zf + zs * 0.05), (w - 0.48, 0.22, 0.1), "gunmetal", "metal", "xXyY" + fz)
        if zs != front and braces:
            for ya, yb_ in zip(rows[:-1], rows[1:]):
                beam(dg, (x0 + 0.3, ya + 0.12, zf + zs * 0.04), (x1 - 0.3, yb_ - 0.12, zf + zs * 0.04), 0.18, 0.08,
                     "gunmetal", "metal", up=(0, 0, zs), faces="xXzZ")
        if zs == front:
            rv = []
            for yy in rows:
                n = int((w - 0.5) / 0.32)
                rv += [(x0 + 0.25 + (w - 0.5) * k / max(1, n - 1), yy, zf + zs * 0.1) for k in range(n)]
            for xx in (x0 + 0.12, x1 - 0.12):
                rv += [(xx, y0 + 0.4 + k * 0.62, zf + zs * 0.1) for k in range(int((h - 0.6) / 0.62))]
            rivets(dg, rv, (0, 0, zs), "steel_dark", 0.028)
            with frame(dg, (x0 if zs > 0 else x1, 0, zf + zs * 0.003), (zs, 0, 0), (0, 0, zs)):
                grime(dg, rng, 0.1, w - 0.1, y0 + 0.2, y1 - 0.3, 5, cols=("rust", "brown_dark", "iron"), z=0.0,
                      w=(0.12, 0.5), h=(0.6, 2.2), mat="metal")


def prison_gate():
    """Prison main gate, 16 x 6 m, 9 m high: two squat brick piers (5 x 6 m) on a battered concrete plinth with
    concrete corner pilasters, string course, cornice and parapet, slit and barred windows, a guard hatch in the
    gateway, a wicket door at the back; the concrete gate bridge over the 6 x 6 m opening with a voussoir arch
    band, the Directorate emblem and name board, a lamp over the arch, a coil of wire on its parapet; steel
    guide channels, wheel guards and a slotted sill. The riveted steel leaves are nodes "door_L" / "door_R"
    (x -3..0 / 0..3, 6 m high, at z 0.6): the game sinks them into the ground like the city gate's."""
    g = Geo()
    dark = (Geo(), Geo())
    rng = random.Random(122)
    for sx in (-1, 1):
        cx = sx * 5.5
        sbox(g, (cx, 0.6, 0), (5.24, 1.2, 6.24), "concrete_dark", "stone", "xXzZ")
        g.box((cx, 1.3, 0), (5.24, 0.2, 6.24), "concrete", 0, "stone", taper=(5.0 / 5.24, 6.0 / 6.24))
        sbox(g, (cx, 4.8, 0), (5.0, 7.2, 6.0), "brick_dark", "stone", "xXzZ")
        for y in (0.4, 0.8):  # rustication grooves in the plinth
            for o, r, n, width in faces(5.24, 6.24):
                with frame(g, v3(o) + v3(cx, 0, 0), r, n):
                    sbox(g, (width / 2, y, 0.003), (width, 0.04, 0.006), "charcoal", "stone", "Z")
        for ex in (-2.5, 2.5):  # corner pilasters
            for ez in (-3.0, 3.0):
                sbox(g, (cx + ex, 4.8, ez), (0.56, 7.2, 0.56), "concrete", "stone", "xXzZ")
        sbox(g, (cx, 6.12, 0), (5.16, 0.26, 6.16), "concrete", "stone", "xXzZyY")  # string course
        g.rbox((cx, 8.55, 0), (5.36, 0.3, 6.36), "concrete", 0, "stone", bevel=0.04)  # cornice
        sbox(g, (cx, 8.32, 0), (5.1, 0.16, 6.1), "concrete_dark", "stone", "xXzZy")
        sbox(g, (cx, 8.8, 0), (5.0, 0.2, 6.0), "concrete", "stone", "xXzZ")  # parapet
        g.rbox((cx, 8.95, 0), (5.1, 0.1, 6.1), "concrete_light", 0, "stone", bevel=0.02)
        for o, r, n, width in faces(5.0, 6.0):
            o, r, n = v3(o) + v3(cx, 0, 0), v3(r), v3(n)
            inner = n[0] * sx < -0.5
            outer = n[0] * sx > 0.5
            with frame([g] + list(dark), o, r, n):
                if inner:
                    continue
                grime(g, rng, 0.4, width - 0.4, 1.4, 8.1, 6, cols=("brick", "charcoal"), z=0.004,
                      w=(0.15, 0.6), h=(1.0, 3.0), top=True)
                if abs(n[2]) > 0.5 and n[2] > 0:  # front: slit windows, small barred window, number plate
                    barred_window(g, dark, rng, width / 2, 2.9, 0.34, 1.7, bars=1)
                    barred_window(g, dark, rng, width / 2, 6.75, 0.9, 0.9, lit=0.15)
                    qbox(g, (width / 2, 5.3, 0.01), (0.9, 0.55, 0.02), "black", "metal", "ZxXyY")
                    sign_text(g, rng, width / 2, 5.3, 0.02, 0.7, 0.3, "white", 3)
                elif n[2] < -0.5:  # back: wicket door and a window over it
                    door(g, width / 2, 1.0, 2.1, col="steel_dark", sur=0.14, sur_col="concrete", glass=None,
                         double=False, panels=False, frame_d=0.1)
                    sbox(g, (width / 2, 0.1, 0.4), (1.6, 0.2, 0.8), "concrete", "stone", "ZxXY")
                    barred_window(g, dark, rng, width / 2, 4.2, 0.9, 1.1, lit=0.2)
                    wall_lamp(g, width / 2, 3.0, reach=0.5, shade="black", lit=False)
                elif outer:
                    barred_window(g, dark, rng, width / 2, 3.2, 0.34, 1.6, bars=1)
                    barred_window(g, dark, rng, width / 2, 6.8, 0.9, 0.9)
        # gateway face of the pier: guard hatch, guide channel, hazard stripes, wheel guards
        ix = sx * 3.0
        with frame([g] + list(dark), (ix, 0, -sx * 3.0), (0, 0, sx), (-sx, 0, 0)):
            barred_window(g, dark, rng, 1.6, 1.5, 0.6, 0.45, lit=0.3, bars=3)
            for k in range(6):
                qbox(g, (5.9, 0.1 + k * 0.2, 0.005), (0.18, 0.2, 0.01), "yellow" if k % 2 else "black", "metal", "Z")
                qbox(g, (0.1, 0.1 + k * 0.2, 0.005), (0.18, 0.2, 0.01), "yellow" if k % 2 else "black", "metal", "Z")
        for zz in (0.32, 0.88):  # door guide channel
            qbox(g, (ix - sx * 0.07, 3.08, zz), (0.14, 6.16, 0.06), "gunmetal", "metal", "xXzZY")
        qbox(g, (ix - sx * 0.02, 3.08, 0.6), (0.04, 6.16, 0.5), "steel_dark", "metal", "xX")
        for zz in (-2.7, 2.7):
            g.lathe((ix - sx * 0.28, 0, zz), (0, 1, 0), [(0.26, 0.0), (0.24, 0.5), (0.16, 0.8), (0.0, 0.84)],
                    "iron", 0, "metal", sides=8)
        # floodlight on the front outer corner of the roof
        p = v3(cx + sx * 2.0, 8.75, 3.05)
        beam(g, p, p + v3(0, 0.2, 0.3), 0.06, 0.06, "steel_dark", "metal")
        g.box(p + v3(0, 0, -0.02), (0.18, 0.24, 0.04), "steel_dark", 0, "metal")
        ld = normalize(v3(-sx * 0.5, -0.45, 1.0))
        c = p + v3(0, 0.32, 0.36)
        g.lathe(c - ld * 0.2, ld, [(0.0, -0.02), (0.12, 0.0), (0.18, 0.1), (0.2, 0.3), (0.21, 0.33)], "gunmetal", 0,
                "metal", sides=10, caps=False, crease=50)
        g.lathe(c - ld * 0.2, ld, [(0.19, 0.32), (0.0, 0.31)], "glow_white", 0, "glow", sides=10, caps=False)
    # gate bridge
    sbox(g, (0, 7.35, 0), (6.0, 2.7, 4.4), "concrete", "stone", "zZy")
    sbox(g, (0, 8.75, 0), (6.0, 0.1, 4.4), "asphalt", "stone", "Y")
    for zs in (1, -1):
        sbox(g, (0, 8.85, zs * 2.05), (6.0, 0.3, 0.3), "concrete", "stone", "zZY")
        g.rbox((0, 8.55, zs * 2.2), (6.0, 0.3, 0.3), "concrete", 0, "stone", bevel=0.04)
        # voussoir arch band
        nv = 11
        R = 5.0
        ycen = 6.15 - math.sqrt(R * R - 3.2 * 3.2)
        a0 = math.asin(3.2 / R)
        for k in range(nv):
            a = -a0 + 2 * a0 * (k + 0.5) / nv
            p = v3(math.sin(a) * (R + 0.3), ycen + math.cos(a) * (R + 0.3), zs * 2.24)
            g.rbox(p, (2 * a0 * R / nv - 0.04, 0.6, 0.1), "concrete_light" if k == nv // 2 else "concrete", 0,
                   "stone", bevel=0.02, rot=euler_deg(0, 0, -math.degrees(a)))
    g.rbox((0, 7.65, 2.26), (3.4, 1.3, 0.08), "white", 0, "stone", bevel=0.03)
    emblem(g, (0, 7.65, 2.3), 0.52)
    sbox(g, (0, 7.15, 2.21), (5.6, 0.001, 0.02), "concrete", "stone", "Z")
    qbox(g, (0, 6.55, 2.22), (3.0, 0.32, 0.04), "black", "metal", "ZxXyY")
    sign_text(g, rng, 0, 6.55, 0.0 + 2.24, 2.6, 0.2, "white", 10)
    with frame(g, (-3.0, 0, 2.2), (1, 0, 0), (0, 0, 1)):
        wall_lamp(g, 3.0 + 1.9, 6.75, reach=0.65, shade="black", lit=True)
        wall_lamp(g, 3.0 - 1.9, 6.75, reach=0.65, shade="black", lit=True)
    concertina(g, -3.0, 3.0, 9.22, 2.05, r=0.22, loops=9)
    # sill with the door slot, apron
    sbox(g, (0, 0.015, 0), (6.0, 0.03, 6.0), "concrete", "stone", "Y")
    sbox(g, (0, 0.035, 0.6), (6.0, 0.01, 0.36), "black", "stone", "Y")
    for zz in (0.4, 0.8):
        qbox(g, (0, 0.035, zz), (6.0, 0.012, 0.05), "steel", "metal", "Y")
    for k in range(4):  # oil and tyre stains on the apron
        x, z = rng.uniform(-2.2, 2.2), rng.uniform(-2.6, 2.6)
        if abs(z - 0.6) < 0.5:
            continue
        w_, d_ = rng.uniform(0.4, 1.0), rng.uniform(0.6, 1.6)
        quad(g, [(x, 0.032, z + d_), (x + w_, 0.032, z + d_), (x + w_ * 0.8, 0.032, z), (x + 0.1, 0.032, z)],
             rng.choice(["concrete_dark", "asphalt"]), "stone")
    dl, dr = Geo(), Geo()
    for dg, sx in ((dl, -1), (dr, 1)):
        x0, x1 = (-2.98, -0.01) if sx < 0 else (0.01, 2.98)
        _door_leaf(dg, x0, x1, 0.0, 6.0, 0.6, 0.26, 1, rng)
        for yy in (1.6, 4.4):  # locking-bar brackets on the meeting edge
            qbox(dg, (sx * 0.2, yy, 0.86), (0.36, 0.28, 0.2), "black", "metal", "xXyYZ")
        if sx > 0:  # inspection hatch
            g_ = dg
            qbox(g_, (1.5, 1.75, 0.85), (0.6, 0.4, 0.06), "gunmetal", "metal", "ZxXyY")
            for yy in (1.62, 1.88):
                qbox(g_, (1.17, yy, 0.86), (0.08, 0.06, 0.05), "black", "metal", "ZxXyY")
    qbox(dl, (-0.02, 3.0, 0.95), (0.08, 0.5, 0.1), "black", "metal", "xXyYZ")
    write_static(os.path.join(OUT, "prison_gate.glb"),
                 with_windows(g, dark) + [("door_L", dl), ("door_R", dr)])
    collide("prison_gate", ((-5.5, 4.5, 0), (5, 9, 6)), ((5.5, 4.5, 0), (5, 9, 6)))


@tessellation(0.06, 16)
def louvre_hood(g, x, yb, w, h, col="iron"):
    """Sloping steel louvre box over a cell window (wall frame): open at the top, so the inmate sees only a
    strip of sky."""
    hw = w / 2 + 0.2
    y0, y1 = yb - 0.2, yb + h + 0.15
    z0, z1 = 0.2, 0.5
    quad(g, [(x - hw, y0, z0), (x + hw, y0, z0), (x + hw, y1, z1), (x - hw, y1, z1)], col, "metal", double=True)
    for sx in (-1, 1):
        pts = [(x + sx * hw, y0, 0.0), (x + sx * hw, y0, z0), (x + sx * hw, y1, z1), (x + sx * hw, y1, 0.0)]
        quad(g, pts if sx < 0 else pts[::-1], col, "metal", double=True)
    quad(g, [(x - hw, y0, 0.0), (x + hw, y0, 0.0), (x + hw, y0, z0), (x - hw, y0, z0)], col, "metal")
    n = int((y1 - y0) / 0.22)
    for k in range(1, n):
        t = k / n
        qbox(g, (x, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t + 0.015), (2 * hw - 0.06, 0.04, 0.03), "steel_dark",
             "metal", "ZY")
    quad(g, [(x - hw + 0.1, y0 - 0.5, 0.004), (x - hw + 0.18, y0 - 0.5, 0.004), (x - hw + 0.24, y0, 0.004),
             (x - hw + 0.08, y0, 0.004)], "rust", "metal")  # rust run from the box


def flood_lamp(g, p, out):
    """Floodlight on a bracket arm from a parapet corner (p), reaching out along `out`, aimed down."""
    p, out = v3(p), normalize(v3(out))
    q = p + out * 0.7 + v3(0, 0.35, 0)
    g.tube(p, q, 0.04, 0.04, "steel_dark", 0, "metal", sides=4)
    d = normalize(out * 0.5 + v3(0, -1, 0))
    g.tube(q - d * 0.2, q + d * 0.18, 0.17, 0.22, "black", 0, "metal", sides=8)
    g.tube(q + d * 0.18, q + d * 0.2, 0.2, 0.2, "glow_white", 0, "glow", sides=8)


def cell_block():
    """Three-storey cell block, 24 x 10 x 11 m: concrete frame (corner and bay pilasters, floor bands, top beam)
    with dark brick infill on a concrete plinth; rows of small barred cell windows (dark panes in win_a /
    win_b), many behind sloping steel louvre hoods, tall stair windows over the entrance, painted block
    letters on the end walls; parapet with coping and corner floodlights, a tarred roof with chimneys, vents
    and a hatch; downpipes, rain and rust streaks. Front entrance at (0, 0, 5): portal surround, canopy with a name board,
    a pendant lamp, an alarm bell. The steel door leaf (2.4 x 3.2 m) is node "door", modelled closed, with its
    origin on the hinge line at its left edge (-1.2, 0, 5.07): rotate it about y to open."""
    g = Geo()
    dark = (Geo(), Geo())
    rng = random.Random(123)
    W, D, Hr = 24.0, 10.0, 10.45
    FL = (0.0, 3.6, 7.2)
    sbox(g, (0, Hr - 0.01, 0), (W - 0.5, 0.02, D - 0.5), "asphalt", "stone", "Y")
    # plinth skins (split round the doorway)
    for x0, x1 in ((-W / 2 - 0.08, -1.56), (1.56, W / 2 + 0.08)):
        sbox(g, ((x0 + x1) / 2, 0.35, D / 2 + 0.04), (x1 - x0, 0.7, 0.08), "concrete_dark", "stone", "ZYxX")
    sbox(g, (0, 0.35, -D / 2 - 0.04), (W + 0.16, 0.7, 0.08), "concrete_dark", "stone", "zYxX")
    for sx in (-1, 1):
        sbox(g, (sx * (W / 2 + 0.04), 0.35, 0), (0.08, 0.7, D), "concrete_dark", "stone", "xXY")
    for fi, (o, r, n, width) in enumerate(faces(W, D)):
        o, r, n = v3(o), v3(r), v3(n)
        long_side = fi < 2
        bays = [0.0, 4.8, 9.6, 14.4, 19.2, 24.0] if long_side else [0.0, 5.0, 10.0]
        with frame([g] + list(dark), o, r, n), facade_holes() as holes:
            for i, x in enumerate(bays):  # pilasters
                xx = min(max(x, 0.25), width - 0.25)
                sbox(g, (xx, (Hr + 0.7) / 2, 0.06), (0.5, Hr - 0.7, 0.12), "concrete", "stone", "ZxX")
            for y in (FL[1], FL[2]):
                sbox(g, (width / 2, y, 0.08), (width, 0.4, 0.16), "concrete", "stone", "ZyYxX")
            sbox(g, (width / 2, Hr - 0.18, 0.08), (width, 0.36, 0.16), "concrete", "stone", "ZyxX")
            for b in range(len(bays) - 1):
                bc = (bays[b] + bays[b + 1]) / 2
                for f in range(3):
                    if fi == 0 and b == 2:
                        if f > 0:  # stair windows over the entrance
                            barred_window(g, dark, rng, bc, FL[f] + 1.0, 0.9, 1.8, lit=0.15, bars=4)
                        continue
                    xs = (bc - 1.15, bc + 1.15) if long_side else (bc,)
                    for x in xs:
                        barred_window(g, dark, rng, x, FL[f] + 1.75, 0.8, 1.0, lit=0.08, bars=4, rust=0.25)
                        if long_side and f > 0 and rng.random() < (0.45 if fi == 0 else 0.8):
                            louvre_hood(g, x, FL[f] + 1.75, 0.8, 1.0)
            if not long_side:  # the block's letters, stencilled in white
                sign_text(g, rng, 3.85, FL[1] + 2.25, 0.004, 1.4, 1.2, "white", 2)
            holed_wall(g, 0.0, width, 0.0, Hr, holes, "brick_dark")
            grime(g, rng, 0.5, width - 0.5, 0.8, Hr - 0.4, 14 if long_side else 6, cols=("charcoal", "brown_dark"),
                  z=0.005, w=(0.12, 0.5), h=(1.5, 4.5), top=True)
            grime(g, rng, 0.0, width, 0.7, 1.3, 4 if long_side else 2, cols=("concrete_dark",), z=0.13,
                  w=(1.5, 3.5), h=(0.2, 0.5))
        # parapet with coping
        mid = o + r * width / 2
        qbox(g, mid - n * 0.125 + v3(0, Hr + 0.25, 0), np.abs(r * width + n * 0.25) + v3(0, 0.5, 0), "concrete",
             "stone", "xXzZ")
        g.rbox(mid - n * 0.1 + v3(0, Hr + 0.55, 0), np.abs(r * (width + 0.1) + n * 0.4) + v3(0, 0.1, 0),
               "concrete_light", 0, "stone", bevel=0.02)
    for sx in (-1, 1):  # downpipes at the corners of the long walls, floodlights on the corners
        for sz in (-1, 1):
            drainpipe(g, sx * (W / 2 - 0.65), sz * (D / 2 + 0.2), 0.0, Hr + 0.2)
            flood_lamp(g, (sx * (W / 2 + 0.05), Hr + 0.3, sz * (D / 2 + 0.05)), (sx, 0, sz))
    # roof: chimneys, mushroom vents, hatch
    chimney(g, -7.5, Hr, -2.0, w=0.8, d=0.6, hh=0.45, col="brick_dark", pots=2)
    chimney(g, 7.5, Hr, -2.0, w=0.8, d=0.6, hh=0.45, col="brick_dark", pots=2)
    for x in (-3.5, 0.0, 3.5):
        g.tube((x, Hr, 1.5), (x, Hr + 0.5, 1.5), 0.08, 0.08, "steel_dark", 0, "metal", sides=6)
        g.lathe((x, Hr + 0.5, 1.5), (0, 1, 0), [(0.0, 0.0), (0.22, 0.02), (0.18, 0.14), (0.0, 0.2)], "iron", 0,
                "metal", sides=8)
    g.rbox((5.0, Hr + 0.2, 2.5), (0.9, 0.4, 0.9), "concrete", 0, "stone", bevel=0.03)
    g.rbox((5.0, Hr + 0.44, 2.5), (0.8, 0.08, 0.8), "steel_dark", 0, "metal", bevel=0.02)
    # entrance portal, doorway, canopy, lamp, bell
    zf = D / 2
    quad(g, [(-1.2, 0.0, zf + 0.004), (1.2, 0.0, zf + 0.004), (1.2, 3.2, zf + 0.004), (-1.2, 3.2, zf + 0.004)], "black",
         "stone")
    for sx in (-1, 1):
        sbox(g, (sx * 1.38, 1.75, zf + 0.15), (0.36, 3.5, 0.3), "concrete", "stone", "ZxX")
    sbox(g, (0, 3.35, zf + 0.15), (3.12, 0.3, 0.3), "concrete", "stone", "ZyY")
    sbox(g, (0, 0.03, zf + 0.12), (2.4, 0.06, 0.24), "concrete_dark", "stone", "ZY")
    g.rbox((0, 3.75, zf + 0.75), (3.8, 0.2, 1.5), "concrete", 0, "stone", bevel=0.03)
    qbox(g, (0, 3.75, zf + 1.505), (3.3, 0.16, 0.01), "black", "metal", "Z")
    sign_text(g, rng, 0, 3.75, zf + 1.51, 3.0, 0.11, "white", 14)
    for sx in (-1, 1):
        g.tube((sx * 1.6, 5.1, zf + 0.02), (sx * 1.7, 3.85, zf + 1.4), 0.018, 0.018, "steel_dark", 0, "metal", sides=4)
        g.box((sx * 1.6, 5.1, zf + 0.02), (0.1, 0.14, 0.04), "steel_dark", 0, "metal")
    lc = v3(0, 3.4, zf + 0.85)
    g.tube(lc + v3(0, 0.25, 0), lc + v3(0, 0.02, 0), 0.015, 0.015, "steel_dark", 0, "metal", sides=4)
    g.lathe(lc, (0, 1, 0), [(0.24, -0.12), (0.22, -0.09), (0.1, -0.01), (0.05, 0.04), (0.0, 0.05)], "dark_green", 0,
            "metal", sides=10, caps=False, crease=50)
    g.lathe(lc, (0, 1, 0), [(0.06, 0.03), (0.1, -0.02), (0.22, -0.1), (0.235, -0.115)], "white", 0, "metal",
            sides=10, caps=False)
    g.lathe(lc + v3(0, -0.04, 0), (0, 1, 0), [(0.0, -0.09), (0.05, -0.075), (0.06, -0.02), (0.03, 0.01)],
            "glow_window", 0, "glow", sides=8, caps=False)
    g.lathe((2.1, 2.9, zf), (0, 0, 1), [(0.16, 0.0), (0.16, 0.04), (0.14, 0.1), (0.08, 0.15), (0.0, 0.16)], "red", 0,
            "metal", sides=10, caps=False)
    g.box((2.1, 3.15, zf + 0.03), (0.08, 0.12, 0.06), "steel_dark", 0, "metal")
    qbox(g, (-2.0, 1.6, zf + 0.012), (0.6, 0.8, 0.024), "wood_dark", "cloth", "ZxXyY")  # notice board
    for k in range(3):
        quad(g, [(-2.22 + k * 0.16, 1.32 + 0.1 * (k % 2), zf + 0.026), (-2.1 + k * 0.16, 1.32 + 0.1 * (k % 2), zf + 0.026),
                 (-2.1 + k * 0.16, 1.72 + 0.1 * (k % 2), zf + 0.026), (-2.22 + k * 0.16, 1.72 + 0.1 * (k % 2), zf + 0.026)],
             rng.choice(["cream", "white", "grey_light"]), "cloth")
    # the door leaf
    piv = v3(-1.2, 0, zf + 0.07)
    dg = local_geo(piv)
    _door_leaf(dg, -1.18, 1.18, 0.04, 3.18, zf + 0.07, 0.08, 1, rng, braces=False,
               rivet_rows=[0.2, 1.15, 2.15, 3.02])
    for y in (0.5, 1.6, 2.7):  # hinge knuckles
        dg.tube((-1.2, y - 0.14, zf + 0.15), (-1.2, y + 0.14, zf + 0.15), 0.05, 0.05, "black", 0, "metal", sides=6)
    qbox(dg, (0.85, 1.15, zf + 0.25), (0.22, 0.34, 0.08), "black", "metal", "ZxXyY")  # lock case
    dg.tube((0.85, 1.25, zf + 0.3), (0.85, 1.25, zf + 0.42), 0.02, 0.02, "steel", 0, "metal", sides=4)
    dg.tube((0.85, 1.25, zf + 0.42), (0.6, 1.25, zf + 0.42), 0.02, 0.02, "steel", 0, "metal", sides=4)
    qbox(dg, (0.0, 2.45, zf + 0.215), (0.4, 0.3, 0.03), "window", "metal", "Z")  # spy hatch with bars
    for x in (-0.1, 0.0, 0.1):
        qbox(dg, (x, 2.45, zf + 0.24), (0.025, 0.3, 0.025), "black", "metal", "ZxX")
    qbox(dg, (0.0, 2.45, zf + 0.22), (0.52, 0.42, 0.02), "gunmetal", "metal", "xXyY")
    write_nodes("cell_block", [("mesh", g, (0, 0, 0), []), ("win_a", dark[0], (0, 0, 0), []),
                               ("win_b", dark[1], (0, 0, 0), []), ("door", dg, piv, [])])
    collide("cell_block", ((0, 5.5, 0), (24, 11, 10)))


def searchlight():
    """Carbon-arc searchlight on a yoke (~1 x 1 m, 1.4 m high) for the watchtower deck. Static "mesh": bolted
    base plate, ribbed pedestal, turntable ring, traverse hand wheel. Node "head" (origin on the yoke /
    trunnion axis at y 0.98, barrel pointing +z): turntable plate, fork, trunnions, elevation lock wheel,
    banded drum with domed back, vent hood, rear handles, sighting scope, feed motor. Its child "lens" is the
    emissive front glass (origin at its centre, z 0.47) behind the radial glazing strips."""
    b = Geo()
    Hy = 0.98
    piv = v3(0, Hy, 0)
    b.rbox((0, 0.025, 0), (0.8, 0.05, 0.8), "gunmetal", 0, "metal", bevel=0.012)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.tube((sx * 0.32, 0.05, sz * 0.32), (sx * 0.32, 0.085, sz * 0.32), 0.03, 0.03, "steel_dark", 0, "metal",
                   sides=6)
    b.lathe((0, 0.05, 0), (0, 1, 0), [(0.3, 0.0), (0.3, 0.04), (0.2, 0.1), (0.14, 0.2), (0.13, 0.42), (0.2, 0.44),
                                      (0.2, 0.48), (0.0, 0.49)], "gunmetal", 0, "metal", sides=14, caps=False,
            crease=40, colors=["steel_dark", "gunmetal", "gunmetal", "gunmetal", "steel_dark", "steel_dark",
                               "steel_dark"])
    for k in range(4):  # ribs
        a = math.radians(45 + 90 * k)
        n = v3(math.cos(a), 0, math.sin(a))
        s = v3(-n[2], 0, n[0]) * 0.012
        p0, p1, p2 = n * 0.29 + v3(0, 0.09, 0), n * 0.135 + v3(0, 0.09, 0), n * 0.135 + v3(0, 0.38, 0)
        for o in (s, -s):
            b._oriented([p0 + o, p1 + o, p2 + o], o, "gunmetal", 0, "metal")
        b._oriented([p0 + s, p0 - s, p2 - s, p2 + s], n + v3(0, 0.5, 0), "gunmetal", 0, "metal")
    b.lathe((0, 0.53, 0), (0, 1, 0), [(0.27, 0.0), (0.27, 0.05), (0.0, 0.05)], "steel_dark", 0, "metal", sides=16)
    handwheel(b, (0.0, 0.34, 0.22), (0, 0, 1), 0.09, "black", spokes=3)
    b.tube((0.0, 0.34, 0.13), (0.0, 0.34, 0.2), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
    h = local_geo(piv)
    h.lathe((0, 0.58, 0), (0, 1, 0), [(0.25, 0.0), (0.25, 0.04), (0.0, 0.045)], "gunmetal", 0, "metal", sides=16)
    for sx in (-1, 1):  # fork
        pts = [(sx * 0.08, 0.6, 0), (sx * 0.36, 0.65, 0), (sx * 0.41, 0.76, 0), (sx * 0.41, Hy, 0)]
        for p, q in zip(pts[:-1], pts[1:]):
            beam(h, p, q, 0.06, 0.12, "gunmetal", "metal", up=(0, 0, 1))
        h.tube((sx * 0.37, Hy, 0), (sx * 0.46, Hy, 0), 0.075, 0.075, "steel_dark", 0, "metal", sides=8)
        h.tube((sx * 0.3, Hy, 0), (sx * 0.37, Hy, 0), 0.045, 0.045, "steel", 0, "metal", sides=6)
    handwheel(h, (0.5, Hy, 0), (1, 0, 0), 0.075, "black", spokes=3)
    h.lathe((0, Hy, 0), (0, 0, 1), [(0.0, -0.5), (0.13, -0.49), (0.22, -0.45), (0.28, -0.39), (0.3, -0.31),
                                    (0.3, 0.37), (0.335, 0.385), (0.335, 0.465), (0.3, 0.475)], "gunmetal", 0, "metal",
            sides=18, caps=False, crease=35,
            colors=["steel_dark", "gunmetal", "gunmetal", "gunmetal", "army", "steel_dark", "steel_dark", "steel"])
    for z in (-0.12, 0.16):
        torus(h, (0, Hy, z), (0, 0, 1), 0.302, 0.012, "steel_dark", seg=18, sides=4)
    for k in range(-2, 3):  # radial glazing strips in front of the lens
        h.box((k * 0.1, Hy, 0.48), (0.014, 2 * math.sqrt(max(0.0, 0.3 ** 2 - (k * 0.1) ** 2)), 0.012), "black", 0,
              "metal")
    h.box((0, Hy + 0.33, -0.08), (0.16, 0.1, 0.26), "steel_dark", 0, "metal")  # vent hood
    h.rbox((0, Hy + 0.39, -0.08), (0.26, 0.035, 0.36), "gunmetal", 0, "metal", bevel=0.01)
    for k in range(3):
        h.box((0, Hy + 0.33, -0.17 + k * 0.09), (0.165, 0.012, 0.02), "black", 0, "metal")
    for sx in (-1, 1):
        curve_tube(h, [(sx * 0.17, Hy + 0.08, -0.44), (sx * 0.17, Hy + 0.08, -0.58), (sx * 0.17, Hy - 0.1, -0.58),
                       (sx * 0.17, Hy - 0.12, -0.44)], 0.016, "black", sides=4, smooth=False)
    h.tube((0.24, Hy + 0.3, -0.22), (0.24, Hy + 0.3, 0.24), 0.025, 0.028, "black", 0, "metal", sides=6)
    for z in (-0.12, 0.14):
        h.box((0.21, Hy + 0.27, z), (0.05, 0.08, 0.03), "steel_dark", 0, "metal")
    h.rbox((0, Hy - 0.33, -0.15), (0.18, 0.1, 0.3), "army", 0, "metal", bevel=0.015)
    curve_tube(h, [(0.05, Hy - 0.36, -0.28), (0.07, 0.8, -0.3), (0.07, 0.64, -0.16)], 0.018, "rubber", sides=4)
    lp = v3(0, Hy, 0.47)
    lg = local_geo(lp)
    lg.lathe((0, Hy, 0), (0, 0, 1), [(0.3, 0.47), (0.0, 0.462)], "glow_white", 0, "glow", sides=18, caps=False)
    write_nodes("searchlight", [("mesh", b, (0, 0, 0), []), ("head", h, piv, [("lens", lg, lp, [])])])


def barbed_fence():
    """Security fence, 6 m along x (tiles end to end), 2.6 m high: concrete kerb, concrete posts at x = +-1.5
    with outward-cranked tops, chain-link with line wires, three barbed strands on the cranks and a coil of
    concertina wire on top; a warning plate and a few rust stains."""
    g = Geo()
    rng = random.Random(127)
    L = 6.0
    hl = L / 2
    qbox(g, (0, 0.1, 0), (L, 0.2, 0.24), "concrete", "stone", "xXzZY")
    for px in (-1.5, 1.5):
        g.rbox((px, 1.15, 0), (0.15, 2.1, 0.15), "concrete", 0, "stone", bevel=0.015)
        d = normalize(v3(0, 1, 0.75))
        p0 = v3(px, 2.12, 0.0)
        g.rbox(p0 + d * 0.3, (0.12, 0.62, 0.12), "concrete", 0, "stone", bevel=0.012, rot=rot_between((0, 1, 0), d))
        for t in (0.14, 0.3, 0.46):
            g.box(p0 + d * (t * 1.25) + v3(0, 0, 0.065), (0.03, 0.03, 0.02), "black", 0, "metal")
        for y in (0.35, 1.2, 2.05):
            g.box((px, y, 0.08), (0.17, 0.04, 0.02), "steel_dark", 0, "metal")
        quad(g, [(px - 0.06, 0.8, 0.077), (px + 0.03, 0.8, 0.077), (px + 0.07, 2.0, 0.077), (px - 0.05, 2.0, 0.077)],
             "concrete_dark", "stone")
    chain_link(g, -hl, hl, 0.2, 2.1, 0.09, mesh=0.2)
    for y in (0.22, 1.15, 2.08):
        wire(g, (-hl, y, 0.09), (hl, y, 0.09), "steel_dark", r=0.01)
    d = normalize(v3(0, 1, 0.75))
    for t in (0.2, 0.38, 0.56):
        p = v3(0, 2.12, 0) + d * t + v3(0, 0, 0.07)
        barbed(g, (-hl, p[1], p[2]), (hl, p[1], p[2]), step=0.5)
    concertina(g, -hl, hl, 2.34, 0.12, r=0.24, loops=8)
    qbox(g, (0.0, 1.45, 0.11), (0.5, 0.34, 0.012), "red_dark", "metal", "ZzxXyY")
    sign_text(g, rng, 0.0, 1.5, 0.116, 0.4, 0.1, "white", 5)
    sign_text(g, rng, 0.0, 1.36, 0.116, 0.34, 0.06, "white", 6)
    write_static(os.path.join(OUT, "barbed_fence.glb"), g)
    collide("barbed_fence", ((0, 1.3, 0), (6, 2.6, 0.3)))


def guard_house():
    """Brick guard hut, 5 x 4 m, 3.6 m high: concrete plinth, brick walls with a concrete ring beam, flat slab
    roof with a drip edge and bitumen top, a steel door with a step and a lamp over it, barred windows (dark
    panes in win_a / win_b), a name plate, a field telephone box and a fire bucket, a stove pipe through the
    roof with a rain cap."""
    g = Geo()
    dark = (Geo(), Geo())
    rng = random.Random(125)
    W, D = 5.0, 4.0
    sbox(g, (0, 0.2, 0), (W + 0.1, 0.4, D + 0.1), "concrete_dark", "stone", "xXzZY")
    round_corners(g, W, D, 0.0, 3.2, 0.05, "brick")
    sbox(g, (0, 3.31, 0), (W + 0.04, 0.22, D + 0.04), "concrete", "stone", "xXzZ")
    g.rbox((0, 3.5, 0), (W + 0.36, 0.16, D + 0.36), "concrete", 0, "stone", bevel=0.02)
    sbox(g, (0, 3.585, 0), (W + 0.2, 0.01, D + 0.2), "asphalt", "stone", "Y")
    for o, r, n, width in faces(W + 0.3, D + 0.3):  # drip edge upstand
        o, r, n = v3(o), v3(r), v3(n)
        qbox(g, o + r * width / 2 - n * 0.02 + v3(0, 3.6, 0), np.abs(r * width + n * 0.04) + v3(0, 0.04, 0),
             "steel_dark", "metal", "xXzZY")
    for fi, (o, r, n, width) in enumerate(faces(W, D)):
        o, r, n = v3(o), v3(r), v3(n)
        with frame([g] + list(dark), o, r, n), facade_holes() as holes:
            if fi == 0:
                door(g, 1.2, 0.9, 2.1, col="steel_dark", sur=0.14, sur_col="concrete", glass=None, double=False,
                     panels=True, frame_d=0.1)
                sbox(g, (1.2, 0.08, 0.3), (1.3, 0.16, 0.6), "concrete", "stone", "ZxXY")
                wall_lamp(g, 1.2, 2.85, reach=0.45, shade="black", lit=True)
                barred_window(g, dark, rng, 3.45, 1.1, 1.3, 1.0, lit=0.35, bars=6)
                qbox(g, (3.45, 1.02, 0.17), (1.5, 0.05, 0.3), "wood_dark", "cloth", "ZYyxX")
                qbox(g, (2.35, 2.55, 0.01), (0.55, 0.25, 0.02), "black", "metal", "ZxXyY")
                sign_text(g, rng, 2.35, 2.55, 0.02, 0.45, 0.12, "white", 5)
            elif fi == 1:
                barred_window(g, dark, rng, width / 2, 1.6, 0.7, 0.6, bars=3)
            elif fi == 2:
                barred_window(g, dark, rng, width / 2, 1.1, 1.0, 1.0, lit=0.3, bars=5)
            else:
                barred_window(g, dark, rng, 2.6, 1.1, 1.0, 1.0, lit=0.3, bars=5)
                g.rbox((1.0, 1.45, 0.08), (0.3, 0.42, 0.16), "dark_green", 0, "metal", bevel=0.02)
                g.box((1.0, 1.52, 0.18), (0.08, 0.2, 0.06), "black", 0, "metal")
                g.tube((1.0, 1.24, 0.06), (1.0, 0.4, 0.06), 0.012, 0.012, "black", 0, "metal", sides=4)
                g.box((3.6, 1.55, 0.02), (0.05, 0.05, 0.04), "steel_dark", 0, "metal")
                g.lathe((3.6, 1.0, 0.16), (0, 1, 0), [(0.0, 0.0), (0.1, 0.0), (0.15, 0.32), (0.16, 0.34)], "red", 0,
                        "metal", sides=8, caps=False)
                g.tube((3.47, 1.32, 0.16), (3.6, 1.53, 0.04), 0.008, 0.008, "steel_dark", 0, "metal", sides=3)
                g.tube((3.73, 1.32, 0.16), (3.6, 1.53, 0.04), 0.008, 0.008, "steel_dark", 0, "metal", sides=3)
            holed_wall(g, 0.05, width - 0.05, 0.0, 3.2, holes, "brick")
            rain_streaks(g, rng, 0.2, width - 0.2, 3.15, 6, ("brick_dark", "brick_dark", "soot"), length=(0.5, 2.0),
                         width=(0.05, 0.18), z=0.004, holes=list(holes) + [(0.65, 0.0, 1.75, 2.4)] * (fi == 0))
    # stove pipe through the roof
    sp = v3(1.7, 3.59, -1.3)
    g.lathe(sp, (0, 1, 0), [(0.16, 0.0), (0.1, 0.08), (0.08, 0.1)], "black", 0, "metal", sides=8, caps=False)
    g.tube(sp, sp + v3(0, 0.36, 0), 0.075, 0.075, "black", 0, "metal", sides=8, caps=False, smooth=True)
    g.cone(sp + v3(0, 0.42, 0), sp + v3(0, 0.52, 0), 0.17, "black", 0, "metal", sides=8)
    for k in range(3):
        a = 2 * math.pi * k / 3
        g.tube(sp + v3(math.cos(a) * 0.07, 0.36, math.sin(a) * 0.07), sp + v3(math.cos(a) * 0.12, 0.43, math.sin(a) * 0.12),
               0.008, 0.008, "black", 0, "metal", sides=3, caps=False)
    write_static(os.path.join(OUT, "guard_house.glb"), with_windows(g, dark))
    collide("guard_house", ((0, 1.8, 0), (5, 3.6, 4)))


def kennel():
    """Guard-dog run, 6 x 4 m, 2 m high: concrete slab with a drain gutter, galvanised tube posts and rails,
    chain-link on all sides, a hinged gate with a padlocked latch, corrugated sheets over the back half; a
    timber doghouse with a felt-covered gable roof and straw, a galvanised water trough and a feeding bowl."""
    g = Geo()
    rng = random.Random(126)
    W, D, H = 6.0, 4.0, 2.0
    hw, hd = W / 2 - 0.05, D / 2 - 0.05
    sbox(g, (0, 0.06, 0), (W + 0.2, 0.12, D + 0.2), "concrete", "stone", "xXzZY")
    sbox(g, (0, 0.122, 1.35), (W - 0.4, 0.004, 0.12), "concrete_dark", "stone", "Y")
    for k in range(4):
        x, z = rng.uniform(-2.4, 2.4), rng.uniform(-1.6, 1.6)
        quad(g, [(x, 0.123, z + 0.5), (x + 0.8, 0.123, z + 0.4), (x + 0.7, 0.123, z), (x + 0.1, 0.123, z - 0.1)],
             rng.choice(["concrete_dark", "sandbag_dark"]), "stone")
    gx0, gx1 = 1.0, 2.0
    posts = [(-hw, -hd), (0, -hd), (hw, -hd), (-hw, hd), (-1.0, hd), (gx0 - 0.05, hd), (gx1 + 0.05, hd), (hw, hd),
             (-hw, 0), (hw, 0)]
    for x, z in posts:
        g.tube((x, 0.12, z), (x, H, z), 0.035, 0.035, "steel", 0, "metal", sides=6, smooth=True)
        g.lathe((x, H, z), (0, 1, 0), [(0.045, 0.0), (0.045, 0.03), (0.0, 0.06)], "steel_dark", 0, "metal", sides=6)
    for p, q in (((-hw, -hd), (hw, -hd)), ((-hw, hd), (gx0 - 0.05, hd)), ((gx1 + 0.05, hd), (hw, hd)),
                 ((-hw, -hd), (-hw, hd)), ((hw, -hd), (hw, hd))):
        for y in (0.2, H - 0.04):
            g.tube((p[0], y, p[1]), (q[0], y, q[1]), 0.022, 0.022, "steel", 0, "metal", sides=5, caps=False)
    chain_link(g, -hw, hw, 0.2, H - 0.05, -hd, mesh=0.2)
    chain_link(g, -hw, gx0 - 0.05, 0.2, H - 0.05, hd, mesh=0.2)
    chain_link(g, gx1 + 0.05, hw, 0.2, H - 0.05, hd, mesh=0.2)
    for o, r, nn in (((hw, 0, hd), (0, 0, -1), (1, 0, 0)), ((-hw, 0, -hd), (0, 0, 1), (-1, 0, 0))):
        with frame(g, o, r, nn):
            chain_link(g, 0, 2 * hd, 0.2, H - 0.05, 0.0, mesh=0.2)
    # gate leaf with hinges, latch and padlock
    gz = hd + 0.03
    for p, q in (((gx0, 0.18), (gx1, 0.18)), ((gx0, 1.88), (gx1, 1.88)), ((gx0, 0.18), (gx0, 1.88)),
                 ((gx1, 0.18), (gx1, 1.88)), ((gx0, 0.18), (gx1, 1.88))):
        g.tube((p[0], p[1], gz), (q[0], q[1], gz), 0.02, 0.02, "steel", 0, "metal", sides=5)
    chain_link(g, gx0 + 0.02, gx1 - 0.02, 0.2, 1.86, gz, mesh=0.2)
    for y in (0.4, 1.6):
        g.tube((gx1 + 0.05, y - 0.06, gz), (gx1 + 0.05, y + 0.06, gz), 0.04, 0.04, "steel_dark", 0, "metal", sides=6)
    g.box((gx0 - 0.03, 1.1, gz + 0.02), (0.14, 0.05, 0.03), "steel_dark", 0, "metal")
    g.rbox((gx0 - 0.05, 1.0, gz + 0.05), (0.06, 0.08, 0.03), "gold_dark", 0, "metal", bevel=0.008)
    qbox(g, (-2.0, 1.3, hd + 0.03), (0.46, 0.3, 0.012), "red_dark", "metal", "ZzxXyY")
    sign_text(g, rng, -2.0, 1.33, hd + 0.036, 0.38, 0.12, "white", 4)
    # corrugated roof over the back half
    sheet_rows(g, (-hw - 0.1, 2.08, 0.15), (hw + 0.1, 2.08, 0.15), (-hw - 0.1, 2.02, -hd - 0.15), 2,
               ["iron", "roof_dark"], rng, lift=0.03, patch_cols=("rust",), patches=2)
    g._oriented([v3(-hw - 0.1, 2.0, 0.15), v3(hw + 0.1, 2.0, 0.15), v3(hw + 0.1, 1.95, -hd - 0.15),
                 v3(-hw - 0.1, 1.95, -hd - 0.15)], v3(0, -1, 0), "brown_dark", 0, "metal")
    for k in range(7):
        x = -hw + k * (2 * hw) / 6
        g.tube((x, 2.08, 0.15), (x, 2.02, -hd - 0.15), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
    # doghouse
    cx, cz = -1.7, -1.0
    w, d, hw_ = 1.1, 1.3, 0.75
    y0 = 0.12
    qbox(g, (cx, y0 + 0.05, cz), (w + 0.1, 0.1, d + 0.1), "wood_dark", "cloth", "xXzZY")
    qbox(g, (cx, y0 + 0.1 + hw_ / 2, cz), (w, hw_, d), "wood", "cloth", "xXzZ")
    ridge = y0 + 0.1 + hw_ + 0.42
    for zs in (1, -1):
        zz = cz + zs * d / 2
        g._oriented([v3(cx - w / 2, y0 + 0.1 + hw_, zz), v3(cx + w / 2, y0 + 0.1 + hw_, zz), v3(cx, ridge, zz)],
                    v3(0, 0, zs), "wood", 0, "cloth")
    for o, r, n, width in faces(w, d):
        o, r, n = v3(o) + v3(cx, y0 + 0.1, cz), v3(r), v3(n)
        with frame(g, o, r, n):
            for k in range(1, 5):
                qbox(g, (width / 2, k * 0.15, 0.003), (width, 0.012, 0.006), "wood_dark", "cloth", "Z")
    zf = cz + d / 2 + 0.004
    arch = [(cx - 0.22, y0 + 0.1), (cx + 0.22, y0 + 0.1), (cx + 0.22, y0 + 0.45)]
    for k in range(1, 6):
        a = math.pi * k / 6
        arch.append((cx + 0.22 * math.cos(a), y0 + 0.45 + 0.18 * math.sin(a)))
    arch.append((cx - 0.22, y0 + 0.45))
    g.poly([v3(x, y, zf) for x, y in arch], "black", 0, "stone")
    for sx in (-1, 1):
        mid = v3(cx + sx * (w / 4 + 0.04), (ridge + y0 + 0.1 + hw_) / 2 - 0.01, cz)
        ang = math.degrees(math.atan2(0.42, w / 2)) * -sx
        g.rbox(mid, (w / 2 + 0.2, 0.04, d + 0.3), "roof_dark", 0, "cloth", bevel=0.01, rot=euler_deg(0, 0, ang))
    g.tube((cx, ridge + 0.02, cz - d / 2 - 0.15), (cx, ridge + 0.02, cz + d / 2 + 0.15), 0.03, 0.03, "black", 0,
           "cloth", sides=4)
    for _ in range(7):  # straw
        x, z = cx + rng.uniform(-0.45, 0.45), zf + rng.uniform(0.0, 0.35)
        a = rng.uniform(0, math.pi)
        dx, dz = math.cos(a) * 0.18, math.sin(a) * 0.18
        quad(g, [(x - dx, 0.125, z - dz), (x + dx, 0.125, z + dz), (x + dx + 0.03, 0.125, z + dz + 0.03),
                 (x - dx + 0.03, 0.125, z - dz + 0.03)][::-1], rng.choice(["khaki", "sandbag", "gold_dark"]), "cloth")
    # water trough and bowl
    tx, tz = 1.6, -1.45
    for sx in (-1, 1):
        qbox(g, (tx + sx * 0.5, 0.3, tz), (0.03, 0.36, 0.4), "steel", "metal", "xXY")
    for sz in (-1, 1):
        qbox(g, (tx, 0.3, tz + sz * 0.2), (1.03, 0.36, 0.03), "steel", "metal", "zZY")
    qbox(g, (tx, 0.4, tz), (0.97, 0.01, 0.37), "window", "metal", "Y")
    g.lathe((0.4, 0.12, -1.2), (0, 1, 0), [(0.0, 0.0), (0.12, 0.0), (0.15, 0.07), (0.13, 0.075), (0.11, 0.02)],
            "steel_dark", 0, "metal", sides=10, caps=False)
    write_static(os.path.join(OUT, "kennel.glb"), g)
    collide("kennel", ((0, 1, 0), (6, 2, 4)))


# ---------------------------------------------------------------------------
# Radio Kaldor
# ---------------------------------------------------------------------------

def band_window(g, dark, rng, x, y0, y1, w, floors, lit, spandrel="bronze_dark", frame_col="bronze_dark",
                sur_col="concrete_light", depth=0.16):
    """Vertical window band over several storeys on a wall frame (surface at z=0): one tall pane (lit or dark
    node) with a centre mullion and transoms, bronze spandrel panels at the floor lines, a projecting stone
    surround (deep reveals) and a sill."""
    tgt, col, mat = pane_target(g, dark, rng, lit)
    tgt.poly([v3(x - w / 2, y0, 0.01), v3(x + w / 2, y0, 0.01), v3(x + w / 2, y1, 0.01), v3(x - w / 2, y1, 0.01)],
             col, 0, mat)
    for sx in (-1, 1):  # jambs
        sbox(g, (x + sx * (w / 2 + 0.07), (y0 + y1) / 2, depth / 2), (0.14, y1 - y0 + 0.02, depth), sur_col, "stone",
             "ZxX")
    qbox(g, (x, y1 + 0.08, depth / 2), (w + 0.28, 0.16, depth), sur_col, "stone", "ZyYxX")
    qbox(g, (x, y0 - 0.06, depth / 2 + 0.03), (w + 0.36, 0.12, depth + 0.06), sur_col, "stone", "ZYyxX")
    qbox(g, (x, (y0 + y1) / 2, 0.03), (0.07, y1 - y0, 0.04), frame_col, "metal", "ZxX")
    for f in floors:  # spandrels at the floor lines
        qbox(g, (x, f, 0.035), (w, 0.7, 0.03), spandrel, "metal", "ZyY")
        for k in (-1, 1):
            qbox(g, (x + k * w / 4, f, 0.055), (0.04, 0.5, 0.01), "bronze", "metal", "Z")
    yy = y0 + 1.15
    while yy < y1 - 0.5:
        if all(abs(yy - f) > 0.5 for f in floors):
            qbox(g, (x, yy, 0.03), (w, 0.05, 0.04), frame_col, "metal", "ZyY")
        yy += 1.15


@tessellation(0.06, 16)
def radio_house():
    """Radio Kaldor broadcasting house, 1930s monumental: 36 x 20 x 16 m main block (granite plinth, light
    stucco, vertical window bands with bronze spandrels, crisp frieze and cornice), a projecting centre with a
    deep loggia behind four fluted columns (entrance doors, lanterns, coffered soffit; the loggia floor is one
    0.12 m step), the station name on the entablature, and a central tower to 25.8 m with a large relief of
    the Directorate emblem, flanking window slots, a stepped crown and a short antenna with a red lamp (28.9 m).
    Roof: wire aerial on posts, vents, skylights. Dark panes in win_a / win_b."""
    g = Geo()
    dark = (Geo(), Geo())
    rng = random.Random(131)
    H = 16.0
    zw, zc, zl = 9.4, 10.0, 6.4  # wing front, centre front, loggia back wall
    FLOORS = (4.0, 7.6, 11.1)
    # body: wings, centre block behind the loggia, portal piers, entablature
    for sx in (-1, 1):
        sbox(g, (sx * 12.5, H / 2, (zw - 10) / 2), (11.0, H, zw + 10), "plaster", "stone", "xXzZ")
        sbox(g, (sx * 6.0, H / 2, (zc + zl) / 2), (2.0, H, zc - zl), "plaster", "stone", "xXZ")
    sbox(g, (0, H / 2, (zl - 10) / 2), (14.0, H, zl + 10), "plaster", "stone", "zZ")
    sbox(g, (0, (H + 7.5) / 2, (zc + zl) / 2), (10.0, H - 7.5, zc - zl), "plaster", "stone", "Zy")
    sbox(g, (0, H - 0.01, 0), (35.6, 0.02, 19.6), "asphalt", "stone", "Y")
    # plinth: granite skins along every face (split at the loggia)
    for o, r, n, width in faces(36.0, 20.0):
        o, r, n = v3(o), v3(r), v3(n)
        if n[2] > 0.5:
            continue
        mid = o + r * width / 2 + n * 0.05
        sbox(g, mid + v3(0, 0.6, 0), np.abs(r * (width + 0.1) + n * 0.1) + v3(0, 1.2, 0), "concrete_dark", "stone",
             "xXzZY")
    for x0, x1, z in ((-18.05, -7.0, zw), (7.0, 18.05, zw), (-7.05, -5.0, zc), (5.0, 7.05, zc)):
        sbox(g, ((x0 + x1) / 2, 0.6, z + 0.05), (x1 - x0, 1.2, 0.1), "concrete_dark", "stone", "ZYxX")
    for sx in (-1, 1):
        sbox(g, (sx * 7.0, 0.6, (zw + zc) / 2 + 0.05), (0.1, 1.2, zc - zw), "concrete_dark", "stone", "xXY")
    # frieze and cornice
    for o, r, n, width in faces(36.0, 20.0):
        o, r, n = v3(o), v3(r), v3(n)
        if n[2] > 0.5:
            for x0, x1, z in ((-18.0, -7.0, zw), (7.0, 18.0, zw), (-7.0, 7.0, zc)):
                sbox(g, ((x0 + x1) / 2, 15.0, z + 0.04), (x1 - x0, 0.5, 0.08), "concrete_light", "stone", "ZyYxX")
                g.rbox(((x0 + x1) / 2, 15.75, z + 0.15), (x1 - x0 + 0.3, 0.3, 0.6), "concrete_light", 0, "stone",
                       bevel=0.03)
            continue
        mid = o + r * width / 2
        qbox(g, mid + n * 0.04 + v3(0, 15.0, 0), np.abs(r * width + n * 0.08) + v3(0, 0.5, 0), "concrete_light",
             "stone", "xXzZyY")
        g.rbox(mid + n * 0.15 + v3(0, 15.75, 0), np.abs(r * (width + 0.3) + n * 0.6) + v3(0, 0.3, 0),
               "concrete_light", 0, "stone", bevel=0.03)
    for sx in (-1, 1):
        g._oriented([v3(sx * 7.0, 15.6, zw + 0.45), v3(sx * 7.0, 15.6, zc + 0.45), v3(sx * 7.0, 15.9, zc + 0.45),
                     v3(sx * 7.0, 15.9, zw + 0.45)], v3(sx, 0, 0), "concrete_light", 0, "stone")
    # window bands
    def bands(o, r, n, x0, x1, step):
        with frame([g] + list(dark), o, r, n):
            cnt = int((x1 - x0) / step)
            pad = (x1 - x0 - cnt * step) / 2
            for k in range(cnt):
                x = x0 + pad + step * (k + 0.5)
                band_window(g, dark, rng, x, 4.3, 14.4, 1.3, FLOORS[1:], 0.06)
                band_window(g, dark, rng, x, 1.6, 3.3, 1.2, (), 0.1)
                if k < cnt - 1:  # pilaster fin between the bands
                    sbox(g, (x + step / 2, 8.9, 0.08), (0.36, 11.6, 0.16), "concrete_light", "stone", "ZxXY")
            grime(g, rng, 0.3, x1 - 0.3, 1.3, 14.6, int(x1 - x0) // 3, cols=("plaster_dark", "concrete"), z=0.004,
                  w=(0.15, 0.5), h=(1.5, 5.0), top=True)
    bands((-18.0, 0, zw), (1, 0, 0), (0, 0, 1), 0.0, 11.0, 2.4)
    bands((7.0, 0, zw), (1, 0, 0), (0, 0, 1), 0.0, 11.0, 2.4)
    bands((18.0, 0, -10.0), (-1, 0, 0), (0, 0, -1), 0.0, 36.0, 2.4)
    bands((18.0, 0, zw), (0, 0, -1), (1, 0, 0), 0.0, 19.4, 2.4)
    bands((-18.0, 0, -10.0), (0, 0, 1), (-1, 0, 0), 0.0, 19.4, 2.4)
    # portal piers: lanterns, name panels; columns; loggia
    with frame([g] + list(dark), (-7.0, 0, zc), (1, 0, 0), (0, 0, 1)):
        for x in (1.0, 13.0):
            sbox(g, (x, 8.9, 0.05), (1.2, 11.6, 0.1), "concrete_light", "stone", "ZxX")
            band_window(g, dark, rng, x, 4.3, 14.4, 0.6, FLOORS[1:], 0.1)
    for x in (-3.75, -1.25, 1.25, 3.75):
        column(g, x, 0.12, 7.5, zc - 0.7, 0.4, color="marble", base_col="concrete_light", flutes=12)
    sbox(g, (0, 0.06, (zc + zl) / 2), (10.0, 0.12, zc - zl), "marble", "stone", "YZ")
    for k in range(5):  # floor slabs
        sbox(g, (-5.0 + k * 2.5, 0.125, (zc + zl) / 2), (0.03, 0.01, zc - zl), "concrete_light", "stone", "Y")
    for x in (-2.5, 0.0, 2.5):  # coffers
        sbox(g, (x, 7.38, (zc + zl) / 2), (0.25, 0.25, zc - zl), "concrete_light", "stone", "yxX")
    sbox(g, (0, 7.38, (zc + zl) / 2), (10.0, 0.25, 0.25), "concrete_light", "stone", "yzZ")
    with frame([g] + list(dark), (-5.0, 0, zl), (1, 0, 0), (0, 0, 1)):
        for x in (2.2, 5.0, 7.8):
            door(g, x, 1.8, 3.6, col="bronze_dark", sur=0.2, sur_col="marble", glass="window", double=True,
                 transom_h=0.9, frame_d=0.14)
        band_window(g, dark, rng, 5.0, 5.2, 7.2, 6.4, (), 0.3)
        for x in (0.7, 9.3):
            wall_lamp(g, x, 3.4, reach=0.4, shade="bronze_dark", lit=True)
    for sx in (-1, 1):  # bronze lanterns on the loggia side walls
        p = v3(sx * 4.98, 3.2, zc - 1.6)
        g.box(p, (0.06, 0.4, 0.3), "bronze_dark", 0, "metal")
        g.tube(p, p + v3(-sx * 0.35, 0.1, 0), 0.03, 0.03, "bronze_dark", 0, "metal", sides=4)
        c = p + v3(-sx * 0.42, -0.2, 0)
        g.box(c + v3(0, 0.22, 0), (0.34, 0.06, 0.34), "bronze_dark", 0, "metal", taper=(0.4, 0.4))
        g.box(c, (0.26, 0.4, 0.26), "glow_window", 0, "glow")
        g.box(c - v3(0, 0.23, 0), (0.3, 0.06, 0.3), "bronze_dark", 0, "metal")
    # entablature: station name, relief band
    sbox(g, (0, 8.75, zc + 0.03), (8.6, 1.3, 0.06), "concrete_light", "stone", "ZyYxX")
    sign_text(g, rng, 0, 8.75, zc + 0.06, 7.6, 0.8, "bronze", 12)
    for k in range(9):
        sbox(g, (-4.0 + k, 10.1, zc + 0.05), (0.5, 0.5, 0.1), "concrete_light", "stone", "ZyYxX")
    # tower
    TW, TZ0, TZ1, TH = 11.0, 1.0, zc, 25.0
    sbox(g, (0, (H + TH) / 2, (TZ0 + TZ1) / 2), (TW, TH - H, TZ1 - TZ0), "plaster", "stone", "xXzZ")
    tcz = (TZ0 + TZ1) / 2
    for o, r, n, width in faces(TW, TZ1 - TZ0):
        o, r, n = v3(o) + v3(0, 0, tcz), v3(r), v3(n)
        with frame([g] + list(dark), o, r, n):
            for x in (0.35, width - 0.35):
                sbox(g, (x, (H + TH) / 2, 0.06), (0.7, TH - H, 0.12), "concrete_light", "stone", "ZxX")
            if n[2] > 0.5:
                for x in (1.7, width - 1.7):
                    band_window(g, dark, rng, x, 16.8, 24.0, 0.7, (), 0.15)
                g.rbox((width / 2, 20.6, 0.06), (5.2, 5.2, 0.12), "concrete_light", 0, "stone", bevel=0.05)
                emblem(g, (width / 2, 20.6, 0.12), 2.2)
                for k in range(2):
                    sbox(g, (width / 2, 17.4 - k * 0.0, 0.08), (4.4, 0.24, 0.16), "concrete_light", "stone", "ZyYxX")
            else:
                for x in np.arange(2.0, width - 1.5, 1.8):
                    band_window(g, dark, rng, x, 16.8, 24.0, 0.8, (20.4,), 0.12)
            sbox(g, (width / 2, 24.4, 0.05), (width, 0.6, 0.1), "concrete_light", "stone", "ZyYxX")
            grime(g, rng, 0.8, width - 0.8, 16.2, 24.0, 4, cols=("plaster_dark",), z=0.004, w=(0.15, 0.5),
                  h=(1.5, 4.0), top=True)
    g.rbox((0, 25.15, tcz), (TW + 0.4, 0.3, TZ1 - TZ0 + 0.4), "concrete_light", 0, "stone", bevel=0.03)
    sbox(g, (0, 25.5, tcz), (7.0, 0.6, 5.6), "concrete_light", "stone", "xXzZY")
    g.rbox((0, 25.85, tcz), (5.0, 0.1, 3.6), "concrete", 0, "stone", bevel=0.02)
    # antenna with a red lamp
    a0 = v3(0, 25.9, tcz)
    g.tube(a0, a0 + v3(0, 2.8, 0), 0.08, 0.05, "steel_dark", 0, "metal", sides=6)
    g.lathe(a0, (0, 1, 0), [(0.18, 0), (0.16, 0.1), (0.18, 0.2), (0.15, 0.3), (0.17, 0.4), (0.0, 0.45)], "white", 0,
            "stone", sides=8)
    for y, L_ in ((26.8, 1.4), (27.6, 1.0)):
        g.tube(a0 + v3(-L_ / 2, y - 25.9, 0), a0 + v3(L_ / 2, y - 25.9, 0), 0.025, 0.025, "steel_dark", 0, "metal",
               sides=4)
        for sx in (-1, 1):
            g.lathe(a0 + v3(sx * L_ / 2, y - 25.9, 0), (0, -1, 0), [(0.05, 0), (0.04, 0.1), (0.0, 0.12)], "white", 0,
                    "stone", sides=5)
    g.lathe(a0 + v3(0, 2.8, 0), (0, 1, 0), [(0.08, 0), (0.09, 0.08), (0.0, 0.2)], "glow_red", 0, "glow", sides=8)
    for sx in (-1, 1):  # guys
        wire(g, a0 + v3(0, 2.2, 0), a0 + v3(sx * 2.4, 0, sx * 1.6), "steel_dark", r=0.01)
    # roof: wire aerial between posts, vents, skylights
    for sx in (-1, 1):
        for z in (-6.0, 3.0):
            g.tube((sx * 15.0, H, z), (sx * 15.0, H + 3.0, z), 0.05, 0.04, "steel_dark", 0, "metal", sides=5)
        wire(g, (sx * 15.0, H + 2.9, -6.0), (sx * 15.0, H + 2.9, 3.0), "steel", sag=0.25, n=6)
        wire(g, (sx * 15.0, H + 2.7, -1.5), (sx * 5.6, 22.0, 4.0), "steel", sag=0.3, n=6)
        g.rbox((sx * 11.0, H + 0.35, -5.0), (3.0, 0.7, 1.6), "concrete", 0, "stone", bevel=0.03)
        g.box((sx * 11.0, H + 0.75, -5.0), (2.8, 0.1, 1.4), "window", 0, "metal", taper=(0.8, 0.6))
        for x in (sx * 9.0, sx * 13.0):
            g.tube((x, H, 6.0), (x, H + 0.6, 6.0), 0.12, 0.12, "steel_dark", 0, "metal", sides=6)
            g.lathe((x, H + 0.6, 6.0), (0, 1, 0), [(0.0, 0.0), (0.3, 0.02), (0.24, 0.16), (0.0, 0.22)], "iron", 0,
                    "metal", sides=8)
    write_static(os.path.join(OUT, "radio_house.glb"), with_windows(g, dark))
    collide("radio_house", ((0, 8, 0), (36, 16, 20)))


def radio_mast():
    """Self-supporting steel lattice mast, 40 m: square section tapering from 2.6 m to 0.7 m, four legs on
    porcelain base insulators on a concrete footing, girts and zig-zag bracing, aviation red / white bands, rest
    platforms at 20 and 38.6 m with railings, lightning rod, four guys to anchors 5.8 m out (with egg insulators),
    a feeder line. The red aviation lights (top and mid-height) are the emissive node "beacon"."""
    g = Geo()
    bc = Geo()
    rng = random.Random(132)
    Hm, y0 = 40.0, 1.35
    b0, b1 = 1.3, 0.35

    def hw(y):
        return b0 + (b1 - b0) * (y - y0) / (Hm - y0)

    def band(y):
        return "red" if int((y - y0) / ((Hm - y0) / 7)) % 2 == 0 else "stripe_white"
    qbox(g, (0, 0.3, 0), (3.0, 0.6, 3.0), "concrete", "stone", "xXzZY")
    g.box((0, 0.65, 0), (3.0, 0.1, 3.0), "concrete", 0, "stone", taper=(0.95, 0.95))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = v3(sx * b0, 0.7, sz * b0)
            g.rbox(p + v3(0, 0.04, 0), (0.45, 0.08, 0.45), "steel_dark", 0, "metal", bevel=0.01)
            g.lathe(p + v3(0, 0.08, 0), (0, 1, 0), [(0.14, 0.0), (0.18, 0.06), (0.12, 0.12), (0.17, 0.18), (0.11, 0.24),
                                                    (0.16, 0.3), (0.1, 0.36), (0.12, 0.45), (0.0, 0.47)], "cream", 0,
                    "stone", sides=10, crease=60)
    n = 20
    ys = [y0 + (Hm - y0) * i / n for i in range(n + 1)]
    corners = lambda y: [v3(sx * hw(y), y, sz * hw(y)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(n):
        ya, yb = ys[i], ys[i + 1]
        ca, cb = corners(ya), corners(yb)
        col = band((ya + yb) / 2)
        for k in range(4):
            g.tube(ca[k], cb[k], 0.07 - 0.03 * i / n, 0.07 - 0.03 * (i + 1) / n, col, 0, "metal", sides=5, caps=False)
            a, b = ca[k], ca[(k + 1) % 4]
            beam(g, a, b, 0.06, 0.06, col, "metal", faces="xXzZ")
            p, q = (ca[k], cb[(k + 1) % 4]) if i % 2 == 0 else (ca[(k + 1) % 4], cb[k])
            beam(g, p, q, 0.05, 0.05, col, "metal", faces="xXzZ")
    for k in range(4):
        beam(g, corners(Hm)[k], corners(Hm)[(k + 1) % 4], 0.08, 0.08, "red", "metal", faces="xXzZY")
    # platforms
    for yp in (20.0, 38.6):
        h_ = hw(yp) + 0.45
        qbox(g, (0, yp, 0), (2 * h_, 0.06, 2 * h_), "steel_dark", "metal", "xXzZYy")
        for k in range(6):
            qbox(g, (-h_ + (k + 0.5) * 2 * h_ / 6, yp + 0.032, 0), (0.02, 0.005, 2 * h_), "black", "metal", "Y")
        railing(g, [(-h_, yp, -h_), (h_, yp, -h_), (h_, yp, h_), (-h_, yp, h_)], h=1.0, col="stripe_white",
                post_step=1.2, closed=True, toe=False)
    # beacons: black housings, red glass (node "beacon")
    for p in [v3(0, Hm + 0.08, 0)] + [v3(sx * (hw(20.0) + 0.4), 20.06, sz * (hw(20.0) + 0.4))
                                      for sx, sz in ((1, 1), (-1, -1))]:
        g.lathe(p, (0, 1, 0), [(0.14, 0.0), (0.14, 0.1), (0.12, 0.12)], "black", 0, "metal", sides=8)
        bc.lathe(p + v3(0, 0.12, 0), (0, 1, 0), [(0.11, 0.0), (0.12, 0.1), (0.1, 0.2), (0.05, 0.26), (0.0, 0.27)],
                 "glow_red", 0, "glow", sides=10)
        g.lathe(p + v3(0, 0.39, 0), (0, 1, 0), [(0.06, 0.0), (0.0, 0.05)], "black", 0, "metal", sides=6)
    g.tube((0.2, Hm, 0.2), (0.2, Hm + 0.9, 0.2), 0.025, 0.012, "steel", 0, "metal", sides=4)
    # guys with egg insulators and anchors
    yg = 26.0
    for sx, sz in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        top = v3(sx * hw(yg), yg, sz * hw(yg))
        anc = v3(sx * 4.1, 0.35, sz * 4.1)
        g.rbox(anc + v3(0, -0.1, 0), (0.7, 0.5, 0.7), "concrete", 0, "stone", bevel=0.04)
        g.tube(anc + v3(0, 0.15, 0), anc + v3(0, 0.3, 0), 0.06, 0.06, "rust", 0, "metal", sides=5)
        pa = anc + v3(0, 0.3, 0)
        d = top - pa
        for t0, t1 in ((0.0, 0.08), (0.1, 0.55), (0.57, 1.0)):
            g.tube(pa + d * t0, pa + d * t1, 0.012, 0.012, "steel_dark", 0, "metal", sides=3, caps=False)
        for t in (0.09, 0.56):
            g.sphere(pa + d * t, (0.07, 0.07, 0.07), "cream", 0, "stone", rings=3, segs=6)
        g.box(pa + d * 0.04, (0.05, 0.05, 0.05), "steel_dark", 0, "metal")
    # feeder from the base
    for k in range(4):
        z = -1.6 - k * 0.6
        g.tube((0.3, 0.0, z), (0.3, 0.9, z), 0.03, 0.03, "wood_dark", 0, "cloth", sides=4)
    curve_tube(g, [(0.3, 1.1, 0.0), (0.3, 0.9, -1.4), (0.3, 0.88, -3.4)], 0.02, "black", sides=4)
    write_static(os.path.join(OUT, "radio_mast.glb"), [("mesh", g), ("beacon", bc)])
    collide("radio_mast", ((0, 3, 0), (3, 6, 3)))


def relay_station():
    """Radio relay hut, 6 x 5 x 4 m: cast-concrete walls on a plinth, flat roof slab with a drip edge, steel
    door with a lamp and a warning plate, barred window (win_a), louvred vents; a three-leg lattice antenna on
    the roof with dipole arms and insulators; feeder cables in a tray down the wall into the hut, a wall-mounted
    switch cabinet with conduits to the ground and a cable on short posts."""
    g = Geo()
    dark = (Geo(), Geo())
    rng = random.Random(133)
    W, D, Hh = 6.0, 5.0, 3.7
    sbox(g, (0, 0.2, 0), (W + 0.1, 0.4, D + 0.1), "concrete_dark", "stone", "xXzZY")
    round_corners(g, W, D, 0.0, Hh, 0.06, "concrete")
    g.rbox((0, Hh + 0.12, 0), (W + 0.3, 0.24, D + 0.3), "concrete", 0, "stone", bevel=0.02)
    sbox(g, (0, Hh + 0.245, 0), (W + 0.2, 0.01, D + 0.2), "asphalt", "stone", "Y")
    for fi, (o, r, n, width) in enumerate(faces(W, D)):
        o, r, n = v3(o), v3(r), v3(n)
        with frame([g] + list(dark), o, r, n), facade_holes() as holes:
            for y in (1.2, 2.4):
                sbox(g, (width / 2, y, 0.003), (width - 0.12, 0.03, 0.006), "concrete_dark", "stone", "Z")
            streaks = grime_items(rng, 0.2, width - 0.2, 0.4, Hh, 5, cols=("concrete_dark",), w=(0.15, 0.6),
                                  h=(0.8, 2.6), top=True)
            if fi == 0:
                door(g, 1.5, 1.0, 2.15, col="steel_dark", sur=0.12, sur_col="concrete_dark", glass=None,
                     double=False, panels=True, frame_d=0.08)
                wall_lamp(g, 1.5, 2.85, reach=0.4, shade="dark_green", lit=True)
                qbox(g, (1.5, 1.6, 0.06), (0.32, 0.24, 0.01), "yellow", "metal", "Z")
                sign_text(g, rng, 1.5, 1.6, 0.065, 0.26, 0.1, "black", 3)
                sbox(g, (1.5, 0.08, 0.3), (1.3, 0.16, 0.6), "concrete_dark", "stone", "ZxXY")
                g.rbox((4.2, 1.5, 0.18), (1.0, 1.3, 0.36), "army", 0, "metal", bevel=0.03)  # switch cabinet
                for sx in (-1, 1):
                    qbox(g, (4.2 + sx * 0.245, 1.5, 0.365), (0.47, 1.2, 0.01), "army", "metal", "Z")
                    qbox(g, (4.2 + sx * 0.06, 1.5, 0.375), (0.03, 0.14, 0.02), "black", "metal", "ZxXyY")
                qbox(g, (4.2, 1.95, 0.372), (0.3, 0.2, 0.01), "yellow", "metal", "Z")
                g.box((4.2, 2.18, 0.2), (1.1, 0.06, 0.42), "army", 0, "metal")
                for k in range(3):
                    g.tube((3.9 + k * 0.3, 0.85, 0.2), (3.9 + k * 0.3, 0.0, 0.2), 0.035, 0.035, "steel_dark", 0, "metal",
                           sides=5)
                for x in (2.8, 5.0):  # louvred vents
                    qbox(g, (x, 3.1, 0.02), (0.6, 0.4, 0.04), "steel_dark", "metal", "ZxXyY")
                    for k in range(4):
                        qbox(g, (x, 2.95 + k * 0.1, 0.05), (0.56, 0.02, 0.03), "black", "metal", "ZY")
            elif fi == 2:
                barred_window(g, dark, rng, width / 2, 1.3, 1.0, 0.9, lit=0.3, bars=5)
            elif fi == 1:
                for x in (1.5, 4.5):
                    qbox(g, (x, 3.0, 0.02), (0.6, 0.4, 0.04), "steel_dark", "metal", "ZxXyY")
                    for k in range(4):
                        qbox(g, (x, 2.85 + k * 0.1, 0.05), (0.56, 0.02, 0.03), "black", "metal", "ZY")
            else:
                barred_window(g, dark, rng, 1.6, 1.3, 1.0, 0.9, lit=0.2, bars=5)
                # cable tray down the wall, feeders into the hut
                qbox(g, (3.6, 2.25, 0.1), (0.3, 3.0, 0.05), "steel_dark", "metal", "ZxXyY")
                for k in range(3):
                    g.tube((3.52 + k * 0.08, 3.75, 0.14), (3.52 + k * 0.08, 0.8, 0.14), 0.02, 0.02, "black", 0,
                           "metal", sides=4, caps=False)
                g.rbox((3.6, 0.65, 0.12), (0.4, 0.3, 0.24), "steel_dark", 0, "metal", bevel=0.02)
            holed_wall(g, 0.06, width - 0.06, 0.0, Hh, holes, "concrete")
            draw_grime(g, streaks, z=0.005)
    # lattice antenna on the roof (three legs)
    base = v3(1.2, Hh + 0.25, -0.8)
    Ha, ra0, ra1 = 3.8, 0.4, 0.18
    legs = [base + v3(math.cos(a) * ra0, 0, math.sin(a) * ra0) for a in (0.3, 0.3 + 2.094, 0.3 + 4.189)]
    tops = [base + v3(math.cos(a) * ra1, Ha, math.sin(a) * ra1) for a in (0.3, 0.3 + 2.094, 0.3 + 4.189)]
    for k in range(3):
        g.rbox(legs[k] + v3(0, 0.05, 0), (0.22, 0.1, 0.22), "concrete_dark", 0, "stone", bevel=0.01)
        g.tube(legs[k], tops[k], 0.03, 0.022, "steel", 0, "metal", sides=4, caps=False)
    nseg = 8
    for i in range(nseg):
        t0, t1 = i / nseg, (i + 1) / nseg
        for k in range(3):
            a0 = legs[k] + (tops[k] - legs[k]) * t0
            b0_ = legs[(k + 1) % 3] + (tops[(k + 1) % 3] - legs[(k + 1) % 3]) * t0
            b1_ = legs[(k + 1) % 3] + (tops[(k + 1) % 3] - legs[(k + 1) % 3]) * t1
            g.tube(a0, b0_, 0.012, 0.012, "steel", 0, "metal", sides=3, caps=False)
            g.tube(a0, b1_, 0.01, 0.01, "steel", 0, "metal", sides=3, caps=False)
    top = base + v3(0, Ha, 0)
    g.tube(top, top + v3(0, 1.1, 0), 0.03, 0.02, "steel", 0, "metal", sides=5)
    for y, L_ in ((Ha + 0.4, 1.6), (Ha + 0.9, 1.1), (Ha - 0.9, 2.2)):
        p = base + v3(0, y, 0)
        g.tube(p + v3(-L_ / 2, 0, 0), p + v3(L_ / 2, 0, 0), 0.018, 0.018, "steel_dark", 0, "metal", sides=4)
        for sx in (-1, 1):
            g.lathe(p + v3(sx * L_ * 0.35, 0, 0), (1, 0, 0), [(0.035, -0.05), (0.04, 0.0), (0.035, 0.05)], "white", 0,
                    "stone", sides=6, caps=True)
    g.lathe(top + v3(0, 1.1, 0), (0, 1, 0), [(0.05, 0.0), (0.06, 0.06), (0.0, 0.14)], "glow_red", 0, "glow", sides=6)
    curve_tube(g, [base + v3(0, 0.3, 0), base + v3(1.2, 0.1, 0.8), v3(W / 2 - 0.4, Hh + 0.3, -0.8 + 0.8),
                   v3(W / 2 + 0.14, Hh + 0.2, -D / 2 + 1.1)], 0.03, "black", sides=4)
    curve_tube(g, [v3(-W / 2 - 0.15, 0.85, D / 2 - 2.0), v3(-W / 2 - 0.3, 0.25, D / 2 - 2.0),
                   v3(-W / 2 - 1.2, 0.2, D / 2 - 2.0)], 0.03, "black", sides=4)
    write_static(os.path.join(OUT, "relay_station.glb"), with_windows(g, dark))
    collide("relay_station", ((0, 2, 0), (6, 4, 5)))


def _plain_png(rgb, size=(8, 4)):
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", size, rgb).save(buf, "PNG")
    return buf.getvalue()


def billboard():
    """Propaganda billboard: two steel I-section posts at x = +-2.6 on concrete footings, X-bracing and raking
    back struts, a steel-framed 6 x 3 m panel (face centre (0, 4.0, 0.15), facing +z) on timber backing boards
    and stringers, a service walkway with a railing, and three gooseneck floodlights over the top. Everything is
    node "board" (origin at the ground centre); its child "panel" is the plain light face (u 0..1 left to right,
    v 0..1 top to bottom) for the game to put a poster texture on."""
    b = Geo()
    pn = Geo()
    rng = random.Random(134)
    for sx in (-1, 1):
        x = sx * 2.6
        b.rbox((x, 0.15, 0), (0.6, 0.3, 0.6), "concrete", 0, "stone", bevel=0.03)
        ibeam(b, (x, 0.3, -0.1), (x, 5.65, -0.1), 0.3, 0.22, 0.022, 0.014, "gunmetal", (0, 0, 1))
        beam(b, (x, 0.3, -1.6), (x, 3.0, -0.2), 0.1, 0.1, "gunmetal", "metal")
        b.rbox((x, 0.12, -1.6), (0.35, 0.24, 0.35), "concrete", 0, "stone", bevel=0.02)
    for ya, yb in ((0.6, 2.2), (2.2, 0.6)):
        beam(b, (-2.6, ya, -0.1), (2.6, yb, -0.1), 0.08, 0.04, "gunmetal", "metal", up=(0, 0, 1))
    beam(b, (-2.6, 2.3, -0.1), (2.6, 2.3, -0.1), 0.12, 0.08, "gunmetal", "metal", up=(0, 0, 1))
    # backing: boards and stringers
    qbox(b, (0, 4.0, 0.06), (6.0, 3.0, 0.12), "wood_dark", "cloth", "zxXyY")
    for y in (2.75, 4.0, 5.25):
        qbox(b, (0, y, -0.06), (6.2, 0.16, 0.12), "wood", "cloth", "zxXyY")
    for k in range(12):
        qbox(b, (-2.75 + k * 0.5, 4.0, -0.002), (0.012, 3.0, 0.004), "brown_dark", "cloth", "z")
    # frame round the face
    for y, h_ in ((2.45, 0.1), (5.55, 0.1)):
        qbox(b, (0, y, 0.18), (6.2, h_, 0.08), "steel_dark", "metal", "ZyYxX")
    for sx in (-1, 1):
        qbox(b, (sx * 3.05, 4.0, 0.18), (0.1, 3.2, 0.08), "steel_dark", "metal", "ZxXyY")
    # the face (node "panel")
    pn.poly([v3(-3.0, 2.5, 0.15), v3(3.0, 2.5, 0.15), v3(3.0, 5.5, 0.15), v3(-3.0, 5.5, 0.15)], None, 0, "panel",
            uvs=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
    # walkway and railing
    qbox(b, (0, 2.27, 0.45), (6.4, 0.05, 0.7), "steel_dark", "metal", "xXzZYy")
    for k in range(10):
        qbox(b, (-3.0 + (k + 0.5) * 0.64, 2.298, 0.45), (0.02, 0.004, 0.66), "black", "metal", "Y")
    for sx in (-1, 1):
        beam(b, (sx * 2.6, 2.25, 0.0), (sx * 2.6, 2.25, 0.8), 0.08, 0.1, "gunmetal", "metal", up=(0, 1, 0))
        beam(b, (sx * 2.6, 1.6, 0.0), (sx * 2.6, 2.22, 0.75), 0.06, 0.06, "gunmetal", "metal")
    railing(b, [(-3.2, 2.3, 0.78), (3.2, 2.3, 0.78)], h=0.9, col="gunmetal", post_step=1.6, toe=False)
    # floodlights over the top
    for x in (-2.0, 0.0, 2.0):
        curve_tube(b, [(x, 5.6, 0.0), (x, 6.0, 0.15), (x, 6.0, 0.6), (x, 5.9, 0.75)], 0.02, "steel_dark", sides=4)
        c = v3(x, 5.86, 0.78)
        ld = normalize(v3(0, -1.0, -0.6))
        b.lathe(c - ld * 0.12, ld, [(0.0, -0.02), (0.08, 0.0), (0.14, 0.08), (0.16, 0.16)], "dark_green", 0, "metal",
                sides=8, caps=False, crease=50)
        b.lathe(c - ld * 0.12, ld, [(0.15, 0.15), (0.0, 0.13)], "glow_window", 0, "glow", sides=8, caps=False)
    curve_tube(b, [(2.6, 5.6, -0.25), (2.75, 3.0, -0.3), (2.75, 0.5, -0.3), (3.1, 0.0, -0.3)], 0.02, "black", sides=4)
    write_nodes("billboard", [("board", b, (0, 0, 0), [("panel", pn, (0, 0, 0), [])])],
                textures={"panel": _plain_png((226, 220, 204))})
    collide("billboard", ((-2.6, 3, 0), (0.4, 6, 0.4)), ((2.6, 3, 0), (0.4, 6, 0.4)))


def tram():
    """Wrecked 1940s streetcar, 12 x 2.6 m, 3.4 m to the roof (3.85 m over the lowered pantograph): a lofted
    body with rounded ends in crimson and cream livery, belt rail, riveted lower panels with rust and the fleet
    number, a row of windows mostly shot out (glass shards) with soot above, folding doors on the +z side
    (one torn open), windscreens (one smashed), destination boxes, headlamps, lifeguard trays, couplers; roof
    with a resistor box, vents and a bent pantograph; two bogies with spoked wheels, springs and motors."""
    g = Geo()
    rng = random.Random(141)
    sec = [(1.3, 0.75), (1.3, 1.95), (1.3, 2.95), (1.18, 3.17), (0.85, 3.31), (0.4, 3.37), (-0.4, 3.37),
           (-0.85, 3.31), (-1.18, 3.17), (-1.3, 2.95), (-1.3, 1.95), (-1.3, 0.75), (-0.5, 0.72), (0.5, 0.72)]
    xs = [-6.0, -5.93, -5.78, -5.55, -5.2, 5.2, 5.55, 5.78, 5.93, 6.0]

    def sc(x):
        d = abs(x) - 5.2
        return 1.0 if d <= 0 else 0.55 + 0.45 * math.sqrt(max(0.0, 1 - (d / 0.8) ** 2))
    rings = [[v3(x, y, z * sc(x)) for z, y in sec] for x in xs]
    loft(g, rings, "red_dark", "metal", smooth=True, cap0=True, cap1=True, center=(0, 2.0, 0))
    roof = [[v3(x, y + 0.012, z * (sc(x) + 0.006)) for z, y in sec[2:10]] for x in xs]
    loft(g, roof, "grey", "metal", smooth=True, close=False)
    loft(g, roof, "grey", "metal", smooth=True, close=False, flip=True)
    doors = [(3.9, 4.9), (-4.9, -3.9)]
    for zs in (1, -1):
        z = zs * 1.3
        with frame(g, (-5.2 * zs, 0, z), (zs, 0, 0), (0, 0, zs)):
            lx = lambda x: x * zs + 5.2  # world x -> local x
            # cream window band, letterboard, belt rail
            qbox(g, (5.2, 2.45, 0.006), (10.4, 1.0, 0.012), "cream", "metal", "Z")
            qbox(g, (5.2, 1.95, 0.03), (10.4, 0.08, 0.05), "gold_dark", "metal", "ZyY")
            qbox(g, (5.2, 2.93, 0.02), (10.4, 0.05, 0.03), "gold_dark", "metal", "ZyY")
            qbox(g, (5.2, 0.78, 0.025), (10.4, 0.06, 0.05), "black", "metal", "Zy")
            dset = doors if zs > 0 else []
            wins = [-3.0, -1.8, -0.6, 0.6, 1.8, 3.0] if zs > 0 else [-4.2, -3.0, -1.8, -0.6, 0.6, 1.8, 3.0, 4.2]
            for wx in wins:
                x = lx(wx)
                r_ = rng.random()
                y0, y1 = 2.05, 2.82
                if r_ < 0.62:  # shot out: dark hole, shards in the corners, soot above
                    quad(g, [(x - 0.48, y0, 0.014), (x + 0.48, y0, 0.014), (x + 0.48, y1, 0.014), (x - 0.48, y1, 0.014)],
                         "black", "stone")
                    for cx_, cy_, sx_, sy_ in ((x - 0.48, y0, 1, 1), (x + 0.48, y1, -1, -1), (x + 0.48, y0, -1, 1)):
                        if rng.random() < 0.7:
                            a, b = rng.uniform(0.12, 0.35), rng.uniform(0.1, 0.3)
                            quad(g, [(cx_, cy_, 0.016), (cx_ + sx_ * a, cy_, 0.016), (cx_, cy_ + sy_ * b, 0.016),
                                     (cx_, cy_ + sy_ * b, 0.016)][::(1 if sx_ * sy_ > 0 else -1)], "grey_light", "metal")
                    if rng.random() < 0.6:
                        w_ = rng.uniform(0.6, 1.1)
                        quad(g, [(x - w_ / 2, y1, 0.014), (x + w_ / 2, y1, 0.014), (x + w_ * 0.3, 3.1, 0.014),
                                 (x - w_ * 0.4, 3.1, 0.014)], "charcoal", "metal")
                else:
                    quad(g, [(x - 0.48, y0, 0.014), (x + 0.48, y0, 0.014), (x + 0.48, y1, 0.014), (x - 0.48, y1, 0.014)],
                         "window", "metal")
                    qbox(g, (x, 2.6, 0.02), (0.96, 0.03, 0.012), "gold_dark", "metal", "Z")
                    if r_ < 0.8:
                        for k in range(3):
                            a = rng.uniform(0, math.pi)
                            dx, dy = math.cos(a) * 0.2, math.sin(a) * 0.2
                            quad(g, [(x - dx, 2.35 - dy, 0.017), (x + dx, 2.35 + dy, 0.017),
                                     (x + dx, 2.35 + dy + 0.012, 0.017), (x - dx, 2.35 - dy + 0.012, 0.017)],
                                 "grey_light", "metal")
                for sx_ in (-1, 1):
                    qbox(g, (x + sx_ * 0.52, 2.44, 0.022), (0.08, 0.82, 0.02), "cream", "metal", "ZxX")
            # doors (+z side): folding leaves, one torn open
            for k, (d0, d1) in enumerate(dset):
                x0, x1 = sorted((lx(d0), lx(d1)))
                quad(g, [(x0, 0.45, 0.03), (x1, 0.45, 0.03), (x1, 2.85, 0.03), (x0, 2.85, 0.03)], "black", "stone")
                if k == 0:
                    for j in range(2):
                        cx = x0 + 0.25 + j * 0.5
                        qbox(g, (cx, 1.65, 0.05), (0.46, 2.3, 0.03), "red_dark", "metal", "ZxXyY")
                        quad(g, [(cx - 0.17, 1.9, 0.067), (cx + 0.17, 1.9, 0.067), (cx + 0.17, 2.65, 0.067),
                                 (cx - 0.17, 2.65, 0.067)], "black", "stone")
                else:
                    qbox(g, (x1 + 0.05, 1.6, 0.3), (0.04, 2.2, 0.46), "red_dark", "metal", "xXzZyY")
                qbox(g, ((x0 + x1) / 2, 0.42, 0.14), (x1 - x0, 0.05, 0.3), "steel_dark", "metal", "ZYy")
                qbox(g, ((x0 + x1) / 2, 2.87, 0.04), (x1 - x0 + 0.1, 0.06, 0.06), "gold_dark", "metal", "ZyY")
            # lower panels: rivet lines, rust, fleet number
            rv = []
            for wx in np.arange(-5.0, 5.05, 0.5):
                if any(d0 - 0.05 < wx < d1 + 0.05 for d0, d1 in dset):
                    continue
                rv += [(lx(wx), 1.0, 0.012), (lx(wx), 1.8, 0.012)]
            rivets(g, rv, (0, 0, 1), "red_dark", 0.018)
            for _ in range(5):
                x, y = rng.uniform(0.6, 9.8), rng.uniform(0.85, 1.6)
                if any(min(lx(d0), lx(d1)) - 0.3 < x < max(lx(d0), lx(d1)) + 0.3 for d0, d1 in dset):
                    continue
                w_, h_ = rng.uniform(0.2, 0.7), rng.uniform(0.15, 0.45)
                quad(g, [(x, y, 0.01), (x + w_, y + 0.05, 0.01), (x + w_ * 0.8, y + h_, 0.01), (x + 0.1, y + h_ * 0.9, 0.01)],
                     rng.choice(["rust", "brown_dark", "charcoal"]), "metal")
            sign_text(g, rng, lx(0.0), 1.42, 0.012, 0.6, 0.26, "gold", 3)
            qbox(g, (5.2, 0.6, -0.05), (4.8, 0.3, 0.02), "red_dark", "metal", "Z")
    # ends: windscreens, destination box, headlamp, coupler, lifeguard tray
    for xs_ in (1, -1):
        xe = xs_ * 6.0
        with frame(g, (xe, 0, xs_ * 0.715), (0, 0, -xs_), (xs_, 0, 0)):
            for k, (z0, z1) in enumerate(((0.06, 0.68), (0.75, 1.37))):
                broken = (k == 0) == (xs_ > 0)
                quad(g, [(z0, 2.0, 0.008), (z1, 2.0, 0.008), (z1, 2.85, 0.008), (z0, 2.85, 0.008)],
                     "black" if broken else "window", "stone" if broken else "metal")
                if broken:
                    quad(g, [(z0, 2.0, 0.01), (z0 + 0.3, 2.0, 0.01), (z0, 2.4, 0.01), (z0, 2.4, 0.01)], "grey_light",
                         "metal")
                    quad(g, [(z1, 2.85, 0.01), (z1 - 0.25, 2.85, 0.01), (z1, 2.6, 0.01), (z1, 2.6, 0.01)], "grey_light",
                         "metal")
            qbox(g, (0.715, 2.42, 0.02), (0.08, 0.9, 0.03), "cream", "metal", "ZxX")
            qbox(g, (0.715, 2.42, 0.002), (1.43, 0.95, 0.004), "cream", "metal", "Z")
            qbox(g, (0.715, 3.1, 0.03), (0.8, 0.22, 0.06), "black", "metal", "ZxXyY")
            sign_text(g, rng, 0.715, 3.1, 0.06, 0.66, 0.12, "white", 6)
            g.lathe((0.715, 1.35, 0.0), (0, 0, 1), [(0.13, 0.0), (0.14, 0.08), (0.12, 0.1)], "black", 0, "metal",
                    sides=10, caps=False)
            g.lathe((0.715, 1.35, 0.08), (0, 0, 1), [(0.115, 0.0), (0.0, 0.02)], "white", 0, "metal", sides=10)
            sign_text(g, rng, 0.715, 1.0, 0.01, 0.4, 0.14, "gold", 3)
        g.box((xs_ * 6.1, 0.62, 0), (0.25, 0.14, 0.18), "black", 0, "metal")
        g.tube((xs_ * 6.0, 0.62, 0), (xs_ * 6.3, 0.62, 0), 0.05, 0.05, "black", 0, "metal", sides=6)
        for k in range(4):  # lifeguard tray slats
            g.box((xs_ * (5.82 + k * 0.09), 0.3, 0), (0.05, 0.025, 1.3), "wood_dark", 0, "cloth")
        for zs in (1, -1):
            g.box((xs_ * 5.95, 0.3, zs * 0.66), (0.36, 0.05, 0.04), "black", 0, "metal")
    # bogies: wheels, side frames, springs, motors, brake shoes
    for bx in (-3.6, 3.6):
        for ax_ in (-0.85, 0.85):
            for zs in (1, -1):
                c = v3(bx + ax_, 0.34, zs * 0.72)
                g.lathe(c, (0, 0, zs), [(0.12, -0.05), (0.3, -0.05), (0.34, -0.04), (0.36, -0.06), (0.37, -0.03),
                                        (0.34, 0.04), (0.3, 0.05), (0.12, 0.05)], "gunmetal", 0, "metal", sides=10,
                        caps=False, crease=40, colors=["black", "steel_dark", "steel", "steel", "steel_dark", "black",
                                                       "black"])
                g.lathe(c + v3(0, 0, zs * 0.05), (0, 0, zs), [(0.12, 0.0), (0.06, 0.04), (0.0, 0.05)], "black", 0,
                        "metal", sides=6)
            g.tube((bx + ax_, 0.34, -0.72), (bx + ax_, 0.34, 0.72), 0.06, 0.06, "black", 0, "metal", sides=5)
        for zs in (1, -1):
            qbox(g, (bx, 0.42, zs * 0.9), (2.4, 0.2, 0.08), "black", "metal", "xXyYzZ")
            for ax_ in (-0.85, 0.85):
                g.rbox((bx + ax_, 0.34, zs * 0.92), (0.24, 0.26, 0.12), "black", 0, "metal", bevel=0.02)
            for k in range(2):
                g.tube((bx + (k - 0.5) * 0.4, 0.52, zs * 0.9), (bx + (k - 0.5) * 0.4, 0.7, zs * 0.9), 0.07, 0.07,
                       "steel_dark", 0, "metal", sides=6)
        g.rbox((bx, 0.42, 0), (0.6, 0.4, 0.9), "black", 0, "metal", bevel=0.04)
    qbox(g, (0, 0.6, 0), (6.6, 0.3, 2.4), "black", "metal", "yxX")
    # roof: resistor box, vents, pantograph (lowered, bent)
    g.rbox((-2.6, 3.47, 0), (1.6, 0.2, 0.9), "steel_dark", 0, "metal", bevel=0.02)
    for k in range(6):
        g.box((-3.3 + k * 0.28, 3.58, 0), (0.06, 0.03, 0.85), "rust", 0, "metal")
    for x in (-4.4, 2.6, 4.4):
        g.capsule((x, 3.42, 0.0), (x + 0.3, 3.42, 0.0), 0.08, 0.08, "grey", 0, "metal", sides=6, rings=2)
    pb = v3(0.0, 3.38, 0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.lathe(pb + v3(sx * 0.45, 0, sz * 0.45), (0, 1, 0), [(0.06, 0.0), (0.07, 0.04), (0.05, 0.08), (0.07, 0.12),
                                                                  (0.0, 0.13)], "white", 0, "stone", sides=6)
    qbox(g, pb + v3(0, 0.15, 0), (1.0, 0.04, 1.0), "black", "metal", "xXzZY")
    for zs in (1, -1):
        knee = pb + v3(0.75, 0.42, zs * 0.25)
        g.tube(pb + v3(-0.4, 0.17, zs * 0.4), knee, 0.025, 0.02, "black", 0, "metal", sides=4)
        head = pb + v3(-0.55, 0.38 + (0.08 if zs > 0 else 0.0), zs * 0.15)
        g.tube(knee, head, 0.02, 0.015, "black", 0, "metal", sides=4)
    g.tube(pb + v3(-0.6, 0.44, -0.75), pb + v3(-0.5, 0.48, 0.75), 0.035, 0.035, "steel_dark", 0, "metal", sides=5)
    for zs in (1, -1):
        g.tube(pb + v3(-0.5, 0.48, zs * 0.75), pb + v3(-0.42, 0.4, zs * 0.95), 0.03, 0.03, "steel_dark", 0, "metal",
               sides=4)
    g.tube(pb + v3(0.0, 0.17, 0), pb + v3(0.7, 0.17, 0), 0.04, 0.04, "black", 0, "metal", sides=5)
    # soot on the roof
    for _ in range(4):
        x = rng.uniform(-4.5, 4.5)
        quad(g, [(x, 3.39, -0.5), (x + 1.2, 3.39, -0.4), (x + 1.0, 3.39, 0.6), (x - 0.2, 3.39, 0.4)][::-1], "charcoal",
             "metal")
    write_static(os.path.join(OUT, "tram.glb"), g)
    collide("tram", ((0, 1.7, 0), (12, 3.4, 2.6)))


def kiosk():
    """Octagonal newspaper kiosk, 2.6 m across, 3.0 m high: concrete plinth, green-painted panelled body with
    poster frames, a serving window with a half-lowered roller shutter, a counter with newspapers, wire racks of
    papers on the flanking faces, a sign band with lettering, a lamp, a door at the back, and a pagoda-like
    sheet-metal roof with a finial."""
    g = Geo()
    rng = random.Random(142)
    ap = 1.2
    ph = math.pi / 8
    R = ap / math.cos(ph)
    with polygonal():  # an octagon, faces flush with the panels and poster frames
        g.lathe((0, 0, 0), (0, 1, 0), [(R * 1.06, 0.0), (R * 1.06, 0.25), (R, 0.27)], "concrete_dark", 0, "stone",
                sides=8, phase=ph, smooth=False, caps=False)
        g.lathe((0, 0, 0), (0, 1, 0), [(R, 0.25), (R, 2.25)], "dark_green", 0, "metal", sides=8, phase=ph, smooth=False,
                caps=False)
        g.lathe((0, 0, 0), (0, 1, 0), [(R * 1.03, 2.22), (R * 1.03, 2.55), (R * 0.9, 2.57)], "cream", 0, "metal", sides=8,
                phase=ph, smooth=False, caps=False)
        Re = 1.62 / math.cos(ph)
        g.lathe((0, 0, 0), (0, 1, 0), [(R * 0.9, 2.55), (Re, 2.55), (Re, 2.62), (Re * 0.95, 2.66), (0.42, 2.9),
                                       (0.3, 2.92), (0.3, 2.96), (0.0, 2.97)], "dark_green", 0, "metal", sides=8, phase=ph,
                smooth=False, caps=False, colors=["roof_dark", "steel_dark", "dark_green", "dark_green", "steel_dark",
                                                  "steel_dark", "steel_dark"])
    for k in range(8):  # rounded corner posts soften the octagon's arrises
        th = ph + k * math.pi / 4
        p = v3(math.cos(th) * R, 0, math.sin(th) * R)
        g.tube(p + v3(0, 0.27, 0), p + v3(0, 2.22, 0), 0.045, 0.045, "dark_green", 0, "metal", sides=8, caps=False)
    g.sphere((0, 3.0, 0), (0.06, 0.06, 0.06), "gold_dark", 0, "metal", rings=3, segs=6)
    w = 2 * ap * math.tan(ph)
    for k in range(8):
        th = math.pi / 2 + k * math.pi / 4
        n = v3(math.cos(th), 0, math.sin(th))
        right = v3(n[2], 0, -n[0])
        o = n * ap - right * w / 2
        with frame(g, o, right, n):
            qbox(g, (w / 2, 2.38, 0.05), (w * 0.9, 0.24, 0.01), "cream", "metal", "Z")
            if k == 0:  # front: serving window with the shutter, counter, papers, lamp, sign
                quad(g, [(0.08, 1.0, 0.004), (w - 0.08, 1.0, 0.004), (w - 0.08, 1.95, 0.004), (0.08, 1.95, 0.004)],
                     "black", "stone")
                for j in range(5):
                    qbox(g, (w / 2, 1.5 + j * 0.09, 0.02), (w - 0.16, 0.08, 0.02), "grey_light" if j % 2 else "steel",
                         "metal", "ZyY")
                qbox(g, (w / 2, 2.0, 0.07), (w - 0.06, 0.12, 0.14), "steel_dark", "metal", "ZyYxX")
                qbox(g, (w / 2, 0.98, 0.15), (w + 0.1, 0.05, 0.3), "wood", "cloth", "ZYyxX")
                for j in range(3):
                    x = 0.25 + j * 0.27
                    for m in range(3 - j % 2):
                        qbox(g, (x, 1.02 + m * 0.025, 0.16), (0.24, 0.022, 0.18), "white" if m % 2 else "cream",
                             "cloth", "ZYxX")
                    qbox(g, (x, 1.03 + (3 - j % 2) * 0.025, 0.16), (0.2, 0.003, 0.03), "black", "cloth", "Y")
                sign_text(g, rng, w / 2, 2.38, 0.056, w * 0.8, 0.14, "red_dark", 5)
                wall_lamp(g, w / 2, 2.75, reach=0.35, shade="dark_green", lit=True)
            elif k in (1, 7):  # wire racks of newspapers
                for j in range(3):
                    y = 0.75 + j * 0.42
                    g.tube((0.1, y, 0.12), (w - 0.1, y, 0.12), 0.008, 0.008, "steel", 0, "metal", sides=3)
                    for m in range(3):
                        x = 0.2 + m * 0.33
                        quad(g, [(x - 0.13, y - 0.02, 0.06), (x + 0.13, y - 0.02, 0.06), (x + 0.13, y + 0.32, 0.03),
                                 (x - 0.13, y + 0.32, 0.03)], rng.choice(["cream", "white", "grey_light"]), "cloth")
                        qbox(g, (x, y + 0.26, 0.04), (0.2, 0.04, 0.004), rng.choice(["black", "red_dark"]), "cloth", "Z")
                sign_text(g, rng, w / 2, 2.38, 0.056, w * 0.8, 0.14, "red_dark", 5)
            elif k == 4:  # back door
                qbox(g, (w / 2, 1.15, 0.02), (0.62, 1.8, 0.04), "olive_dark", "metal", "ZxXyY")
                g.box((w / 2 + 0.22, 1.1, 0.06), (0.04, 0.12, 0.04), "steel", 0, "metal")
            else:  # panel mouldings with posters
                qbox(g, (w / 2, 0.6, 0.012), (w * 0.78, 0.5, 0.02), "olive_dark", "metal", "ZxXyY")
                if rng.random() < 0.8:
                    pc = rng.choice(["cream", "white", "red_dark"])
                    qbox(g, (w / 2, 1.55, 0.008), (w * 0.7, 0.9, 0.006), pc, "cloth", "Z")
                    sign_text(g, rng, w / 2, 1.85, 0.012, w * 0.55, 0.12, "black" if pc != "red_dark" else "white", 4)
                    sign_text(g, rng, w / 2, 1.35, 0.012, w * 0.5, 0.08, "red_dark" if pc != "red_dark" else "cream", 5)
                    if rng.random() < 0.5:  # torn corner
                        quad(g, [(w * 0.85 - 0.2, 1.1, 0.012), (w * 0.85, 1.1, 0.012), (w * 0.85, 1.32, 0.012)],
                             "dark_green", "metal")
                else:
                    qbox(g, (w / 2, 1.55, 0.012), (w * 0.78, 0.9, 0.02), "olive_dark", "metal", "ZxXyY")
            grime(g, rng, 0.05, w - 0.05, 0.27, 0.7, 2, cols=("charcoal", "olive_dark"), z=0.004, w=(0.2, 0.5),
                  h=(0.15, 0.35))
    write_static(os.path.join(OUT, "kiosk.glb"), g)
    collide("kiosk", ((0, 1.5, 0), (2.6, 3, 2.6)))


# ---------------------------------------------------------------------------
# Observation balloon and its winch
# ---------------------------------------------------------------------------

def balloon():
    """Kite (observation) balloon. The origin is the tether point under the gondola. Node "envelope" (origin
    at the gas bag's centre, (0, 6.5, 0)): the 14.1 m long, 5 m thick gas bag along z (nose +z, bottom at
    y 4.0) with gore seams, a reinforced nose cap, rigging patches and three inflated tail fins. The static
    "mesh": suspension lines to a load ring, the wicker gondola (y 0.3..1.42 on a tether bridle from the
    origin) with a padded rim, instruments, a parachute pack and ballast, dangling handling lines, and a small
    searchlight on the front rim; its glass is the emissive node "lens" (origin at its centre)."""
    rng = random.Random(151)
    m = Geo()
    yc = 6.5
    ec = v3(0, yc, 0)
    env = local_geo(ec)
    prof = [(0.0, -7.0), (0.5, -6.75), (0.95, -6.1), (1.4, -4.9), (1.9, -3.1), (2.25, -1.1), (2.45, 0.9), (2.5, 2.5),
            (2.42, 4.0), (2.2, 5.1), (1.85, 5.95), (1.4, 6.55), (0.85, 6.93), (0.35, 7.08), (0.0, 7.1)]
    env.lathe(ec, (0, 0, 1), prof, "grey_light", 0, "cloth", sides=22, caps=False,
              colors=["stripe_grey"] + ["grey_light"] * 11 + ["stripe_grey"] * 2)

    def surf(z, ang, off=0.035):
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = 0.0
        return ec + v3(math.cos(ang) * (r + off), math.sin(ang) * (r + off), z)
    for k in range(10):  # gore seams
        ang = 2 * math.pi * k / 10 + 0.15
        zs_ = [-6.6] + [z_ for r_, z_ in prof[2:-2]] + [6.95]
        for za, zb in zip(zs_[:-1], zs_[1:]):
            pa, pb = surf(za, ang), surf(zb, ang)
            t = v3(-math.sin(ang), math.cos(ang), 0) * 0.025
            env._oriented([pa - t, pa + t, pb + t, pb - t], v3(math.cos(ang), math.sin(ang), 0), "stripe_grey", 0,
                          "cloth")
    patches = []
    for side in (-1, 1):  # rigging band and patches along the belly
        ang = math.radians(270 + side * 38)
        for z in (-3.4, -1.7, 0.0, 1.7, 3.4):
            p = surf(z, ang, 0.02)
            n = v3(math.cos(ang), math.sin(ang), 0)
            t = v3(-math.sin(ang), math.cos(ang), 0)
            env._oriented([p - t * 0.14 - v3(0, 0, 0.18), p + t * 0.14 - v3(0, 0, 0.18), p + t * 0.14 + v3(0, 0, 0.18),
                           p - t * 0.14 + v3(0, 0, 0.18)], n, "khaki", 0, "cloth")
            patches.append(p)
    for ang_d in (270, 30, 150):  # inflated fins
        a = math.radians(ang_d)
        n = v3(math.cos(a), math.sin(a), 0)
        t = v3(-math.sin(a), math.cos(a), 0)
        z = -4.9
        r = 1.4
        R = np.column_stack([t, n, v3(0, 0, 1)])
        env.push(R, ec + n * (r + 0.75) + v3(0, 0, z))
        env.sphere((0, 0, 0), (0.32, 1.05, 2.0), "grey_light", 0, "cloth", rings=6, segs=10, smooth=True)
        env.pop()
        env.tube(ec + n * (r - 0.1) + v3(0, 0, z - 1.4), ec + n * (r + 1.6) + v3(0, 0, z - 0.6), 0.03, 0.03,
                 "stripe_grey", 0, "cloth", sides=3)
    # load ring, suspension lines, gondola lines
    ring = v3(0, 2.55, 0)
    torus(m, ring, (0, 1, 0), 0.14, 0.025, "steel_dark", seg=10, sides=4)
    for p in patches:
        wire(m, p, ring + normalize(p - ring) * 0.14, "rope", r=0.012)
    corners = [v3(sx * 0.55, 1.42, sz * 0.48) for sx in (-1, 1) for sz in (-1, 1)]
    for c in corners:
        wire(m, ring, c, "rope", r=0.014)
    # gondola: wicker basket, rim, bridle to the tether point
    m.rbox((0, 0.86, 0), (1.2, 1.12, 1.05), "khaki", 0, "cloth", bevel=0.06, taper=(1.0, 1.0))
    for y in np.arange(0.45, 1.3, 0.16):
        for o, r, n, width in faces(1.2, 1.05):
            o, r, n = v3(o), v3(r), v3(n)
            qbox(m, o + r * width / 2 + n * 0.004 + v3(0, y, 0), np.abs(r * (width - 0.1)) + v3(0, 0.025, 0) + np.abs(n) * 0.004,
                 "sandbag_dark", "cloth", "Z" if n[2] > 0.5 else "z" if n[2] < -0.5 else "X" if n[0] > 0.5 else "x")
    m.rbox((0, 1.37, 0), (1.28, 0.1, 1.13), "leather", 0, "cloth", bevel=0.04)
    qbox(m, (0, 1.32, 0), (1.12, 0.01, 0.97), "brown_dark", "cloth", "Y")
    for c in corners:
        m.tube(c - v3(0, 0.05, 0), c + v3(0, 0.08, 0), 0.03, 0.03, "wood_dark", 0, "cloth", sides=4)
    for sx in (-1, 1):
        for sz in (-1, 1):
            wire(m, (0, 0, 0), (sx * 0.45, 0.3, sz * 0.4), "steel_dark", r=0.015)
    m.lathe((0, 0, 0), (0, 1, 0), [(0.06, -0.02), (0.06, 0.05), (0.0, 0.07)], "steel_dark", 0, "metal", sides=6)
    m.tube((0.66, 0.7, -0.15), (0.66, 1.2, -0.15), 0.16, 0.16, "olive_dark", 0, "cloth", sides=8, smooth=True)
    for k, x in enumerate((-0.25, 0.25)):
        m.rbox((x, 0.5, -0.6), (0.2, 0.3, 0.14), "sandbag", 0, "cloth", bevel=0.04)
    m.rbox((-0.62, 1.15, 0.1), (0.06, 0.25, 0.3), "black", 0, "metal", bevel=0.01)
    m.tube((-0.3, 1.42, 0.2), (-0.3, 1.5, 0.35), 0.03, 0.03, "black", 0, "metal", sides=5)
    for _ in range(6):  # dangling handling lines
        p = rng.choice(patches)
        q = p + v3(rng.uniform(-0.3, 0.3), -rng.uniform(1.2, 2.2), rng.uniform(-0.3, 0.3))
        curve_tube(m, [p, (p + q) / 2 + v3(0.1, 0, 0.1), q], 0.012, "rope", sides=3)
    # searchlight on the front rim
    sc_ = v3(0, 1.48, 0.58)
    m.box(sc_ + v3(0, -0.07, -0.02), (0.08, 0.1, 0.12), "steel_dark", 0, "metal")
    m.lathe(sc_ + v3(0, 0.12, 0.0), (0, 0, 1), [(0.0, -0.18), (0.1, -0.16), (0.13, -0.1), (0.13, 0.16), (0.145, 0.17),
                                               (0.145, 0.2), (0.13, 0.205)], "army", 0, "metal", sides=12,
            caps=False, crease=40)
    lp = sc_ + v3(0, 0.12, 0.205)
    lg = local_geo(lp)
    lg.lathe(sc_ + v3(0, 0.12, 0.0), (0, 0, 1), [(0.13, 0.205), (0.0, 0.2)], "glow_white", 0, "glow", sides=12,
             caps=False)
    write_nodes("balloon", [("mesh", m, (0, 0, 0), []), ("envelope", env, ec, []), ("lens", lg, lp, [])])


def winch():
    """Balloon winch lorry, 1940s: 7 m long (z, cab at +z), 2.6 m wide, 3.2 m to the fairlead. Bonneted cab with
    split windscreen, louvred bonnet, grille, wings with headlamps, running boards, six wheels; flatbed with drop
    sides carrying the winch: side frames, the cable drum, a fairlead with guide rollers above it, a petrol
    power unit with radiator and exhaust, gearbox, band brake and the operator's seat and levers. The drum is
    node "drum" (origin on its axle (0, 2.05, -1.0), axis +x; spoked flanges with a painted mark and the big
    spur gear turn with it). The cable leaves the drum's front tangent upward through the fairlead; exit point
    (0, 3.2, -0.5)."""
    g = Geo()
    rng = random.Random(152)
    col = "army"
    # chassis and wheels
    for sx in (-1, 1):
        qbox(g, (sx * 0.45, 0.85, -0.1), (0.12, 0.22, 6.6), "black", "metal", "xXyYzZ")
    for z in (2.35, -1.45, -2.65):
        for sx in (-1, 1):
            wheel(g, (sx * 1.0, 0.5, z), sx, r=0.5, w=0.32, hub=col, rim_r=0.3, sides=12)
        g.tube((-0.9, 0.5, z), (0.9, 0.5, z), 0.06, 0.06, "black", 0, "metal", sides=5)
        g.rbox((0, 0.5, z), (0.4, 0.3, 0.35), "black", 0, "metal", bevel=0.03)
    for z in (-1.45, -2.65):
        for sx in (-1, 1):
            g.box((sx * 0.62, 0.72, z), (0.1, 0.12, 1.1), "black", 0, "metal")
    # cab
    g.rbox((0, 1.75, 1.55), (2.1, 1.3, 1.1), col, 0, "metal", bevel=0.06)
    g.rbox((0, 2.45, 1.55), (2.0, 0.14, 1.16), col, 0, "metal", bevel=0.05)
    for sx in (-1, 1):  # side windows, doors, mirrors
        g._oriented([v3(sx * 1.052, 1.95, 1.15), v3(sx * 1.052, 1.95, 2.0), v3(sx * 1.052, 2.32, 2.0),
                     v3(sx * 1.052, 2.32, 1.15)], v3(sx, 0, 0), "window", 0, "metal")
        qbox(g, (sx * 1.052, 1.45, 1.55), (0.01, 0.9, 0.95), "olive_dark", "metal", "X" if sx > 0 else "x")
        qbox(g, (sx * 1.07, 1.6, 1.95), (0.03, 0.05, 0.12), "black", "metal", "XxyY")
        g.tube((sx * 1.05, 2.25, 2.05), (sx * 1.3, 2.25, 2.2), 0.015, 0.015, "black", 0, "metal", sides=4)
        g.box((sx * 1.3, 2.18, 2.2), (0.04, 0.2, 0.14), "black", 0, "metal")
        qbox(g, (sx * 1.15, 0.95, 1.55), (0.3, 0.04, 1.0), "black", "metal", "YxXzZ")  # running board
    for sx in (-1, 1):  # split windscreen
        g._oriented([v3(sx * 0.05, 1.95, 2.106), v3(sx * 0.9, 1.95, 2.106), v3(sx * 0.9, 2.32, 2.106),
                     v3(sx * 0.05, 2.32, 2.106)], v3(0, 0, 1), "window", 0, "metal")
    qbox(g, (0, 2.13, 2.11), (0.06, 0.42, 0.02), col, "metal", "ZxX")
    # bonnet, grille, wings, headlamps, bumper
    g.rbox((0, 1.45, 2.65), (1.1, 0.7, 1.1), col, 0, "metal", bevel=0.08)
    for sx in (-1, 1):
        for k in range(5):
            qbox(g, (sx * 0.552, 1.5, 2.35 + k * 0.12), (0.01, 0.3, 0.04), "black", "metal", "X" if sx > 0 else "x")
    qbox(g, (0, 1.4, 3.21), (0.9, 0.62, 0.02), "black", "metal", "Z")
    for k in range(8):
        qbox(g, (-0.385 + k * 0.11, 1.4, 3.23), (0.035, 0.58, 0.03), col, "metal", "ZxX")
    for sx in (-1, 1):
        g.rbox((sx * 0.85, 1.12, 2.7), (0.6, 0.08, 1.2), col, 0, "metal", bevel=0.03)
        g.rbox((sx * 0.85, 0.92, 3.3), (0.6, 0.06, 0.45), col, 0, "metal", bevel=0.02,
               rot=euler_deg(-28, 0, 0))
        g.rbox((sx * 0.85, 1.05, 2.03), (0.6, 0.25, 0.08), col, 0, "metal", bevel=0.02)
        c = v3(sx * 0.82, 1.3, 3.1)
        g.lathe(c, (0, 0, 1), [(0.0, -0.12), (0.1, -0.1), (0.13, 0.0), (0.13, 0.04)], "black", 0, "metal", sides=10,
                caps=False)
        g.lathe(c, (0, 0, 1), [(0.12, 0.04), (0.0, 0.05)], "white", 0, "metal", sides=10)
        g.tube(c - v3(0, 0.08, 0.05), c - v3(0, 0.2, 0.05), 0.02, 0.02, "black", 0, "metal", sides=4)
    g.rbox((0, 0.72, 3.4), (2.2, 0.16, 0.1), "black", 0, "metal", bevel=0.02)
    for sx in (-1, 1):
        g.tube((sx * 0.5, 0.72, 3.45), (sx * 0.5, 0.72, 3.5), 0.05, 0.05, "black", 0, "metal", sides=5)
    # flatbed with drop sides
    qbox(g, (0, 1.12, -1.3), (2.5, 0.12, 4.3), "wood_dark", "cloth", "xXzZYy")
    for k in range(9):
        qbox(g, (-1.11 + k * 0.278, 1.185, -1.3), (0.01, 0.005, 4.3), "black", "cloth", "Y")
    for sx in (-1, 1):
        qbox(g, (sx * 1.22, 1.38, -1.3), (0.06, 0.4, 4.3), col, "metal", "xXzZY")
        for k in range(4):
            qbox(g, (sx * 1.255, 1.38, -3.2 + k * 1.3), (0.02, 0.4, 0.06), "black", "metal", "X" if sx > 0 else "x")
    qbox(g, (0, 1.38, -3.42), (2.5, 0.4, 0.06), col, "metal", "xXzZY")
    for sx in (-1, 1):
        g.rbox((sx * 0.95, 0.75, -3.42), (0.2, 0.1, 0.06), "red_dark", 0, "metal", bevel=0.01)
        qbox(g, (sx * 1.0, 0.4, -3.1), (0.4, 0.5, 0.02), "black", "cloth", "zZ")
    # winch frames, power unit, seat, levers
    yc, zc, rc, rf = 2.05, -1.0, 0.5, 0.74
    for sx in (-1, 1):
        x = sx * 0.88
        g._oriented([v3(x, 1.18, zc - 0.95), v3(x, 1.18, zc + 0.95), v3(x, yc + 0.15, zc + 0.25), v3(x, yc + 0.15, zc - 0.25)],
                    v3(sx, 0, 0), "steel_dark", 0, "metal")
        g._oriented([v3(x - sx * 0.04, 1.18, zc - 0.95), v3(x - sx * 0.04, 1.18, zc + 0.95),
                     v3(x - sx * 0.04, yc + 0.15, zc + 0.25), v3(x - sx * 0.04, yc + 0.15, zc - 0.25)], v3(-sx, 0, 0),
                    "steel_dark", 0, "metal")
        g.lathe((x, yc, zc), (sx, 0, 0), [(0.18, -0.02), (0.18, 0.1), (0.0, 0.12)], "black", 0, "metal", sides=8)
        # fairlead posts
        beam(g, (x, yc + 0.1, zc + 0.5), (sx * 0.3, 3.0, -0.5), 0.08, 0.08, "steel_dark", "metal")
    g.box((0, 3.02, -0.5), (0.8, 0.08, 0.16), "steel_dark", 0, "metal")
    for sx in (-1, 1):
        g.tube((sx * 0.09, 2.9, -0.62), (sx * 0.09, 2.9, -0.38), 0.05, 0.05, "steel", 0, "metal", sides=6)
    for dz in (-0.12, 0.12):
        g.tube((-0.2, 3.1, -0.5 + dz), (0.2, 3.1, -0.5 + dz), 0.045, 0.045, "steel", 0, "metal", sides=6)
    g.tube((0, yc, zc + rc), (0, 3.2, zc + rc), 0.018, 0.018, "steel_dark", 0, "metal", sides=4)
    g.rbox((0, 1.75, -2.75), (1.6, 1.15, 0.95), "olive_dark", 0, "metal", bevel=0.05)  # power unit
    qbox(g, (0, 1.8, -3.235), (1.1, 0.8, 0.02), "black", "metal", "z")
    for k in range(6):
        qbox(g, (0, 1.45 + k * 0.13, -3.25), (1.06, 0.03, 0.02), "steel_dark", "metal", "z")
    g.tube((0.65, 2.3, -2.5), (0.65, 3.05, -2.5), 0.05, 0.05, "black", 0, "metal", sides=5)
    g.lathe((0.65, 3.05, -2.5), (0, 1, 0), [(0.07, 0.0), (0.0, 0.06)], "black", 0, "metal", sides=5)
    g.rbox((1.0, 1.55, -2.1), (0.3, 0.5, 0.5), "black", 0, "metal", bevel=0.03)  # gearbox
    g.tube((1.0, yc, zc), (1.0, 1.75, -2.0), 0.05, 0.05, "black", 0, "metal", sides=5)
    g.rbox((-0.3, 1.6, 0.45), (0.45, 0.08, 0.4), "leather", 0, "cloth", bevel=0.02)  # operator seat
    g.tube((-0.3, 1.2, 0.45), (-0.3, 1.56, 0.45), 0.04, 0.04, "black", 0, "metal", sides=5)
    g.rbox((-0.3, 1.9, 0.68), (0.45, 0.5, 0.06), "leather", 0, "cloth", bevel=0.02)
    for k, x in enumerate((0.15, 0.35, 0.55)):
        g.tube((x, 1.2, 0.0), (x, 1.85, -0.12), 0.02, 0.02, "steel_dark", 0, "metal", sides=4)
        g.sphere((x, 1.87, -0.13), (0.04, 0.04, 0.04), "red" if k == 1 else "black", 0, "metal", rings=2, segs=5)
    torus(g, (-0.79, yc, zc), (1, 0, 0), rf + 0.03, 0.02, "steel_dark", seg=16, sides=4)  # brake band
    g.tube((-0.79, yc - rf - 0.03, zc), (-0.79, 1.3, zc + 0.6), 0.025, 0.025, "steel_dark", 0, "metal", sides=4)
    # jerry cans and spare wheel behind the cab
    for k in range(2):
        g.rbox((-0.85 + k * 0.25, 1.4, 0.85), (0.16, 0.45, 0.32), "olive_dark", 0, "metal", bevel=0.02)
    wheel(g, (0.7, 1.68, 0.85), 1, r=0.48, w=0.28, hub=col, rim_r=0.28, sides=10)
    # drum node: core wound with cable, spoked flanges with a mark, spur gear
    piv = v3(0, yc, zc)
    d = local_geo(piv)
    d.lathe(piv, (1, 0, 0), [(rc, -0.7), (rc, 0.7)], "steel_dark", 0, "metal", sides=16, caps=False)
    for k in range(13):
        x = -0.65 + k * 0.108
        d.lathe(piv + v3(x, 0, 0), (1, 0, 0), [(rc, -0.05), (rc + 0.018, -0.03), (rc + 0.018, 0.03), (rc, 0.05)],
                "steel" if k % 2 else "steel_dark", 0, "metal", sides=14, caps=False)
    for sx in (-1, 1):
        x = sx * 0.72
        d.lathe(piv + v3(x, 0, 0), (1, 0, 0), [(0.0, -0.03), (rf, -0.03), (rf, 0.03), (0.0, 0.03)], "gunmetal", 0,
                "metal", sides=18, caps=False, crease=40)
        for k in range(6):
            a = 2 * math.pi * k / 6
            dd = v3(0, math.cos(a), math.sin(a))
            d.box(piv + v3(x + sx * 0.04, 0, 0) + dd * (rf * 0.55), (0.03, 0.06, 0.06), "black", 0, "metal")
            d.tube(piv + v3(x + sx * 0.035, 0, 0) + dd * 0.1, piv + v3(x + sx * 0.035, 0, 0) + dd * (rf - 0.05), 0.022,
                   0.022, "steel_dark", 0, "metal", sides=4)
        d.box(piv + v3(x + sx * 0.035, rf * 0.75, 0), (0.012, 0.3, 0.1), "yellow", 0, "metal")
        d.tube(piv + v3(x, 0, 0), piv + v3(x + sx * 0.12, 0, 0), 0.1, 0.1, "black", 0, "metal", sides=8)
    gx = 0.98
    nt = 28
    out = []
    for i in range(nt * 2):
        a = 2 * math.pi * i / (nt * 2)
        rr = 0.55 if i % 2 == 0 else 0.5
        out.append((math.cos(a) * rr, math.sin(a) * rr))
    d.push(np.column_stack([v3(0, 1, 0), v3(1, 0, 0), v3(0, 0, -1)]) @ np.eye(3), piv + v3(gx, 0, 0))
    d.prism([(z_, y_) for y_, z_ in out][::-1], -0.04, 0.04, "steel_dark", 0, "metal")
    d.pop()
    d.lathe(piv + v3(gx, 0, 0), (1, 0, 0), [(0.0, 0.04), (0.12, 0.045), (0.12, 0.12), (0.0, 0.12)], "black", 0,
            "metal", sides=8)
    write_nodes("winch", [("mesh", g, (0, 0, 0), []), ("drum", d, piv, [])])
    collide("winch", ((0, 1.6, 0), (2.6, 3.2, 7)))


# ---------------------------------------------------------------------------
# Kaldor's new districts: the river quay, the Old Market, the park's parade ground, the rail yard
# ---------------------------------------------------------------------------

@tessellation(0.05, 12)
def quay_railing():
    """10 m of cast-iron quay railing along x: stone kerb, square newel posts with ball finials every
    2.5 m, top and bottom rails, round balusters with a ring at mid height. Laid end to end along the
    river (the level stretches the last piece and adds one collision box per run)."""
    g = Geo()
    C = "black"
    L = 10.0
    sbox(g, (0, 0.11, 0), (L, 0.22, 0.42), "concrete", "stone", "xXyYzZ")  # kerb
    qbox(g, (0, 0.225, 0), (L, 0.01, 0.3), "concrete_light", "stone", "Y")
    for i in range(4):
        x = -L / 2 + 0.08 + i * 2.5 - (0.08 if i else 0.0)
        bbox(g, (x, 0.75, 0), (0.16, 1.05, 0.16), C, "metal", 0.02)
        g.sphere((x, 1.36, 0), (0.1, 0.1, 0.1), C, 0, "metal", rings=3, segs=8)
        g.lathe((x, 1.27, 0), (0, 1, 0), [(0.11, 0.0), (0.11, 0.03), (0.07, 0.06)], C, 0, "metal", sides=8,
                caps=False)
    beam(g, (-L / 2, 1.18, 0), (L / 2, 1.18, 0), 0.08, 0.06, C, "metal")
    beam(g, (-L / 2, 0.36, 0), (L / 2, 0.36, 0), 0.06, 0.05, C, "metal", faces="xXyYzZ")
    n = 40
    for i in range(n):
        x = -L / 2 + (i + 0.5) * L / n
        if abs(((x + L / 2) % 2.5)) < 0.16 or abs(((x + L / 2) % 2.5) - 2.5) < 0.16:
            continue
        g.tube((x, 0.36, 0), (x, 1.15, 0), 0.018, 0.018, C, 0, "metal", sides=5, caps=False)
        g.sphere((x, 0.76, 0), (0.035, 0.035, 0.035), C, 0, "metal", rings=2, segs=5)
    write_static(os.path.join(OUT, "quay_railing.glb"), g)
    collide("quay_railing", ((0, 0.6, 0), (10.0, 1.2, 0.42)))


@tessellation(0.05, 16)
def market_stall():
    """Market stall, 3 m wide and 2 m deep (front to +z): a timber frame with a striped canvas roof, a
    counter of trestles and planks with crates and baskets of produce, sacks and a scale; a hand cart
    behind it."""
    g = Geo()
    rng = random.Random(171)
    W, D = 3.0, 2.0
    wd = "wood_dark"
    for x in (-W / 2 + 0.06, W / 2 - 0.06):
        for z, h in ((D / 2 - 0.06, 2.25), (-D / 2 + 0.06, 2.6)):
            beam(g, (x, 0, z), (x, h, z), 0.08, 0.08, wd, "cloth", faces="xXzZY")
        beam(g, (x, 2.25, D / 2 - 0.06), (x, 2.6, -D / 2 + 0.06), 0.07, 0.06, wd, "cloth")
    for z, h in ((D / 2 - 0.06, 2.25), (-D / 2 + 0.06, 2.6)):
        beam(g, (-W / 2, h, z), (W / 2, h, z), 0.07, 0.07, wd, "cloth")
    # striped canvas roof, sloping to the front, with a scalloped valance
    n = 6
    for i in range(n):
        xa, xb = -W / 2 - 0.1 + i * (W + 0.2) / n, -W / 2 - 0.1 + (i + 1) * (W + 0.2) / n
        col = "red" if i % 2 == 0 else "cream"
        pts = [v3(xa, 2.66, -D / 2 - 0.05), v3(xb, 2.66, -D / 2 - 0.05), v3(xb, 2.28, D / 2 + 0.25),
               v3(xa, 2.28, D / 2 + 0.25)]
        quad(g, pts[::-1], col, "cloth", double=True)
        val = [v3(xa, 2.28, D / 2 + 0.25), v3(xb, 2.28, D / 2 + 0.25)]
        for k in range(5):
            xx = xb - (xb - xa) * k / 4
            val.append(v3(xx, 2.0 - 0.08 * math.sin(math.pi * k / 4), D / 2 + 0.26))
        quad(g, val, col, "cloth", double=True)
    # back and side cloths
    quad(g, [(-W / 2, 0.9, -D / 2 + 0.02), (W / 2, 0.9, -D / 2 + 0.02), (W / 2, 2.55, -D / 2 + 0.02),
             (-W / 2, 2.55, -D / 2 + 0.02)], "khaki", "cloth", double=True)
    # counter: two trestles and planks
    for x in (-W / 2 + 0.35, W / 2 - 0.35):
        for dz in (-0.25, 0.25):
            beam(g, (x - 0.2, 0, 0.45 + dz), (x, 0.9, 0.45 + dz), 0.05, 0.05, "wood", "cloth")
            beam(g, (x + 0.2, 0, 0.45 + dz), (x, 0.9, 0.45 + dz), 0.05, 0.05, "wood", "cloth")
    for k in range(4):
        g.rbox((0, 0.93, 0.15 + k * 0.2), (W - 0.1, 0.05, 0.19), rng.choice(["wood", "wood_dark", "wood"]), 0,
               "cloth", bevel=0.01)
    produce = [("red", "red_dark"), ("yellow", "gold_dark"), ("green", "olive"), ("brown", "khaki"),
               ("olive", "dark_green")]
    for j, x in enumerate((-1.05, -0.35, 0.35, 1.05)):
        ca, cb = produce[(j + rng.randrange(5)) % 5]
        g.rbox((x, 1.02, 0.5), (0.6, 0.14, 0.5), "wood", 0, "cloth", bevel=0.015)  # shallow crate, tilted toward the front
        for _ in range(9):
            px, pz = x + rng.uniform(-0.24, 0.24), 0.5 + rng.uniform(-0.19, 0.19)
            r = rng.uniform(0.045, 0.07)
            g.sphere((px, 1.12 + r * 0.6, pz), (r, r * 0.9, r), rng.choice([ca, ca, cb]), 0, "cloth", rings=2, segs=6)
    # baskets and sacks in front, crates behind
    for x in (-0.9, 0.7):
        g.lathe((x, 0, 1.25), (0, 1, 0), [(0.18, 0.0), (0.24, 0.32), (0.26, 0.36), (0.0, 0.36)], "rope", 0, "cloth",
                sides=10, caps=False)
        for _ in range(5):
            r = rng.uniform(0.05, 0.07)
            g.sphere((x + rng.uniform(-0.12, 0.12), 0.36 + r * 0.5, 1.25 + rng.uniform(-0.12, 0.12)), (r, r, r),
                     rng.choice(["red", "yellow", "green", "brown"]), 0, "cloth", rings=2, segs=6)
    sack(g, (0.05, 0.2, 1.25), 0.55, 0.4, 0.4, "sandbag", rng, tied=1)
    for k, (x, z) in enumerate(((-1.0, -0.55), (-0.45, -0.6), (0.9, -0.5))):
        g.rbox((x, 0.21, z), (0.5, 0.42, 0.42), "wood" if k % 2 else "wood_dark", 0, "cloth", bevel=0.02)
    g.rbox((-1.0, 0.63, -0.55), (0.46, 0.42, 0.4), "wood", 0, "cloth", bevel=0.02)
    # a balance scale on the counter
    g.tube((0.0, 0.955, 0.3), (0.0, 1.35, 0.3), 0.015, 0.015, "steel_dark", 0, "metal", sides=5)
    beam(g, (-0.22, 1.35, 0.3), (0.22, 1.35, 0.3), 0.02, 0.02, "steel_dark", "metal")
    for x in (-0.22, 0.22):
        g.lathe((x, 1.15, 0.3), (0, 1, 0), [(0.1, 0.0), (0.12, 0.03), (0.0, 0.03)], "bronze", 0, "metal", sides=8,
                caps=False)
    # price board hanging under the roof
    qbox(g, (0, 1.95, D / 2 + 0.1), (0.9, 0.3, 0.03), "black", "cloth", "zZxXyY")
    sign_text(g, rng, 0, 1.95, D / 2 + 0.117, 0.7, 0.12, "white", 4)
    write_static(os.path.join(OUT, "market_stall.glb"), g)
    collide("market_stall", ((0, 0.9, 0.2), (3.0, 1.8, 1.9)))


@tessellation(0.06, 16)
def tribune():
    """The reviewing stand of the parade ground (front to +z), 18 m wide: a stepped granite base with a
    central rostrum and the Directorate's emblem, stairs at both ends with bronze handrails, a colonnaded
    canopy over the leaders' gallery and long red drapes; floodlights and loudspeaker clusters on the roof.
    Two marble pylons on the front terrace carry the crossbars the level hangs its banners from
    (at x = +-7, y 4.2..10.8, z 2.6)."""
    g = Geo()
    rng = random.Random(173)
    W, D = 18.0, 7.0
    # stepped base: three terraces rising to the back
    for k, (z0, z1, h) in enumerate(((0.6, 3.5, 1.0), (-1.2, 0.6, 2.0), (-3.5, -1.2, 3.0))):
        sbox(g, (0, h / 2, (z0 + z1) / 2), (W, h, z1 - z0), "concrete" if k % 2 else "concrete_light", "stone",
             "xXyYzZ")
        qbox(g, (0, h + 0.05, (z0 + z1) / 2), (W + 0.1, 0.1, z1 - z0 + 0.1), "marble", "stone", "xXyYzZ")
    # front wall: plinth, dark granite panels
    for i in range(6):
        x = -W / 2 + 1.5 + i * 3.0
        if abs(x) < 2.5:
            continue
        qbox(g, (x, 0.5, 3.52), (2.4, 0.7, 0.04), "charcoal", "stone", "Z")
    # rostrum: a projecting pulpit at the front centre with the emblem
    sbox(g, (0, 1.4, 4.1), (3.6, 2.8, 1.4), "marble", "stone", "xXyYzZ")
    sbox(g, (0, 2.85, 4.1), (3.9, 0.12, 1.6), "concrete_light", "stone", "xXyYzZ")
    emblem(g, (0, 1.55, 4.82), 0.9, lit=False)
    for x in (-1.2, 1.2):  # microphones
        g.tube((x, 2.9, 4.6), (x, 3.3, 4.7), 0.012, 0.012, "black", 0, "metal", sides=4)
        g.sphere((x, 3.33, 4.72), (0.04, 0.05, 0.04), "steel_dark", 0, "metal", rings=2, segs=6)
    # stairs at both ends, up to the top terrace
    for s in (-1, 1):
        for k in range(10):
            sbox(g, (s * (W / 2 + 0.75), 0.15 + k * 0.3 - 0.15 * 0, 2.8 - k * 0.6), (1.5, 0.3 + k * 0.3, 0.6),
                 "concrete", "stone", "xXyYzZ")
    # leaders' gallery: canopy on square columns over the top terrace
    for x in (-8.0, -4.0, 0.0, 4.0, 8.0):
        for z in (-3.1, -1.5):
            sbox(g, (x, 4.75, z), (0.4, 3.5, 0.4), "marble", "stone", "xXzZ")
    sbox(g, (0, 6.75, -2.3), (W + 0.6, 0.5, 3.0), "concrete_light", "stone", "xXyYzZ")
    sbox(g, (0, 7.15, -2.3), (W - 1.0, 0.3, 2.4), "concrete", "stone", "xXyYzZ")
    qbox(g, (0, 6.75, -0.79), (8.0, 0.36, 0.02), "red_dark", "cloth", "Z")
    sign_text(g, rng, 0, 6.75, -0.775, 7.0, 0.26, "gold", 9)
    # parapet along the front of the top terrace
    sbox(g, (0, 3.45, -1.15), (W - 3.0, 0.9, 0.2), "marble", "stone", "xXyYzZ")
    # long red drapes down the front of the terraces
    for x in (-7.5, -4.5, 4.5, 7.5):
        quad(g, [(x - 0.7, 0.1, 3.53), (x + 0.7, 0.1, 3.53), (x + 0.7, 1.0, 3.53), (x - 0.7, 1.0, 3.53)], "red",
             "cloth")
        quad(g, [(x - 0.7, 2.02, 0.62), (x + 0.7, 2.02, 0.62), (x + 0.7, 3.0, -1.04), (x - 0.7, 3.0, -1.04)][::-1],
             "red", "cloth", double=True)
        for y in (0.15, 0.95):
            qbox(g, (x, y, 3.54), (1.4, 0.06, 0.02), "gold_dark", "cloth", "Z")
    # back wall
    sbox(g, (0, 4.75, -3.45), (W, 3.5, 0.2), "concrete_dark", "stone", "xXyYzZ")
    for x in (-6.0, 6.0):  # floodlights on the roof
        g.tube((x, 7.3, -2.0), (x, 8.0, -2.0), 0.05, 0.05, "steel_dark", 0, "metal", sides=6)
        g.rbox((x, 8.15, -1.95), (0.5, 0.4, 0.35), "steel_dark", 0, "metal", bevel=0.04,
               rot=euler_deg(-25, 0, 0))
        quad(g, [(x - 0.2, 8.0, -1.76), (x + 0.2, 8.0, -1.76), (x + 0.2, 8.3, -1.7), (x - 0.2, 8.3, -1.7)],
             "glow_white", "glow")
    for sx in (-1, 1):  # banner pylons
        x, z = sx * 7.0, 2.15
        sbox(g, (x, 1.45, z), (1.0, 0.7, 1.0), "granite", "stone", "xXzZY")
        g.box((x, 1.86, z), (1.0, 0.12, 1.0), "granite", 0, "stone", taper=(0.6, 0.6))
        sbox(g, (x, 6.4, z), (0.44, 9.0, 0.44), "marble", "stone", "xXzZ")
        sbox(g, (x, 10.98, z), (0.62, 0.16, 0.62), "bronze_dark", "metal", "xXzZyY")
        g.cone((x, 11.06, z), (x, 11.7, z), 0.2, "gold_dark", 0, "metal", sides=4)
        g.tube((x - 1.25, 10.84, 2.5), (x + 1.25, 10.84, 2.5), 0.045, 0.045, "steel_dark", 0, "metal", sides=6)
        for k in (-1, 1):
            g.box((x + k * 1.3, 10.84, 2.5), (0.1, 0.1, 0.1), "gold_dark", 0, "metal")
        g.box((x, 10.84, 2.33), (0.5, 0.14, 0.34), "steel_dark", 0, "metal")
    for sx in (-1, 1):  # handrails on the outer side of the end stairs
        x = sx * (W / 2 + 1.42)
        tops = []
        for k in range(0, 10, 2):
            y, zz = 0.3 + k * 0.3, 2.8 - k * 0.6
            g.tube((x, y, zz), (x, y + 0.95, zz), 0.03, 0.03, "bronze_dark", 0, "metal", sides=4)
            tops.append(v3(x, y + 0.95, zz))
        tops.append(v3(x, 3.0 + 0.95, -2.7))
        g.tube((x, 3.0, -2.7), (x, 3.95, -2.7), 0.03, 0.03, "bronze_dark", 0, "metal", sides=4)
        for a, b in zip(tops[:-1], tops[1:]):
            g.tube(a, b, 0.035, 0.035, "bronze_dark", 0, "metal", sides=6)
    for sx in (-1, 1):  # loudspeaker clusters on the canopy corners
        px, pz = sx * 8.6, -1.2
        g.tube((px, 7.3, pz), (px, 8.4, pz), 0.05, 0.05, "steel_dark", 0, "metal", sides=6)
        for dx, dy in ((0.55 * sx, 0.0), (0.15 * sx, 0.12), (-0.3 * sx, -0.06)):
            d = normalize(v3(dx, -0.25 + dy, 1.0))
            p = v3(px, 8.25 + dy, pz + 0.1)
            g.tube(p, p + d * 0.75, 0.07, 0.26, "gunmetal", 0, "metal", sides=8, caps=False)
            g.tube(p - d * 0.12, p, 0.1, 0.07, "black", 0, "metal", sides=6)
    write_static(os.path.join(OUT, "tribune.glb"), g)
    collide("tribune", ((0, 1.5, 0.0), (W + 3.0, 3.0, 7.0)), ((0, 5.25, -2.3), (W, 4.5, 2.6)),
            ((0, 1.4, 4.1), (3.6, 2.8, 1.4)))


@tessellation(0.12, 12)
def tree():
    """Leafy park tree, about 7 m tall: a forked trunk and a crown of overlapping, lumpy leaf clusters in
    three greens (low-poly, it stands by the dozen along the park's avenues)."""
    g = Geo()
    rng = random.Random(177)
    bark = "brown_dark"
    curve_tube(g, [(0, -0.05, 0), (0.05, 1.2, 0.0), (0.1, 2.4, 0.05)], 0.26, bark, "cloth", sides=7, r_end=0.18)
    for a, L in ((0.3, 2.2), (2.4, 2.0), (4.3, 1.9)):
        d = v3(math.cos(a) * 0.55, 1.0, math.sin(a) * 0.55)
        curve_tube(g, [(0.1, 2.3, 0.05), v3(0.1, 2.3, 0.05) + d * L * 0.5, v3(0.1, 2.3, 0.05) + d * L], 0.15, bark,
                   "cloth", sides=6, r_end=0.07)
    for i in range(5):  # root flare
        a = 2 * math.pi * i / 5 + 0.3
        curve_tube(g, [(math.cos(a) * 0.1, 0.4, math.sin(a) * 0.1), (math.cos(a) * 0.45, 0.05, math.sin(a) * 0.45)],
                   0.11, bark, "cloth", sides=5, r_end=0.04)
    blobs = [((0.0, 4.6, 0.0), 2.2), ((1.3, 4.0, 0.4), 1.5), ((-1.2, 4.1, 0.6), 1.5), ((0.4, 4.2, -1.3), 1.5),
             ((-0.5, 5.6, -0.3), 1.6), ((0.7, 5.5, 0.7), 1.4), ((-0.9, 4.0, -0.9), 1.3), ((0.2, 6.3, 0.2), 1.1)]
    cols = ["dark_green", "green", "olive", "camo"]
    for k, (c, r) in enumerate(blobs):
        g.sphere(c, (r, r * 0.82, r), cols[k % len(cols)], 0, "cloth", rings=4, segs=8, smooth=False)
    write_static(os.path.join(OUT, "tree.glb"), g)
    collide("tree", ((0, 1.5, 0), (0.6, 3.0, 0.6)))


def armored_loco():
    """The Directorate's armoured locomotive (10.6 m over the buffers, along x like rail_wagon): bogies on
    the rails, a hull of sloped riveted plates in camouflage over the boiler, a stubby chimney, a raised
    cab with vision slits, a turret with a cannon on the front deck, a headlamp and a cow-catcher plough;
    the regime's emblem on the cab sides."""
    g = Geo()
    rng = random.Random(179)
    wr = 0.5
    ya = RAIL_TOP + wr
    uf = "black"
    for bx in (-3.3, 0.0, 3.3):  # three driving axles under skirts
        for s in (-1, 1):
            g.lathe((bx, ya, s * RAIL_Z), (0, 0, s), [(0.12, -0.09), (0.51, -0.07), (wr, -0.02), (wr - 0.006, 0.06),
                                                      (0.15, 0.06), (0.0, 0.085)], "iron", 0, "metal", sides=12,
                    crease=50, colors=["black", "iron", "steel", "iron", "black"])
        g.tube((bx, ya, -RAIL_Z + 0.05), (bx, ya, RAIL_Z - 0.05), 0.08, 0.08, "iron", 0, "metal", sides=6, caps=False)
    for s in (-1, 1):  # coupling rods
        beam(g, (-3.3, ya - 0.15, s * (RAIL_Z + 0.12)), (3.3, ya - 0.15, s * (RAIL_Z + 0.12)), 0.1, 0.05, "steel",
             "metal", up=(0, 0, 1))
    yf = 1.35
    qbox(g, (0, yf - 0.2, 0), (9.6, 0.4, 2.6), uf, "metal", "xXyYzZ")  # frame
    # armoured skirts down over the wheels
    for s in (-1, 1):
        pts = [(-4.6, 0.45), (4.6, 0.45), (4.75, yf), (-4.75, yf)]
        g._oriented([v3(x, y, s * 1.5) for x, y in pts], v3(0, 0, s), "camo_dark", 0, "metal")
        g._oriented([v3(x, y, s * 1.49) for x, y in pts], v3(0, 0, -s), "black", 0, "metal")
        rivets(g, [(x, yf - 0.1, s * 1.51) for x in np.linspace(-4.4, 4.4, 14)], (0, 0, s), "iron", 0.03)
    # hull: sloped plates over the boiler (a long hexagonal section), raised cab at the back (-x)
    def hull(x0, x1, y0, h, w0, w1, col):
        sec = [(-w0, y0), (w0, y0), (w1, y0 + h), (-w1, y0 + h)]
        yc = y0 + h / 2
        for (za, ya_), (zb, yb) in zip(sec, sec[1:] + sec[:1]):
            pts = [v3(x0, ya_, za), v3(x1, ya_, za), v3(x1, yb, zb), v3(x0, yb, zb)]
            g._oriented(pts, v3(0, (ya_ + yb) / 2 - yc, (za + zb) / 2), col, 0, "metal")
        for x, sgn in ((x0, -1), (x1, 1)):
            g._oriented([v3(x, y, z) for z, y in sec], v3(sgn, 0, 0), col, 0, "metal")
    hull(-1.4, 4.2, yf, 1.6, 1.45, 0.95, "camo")       # boiler casing
    hull(-4.7, -1.4, yf, 2.5, 1.5, 1.2, "camo")       # cab
    qbox(g, (-3.05, yf + 2.55, 0), (3.2, 0.1, 2.3), "camo_dark", "metal", "xXyYzZ")  # cab roof
    for s in (-1, 1):
        for x in (-4.1, -3.3, -2.5):
            qbox(g, (x, yf + 1.9, s * 1.27), (0.5, 0.07, 0.02), "black", "metal", "zZ")  # vision slits
        with frame(g, (0, 0, 0), (s, 0, 0), (0, 0, s)):  # the far side: the same, turned round
            emblem(g, (s * -3.05, yf + 1.1, 1.5), 0.42, lit=False)
        rivets(g, [(x, yf + 0.08, s * 1.46) for x in np.linspace(-4.5, 4.0, 16)], (0, 0, s), "iron", 0.028)
    # camouflage blotches on the boiler casing
    for _ in range(10):
        x, y = rng.uniform(-1.0, 3.8), rng.uniform(yf + 0.2, yf + 1.3)
        w_, h_ = rng.uniform(0.4, 0.9), rng.uniform(0.2, 0.4)
        col = rng.choice(["camo_dark", "olive_dark", "army"])
        for s in (-1, 1):
            def zz(yy, s=s):
                return s * (1.45 - (yy - yf) / 1.6 * 0.5 + 0.012)
            g._oriented([v3(x, y, zz(y)), v3(x + w_, y, zz(y)), v3(x + w_ * 0.8, y + h_, zz(y + h_)),
                         v3(x + 0.15, y + h_, zz(y + h_))], v3(0, 0.3, s), col, 0, "metal")
    # chimney, dome and a headlamp at the front (+x)
    g.tube((3.2, yf + 1.6, 0), (3.2, yf + 2.25, 0), 0.32, 0.36, "iron", 0, "metal", sides=10)
    g.lathe((3.2, yf + 2.25, 0), (0, 1, 0), [(0.36, 0.0), (0.42, 0.08), (0.3, 0.12)], "black", 0, "metal", sides=10,
            caps=False)
    g.lathe((0.9, yf + 1.6, 0), (0, 1, 0), [(0.45, 0.0), (0.4, 0.2), (0.2, 0.36), (0.0, 0.4)], "camo_dark", 0, "metal",
            sides=10, caps=False)
    g.tube((4.22, yf + 1.2, 0), (4.4, yf + 1.2, 0), 0.22, 0.22, "steel_dark", 0, "metal", sides=10)
    g.lathe((4.4, yf + 1.2, 0), (1, 0, 0), [(0.18, 0.0), (0.0, 0.01)], "glow_white", 0, "glow", sides=10, caps=False)
    # turret with a cannon on the front deck, over the boiler
    g.lathe((1.9, yf + 1.6, 0), (0, 1, 0), [(0.95, 0.0), (0.95, 0.55), (0.7, 0.8), (0.0, 0.82)], "camo", 0, "metal",
            sides=12, caps=False, crease=40)
    g.tube((2.5, yf + 2.0, 0), (4.6, yf + 2.05, 0), 0.1, 0.08, "gunmetal", 0, "metal", sides=8)
    g.tube((4.4, yf + 2.04, 0), (4.7, yf + 2.06, 0), 0.12, 0.12, "black", 0, "metal", sides=8)
    # buffers, plough
    for sx in (-1, 1):
        x = sx * 4.85
        qbox(g, (x, 1.2, 0), (0.25, 0.45, 2.9), uf, "metal", "xXyYzZ")
        for z in (-0.875, 0.875):
            g.tube((sx * 4.97, 1.2, z), (sx * 5.2, 1.2, z), 0.13, 0.11, uf, 0, "metal", sides=8)
            g.tube((sx * 5.2, 1.2, z), (sx * 5.28, 1.2, z), 0.2, 0.2, "iron", 0, "metal", sides=10)
    plough = [(4.97, 0.95, -1.4), (4.97, 0.95, 1.4), (5.25, 0.12, 0.0)]
    g._oriented([v3(p) for p in plough], v3(1, 0.3, 0), "red_dark", 0, "metal")
    for s in (-1, 1):
        g._oriented([v3(4.97, 0.95, s * 1.4), v3(5.25, 0.12, 0.0), v3(4.97, 0.12, s * 1.3)], v3(0.4, 0, s), "red_dark",
                    0, "metal")
    write_static(os.path.join(OUT, "armored_loco.glb"), g)
    collide("armored_loco", ((0, 1.9, 0), (10.6, 3.8, 3.0)))



def build_all(out_dir):
    global OUT
    OUT = out_dir
    building_block("bld_block_a", 14, 10, 15, 5, "stucco_grey", "concrete_dark", 1, lit=0.18, sash="white",
                   style={"balconies": {"cols": (1, 3), "floors": (2, 3, 4), "depth": 1.0},
                          "chimneys": 2, "antennas": 2, "roof": "mansard", "roof_col": "slate"})
    building_block("bld_block_b", 10, 10, 21, 7, "stucco_ochre", "concrete_light", 2, lit=0.25, sash="wood_dark",
                   style={"balconies": {"cols": (1,), "floors": (2, 3, 4, 5, 6), "depth": 1.1, "panel": "concrete"},
                          "back_balconies": {"cols": (0, 2), "floors": (3, 5), "depth": 0.9},
                          "lesenes": True, "bands": False, "water_tank": True, "chimneys": 1, "antennas": 3})
    building_block("bld_block_c", 15, 9, 12, 4, "stucco_green", "concrete_light", 3, ground_col="brick_dark",
                   sash="cream", style={"hoods": True, "keystones": True, "chimneys": 3, "antennas": 1,
                                        "win_h": 1.6, "roof": "hipped", "roof_col": "roof_red", "oriel_col": 2})
    townhouse("bld_house_a", 8, 8, 9, 3, "brick", "roof_red", 4, quoin="plaster", trim="plaster", sash="white")
    townhouse("bld_house_b", 9, 7, 11, 3, "plaster", "roof_dark", 5, quoin="plaster_dark", trim="plaster_dark",
              sash="wood_dark", shutters="dark_green")
    townhouse("bld_house_c", 7, 9, 8, 2, "brick_dark", "slate", 6, quoin="concrete_light", trim="concrete_light",
              sash="cream", dormer=False, shutters="brown_dark")
    shop("bld_shop", 10, 8, 5, "plaster", "red", 7)
    ministry()
    wall_segment()
    gate()
    statue()
    sandbags()
    barricade()
    hedgehog()
    crate()
    barrel()
    lamp()
    loudspeaker()
    watchtower()
    booth()
    apc()
    car_wreck()
    rubble()
    tent()
    campfire()
    tree_dead()
    fountain()
    bench()
    # campaign stages
    factory_hall()
    smokestack()
    pipe_rack()
    rail_track()
    rail_wagon()
    coal_pile()
    steel_beams()
    blast_furnace()
    prison_wall()
    prison_gate()
    cell_block()
    searchlight()
    barbed_fence()
    guard_house()
    kennel()
    radio_house()
    radio_mast()
    relay_station()
    billboard()
    tram()
    kiosk()
    balloon()
    winch()
    # Kaldor's new districts
    quay_railing()
    market_stall()
    tribune()
    tree()
    armored_loco()
    print(f"props: {len(META)} written")
