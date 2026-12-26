"""The mountains round the Kessel Dam (scripts/world/mountains.gd): the slopes that begin at the edge of the map, the lake's basin,
the gorge on its way out and the peaks behind, as one mesh with a painted light.

    python3 tools/gen_mountains.py [folder for pictures to check]

The land is a function (`height`): a floor (the map, the lake, the gorge, the valley that opens to the south, down to the plain), slopes that
rise with the distance from it, and on them ridges and gullies of noise whose fine octaves fade where it is steep, the way water carves rock.
The mesh is a fan of rings round the map: RINGS distances from its edge, SPOKES directions, two of which run exactly along the gorge's edges. The
same fan, much finer, is the texture: the lie of the ground (normal), the sun (its long shadows, for the one light this stage has) and the woods.

Outputs:
    assets/models/kessel_valley.glb        x east, z south, in metres of the map; UV = (direction, distance)
    assets/textures/kessel_valley.png      R, G: normal x and z (0.5 = 0), B: how much sun, A: woods (0 = none; never quite 0, or the colours are lost)
"""
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

from glb import GLTF, Geo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the map (scripts/world/stages/dam_level.gd)
X0, X1, Z0, Z1 = -128.0, 128.0, -142.0, 110.0
C = (0.0, -16.0)                            # the hub of the fan
SHORE = -112.0                              # north of this lies the lake
GORGE = (14.0, 40.0)                        # where the gorge leaves the map in the east (z)
DEEP = -58.0
SUN = (-25.0, -26.0)                        # pitch and yaw of the light (DamStage._day_keys)
# the way the avalanche takes down to the pass road (scripts/world/avalanche.gd): x, z, half its width. No firs grow on it
TRACK = np.array([(214, -58, 9), (197, -47.5, 10.5), (178, -35, 11.5), (160, -23, 12), (144, -13, 12.5), (130, -5, 12), (117, -0.5, 10.5), (103, 0.5, 9)], float)
SPOKES = 384
RINGS = np.array([0, 5, 11, 18, 26, 35, 46, 59, 74, 91, 110, 131, 154, 180, 209, 241, 277, 317, 362, 412, 467, 528, 596, 672, 757, 852, 960], float)
TEX = (2048, 512)
CELL, HALF = 4.0, 1240.0                    # the raster for distances and shadows


def track(n):
    """The avalanche's way in n steps: x, z, half width, and the direction across it."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(TRACK[:, :2], axis=0).T))]
    f = np.linspace(0, s[-1], n)
    p = np.stack([ndimage.gaussian_filter1d(np.interp(f, s, TRACK[:, i]), n / 26.0, mode="nearest") for i in range(3)], -1)
    d = np.gradient(p[:, :2], axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return p, np.stack([-d[:, 1], d[:, 0]], -1)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def noise(x, z, seed):
    """Smooth gradient noise and its slope: (value about -1..1, d/dx, d/dz)."""
    xi, zi = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fz = x - xi, z - zi

    def g(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        a = ((n ^ (n >> 16)) & 0xFFFFFF) / float(0xFFFFFF) * 2.0 * math.pi
        return np.cos(a), np.sin(a)
    ga, gb, gc, gd = g(xi, zi), g(xi + 1, zi), g(xi, zi + 1), g(xi + 1, zi + 1)
    va = ga[0] * fx + ga[1] * fz
    vb = gb[0] * (fx - 1) + gb[1] * fz
    vc = gc[0] * fx + gc[1] * (fz - 1)
    vd = gd[0] * (fx - 1) + gd[1] * (fz - 1)
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fz * fz * fz * (fz * (fz * 6 - 15) + 10)
    du, dv = 30 * fx * fx * (fx * (fx - 2) + 1), 30 * fz * fz * (fz * (fz - 2) + 1)
    k = 1.5
    val = va + u * (vb - va) + v * (vc - va) + u * v * (va - vb - vc + vd)
    out = []
    for c, d_, o in ((0, du, 1), (1, dv, 0)):
        slope = ga[c] + u * (gb[c] - ga[c]) + v * (gc[c] - ga[c]) + u * v * (ga[c] - gb[c] - gc[c] + gd[c])
        slope = slope + d_ * ((vb - va) + v * (va - vb - vc + vd) if c == 0 else (vc - va) + u * (va - vb - vc + vd))
        out.append(slope * k)
    return val * k, out[0], out[1]


def carved(x, z, seed, octaves, f=1.0):
    """Mountains: every octave counts less where the ones before it are steep, so ridges stay sharp and the feet smooth. 0..1."""
    w1, _, _ = noise(x * f * 0.7, z * f * 0.7, seed + 900)
    w2, _, _ = noise(x * f * 0.7 + 7.7, z * f * 0.7, seed + 901)
    p, q = x * f + 0.35 * w1, z * f + 0.35 * w2
    s, amp, dx, dz, tot = np.zeros_like(x), 1.0, np.zeros_like(x), np.zeros_like(x), 0.0
    for i in range(octaves):
        n, a, b = noise(p, q, seed + i * 17)
        m = np.sqrt(n * n + 0.004)                                       # (a crest is not a knife's edge)
        r = 1.0 - np.minimum(m * 1.25, 1.0) if i < 5 else 0.5 + 0.5 * n
        dx += (-n / m * a if i < 5 else a) * 0.5
        dz += (-n / m * b if i < 5 else b) * 0.5
        s += amp * r / (1.0 + 0.55 * (dx * dx + dz * dz))
        tot += amp * 0.72
        amp *= 0.5
        p, q = (0.8 * p - 0.6 * q) * 2.03, (0.6 * p + 0.8 * q) * 2.03
    return s / tot


def floors():
    """The raster of the valley floor: which cells belong to it, and how high it lies there."""
    a = np.arange(-HALF, HALF, CELL) + CELL / 2
    x, z = np.meshgrid(a, a)
    inside = (x > X0 - 1) & (x < X1 + 1) & (z > Z0 - 1) & (z < Z1 + 1)
    w1, _, _ = noise(x / 90.0, z / 90.0, 5)
    # the lake: broad behind the dam, bending away between the mountains
    mid = 40.0 * sstep(-180, -420, z) * 1.6
    wide = 150.0 + 26.0 * w1 + 34.0 * sstep(-150, -230, z) - 120.0 * sstep(-300, -470, z)
    lake = (z < SHORE + 1) & (z > -470) & (np.abs(x - mid) < wide)
    # the valley opens to the south
    south = (z > Z1 - 2) & (np.abs(x + 20) < 120 + 0.62 * (z - Z1) + 30.0 * w1)
    # the gorge runs out to the east-south-east and joins it
    g = gorge(x, z)
    floor = np.zeros_like(x)
    floor = np.where(south, -150.0 * (1 - np.exp(-np.maximum(z - Z1 - 14, 0) / 210.0)), floor)
    floor = np.where(lake & ~inside, -9.0, floor)
    floor = np.where(inside & (z < SHORE), -9.0, floor)
    return inside | lake | south | g, floor, g


def angle(x, z):
    """Clockwise from the north, 0..1."""
    return (np.arctan2(x - C[0], -(z - C[1])) / (2 * math.pi)) % 1.0


G0, G1 = float(angle(np.array(X1), np.array(GORGE[0]))), float(angle(np.array(X1), np.array(GORGE[1])))


def gorge(x, z):
    t = angle(x, z)
    return (x > X1 - 1) & (t > G0) & (t < G1)


def interp(raster, x, z):
    return ndimage.map_coordinates(raster, [(z + HALF) / CELL - 0.5, (x + HALF) / CELL - 0.5], order=1, mode="nearest")


class Land:
    def __init__(self):
        mask, floor, g = floors()
        self.d = ndimage.distance_transform_edt(~mask) * CELL                     # metres from the valley floor
        # the floor's height is carried on under the slopes: close by as it is there, further off the average of the country round
        m = mask.astype(float)
        self.floor = floor
        for sig, reach in ((1.2, 6.0), (6.0, 26.0), (20.0, 90.0), (60.0, 1e9)):
            avg = ndimage.gaussian_filter(floor * m, sig) / np.maximum(ndimage.gaussian_filter(m, sig), 1e-6)
            if sig < 2:
                ext = avg
            else:
                k = sstep(last * 0.6, reach if reach < 1e8 else last * 2.6, self.d)
                ext = ext * (1 - k) + avg * k
            last = reach
        self.floor = np.where(mask, floor, ext)
        self.g = g

    def height(self, x, z, octaves=9):
        d = np.maximum(interp(self.d, x, z) - 2.0, 0.0)
        lo = interp(self.floor, x, z)
        t = angle(x, z)
        south = np.exp(-((np.abs(t - 0.5)) / 0.11) ** 2)                          # lower towards the plain
        north = np.exp(-((np.minimum(t, 1 - t)) / 0.17) ** 2)
        big = 122.0 + 78.0 * north - 82.0 * south
        rise = 1.0 - np.exp(-(d / (225.0 + 25.0 * north)) ** 1.25)
        n1, _, _ = noise(x / 420.0 + 3.1, z / 420.0, 31)
        ridge = carved(x, z, 101, octaves, 1.0 / 360.0)
        foot = sstep(10.0, 140.0, d)                                              # the feet are smooth, the rock begins higher up
        h = lo + big * rise * (0.30 + (0.25 + 0.95 * foot) * ridge + 0.14 * n1)
        # a ridge above the pass road, its flank as steep as snow just holds: the avalanche's slope
        n4, _, _ = noise(x / 64.0 + 9.0, z / 64.0, 77)
        n5, _, _ = noise(x / 27.0, z / 27.0, 78)
        off = x - (226.0 + 9.0 * n4 + 0.12 * np.abs(z + 60.0))
        ridge = 0.5 + 0.5 * np.cos(math.pi * np.clip(np.where(off < 0, -off / 100.0, off / 165.0), 0.0, 1.0))
        along = sstep(-215.0, -120.0, z) * (1.0 - sstep(-46.0, 8.0, z + 7.0 * n4))
        h = h + (37.0 + 7.0 * n4 + 1.0 * n5) * ridge * along * sstep(0.0, 34.0, d)
        # snow banks and hummocks right behind the edge
        n2, _, _ = noise(x / 17.0, z / 17.0, 71)
        n3, _, _ = noise(x / 7.0, z / 7.0, 73)
        h = h + (0.75 + 0.75 * n2 + 0.25 * n3) * sstep(0.0, 9.0, d) * 1.5
        # the plain in the south has long waves of its own
        out = np.maximum(z - Z1, 0.0)
        h = h + np.where(d < 1.0, sstep(20, 200, out) * (9.0 * n1 + 2.5 * n2), 0.0)
        cut = gorge(x, z)
        far = np.hypot(x - C[0], z - C[1]) - 135.0
        h = np.where(cut, np.minimum(DEEP - 0.12 * np.maximum(far, 0) + 1.2 * n2, h), h)
        return h


def border(t):
    """Where the ray in direction t (0..1) crosses the edge of the map."""
    a = t * 2 * math.pi
    dx, dz = np.sin(a), -np.cos(a)
    kx = np.where(dx > 0, (X1 - C[0]) / np.maximum(dx, 1e-9), (X0 - C[0]) / np.minimum(dx, -1e-9))
    kz = np.where(dz > 0, (Z1 - C[1]) / np.maximum(dz, 1e-9), (Z0 - C[1]) / np.minimum(dz, -1e-9))
    k = np.minimum(kx, kz)
    return C[0] + dx * k, C[1] + dz * k, dx, dz


def fan(t, r):
    x, z, dx, dz = border(t)
    return x + dx * r, z + dz * r


def main():
    check = sys.argv[1] if len(sys.argv) > 1 else None
    land = Land()
    # --- the mesh
    t = np.arange(SPOKES) / SPOKES
    corners = [float(angle(np.array(x), np.array(z))) for x in (X0, X1) for z in (Z0, Z1)]
    shore = [float(angle(np.array(x), np.array(SHORE))) for x in (X0, X1)]
    e = 0.0012
    for want in corners + shore + [G0 - e, G0 + e * 0.4, G1 - e * 0.4, G1 + e]:
        gap = np.abs((t - want + 0.5) % 1.0 - 0.5)
        t[int(np.argmin(gap))] = want
    t = np.sort(t % 1.0)
    t = np.append(t, t[0] + 1.0)
    T, R = np.meshgrid(t, RINGS, indexing="ij")
    x, z = fan(T % 1.0, R)
    y = land.height(x, z)
    # rings are far apart out there: a peak between two of them would be lost, so each takes the highest ground around it
    for j in range(8, len(RINGS)):
        a, b = RINGS[j - 1], RINGS[min(j + 1, len(RINGS) - 1)]
        for k in np.linspace(0.3, 0.7, 3):
            for r in (RINGS[j] + (a - RINGS[j]) * k, RINGS[j] + (b - RINGS[j]) * k):
                u, w = fan(T[:, j] % 1.0, np.full(len(t), r))
                near = land.height(u, w)
                y[:, j] = np.maximum(y[:, j], y[:, j] + (near - y[:, j]) * 0.55)
    # no needles along the skyline: a peak leans on its neighbours
    for j in range(12, len(RINGS)):
        c = y[:-1, j]
        y[:-1, j] = 0.5 * c + 0.25 * (np.roll(c, 1) + np.roll(c, -1))
        y[-1, j] = y[0, j]
    y[:, 0] = np.where((y[:, 0] > -2.0), -0.05, y[:, 0])
    P = np.stack([x, y, z], -1)
    spokes, heights = t, y
    # smooth normals from the grid
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    N = np.cross(du, dv)
    N *= np.sign(N[..., 1:2] + 1e-9)
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9
    V = np.stack([T, np.broadcast_to(np.arange(len(RINGS)) / (len(RINGS) - 1.0), T.shape)], -1)
    pos, nrm, uv = [], [], []
    for i in range(SPOKES):
        for j in range(len(RINGS) - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(P[a][1] < -7.0 and P[a][2] < SHORE - 20 for a in q):
                continue                                                         # the bottom of the lake
            for k in ((0, 2, 1), (0, 3, 2)) if (i + j) % 2 else ((0, 3, 1), (1, 3, 2)):
                tri = [q[a] for a in k]
                n = np.cross(P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]])
                if n[1] < 0:
                    tri = [tri[0], tri[2], tri[1]]
                for a in tri:
                    pos.append(P[a]); nrm.append(N[a]); uv.append(V[a])
    write(np.array(pos), np.array(nrm), np.array(uv))
    print("mesh: %d triangles, heights %.0f .. %.0f m" % (len(pos) // 3, y.min(), y.max()))
    # --- the texture: the same fan, finer
    W, H = TEX
    tt = (np.arange(W) + 0.5) / W
    jj = (np.arange(H) + 0.5) / H * (len(RINGS) - 1)
    rr = np.interp(jj, np.arange(len(RINGS)), RINGS)
    T, R = np.meshgrid(tt, rr, indexing="ij")
    x, z = fan(T, R)
    h = land.height(x, z)
    step = np.maximum(3.2, 0.0085 * (R + 130.0))                                  # (large forms: small ones made the far slopes look like marble)
    hx = land.height(x + step, z, 6) - land.height(x - step, z, 6)
    hz = land.height(x, z + step, 6) - land.height(x, z - step, 6)
    n = np.stack([-hx / (2 * step), np.ones_like(h), -hz / (2 * step)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # the sun: march towards it over a raster of the land
    a = np.arange(-HALF, HALF, CELL) + CELL / 2
    gx, gz = np.meshgrid(a, a)
    ras = land.height(gx, gz, 7)
    pitch, yaw = math.radians(SUN[0]), math.radians(SUN[1])
    to = np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)])        # towards the sun
    sun = np.ones_like(h)
    s = 7.0
    while s < 900.0:
        q = interp(ras, x + to[0] * s, z + to[2] * s) - (h + 1.5 + to[1] * s)
        sun = np.minimum(sun, np.clip(1.0 - q / (0.035 * s + 1.5), 0.0, 1.0))
        s *= 1.045
        s += 1.5
    lit = np.clip((n * to).sum(-1), 0.0, 1.0)
    # woods: on the lower slopes, not where it is steep, in stands with clearings
    n1, _, _ = noise(x / 75.0, z / 75.0, 201)
    n2, _, _ = noise(x / 21.0, z / 21.0, 203)
    d = interp(land.d, x, z)
    line = 62.0 + 20.0 * n1
    wood = sstep(0.72, 0.86, n[..., 1]) * (1 - sstep(line - 30, line + 25, h)) * sstep(3.0, 14.0, d) * sstep(-0.35, 0.1, n1 + 0.45 * n2)
    wood = np.where(h < -7.5, 0.0, wood)
    p, _ = track(60)
    away = np.min([np.hypot(x - q[0], z - q[1]) - q[2] for q in p], axis=0)
    wood = wood * sstep(0.5, 6.0, away)
    img = np.stack([n[..., 0] * 0.5 + 0.5, n[..., 2] * 0.5 + 0.5, sun, 0.06 + 0.94 * wood], -1)
    img = np.transpose(img, (1, 0, 2))
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(ROOT, "assets", "textures", "kessel_valley.png"), optimize=True)

    def on_mesh(px, pz):
        """The height of the drawn mesh (flat between its rings), 0 on the map."""
        bx, bz, _, _ = border(angle(px, pz))
        r = np.hypot(px, pz + 16.0) - np.hypot(bx, bz + 16.0)
        out = []
        for a, q in zip(angle(px, pz), r):
            i = int(np.clip(np.searchsorted(spokes, a) - 1, 0, len(spokes) - 2))
            k = (a - spokes[i]) / (spokes[i + 1] - spokes[i])
            out.append(0.0 if q <= 0 else (1 - k) * np.interp(q, RINGS, heights[i]) + k * np.interp(q, RINGS, heights[i + 1]))
        return out
    woods(on_mesh, x, z, R, h, wood, W, H, jj)
    if check:
        g = land.height(gx, gz)
        nx, nz = np.gradient(g, CELL, axis=1), np.gradient(g, CELL, axis=0)
        nn = 1 / np.sqrt(1 + nx * nx + nz * nz)
        shade = np.clip((-nx * to[0] + to[1] - nz * to[2]) * nn, 0, 1)
        im = np.stack([shade * 0.9 + 0.1] * 3, -1)
        im[(g < -6) & (g > -14)] = (0.2, 0.4, 0.6)
        im[(np.abs(gx) < 128) & (gz > Z0) & (gz < Z1)] *= 0.6
        Image.fromarray((im * 255).astype(np.uint8)).save(os.path.join(check, "top.png"))
        Image.fromarray((np.clip(np.transpose(lit * sun, (1, 0)), 0, 1) * 255).astype(np.uint8)).save(os.path.join(check, "lit.png"))
        Image.fromarray((np.clip(np.transpose(wood, (1, 0)), 0, 1) * 255).astype(np.uint8)).save(os.path.join(check, "wood.png"))


def woods(on_mesh, x, z, R, h, wood, W, H, jj):
    """Single firs on the slopes near the map (Plants.wood draws them): x, y, z in 1/20 m, size and kind, packed."""
    rng = np.random.default_rng(1931)
    area = np.gradient(R, axis=1) * (R + 160.0) * 2 * math.pi / W                 # what a texel covers
    want = wood * np.where(R < 210, 0.021 * np.exp(-R / 150.0), 0.0) * (R > 7)
    pick = rng.random(want.shape) < want * area
    px, pz, py = x[pick], z[pick], h[pick]
    keep = []                                                                      # not one inside the other
    for i in rng.permutation(len(px)):
        if all((px[i] - px[k]) ** 2 + (pz[i] - pz[k]) ** 2 > 9.0 for k in keep):
            keep.append(i)
        if len(keep) >= 1500:
            break
    out = np.zeros((len(keep), 4), np.int16)
    out[:, 0], out[:, 1], out[:, 2] = np.round(px[keep] * 20), np.round((py[keep] - 0.4) * 20), np.round(pz[keep] * 20)
    out[:, 3] = (rng.uniform(0.6, 1.25, len(keep)) * 100).astype(int) * 2 + (rng.random(len(keep)) < 0.55)
    import base64
    text = base64.b64encode(out.astype("<i2").tobytes()).decode()
    # the ground under the avalanche: rows across its way, each x and z of the middle, half the width, the direction across and 7 heights
    p, side = track(41)
    rows = []
    for q, s in zip(p, side):
        u = np.linspace(-1, 1, 7) * q[2]
        rows += [q[0], q[1], q[2], s[0], s[1], *on_mesh(q[0] + s[0] * u, q[1] + s[1] * u)]
    with open(os.path.join(ROOT, "scripts", "data", "kessel_woods.gd"), "w") as f:
        f.write("class_name KesselWoods\n## The firs on the slopes round the Kessel Dam, made by tools/gen_mountains.py: x, y, z (1/20 m) and\n"
                "## size (1/50) with the kind in the lowest bit, 16 bit each.\nconst COUNT := %d\nconst TREES := \"%s\"\n" % (len(keep), text))
        f.write("## The way of the avalanche (Avalanche), from the top down: rows of x and z of its middle, half its width, the direction across it (x, z)\n"
                "## and the height of the ground at seven places from one side to the other.\nconst SLIDE_ROWS := %d\nconst SLIDE := [\n" % len(p))
        for i in range(len(p)):
            f.write("\t" + ", ".join("%.2f" % v for v in rows[i * 12:i * 12 + 12]) + ",\n")
        f.write("]\n")
    print("woods: %d firs" % len(keep))


def write(pos, nrm, uv):
    """One indexed mesh."""
    key = np.round(np.concatenate([pos, uv], 1), 4)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    g = GLTF()
    pos, nrm, uv = pos[first].astype(np.float32), nrm[first].astype(np.float32), uv[first].astype(np.float32)
    att = {"POSITION": g.accessor(pos, 5126, "VEC3", minmax=True), "NORMAL": g.accessor(nrm, 5126, "VEC3"), "TEXCOORD_0": g.accessor(uv, 5126, "VEC2")}
    prim = {"attributes": att, "indices": g.accessor(inv.astype(np.uint32).reshape(-1), 5125, "SCALAR", target=34963)}
    g.j["meshes"].append({"name": "valley", "primitives": [prim]})
    g.node("valley", mesh=len(g.j["meshes"]) - 1)
    g.save(os.path.join(ROOT, "assets", "models", "kessel_valley.glb"))


if __name__ == "__main__":
    main()
