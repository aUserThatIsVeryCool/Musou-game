"""Minimal glTF 2.0 (.glb) writer + low-poly geometry helpers.

Everything in this game is modelled in code: characters are built from
primitives (boxes, tubes, spheres), coloured through a small palette texture,
rigidly skinned to a humanoid skeleton and animated with hand-authored
keyframes. No external model files are used.
"""
import io
import json
import math
import struct
from collections import defaultdict

import numpy as np
from PIL import Image

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

PALETTE = {
    # people
    "skin": (226, 176, 142), "skin_dark": (172, 120, 92), "skin_pale": (236, 205, 180),
    "hair": (44, 30, 24), "hair_red": (120, 40, 24), "hair_grey": (150, 150, 150),
    # rebels
    "red": (186, 26, 32), "red_dark": (122, 16, 22), "red_bright": (230, 50, 40),
    "olive": (82, 92, 56), "olive_dark": (56, 64, 40), "khaki": (150, 132, 92),
    "brown": (98, 66, 42), "brown_dark": (62, 42, 28), "leather": (84, 54, 34),
    "denim": (58, 70, 96), "cream": (214, 204, 178), "green": (60, 90, 60),
    # regime
    "black": (22, 22, 26), "charcoal": (44, 46, 52), "uniform": (58, 62, 70),
    "uniform_dark": (36, 38, 44), "grey": (98, 102, 110), "grey_light": (156, 158, 162),
    "white": (232, 230, 222), "gold": (206, 164, 62), "gold_dark": (150, 112, 40),
    "steel": (160, 166, 176), "steel_dark": (82, 86, 96), "gunmetal": (52, 56, 62),
    "rubber": (30, 32, 30), "filter": (70, 74, 70),
    # world
    "wood": (126, 88, 54), "wood_dark": (82, 58, 36), "concrete": (146, 142, 134),
    "concrete_dark": (104, 102, 98), "concrete_light": (178, 174, 164),
    "brick": (146, 72, 54), "brick_dark": (104, 52, 42), "plaster": (186, 170, 140),
    "plaster_dark": (140, 126, 104), "roof": (70, 56, 52), "roof_dark": (48, 40, 38),
    "window": (28, 34, 44), "sandbag": (152, 132, 98), "sandbag_dark": (118, 102, 76),
    "rust": (130, 70, 40), "barrel_red": (160, 30, 26), "asphalt": (52, 52, 56),
    "marble": (200, 196, 188), "bronze": (96, 82, 60), "bronze_dark": (66, 58, 44),
    "dark_green": (40, 56, 44), "army": (70, 78, 62), "tire": (26, 26, 26),
    "yellow": (220, 180, 40),
    "iron": (64, 66, 72), "asbestos": (128, 118, 98), "asbestos_dark": (92, 84, 70),
    "camo": (74, 80, 62), "camo_dark": (52, 58, 44), "stripe_grey": (104, 108, 112),
    "stripe_white": (196, 194, 184), "rope": (170, 146, 100),
    # emissive (used with the glow material)
    "glow_red": (255, 46, 30), "glow_window": (255, 196, 110), "glow_white": (255, 244, 220),
    "glow_orange": (255, 140, 40),
}

PAL_CELL = 8  # each palette colour occupies an 8x8 block
PAL_COLS = 16


def _palette_index():
    return {name: i for i, name in enumerate(PALETTE.keys())}


PAL_INDEX = _palette_index()


def palette_png() -> bytes:
    n = len(PALETTE)
    rows = (n + PAL_COLS - 1) // PAL_COLS
    size = PAL_COLS * PAL_CELL
    img = Image.new("RGB", (size, max(size, rows * PAL_CELL)), (255, 0, 255))
    px = img.load()
    for name, i in PAL_INDEX.items():
        cx, cy = (i % PAL_COLS) * PAL_CELL, (i // PAL_COLS) * PAL_CELL
        for y in range(PAL_CELL):
            for x in range(PAL_CELL):
                px[cx + x, cy + y] = PALETTE[name]
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue(), img.size


_PAL_PNG, _PAL_SIZE = palette_png()


def pal_uv(name):
    i = PAL_INDEX[name]
    w, h = _PAL_SIZE
    u = ((i % PAL_COLS) * PAL_CELL + PAL_CELL / 2) / w
    v = ((i // PAL_COLS) * PAL_CELL + PAL_CELL / 2) / h
    return (u, v)


# ---------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------

def v3(*a):
    if len(a) == 1:
        a = a[0]
    return np.array(a, dtype=np.float64)


def normalize(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def euler_deg(x=0.0, y=0.0, z=0.0):
    """Rotation matrix R = Ry @ Rx @ Rz (degrees)."""
    return rot_y(math.radians(y)) @ rot_x(math.radians(x)) @ rot_z(math.radians(z))


def quat_from_euler_deg(x, y, z):
    def q_axis(axis, ang):
        h = math.radians(ang) / 2
        s = math.sin(h)
        return np.array([axis[0] * s, axis[1] * s, axis[2] * s, math.cos(h)])
    return quat_mul(quat_mul(q_axis((0, 1, 0), y), q_axis((1, 0, 0), x)), q_axis((0, 0, 1), z))


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ])


def basis_from_axis(axis):
    """Orthonormal basis (u, w, axis) with `axis` as the third vector."""
    a = normalize(axis)
    helper = v3(0, 0, 1) if abs(a[2]) < 0.9 else v3(1, 0, 0)
    u = normalize(np.cross(helper, a))
    w = np.cross(a, u)
    return u, w, a


# ---------------------------------------------------------------------------
# Geometry accumulation
# ---------------------------------------------------------------------------

class Geo:
    """Collects flat-shaded triangles grouped by material.

    Each vertex stores position, normal, uv and a single joint index
    (rigid skinning). `joint` can be an int or a callable(position)->int.
    """

    def __init__(self):
        self.mats = defaultdict(lambda: {"pos": [], "nrm": [], "uv": [], "jnt": []})
        self.xf_stack = [(np.eye(3), np.zeros(3))]

    # -- transform stack --------------------------------------------------
    def push(self, rot=None, offset=(0, 0, 0)):
        R0, t0 = self.xf_stack[-1]
        R = np.eye(3) if rot is None else np.array(rot)
        self.xf_stack.append((R0 @ R, R0 @ v3(offset) + t0))

    def pop(self):
        self.xf_stack.pop()

    def _xf(self, p):
        R, t = self.xf_stack[-1]
        return R @ v3(p) + t

    # -- core -------------------------------------------------------------
    def tri(self, a, b, c, color, joint=0, mat="cloth", uvs=None, normals=None):
        """normals: optional per-vertex normals (smooth shading); default is the face normal."""
        a, b, c = self._xf(a), self._xf(b), self._xf(c)
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-12:
            return
        n = normalize(n)
        if normals is None:
            nrms = (n, n, n)
        else:
            R = self.xf_stack[-1][0]
            nrms = tuple(normalize(R @ v3(x)) for x in normals)
        m = self.mats[mat]
        if uvs is None:
            uv = pal_uv(color)
            uvs = (uv, uv, uv)
        joints = joint if isinstance(joint, (list, tuple)) else (joint, joint, joint)
        for p, nn, uv, jt in zip((a, b, c), nrms, uvs, joints):
            m["pos"].append(p)
            m["nrm"].append(nn)
            m["uv"].append(uv)
            m["jnt"].append(jt(p) if callable(jt) else jt)

    def poly(self, pts, color, joint=0, mat="cloth", uvs=None, normals=None):
        for i in range(1, len(pts) - 1):
            self.tri(pts[0], pts[i], pts[i + 1], color, joint, mat,
                     None if uvs is None else (uvs[0], uvs[i], uvs[i + 1]),
                     None if normals is None else (normals[0], normals[i], normals[i + 1]))

    def _oriented(self, pts, outward, color, joint, mat, normals=None):
        """Emits a convex polygon, flipping its winding so it faces `outward`."""
        pts = [v3(p) for p in pts]
        n = v3(0, 0, 0)
        for i in range(1, len(pts) - 1):
            n = n + np.cross(pts[i] - pts[0], pts[i + 1] - pts[0])
        if np.dot(n, v3(outward)) < 0:
            pts = list(reversed(pts))
            normals = None if normals is None else list(reversed(normals))
        self.poly(pts, color, joint, mat, normals=normals)

    # -- primitives -------------------------------------------------------
    def box(self, center, size, color, joint=0, mat="cloth", rot=None, taper=(1.0, 1.0),
            colors=None):
        """Axis-aligned (or rotated) box. taper scales the top face (x, z).
        colors: optional dict face->color with faces +x,-x,+y,-y,+z,-z."""
        c = v3(center)
        hx, hy, hz = [s / 2 for s in size]
        tx, tz = taper
        R = np.eye(3) if rot is None else np.array(rot)
        b = [v3(-hx, -hy, -hz), v3(hx, -hy, -hz), v3(hx, -hy, hz), v3(-hx, -hy, hz)]
        t = [v3(-hx * tx, hy, -hz * tz), v3(hx * tx, hy, -hz * tz), v3(hx * tx, hy, hz * tz),
             v3(-hx * tx, hy, hz * tz)]
        b = [R @ p + c for p in b]
        t = [R @ p + c for p in t]
        col = lambda f: (colors or {}).get(f, color)
        self.poly([b[0], b[1], b[2], b[3]], col("-y"), joint, mat)
        self.poly([t[3], t[2], t[1], t[0]], col("+y"), joint, mat)
        self.poly([b[3], b[2], t[2], t[3]], col("+z"), joint, mat)
        self.poly([b[1], b[0], t[0], t[1]], col("-z"), joint, mat)
        self.poly([b[2], b[1], t[1], t[2]], col("+x"), joint, mat)
        self.poly([b[0], b[3], t[3], t[0]], col("-x"), joint, mat)

    def tube(self, p0, p1, r0, r1, color, joint=0, mat="cloth", sides=6, caps=True,
             phase=0.0, scale_u=1.0, smooth=False):
        """Prism from p0 to p1 with radii r0, r1 (scale_u stretches one axis).
        smooth=True shades the sides round (caps stay flat)."""
        p0, p1 = v3(p0), v3(p1)
        u, w, a = basis_from_axis(p1 - p0)
        L = float(np.linalg.norm(p1 - p0))
        ring0, ring1, nrm = [], [], []
        for i in range(sides):
            ang = phase + 2 * math.pi * i / sides
            d = u * math.cos(ang) * scale_u + w * math.sin(ang)
            ring0.append(p0 + d * r0)
            ring1.append(p1 + d * r1)
            dn = normalize(u * math.cos(ang) / max(scale_u, 1e-6) + w * math.sin(ang))
            nrm.append(normalize(dn * L - a * (r1 - r0)))
        for i in range(sides):
            j = (i + 1) % sides
            self.poly([ring0[i], ring0[j], ring1[j], ring1[i]], color, joint, mat,
                      normals=[nrm[i], nrm[j], nrm[j], nrm[i]] if smooth else None)
        if caps:
            self.poly(list(reversed(ring0)), color, joint, mat)
            self.poly(ring1, color, joint, mat)

    def sphere(self, center, radii, color, joint=0, mat="cloth", rings=4, segs=8,
               colors_fn=None, smooth=False):
        c = v3(center)
        rx, ry, rz = radii if hasattr(radii, "__len__") else (radii, radii, radii)
        if smooth:
            self._sphere_smooth(c, (rx, ry, rz), color, joint, mat, rings, segs, colors_fn)
            return
        pts = []
        for i in range(rings + 1):
            phi = math.pi * i / rings
            row = []
            for j in range(segs):
                th = 2 * math.pi * j / segs
                row.append(c + v3(rx * math.sin(phi) * math.cos(th), ry * math.cos(phi),
                                  rz * math.sin(phi) * math.sin(th)))
            pts.append(row)
        for i in range(rings):
            for j in range(segs):
                k = (j + 1) % segs
                quad = [pts[i][j], pts[i][k], pts[i + 1][k], pts[i + 1][j]]
                col = colors_fn(quad) if colors_fn else color
                if i == 0:
                    self.tri(quad[0], quad[2], quad[3], col, joint, mat)
                elif i == rings - 1:
                    self.tri(quad[0], quad[1], quad[2], col, joint, mat)
                else:
                    self.poly(quad, col, joint, mat)

    def cone(self, base, tip, r, color, joint=0, mat="cloth", sides=6):
        base, tip = v3(base), v3(tip)
        u, w, a = basis_from_axis(tip - base)
        ring = [base + (u * math.cos(2 * math.pi * i / sides) + w * math.sin(2 * math.pi * i / sides)) * r
                for i in range(sides)]
        for i in range(sides):
            self.tri(ring[i], ring[(i + 1) % sides], tip, color, joint, mat)
        self.poly(list(reversed(ring)), color, joint, mat)

    def prism(self, outline, y0, y1, color, joint=0, mat="cloth", side_color=None):
        """Extrude a 2D outline (list of (x, z), CCW seen from above) between y0..y1."""
        bot = [v3(x, y0, z) for x, z in outline]
        top = [v3(x, y1, z) for x, z in outline]
        self.poly(list(reversed(top)), color, joint, mat)
        self.poly(bot, color, joint, mat)
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            self.poly([bot[j], bot[i], top[i], top[j]], side_color or color, joint, mat)

    def blade(self, p0, p1, width, thick, color, joint=0, mat="metal", width_dir=(1, 0, 0), tip_len=0.2):
        """Flat blade from p0 (base) to p1 (tip) with a pointed tip."""
        p0, p1 = v3(p0), v3(p1)
        a = normalize(p1 - p0)
        wd = normalize(v3(width_dir) - a * np.dot(v3(width_dir), a))
        td = np.cross(a, wd)
        L = np.linalg.norm(p1 - p0)
        shoulder = p0 + a * (L - tip_len)
        hw, ht = width / 2, thick / 2
        pts_base = [p0 + wd * hw, p0 + td * ht, p0 - wd * hw, p0 - td * ht]
        pts_sh = [shoulder + wd * hw, shoulder + td * ht, shoulder - wd * hw, shoulder - td * ht]
        for i in range(4):
            j = (i + 1) % 4
            self.poly([pts_base[i], pts_base[j], pts_sh[j], pts_sh[i]], color, joint, mat)
            self.tri(pts_sh[i], pts_sh[j], p1, color, joint, mat)
        self.poly(list(reversed(pts_base)), color, joint, mat)

    def _sphere_smooth(self, c, radii, color, joint, mat, rings, segs, colors_fn):
        rx, ry, rz = radii
        pts, nrm = [], []
        for i in range(rings + 1):
            phi = math.pi * i / rings
            row, nrow = [], []
            for j in range(segs):
                th = 2 * math.pi * j / segs
                d = v3(math.sin(phi) * math.cos(th), math.cos(phi), math.sin(phi) * math.sin(th))
                row.append(c + d * v3(rx, ry, rz))
                nrow.append(normalize(d / v3(rx, ry, rz)))
            pts.append(row)
            nrm.append(nrow)
        for i in range(rings):
            for j in range(segs):
                k = (j + 1) % segs
                quad = [pts[i][j], pts[i][k], pts[i + 1][k], pts[i + 1][j]]
                qn = [nrm[i][j], nrm[i][k], nrm[i + 1][k], nrm[i + 1][j]]
                col = colors_fn(quad) if colors_fn else color
                if i == 0:
                    self.tri(quad[0], quad[2], quad[3], col, joint, mat, normals=(qn[0], qn[2], qn[3]))
                elif i == rings - 1:
                    self.tri(quad[0], quad[1], quad[2], col, joint, mat, normals=(qn[0], qn[1], qn[2]))
                else:
                    self.poly(quad, col, joint, mat, normals=qn)

    def rbox(self, center, size, color, joint=0, mat="cloth", bevel=0.02, rot=None, taper=(1.0, 1.0),
             colors=None):
        """Box with chamfered (bevelled) edges, which catch the light like real edges do.
        colors: optional dict face->color for the six main faces (+x,-x,+y,-y,+z,-z); the
        chamfers take the colour of `color`."""
        c = v3(center)
        hx, hy, hz = [x / 2 for x in size]
        bv = min(bevel, hx * 0.9, hy * 0.9, hz * 0.9)
        R = np.eye(3) if rot is None else np.array(rot)
        tx, tz = taper

        def P(x, y, z):  # local point -> tapered, rotated, placed
            f = (y + hy) / (2 * hy) if hy > 0 else 0.0
            return R @ v3(x * (1 + (tx - 1) * f), y, z * (1 + (tz - 1) * f)) + c

        col = lambda f: (colors or {}).get(f, color)
        V = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    V[(sx, sy, sz, 0)] = P(sx * hx, sy * (hy - bv), sz * (hz - bv))
                    V[(sx, sy, sz, 1)] = P(sx * (hx - bv), sy * hy, sz * (hz - bv))
                    V[(sx, sy, sz, 2)] = P(sx * (hx - bv), sy * (hy - bv), sz * hz)
        out = lambda *dirs: R @ v3(*dirs)
        # main faces
        for ax, key in ((0, "x"), (1, "y"), (2, "z")):
            for sg in (-1, 1):
                pts = []
                for a1 in (-1, 1):
                    for a2 in ((-1, 1) if a1 < 0 else (1, -1)):
                        sgn = [0, 0, 0]
                        sgn[ax] = sg
                        others = [i for i in range(3) if i != ax]
                        sgn[others[0]] = a1
                        sgn[others[1]] = a2
                        pts.append(V[(sgn[0], sgn[1], sgn[2], ax)])
                d = [0, 0, 0]
                d[ax] = sg
                self._oriented(pts, out(*d), col(("+" if sg > 0 else "-") + key), joint, mat)
        if bv <= 1e-6:
            return
        # edge chamfers
        for ax in range(3):  # edge runs along axis `ax`
            o = [i for i in range(3) if i != ax]
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    pts = []
                    for sa in (-1, 1):
                        sgn = [0, 0, 0]
                        sgn[ax] = sa
                        sgn[o[0]] = s1
                        sgn[o[1]] = s2
                        pts.append(V[(sgn[0], sgn[1], sgn[2], o[0])])
                    for sa in (1, -1):
                        sgn = [0, 0, 0]
                        sgn[ax] = sa
                        sgn[o[0]] = s1
                        sgn[o[1]] = s2
                        pts.append(V[(sgn[0], sgn[1], sgn[2], o[1])])
                    d = [0, 0, 0]
                    d[o[0]] = s1
                    d[o[1]] = s2
                    self._oriented(pts, out(*d), color, joint, mat)
        # corner triangles
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    self._oriented([V[(sx, sy, sz, 0)], V[(sx, sy, sz, 1)], V[(sx, sy, sz, 2)]],
                                   out(sx, sy, sz), color, joint, mat)

    def lathe(self, base, axis, profile, color, joint=0, mat="cloth", sides=10, smooth=True,
              caps=True, phase=0.0, crease=50.0, colors=None):
        """Surface of revolution around `axis` through `base`. profile: [(radius, height), ...]
        along the axis. Smooth shading except at creases sharper than `crease` degrees.
        colors: optional list with one colour per profile segment."""
        base = v3(base)
        u, w, a = basis_from_axis(v3(axis))
        n = len(profile)
        dirs = [u * math.cos(phase + 2 * math.pi * j / sides) + w * math.sin(phase + 2 * math.pi * j / sides)
                for j in range(sides)]
        rings = [[base + a * h + d * r for d in dirs] for r, h in profile]
        seg_n = []  # 2D outward normal (nr, nh) per segment
        for i in range(n - 1):
            dr = profile[i + 1][0] - profile[i][0]
            dh = profile[i + 1][1] - profile[i][1]
            ln = math.hypot(dr, dh) or 1.0
            seg_n.append((dh / ln, -dr / ln))
        cos_c = math.cos(math.radians(crease))

        def vn(i, seg):  # 2D normal of profile vertex i as used by segment `seg`
            own = seg_n[seg]
            other = seg - 1 if i == seg else seg + 1
            if not smooth:
                return own
            if 0 <= other < len(seg_n):
                o = seg_n[other]
                if own[0] * o[0] + own[1] * o[1] >= cos_c:
                    m = (own[0] + o[0], own[1] + o[1])
                    ln = math.hypot(*m) or 1.0
                    return (m[0] / ln, m[1] / ln)
            return own

        for i in range(n - 1):
            col = colors[i] if colors else color
            n0, n1 = vn(i, i), vn(i + 1, i)
            for j in range(sides):
                k = (j + 1) % sides
                pts = [rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]]
                nr = [dirs[j] * n0[0] + a * n0[1], dirs[k] * n0[0] + a * n0[1],
                      dirs[k] * n1[0] + a * n1[1], dirs[j] * n1[0] + a * n1[1]]
                outward = (dirs[j] + dirs[k]) * (seg_n[i][0] + 1e-4) + a * seg_n[i][1]
                if smooth:
                    self._oriented(pts, outward, col, joint, mat, normals=nr)
                else:
                    self._oriented(pts, outward, col, joint, mat)
        if caps:
            if profile[0][0] > 1e-6:
                self._oriented(rings[0], -a, colors[0] if colors else color, joint, mat)
            if profile[-1][0] > 1e-6:
                self._oriented(rings[-1], a, colors[-1] if colors else color, joint, mat)

    def capsule(self, p0, p1, r0, r1, color, joint=0, mat="cloth", sides=10, rings=3, phase=0.0):
        """Smooth rounded limb from p0 to p1: a tapered tube with half-sphere ends."""
        p0, p1 = v3(p0), v3(p1)
        L = float(np.linalg.norm(p1 - p0))
        prof = []
        for i in range(rings + 1):  # bottom cap, pole to equator
            t = math.pi / 2 * i / rings
            prof.append((r0 * math.sin(t), -r0 * math.cos(t)))
        for i in range(rings + 1):  # top cap, equator to pole
            t = math.pi / 2 * i / rings
            prof.append((r1 * math.cos(t), L + r1 * math.sin(t)))
        self.lathe(p0, p1 - p0, prof, color, joint, mat, sides=sides, smooth=True, caps=False,
                   phase=phase, crease=89.0)

    def quad_textured(self, corners, uvs, joint=0, mat="flag", double=True):
        a, b, c, d = [v3(p) for p in corners]
        self.poly([a, b, c, d], None, joint, mat, uvs=list(uvs))
        if double:
            self.poly([d, c, b, a], None, joint, mat, uvs=list(reversed(uvs)))

    # -- export arrays --------------------------------------------------------
    def arrays(self):
        out = {}
        for mat, m in self.mats.items():
            if not m["pos"]:
                continue
            out[mat] = (np.array(m["pos"], np.float32), np.array(m["nrm"], np.float32),
                        np.array(m["uv"], np.float32), np.array(m["jnt"], np.int32))
        return out


# ---------------------------------------------------------------------------
# glTF builder
# ---------------------------------------------------------------------------

FLOAT, UBYTE, USHORT, UINT = 5126, 5121, 5123, 5125
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963

MATERIAL_PRESETS = {
    "cloth": dict(metal=0.0, rough=0.85),
    "metal": dict(metal=0.75, rough=0.38),
    "glow": dict(metal=0.0, rough=0.6, emissive=True),
    "stone": dict(metal=0.0, rough=0.95),
}


class GLTF:
    def __init__(self):
        self.j = {"asset": {"version": "2.0", "generator": "musou-game tools/glb.py"},
                  "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [],
                  "materials": [], "textures": [], "images": [], "samplers": [],
                  "accessors": [], "bufferViews": [], "buffers": [], "skins": [],
                  "animations": [], "extensionsUsed": []}
        self.bin = bytearray()
        self._mat_cache = {}
        self._img_cache = {}

    # -- buffers ------------------------------------------------------------
    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin.extend(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target:
            bv["target"] = target
        self.j["bufferViews"].append(bv)
        return len(self.j["bufferViews"]) - 1

    def accessor(self, arr, ctype, atype, target=None, minmax=False):
        arr = np.ascontiguousarray(arr)
        view = self._view(arr.tobytes(), target)
        count = arr.shape[0]
        acc = {"bufferView": view, "componentType": ctype, "count": int(count), "type": atype}
        if minmax:
            a = arr.reshape(count, -1).astype(np.float64)
            acc["min"] = [float(x) for x in a.min(axis=0)]
            acc["max"] = [float(x) for x in a.max(axis=0)]
        self.j["accessors"].append(acc)
        return len(self.j["accessors"]) - 1

    # -- textures/materials ---------------------------------------------------
    def image(self, key, png_bytes, nearest=False):
        if key in self._img_cache:
            return self._img_cache[key]
        view = self._view(png_bytes)
        self.j["images"].append({"bufferView": view, "mimeType": "image/png", "name": key})
        if nearest:
            self.j["samplers"].append({"magFilter": 9728, "minFilter": 9984, "wrapS": 33071, "wrapT": 33071})
        else:
            self.j["samplers"].append({"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497})
        self.j["textures"].append({"source": len(self.j["images"]) - 1, "sampler": len(self.j["samplers"]) - 1})
        tex = len(self.j["textures"]) - 1
        self._img_cache[key] = tex
        return tex

    def material(self, name, png=None, png_key=None, double=False, alpha=False):
        if name in self._mat_cache:
            return self._mat_cache[name]
        preset = MATERIAL_PRESETS.get(name, dict(metal=0.0, rough=0.9))
        if png is None:
            tex = self.image("palette", _PAL_PNG, nearest=True)
        else:
            tex = self.image(png_key or name, png, nearest=False)
        m = {"name": name,
             "pbrMetallicRoughness": {"baseColorTexture": {"index": tex},
                                      "metallicFactor": preset["metal"],
                                      "roughnessFactor": preset["rough"]}}
        if preset.get("emissive"):
            m["emissiveTexture"] = {"index": tex}
            m["emissiveFactor"] = [1.0, 1.0, 1.0]
            m["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": 3.0}}
            if "KHR_materials_emissive_strength" not in self.j["extensionsUsed"]:
                self.j["extensionsUsed"].append("KHR_materials_emissive_strength")
        if double:
            m["doubleSided"] = True
        if alpha:
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.5
        self.j["materials"].append(m)
        idx = len(self.j["materials"]) - 1
        self._mat_cache[name] = idx
        return idx

    # -- meshes -----------------------------------------------------------------
    def mesh(self, name, geo, textures=None, skinned=False):
        """textures: dict material_name -> png bytes for textured materials."""
        textures = textures or {}
        prims = []
        for mat, (pos, nrm, uv, jnt) in geo.arrays().items():
            idx = np.arange(len(pos), dtype=np.uint32)
            attrs = {
                "POSITION": self.accessor(pos, FLOAT, "VEC3", ARRAY_BUFFER, minmax=True),
                "NORMAL": self.accessor(nrm, FLOAT, "VEC3", ARRAY_BUFFER),
                "TEXCOORD_0": self.accessor(uv, FLOAT, "VEC2", ARRAY_BUFFER),
            }
            if skinned:
                joints = np.zeros((len(pos), 4), np.uint8)
                joints[:, 0] = jnt
                weights = np.zeros((len(pos), 4), np.float32)
                weights[:, 0] = 1.0
                attrs["JOINTS_0"] = self.accessor(joints, UBYTE, "VEC4", ARRAY_BUFFER)
                attrs["WEIGHTS_0"] = self.accessor(weights, FLOAT, "VEC4", ARRAY_BUFFER)
            if mat in textures:
                mi = self.material(mat, png=textures[mat], double=True, alpha=True)
            else:
                mi = self.material(mat)
            prims.append({"attributes": attrs,
                          "indices": self.accessor(idx, UINT, "SCALAR", ELEMENT_ARRAY_BUFFER),
                          "material": mi})
        self.j["meshes"].append({"name": name, "primitives": prims})
        return len(self.j["meshes"]) - 1

    def node(self, name, parent=None, translation=None, rotation=None, scale=None, mesh=None, skin=None):
        n = {"name": name}
        if translation is not None and any(abs(x) > 1e-9 for x in translation):
            n["translation"] = [float(x) for x in translation]
        if rotation is not None:
            n["rotation"] = [float(x) for x in rotation]
        if scale is not None:
            n["scale"] = [float(x) for x in scale]
        if mesh is not None:
            n["mesh"] = mesh
        if skin is not None:
            n["skin"] = skin
        self.j["nodes"].append(n)
        idx = len(self.j["nodes"]) - 1
        if parent is None:
            self.j["scenes"][0]["nodes"].append(idx)
        else:
            self.j["nodes"][parent].setdefault("children", []).append(idx)
        return idx

    # -- output -------------------------------------------------------------------
    def save(self, path):
        self.j["buffers"] = [{"byteLength": len(self.bin)}]
        j = {k: v for k, v in self.j.items() if not (isinstance(v, list) and len(v) == 0)}
        js = json.dumps(j, separators=(",", ":")).encode("utf-8")
        while len(js) % 4:
            js += b" "
        binb = bytes(self.bin)
        while len(binb) % 4:
            binb += b"\x00"
        total = 12 + 8 + len(js) + 8 + len(binb)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(js), 0x4E4F534A))
            f.write(js)
            f.write(struct.pack("<II", len(binb), 0x004E4942))
            f.write(binb)


# ---------------------------------------------------------------------------
# Skeletons & animation
# ---------------------------------------------------------------------------

class Skeleton:
    def __init__(self):
        self.names = []
        self.parent = {}
        self.gpos = {}
        self.static = set()  # bones no animation keys (the game may scale them, e.g. to drop a shield)

    def add(self, name, parent, gpos):
        self.names.append(name)
        self.parent[name] = parent
        self.gpos[name] = v3(gpos)
        return len(self.names) - 1

    def idx(self, name):
        return self.names.index(name)

    def local(self, name):
        p = self.parent[name]
        return self.gpos[name] - (self.gpos[p] if p else 0)


def ease(t, kind):
    if kind == "lin":
        return t
    if kind == "in":
        return t * t
    if kind == "out":
        return 1 - (1 - t) * (1 - t)
    if kind == "snap":  # very fast start (for strikes)
        return 1 - (1 - t) ** 3
    return t * t * (3 - 2 * t)  # smooth


# Velocity of each ease curve at the start / end of its segment, relative to the segment's average.
_EASE_V0 = {"lin": 1.0, "in": 0.0, "out": 2.0, "snap": 3.0}
_EASE_V1 = {"lin": 1.0, "in": 2.0, "out": 0.0, "snap": 0.0}


class Track(list):
    """Resolved keys of one channel: [(t, value, ease)], with spline tangents computed on demand.

    "smooth" segments are cubic Hermite curves: a key where the motion carries on in the same
    direction is passed through with momentum instead of stopping (monotone PCHIP tangents, so
    nothing overshoots). Keys where the motion turns round, holds, or meets a "snap"/"out"/"in"/
    "lin" segment keep the authored timing, and the joins stay velocity-continuous."""

    loop = False
    _tan = None

    def tangents(self):
        if self._tan is not None:
            return self._tan
        n = len(self)
        T = np.array([k[0] for k in self], np.float64)
        V = np.array([k[1] for k in self], np.float64)
        E = [k[2] for k in self]
        M = np.zeros_like(V)
        self._T = T
        nseg = n - 1
        if nseg < 1:
            self._tan = M
            return M
        h = np.diff(T)
        d = np.zeros((nseg, V.shape[1]))
        ok = h > 1e-6
        d[ok] = (V[1:][ok] - V[:-1][ok]) / h[ok, None]
        loop = self.loop and nseg >= 2 and np.allclose(V[0], V[-1], atol=1e-6)
        for k in range(n):
            si = k - 1 if k > 0 else (nseg - 1 if loop else None)  # incoming segment
            so = k if k < nseg else (0 if loop else None)  # outgoing segment
            ein = E[si + 1] if si is not None and ok[si] else None
            eout = E[so + 1] if so is not None and ok[so] else None
            if ein == "smooth" and eout == "smooth":
                d0, d1, h0, h1 = d[si], d[so], h[si], h[so]
                w1, w2 = 2 * h1 + h0, h1 + 2 * h0
                with np.errstate(divide="ignore", invalid="ignore"):
                    m = (w1 + w2) / (w1 / d0 + w2 / d1)
                M[k] = np.where(d0 * d1 > 0, m, 0.0)
            elif ein == "smooth" or eout == "smooth":
                if ein == "smooth":  # match the start velocity of the outgoing curve
                    ds, v = d[si], (_EASE_V0[eout] * d[so] if eout else 0.0 * d[si])
                else:  # match the end velocity of the incoming curve
                    ds, v = d[so], (_EASE_V1[ein] * d[si] if ein else 0.0 * d[so])
                M[k] = np.where(v * ds > 0, np.sign(v) * np.minimum(np.abs(v), 3 * np.abs(ds)), 0.0)
        self._tan = M
        return M


class Anim:
    """Keyframed animation authored as euler angles (degrees) per bone.

    keys: list of (time, {bone: (x, y, z) | "root": (x, y, z) offset}, ease)
    Unspecified bones carry their previous value forward.

    chain: (span, anchor) of the kinetic-chain timing applied on export (see chain_times),
    None to keep every bone on the authored time, or "auto".
    """

    def __init__(self, name, length, base_pose, loop=False):
        self.name = name
        self.length = length
        self.loop = loop
        self.keys = []
        self.base = dict(base_pose)
        self.hits = []
        self.meta = {}
        self.overlays = []  # callables (bone, t) -> (dx, dy, dz)
        self.chain = "auto"
        self.springs = True

    def key(self, t, pose, ease_kind="smooth"):
        self.keys.append((t, dict(pose), ease_kind))
        return self

    def hit(self, *times):
        self.hits.extend(times)
        return self

    def overlay(self, fn):
        self.overlays.append(fn)
        return self

    def resolved(self, bones):
        """Return per-bone Track of (t, value, ease) with carry-forward."""
        keys = sorted(self.keys, key=lambda k: k[0])
        if not keys or keys[0][0] > 0:
            keys.insert(0, (0.0, {}, "smooth"))
        tracks = {}
        for b in list(bones) + ["root"]:
            cur = self.base.get(b, (0.0, 0.0, 0.0))
            tr = Track()
            tr.loop = self.loop
            for t, pose, e in keys:
                if b in pose:
                    cur = pose[b]
                tr.append((t, tuple(float(x) for x in cur), e))
            if tr[-1][0] < self.length:
                tr.append((self.length, tr[0][1] if self.loop else tr[-1][1], "smooth"))
            tracks[b] = tr
        return tracks

    @staticmethod
    def sample(track, t):
        if t <= track[0][0]:
            return np.array(track[0][1])
        if t >= track[-1][0]:
            return np.array(track[-1][1])
        if not isinstance(track, Track):
            tr = Track(track)
            track = tr
        M = track.tangents()
        i = int(np.searchsorted(track._T, t, side="right")) - 1
        i = min(max(i, 0), len(track) - 2)
        (t0, v0, _), (t1, v1, e1) = track[i], track[i + 1]
        h = t1 - t0
        if h < 1e-9:
            return np.array(v1)
        s = (t - t0) / h
        v0, v1 = np.array(v0), np.array(v1)
        if e1 != "smooth":
            return v0 + (v1 - v0) * ease(s, e1)
        s2, s3 = s * s, s * s * s
        return ((2 * s3 - 3 * s2 + 1) * v0 + (s3 - 2 * s2 + s) * h * M[i]
                + (-2 * s3 + 3 * s2) * v1 + (s3 - s2) * h * M[i + 1])


def mat_to_quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        w, x, y, z = 0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        w, x, y, z = (m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        w, x, y, z = (m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        w, x, y, z = (m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s
    q = np.array([x, y, z, w])
    return q / np.linalg.norm(q)


def quat_to_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def slerp(a, b, t):
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)


def align(a, b):
    """Minimal rotation matrix mapping direction a onto b."""
    a, b = normalize(a), normalize(b)
    c = float(np.dot(a, b))
    axis = np.cross(a, b)
    s = np.linalg.norm(axis)
    if s < 1e-8:
        if c > 0:
            return np.eye(3)
        perp = normalize(np.cross(a, v3(1, 0, 0) if abs(a[0]) < 0.9 else v3(0, 1, 0)))
        return 2 * np.outer(perp, perp) - np.eye(3)
    k = axis / s
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    ang = math.atan2(s, c)
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)


SPECIAL_TRACKS = ("weapon@aim", "ikL", "ikL@pole", "weaponL@aim")
# "scale:<bone>" tracks (value (s, -, -)) key a uniform scale on that bone, e.g. to show an item in a hand.


def evaluate_pose(skel, tracks, overlays, t, times=None):
    """Returns (local rotation matrices per bone, root offset).

    times: optional {channel: time} to sample some channels at their own time (kinetic chain)."""
    eul = {}

    def channel(b, tb):
        e = Anim.sample(tracks[b], tb) if b in tracks else np.zeros(3)
        for fn in overlays:
            d = fn(b, tb)
            if d is not None:
                e = e + np.array(d)
        return e

    for b in list(skel.names) + ["root"] + [s for s in SPECIAL_TRACKS if s in tracks]:
        eul[b] = channel(b, times.get(b, t) if times else t)
    local = {b: euler_deg(*eul[b]) for b in skel.names}
    root_off = eul["root"]
    hips = skel.names[0]
    # weapon aims are relative to the hips *at the weapon's own time*, so a body that leads the
    # strike does not drag the blade off its authored path
    t_aim = times.get("weapon@aim", t) if times else t
    hips_aim = local[hips] if not times or abs(times.get(hips, t) - t_aim) < 1e-9 else euler_deg(*channel(hips, t_aim))

    def globals_():
        G, P = {}, {}
        for b in skel.names:
            p = skel.parent[b]
            if p is None:
                G[b] = local[b]
                P[b] = skel.gpos[b] + root_off
            else:
                G[b] = G[p] @ local[b]
                P[b] = P[p] + G[p] @ skel.local(b)
        return G, P

    G, P = globals_()
    if "weapon@aim" in eul and "weapon" in skel.parent:
        y, x, z = eul["weapon@aim"]
        want = hips_aim @ euler_deg(x, y, z)  # aim is relative to the hips
        local["weapon"] = G[skel.parent["weapon"]].T @ want
        G, P = globals_()
    if "weaponL@aim" in eul and "weapon_L" in skel.parent:  # second (left-hand) weapon, same convention
        y, x, z = eul["weaponL@aim"]
        want = hips_aim @ euler_deg(x, y, z)
        local["weapon_L"] = G[skel.parent["weapon_L"]].T @ want
        G, P = globals_()
    if "ikL" in eul and eul["ikL"][0] > 0.01 and "hand_L" in skel.parent:
        w, dist, out = eul["ikL"]
        w = min(1.0, w)
        target = P["weapon"] + G["weapon"] @ v3(0, 0, dist)
        S = P["upperarm_L"]
        l1 = np.linalg.norm(skel.gpos["forearm_L"] - skel.gpos["upperarm_L"])
        l2 = np.linalg.norm(skel.gpos["hand_L"] - skel.gpos["forearm_L"]) + 0.04
        d_vec = target - S
        d = np.linalg.norm(d_vec)
        d = min(max(d, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
        n = normalize(d_vec)
        a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        pole = eul.get("ikL@pole", None)
        pole_dir = v3(0.7, -1.0, -0.4) if pole is None or not np.any(pole) else v3(pole)
        pole_dir = hips_aim @ pole_dir
        perp = normalize(pole_dir - n * np.dot(pole_dir, n))
        E = S + n * a + perp * h
        T = S + n * d
        rest_ua = normalize(skel.gpos["forearm_L"] - skel.gpos["upperarm_L"])
        rest_fa = normalize(skel.gpos["hand_L"] - skel.gpos["forearm_L"])
        Gua = align(rest_ua, E - S)
        Gfa = Gua @ align(rest_fa, Gua.T @ (T - E))
        ik_ua = G[skel.parent["upperarm_L"]].T @ Gua
        ik_fa = Gua.T @ Gfa
        # point the hand along the forearm, then blend with FK
        for bone, ikm in (("upperarm_L", ik_ua), ("forearm_L", ik_fa), ("hand_L", np.eye(3))):
            qa, qb = mat_to_quat(local[bone]), mat_to_quat(ikm)
            local[bone] = quat_to_mat(slerp(qa, qb, w))
    return local, root_off


# ---------------------------------------------------------------------------
# Secondary motion: kinetic chain, springs, ground contact
# ---------------------------------------------------------------------------

# Where each bone sits on the body's chain of motion (0 = pelvis and legs, 1 = hands and weapons).
HUMAN_PHASE = {
    "hips": 0.0, "thigh_L": 0.0, "shin_L": 0.0, "foot_L": 0.0, "thigh_R": 0.0, "shin_R": 0.0, "foot_R": 0.0,
    "spine": 0.25, "chest": 0.45, "neck": 0.55, "head": 0.7,
    "upperarm_L": 0.55, "forearm_L": 0.78, "hand_L": 1.0, "upperarm_R": 0.55, "forearm_R": 0.78, "hand_R": 1.0,
    "weapon": 1.0, "weapon_L": 1.0, "scarf_1": 0.75, "scarf_2": 1.0,
}
DOG_PHASE = {"neck": 0.35, "head": 0.6, "jaw": 0.8, "tail_1": 0.4, "tail_2": 0.75}

# Bones that hang on a damped spring in world space: (frequency Hz, damping ratio, max lag in degrees).
SPRINGS = {
    "head": (5.0, 0.7, 9.0),
    "scarf_1": (2.4, 0.33, 40.0), "scarf_2": (2.0, 0.3, 50.0),
    "tail_1": (2.8, 0.35, 35.0), "tail_2": (2.3, 0.3, 45.0),
}


def chain_phases(skel):
    """Phase along the body's chain for every channel, or None for rigs without one (flags)."""
    names = set(skel.names)
    if "thigh_L" in names:
        P = {}
        for b in skel.names:
            par = skel.parent[b]
            P[b] = HUMAN_PHASE.get(b, P.get(par, 0.0) if par else 0.0)
        P["root"] = 0.0
        for t in SPECIAL_TRACKS:
            P[t] = 1.0
        return P
    if "front_upper_L" in names:
        P = {b: DOG_PHASE.get(b, 0.0) for b in skel.names}
        P["root"] = 0.0
        return P
    return None


def _sstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def chain_times(an, phases):
    """Per-channel sample times that make a motion travel along the body instead of every part
    moving at once. Strikes (anims with hits) keep the hands and weapon on the authored time and
    let the pelvis, spine and shoulders lead into them; everything else keeps the pelvis on time
    and lets the arms, head and hands trail behind (overlapping action). Non-looping anims ease
    the offsets in and out, so their first and last poses are exactly the authored ones."""
    if phases is None or an.chain is None:
        return None
    L = an.length
    r_in, r_out = min(0.1, 0.3 * L), min(0.15, 0.3 * L)
    if an.chain == "auto":
        if an.loop:
            span, anchor = min(0.05, 0.08 * L), 0.0
        elif an.hits:
            span, anchor = min(0.07, 0.25 * L), 1.0
        else:
            span, anchor = min(0.06, 0.2 * L), 0.0
    else:
        span, anchor = an.chain
    if not an.loop:
        span = min(span, 0.4 * min(r_in, r_out))
    if span <= 1e-4:
        return None

    def times(t):
        w = 1.0 if an.loop else _sstep(t / r_in) * _sstep((L - t) / r_out)
        out = {}
        for b, p in phases.items():
            tb = t + (anchor - p) * span * w
            out[b] = tb % L if an.loop else min(max(tb, 0.0), L)
        return out
    return times


def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def _qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def _qlog(q):
    """Rotation vector (radians) of a unit quaternion, shortest way round."""
    if q[3] < 0:
        q = -q
    v = q[:3]
    s = np.linalg.norm(v)
    if s < 1e-9:
        return 2 * v
    return v / s * 2 * math.atan2(s, q[3])


def _qexp(r):
    a = np.linalg.norm(r)
    if a < 1e-9:
        return np.array([r[0] / 2, r[1] / 2, r[2] / 2, 1.0])
    s = math.sin(a / 2) / a
    return np.array([r[0] * s, r[1] * s, r[2] * s, math.cos(a / 2)])


def _globals(skel, local):
    G = {}
    for b in skel.names:
        p = skel.parent[b]
        G[b] = local[b] if p is None else G[p] @ local[b]
    return G


def apply_springs(skel, frames, an):
    """Follow-through: spring bones chase their authored world orientation with a damped spring,
    so they drag behind fast moves and settle after them. frames: list of (local, root_off)."""
    bones = [b for b in skel.names if b in SPRINGS and skel.parent[b]]
    if not bones or not an.springs or len(frames) < 3:
        return frames
    n = len(frames)
    G_auth = [_globals(skel, f[0]) for f in frames]
    Q_auth = {b: [mat_to_quat(G_auth[i][b]) for i in range(n)] for b in bones}
    sub = 8
    L = an.length
    dt = L / (n - 1)
    h = dt / sub
    r_out = min(0.15, 0.3 * L)
    result = {b: [None] * n for b in bones}
    for b in bones:
        f, zeta, max_deg = SPRINGS[b]
        w0 = 2 * math.pi * f
        k, c = w0 * w0, 2 * zeta * w0
        max_err = math.radians(max_deg)
        qa = Q_auth[b]
        q, w = qa[0].copy(), np.zeros(3)
        passes = 3 if an.loop else 1
        last = n - 1 if an.loop else n  # loops: the last frame repeats the first
        for p in range(passes):
            for i in range(last):
                i0 = i - 1 if i > 0 else (last - 1 if an.loop and p > 0 else 0)
                for s in range(sub):
                    tgt = slerp(qa[i0], qa[i], (s + 1) / sub)
                    if np.dot(tgt, q) < 0:
                        tgt = -tgt
                    e = _qlog(_qmul(tgt, _qconj(q)))
                    ang = np.linalg.norm(e)
                    if ang > max_err:  # never trail further than max_deg
                        q = _qmul(_qexp(e * (1 - max_err / ang)), q)
                        q /= np.linalg.norm(q)
                        e = e * (max_err / ang)
                    w = w + (k * e - c * w) * h
                    q = _qmul(_qexp(w * h), q)
                    q /= np.linalg.norm(q)
                if p == passes - 1:
                    result[b][i] = q.copy()
        if an.loop:
            result[b][n - 1] = result[b][0]
        else:  # land exactly on the authored last pose
            for i in range(n):
                t = i * dt
                u = _sstep((t - (L - r_out)) / r_out) if r_out > 0 else 0.0
                if u > 0:
                    result[b][i] = slerp(result[b][i], qa[i], u)
    out = []
    for i, (local, off) in enumerate(frames):
        local = dict(local)
        G = {}
        for b in skel.names:
            p = skel.parent[b]
            if b in result:
                Gb = quat_to_mat(result[b][i])
                local[b] = G[p].T @ Gb
                G[b] = Gb
            else:
                G[b] = local[b] if p is None else G[p] @ local[b]
        out.append((local, off))
    return out


def _foot_verts(skel, geo):
    """Bind-pose vertices skinned to the feet / paws, per joint."""
    arrs = geo.arrays()
    if not arrs:
        return {}
    pos = np.concatenate([a[0] for a in arrs.values()]).astype(np.float64)
    jnt = np.concatenate([a[3] for a in arrs.values()])
    out = {}
    for ji, b in enumerate(skel.names):
        if b.startswith("foot") or b.startswith("front_paw") or b.startswith("back_paw"):
            m = jnt == ji
            if m.any():
                out[b] = pos[m] - skel.gpos[b]
    return out


def _foot_points(skel, local, off, feet):
    G, P = {}, {}
    for b in skel.names:
        p = skel.parent[b]
        if p is None:
            G[b], P[b] = local[b], skel.gpos[b] + off
        else:
            G[b] = G[p] @ local[b]
            P[b] = P[p] + G[p] @ skel.local(b)
    return {b: v @ G[b].T + P[b] for b, v in feet.items()}


def ground_frames(skel, frames, an, feet):
    """Root height from the legs, for anims with a locomotion overlay (one with `stance(t)`, the
    feet planted at time t, and `lift(t)`): the planted feet rest on the floor, so knees that bend
    really lower the body, and between two stances (the flight of a run) the body travels on an
    arc. Returns the new frames and the measured ground speed (m/s at playback speed 1)."""
    loco = None
    for fn in an.overlays:
        if callable(getattr(fn, "stance", None)):
            loco = fn
    if loco is None or not feet:
        return frames, None
    n = len(frames)
    dt = an.length / (n - 1)
    pts = [_foot_points(skel, local, off, feet) for local, off in frames]
    corr = [None] * n
    planted = []
    for i in range(n):
        st = [f for f in (loco.stance(i * dt) or []) if f in feet]
        planted.append(st)
        if st:
            corr[i] = -min(float(pts[i][f][:, 1].min()) for f in st)
    known = [i for i in range(n) if corr[i] is not None]
    if not known:
        return frames, None
    period = n - 1 if an.loop else None
    for i in range(n):
        if corr[i] is not None:
            continue
        prev = [k for k in known if k < i]
        nxt = [k for k in known if k > i]
        if period:
            a = prev[-1] if prev else known[-1] - period
            b = nxt[0] if nxt else known[0] + period
            ca, cb = corr[a % period if a >= 0 else a + period], corr[b % period]
        else:
            a = prev[-1] if prev else i
            b = nxt[0] if nxt else i
            ca = corr[a] if prev else corr[b]
            cb = corr[b] if nxt else corr[a]
        w = (i - a) / (b - a) if b != a else 0.0
        corr[i] = ca + (cb - ca) * w + loco.lift(i * dt)
    if an.loop:
        corr[n - 1] = corr[0]
    out = [(local, np.array(off, np.float64) + np.array([0.0, corr[i], 0.0])) for i, (local, off) in enumerate(frames)]
    # ground speed: how fast a planted foot moves backwards under the body
    speeds = []
    for i in range(n - 1):
        for f in planted[i]:
            if f in planted[i + 1]:
                v = pts[i][f]
                j = int(np.argmin(v[:, 1]))
                speeds.append(-(pts[i + 1][f][j, 2] - v[j, 2]) / dt)
    speed = float(np.median(speeds)) if speeds else None
    return out, speed


def write_character(path, skel: Skeleton, geo: Geo, anims, textures=None, fps=30):
    g = GLTF()
    root = g.node(path.split("/")[-1].replace(".glb", ""))
    joint_nodes = {}
    for name in skel.names:
        parent = skel.parent[name]
        pnode = joint_nodes[parent] if parent else root
        joint_nodes[name] = g.node(name, pnode, translation=skel.local(name))
    ibms = []
    for name in skel.names:
        m = np.eye(4, dtype=np.float32)
        m[:3, 3] = -skel.gpos[name]
        ibms.append(m.T.reshape(16))  # column-major
    ibm_acc = g.accessor(np.array(ibms, np.float32), FLOAT, "MAT4")
    g.j["skins"].append({"joints": [joint_nodes[n] for n in skel.names],
                         "inverseBindMatrices": ibm_acc,
                         "skeleton": joint_nodes[skel.names[0]]})
    mesh = g.mesh("body", geo, textures=textures, skinned=True)
    g.node("body", root, mesh=mesh, skin=0)

    meta = {}
    hips = skel.names[0]
    phases = chain_phases(skel)
    feet = _foot_verts(skel, geo)
    for an in anims:
        tracks = an.resolved(list(skel.names) + [s for s in SPECIAL_TRACKS
                                                 if s in an.base or any(s in k[1] for k in an.keys)])
        scaled = sorted({k for k in list(an.base) + [k for key in an.keys for k in key[1]]
                         if k.startswith("scale:") and k[6:] in skel.parent})
        if scaled:
            tracks.update(an.resolved(scaled))
        n = max(2, int(round(an.length * fps)) + 1)
        times = np.linspace(0, an.length, n).astype(np.float32)
        t_acc = g.accessor(times, FLOAT, "SCALAR", minmax=True)
        quats = {b: [] for b in skel.names}
        trans = []
        scales = {k: [] for k in scaled}
        warp = chain_times(an, phases)
        for fn in an.overlays:
            if callable(getattr(fn, "bind", None)):
                fn.bind(skel)
        frames = []
        for t in times:
            tt = warp(float(t)) if warp else None
            for k in scaled:
                tk = tt.get(k[6:], float(t)) if tt else float(t)
                scales[k].append([float(Anim.sample(tracks[k], tk)[0])] * 3)
            frames.append(evaluate_pose(skel, tracks, an.overlays, float(t), tt))
        frames = apply_springs(skel, frames, an)
        frames, ground_speed = ground_frames(skel, frames, an, feet)
        if ground_speed and an.loop:
            an.meta["ground_speed"] = round(ground_speed, 3)
        for local, off in frames:
            for b in skel.names:
                q = mat_to_quat(local[b])
                if quats[b] and np.dot(q, quats[b][-1]) < 0:
                    q = -q
                quats[b].append(q)
            trans.append(skel.local(hips) + off)
        samplers, channels = [], []
        for b in skel.names:
            if b in skel.static:
                continue
            out = g.accessor(np.array(quats[b], np.float32), FLOAT, "VEC4")
            samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": joint_nodes[b], "path": "rotation"}})
        for k in scaled:
            out = g.accessor(np.array(scales[k], np.float32), FLOAT, "VEC3")
            samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": joint_nodes[k[6:]], "path": "scale"}})
        out = g.accessor(np.array(trans, np.float32), FLOAT, "VEC3")
        samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
        channels.append({"sampler": len(samplers) - 1,
                         "target": {"node": joint_nodes[hips], "path": "translation"}})
        g.j["animations"].append({"name": an.name, "samplers": samplers, "channels": channels})
        meta[an.name] = {"length": round(an.length, 4), "hits": [round(h, 4) for h in an.hits],
                         "loop": an.loop, **an.meta}
    g.save(path)
    return meta


def write_static(path, parts, textures=None):
    """parts: list of (name, Geo) or a single Geo. Saved as separate mesh nodes."""
    g = GLTF()
    root = g.node(path.split("/")[-1].replace(".glb", ""))
    if isinstance(parts, Geo):
        parts = [("mesh", parts)]
    for name, geo in parts:
        mesh = g.mesh(name, geo, textures=textures)
        g.node(name, root, mesh=mesh)
    g.save(path)


def write_animated_prop(path, skel, geo, anims, textures=None):
    return write_character(path, skel, geo, anims, textures=textures)
