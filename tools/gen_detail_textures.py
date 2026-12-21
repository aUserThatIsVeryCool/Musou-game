"""Surface detail for the props' palette colours (Level.surface_detail in scripts/world/level.gd).

Every prop is coloured from the shared palette (glb.PALETTE). In the game a small shader adds fine,
tileable detail on top of those flat colours, chosen per palette entry: brick coursing on the brick
colours, render on plaster, board-formed concrete, dressed stone, clay roof tiles, wood grain, painted
metal with chipped paint, rust, corrugated sheeting, cloth weave, bitumen roofing felt. All of it is
projected triplanar in the model's own space, so it needs no UVs.

Writes (python3 tools/gen_detail_textures.py, also run by build_assets.py props):
    assets/textures/detail_layers.png   one 256 x 256 tile per class, stacked vertically:
                                        R albedo multiplier (0.5 = x1), G / B tangent normal (u / v),
                                        A mask that blends to the class' second colour (mortar, chipped
                                        paint, moss ...); the last tile is large-scale weathering noise
    assets/textures/detail_classes.png  one texel per palette cell (same 16-column layout as the palette
                                        texture): R = class on matt materials, G = class on metal ones
                                        (255 = no detail: glass, lamps, skin)
Texture rows run with the model's up axis: row index = v = height on a wall.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

import glb

S = 256  # tile size in pixels (the game sees walls from 4 m and more: 256 px per tile is plenty)
CLASSES = ["generic", "brick", "plaster", "concrete", "stone", "tiles", "wood", "metal", "rust", "corrugated",
           "cloth", "tar"]
MACRO = len(CLASSES)  # layer index of the weathering noise
NONE = 255

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")


# ---------------------------------------------------------------------------
# tileable noise
# ---------------------------------------------------------------------------

def noise(cu, cv, seed, size=S):
    """Tileable value noise with cu x cv cells (bicubic), 0..1. Different cell counts per axis stretch it."""
    rng = np.random.default_rng(seed)
    n = rng.random((cv, cu)).astype(np.float32)
    big = np.tile(n, (3, 3))
    img = Image.fromarray((big * 255).astype(np.uint8)).resize((size * 3, size * 3), Image.BICUBIC)
    a = np.asarray(img).astype(np.float32)[size:2 * size, size:2 * size] / 255.0
    return a


def fbm(seed, octaves=((4, 0.5), (8, 0.25), (16, 0.15), (32, 0.1)), stretch=(1, 1), size=S):
    a = np.zeros((size, size), np.float32)
    tot = 0.0
    for i, (c, w) in enumerate(octaves):
        a += noise(max(1, c * stretch[0]), max(1, c * stretch[1]), seed + 31 * i, size) * w
        tot += w
    a /= tot
    return (a - a.min()) / (np.ptp(a) + 1e-6)


def grid():
    v, u = np.mgrid[0:S, 0:S].astype(np.float32)
    return u, v


def normal_from_height(h, strength):
    """Tangent-space normal (x along u / columns, y along v / rows) of a periodic height field."""
    gu = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    gv = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-gu, -gv, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n[..., 0], n[..., 1]


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def cell_rand(ids, seed):
    """A random number per integer cell id (any shape)."""
    rng = np.random.default_rng(seed)
    table = rng.random(4096).astype(np.float32)
    return table[np.mod(ids, 4096)]


def wrap_lines(paths, width, seed=0):
    """Draws polylines (pixel coordinates) wrapped round the tile: a 0..1 mask."""
    img = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(img)
    for pts in paths:
        for dx in (-S, 0, S):
            for dy in (-S, 0, S):
                d.line([(x + dx, y + dy) for x, y in pts], fill=255, width=width)
    return np.asarray(img).astype(np.float32) / 255.0


def blobs(rng, n, rmin, rmax, edge_seed, rough=0.5):
    """Irregular round patches wrapped round the tile: a soft 0..1 mask."""
    u, v = grid()
    m = np.zeros((S, S), np.float32)
    jitter = noise(24, 24, edge_seed) - 0.5
    for _ in range(n):
        cx, cy, r = rng.uniform(0, S), rng.uniform(0, S), rng.uniform(rmin, rmax)
        du = np.abs(u - cx)
        du = np.minimum(du, S - du)
        dv = np.abs(v - cy)
        dv = np.minimum(dv, S - dv)
        d = np.sqrt(du * du + dv * dv) / r + jitter * rough
        m = np.maximum(m, smooth(1.0, 0.75, d))
    return m


def pack(alb, h, nstrength, mask=None):
    """alb: albedo multiplier around 1 (0.5..1.5); h: height 0..1; mask 0..1 -> RGBA uint8 tile."""
    nx, ny = normal_from_height(h, nstrength)
    r = np.clip(alb - 0.5, 0, 1)
    a = np.zeros_like(h) if mask is None else np.clip(mask, 0, 1)
    rgba = np.stack([r, nx * 0.5 + 0.5, ny * 0.5 + 0.5, a], -1)
    return (np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------------------
# the classes
# ---------------------------------------------------------------------------

def generic():
    """Faint mottling and tiny bumps for any plain painted / plastered surface."""
    m = fbm(3)
    f = noise(96, 96, 5)
    alb = 1.0 + (m - 0.5) * 0.22 + (f - 0.5) * 0.06
    h = fbm(7, ((16, 0.4), (48, 0.4), (128, 0.2)))
    return pack(alb, h, 3.0)


def brick():
    """English cross bond on a 1 m tile: courses of stretchers (4 x 25 cm) alternating with header
    courses (8 x 12.5 cm), 14 courses (7.1 cm), recessed mortar joints, per-brick tone, burnt headers,
    chipped arrises. Mask = mortar."""
    u, v = grid()
    rows = 14
    ch = S / rows
    row = np.floor(v / ch).astype(np.int32)
    fv = v / ch - row
    header = row % 2 == 1
    bw = np.where(header, S / 8.0, S / 4.0)
    off = np.where(header, S / 16.0, 0.0) + np.where(row % 4 == 2, S / 8.0, 0.0)
    x = (u + off) / bw
    col = np.floor(x).astype(np.int32)
    fu = x - col
    nb = np.where(header, 8, 4)
    col = np.mod(col, nb)
    bid = row * 16 + col + np.where(header, 8, 0)
    # joints: distance to the brick edge in pixels
    du = np.minimum(fu, 1 - fu) * bw
    dv = np.minimum(fv, 1 - fv) * ch
    edge_n = (noise(64, 64, 11) - 0.5) * 1.2
    d = np.minimum(du, dv) + edge_n
    joint = 1.0 - smooth(0.9, 2.1, d)                    # ~1 cm joints
    tone = cell_rand(bid, 1)
    burnt = (cell_rand(bid, 2) < 0.22) & header
    alb = 0.9 + tone * 0.22
    alb = np.where(burnt, alb * 0.78, alb)
    alb *= 1.0 + (noise(48, 48, 13) - 0.5) * 0.14         # sandy face
    alb *= 1.0 + (fbm(17) - 0.5) * 0.12                   # soot / wash over the wall
    face = 1.0 - (1.0 - smooth(0.0, 2.6, d)) * 0.5        # rounded arrises
    chips = smooth(0.78, 0.9, noise(40, 40, 19)) * (d < 4.5)
    h = face * (1 - joint) - chips * 0.35 + (noise(64, 64, 23) - 0.5) * 0.12
    mortar_tone = 0.85 + noise(80, 80, 29) * 0.3
    alb = alb * (1 - joint) + mortar_tone * joint
    return pack(alb, h, 6.0, joint * 0.92)


def plaster():
    """Lime render on a 3 m tile: soft blotches, sand grain, hairline cracks, a few patched repairs and two
    places where the render has fallen off the brick (mask; the shader only lets the large-scale weathering
    noise show them here and there, so they do not repeat with the tile)."""
    rng = random.Random(41)
    u, v = grid()
    blot = fbm(43, ((3, 0.5), (6, 0.3), (12, 0.2)))
    grain = noise(160, 160, 47)
    alb = 1.0 + (blot - 0.5) * 0.36 + (grain - 0.5) * 0.12
    h = (grain - 0.5) * 0.4 + (fbm(53, ((8, 0.6), (24, 0.4))) - 0.5) * 0.6
    cracks = wrap_lines(T_cracks(rng, 7), 1)
    alb -= cracks * 0.22
    h -= cracks * 0.6
    # patched repairs: slightly different tone, a raised trowelled edge
    patch = blobs(rng, 3, 12, 26, 59, rough=0.8)
    alb += (patch > 0.5) * 0.06 - (np.abs(patch - 0.5) < 0.2) * 0.04
    h += patch * 0.35
    # spalls: render gone, the brick shows (mini courses inside), recessed with a ragged edge
    sp = blobs(rng, 2, 8, 13, 61, rough=1.1)
    sp = smooth(0.35, 0.65, sp)
    ch = S / 3.0 / 14.0  # brick courses at the 3 m scale
    rowi = np.floor(v / ch)
    bj = (np.minimum((v / ch) % 1.0, 1 - (v / ch) % 1.0) < 0.12) | \
         (np.minimum(((u + (rowi % 2) * 3.6) / 7.2) % 1.0, 1 - ((u + (rowi % 2) * 3.6) / 7.2) % 1.0) < 0.06)
    alb = alb * (1 - sp) + sp * np.where(bj, 1.35, 0.95 + cell_rand(rowi.astype(np.int32), 3) * 0.15)
    h = h * (1 - sp) - sp * 0.9
    return pack(alb, h, 3.5, sp * 0.9)


def T_cracks(rng, n):
    paths = []
    for _ in range(n):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        a = rng.uniform(0, 2 * math.pi)
        pts = [(x, y)]
        for _ in range(rng.randint(6, 14)):
            a += rng.uniform(-0.7, 0.7)
            x += math.cos(a) * 4.0
            y += math.sin(a) * 4.0
            pts.append((x, y))
        paths.append(pts)
    return paths


def concrete():
    """Board-formed concrete on a 2.4 m tile: 15 cm boards (tone per board, a faint grain, thin joints),
    a formwork panel joint, tie holes, pores and blowholes."""
    u, v = grid()
    rows = 16
    bh = S / rows
    row = np.floor(v / bh).astype(np.int32)
    fv = v / bh - row
    shift = np.floor((u + cell_rand(row, 71) * S) / (S / 2.0)).astype(np.int32) % 2  # board ends
    bid = row * 2 + shift
    alb = 0.96 + cell_rand(bid, 73) * 0.08
    grain = noise(6, 96, 79)  # wood grain of the boards, stretched along u
    grain = noise(3, 128, 79)
    alb += (grain - 0.5) * 0.05
    joint = 1.0 - smooth(0.0, 0.08, np.minimum(fv, 1 - fv))
    alb -= joint * 0.08
    panel = 1.0 - smooth(0.4, 1.4, np.minimum(np.abs(u - 0.5), S - np.abs(u - 0.5)))
    alb -= panel * 0.08
    alb *= 1.0 + (fbm(83, ((4, 0.6), (12, 0.4))) - 0.5) * 0.16
    # tie holes on a 0.6 m grid and random pores
    tu, tv = (u + 32) % 64 - 32, (v + 32) % 64 - 32
    ties = smooth(3.2, 1.6, np.sqrt(tu * tu + tv * tv))
    pores = smooth(0.9, 0.96, noise(110, 110, 89))
    alb -= ties * 0.35 + pores * 0.3
    h = 0.6 + (grain - 0.5) * 0.15 - joint * 0.25 + (noise(90, 90, 97) - 0.5) * 0.2 - ties * 0.8 - pores * 0.5
    return pack(alb, h, 3.0)


def stone():
    """Dressed stone / granite on a 1.6 m tile: speckle at three scales, faint veins, a fine pick-dressed
    texture."""
    s1 = noise(140, 140, 101)
    s2 = noise(60, 60, 103)
    m = fbm(107, ((3, 0.6), (9, 0.4)))
    speck = (s1 > 0.8) * -0.12 + (s1 < 0.12) * 0.08
    vein = np.abs(fbm(109, ((2, 0.5), (5, 0.3), (14, 0.2))) - 0.5)
    alb = 1.0 + (m - 0.5) * 0.14 + (s2 - 0.5) * 0.08 + speck - smooth(0.03, 0.0, vein) * 0.08
    h = (s1 - 0.5) * 0.3 + (s2 - 0.5) * 0.3
    return pack(alb, h, 2.5)


def tiles():
    """Clay roof tiles on a 1 m tile: 6 courses of 6 tiles laid half-bond, each tile slightly cambered,
    dark gaps under the course above, tone per tile (some replaced), moss / soot in the mask."""
    u, v = grid()
    rows, per = 6, 6
    rh, tw = S / rows, S / per
    row = np.floor(v / rh).astype(np.int32)
    fv = v / rh - row
    x = (u + (row % 2) * tw / 2) / tw
    col = np.floor(x).astype(np.int32)
    fu = x - col
    tid = row * 8 + np.mod(col, per)
    tone = cell_rand(tid, 131)
    alb = 0.88 + tone * 0.22
    alb = np.where(cell_rand(tid, 137) < 0.07, alb * 1.18, alb)   # replaced, brighter tiles
    alb = np.where(cell_rand(tid, 139) < 0.06, alb * 0.8, alb)
    camber = np.sin(np.pi * fu) ** 0.5
    side = 1.0 - smooth(0.0, 0.07, np.minimum(fu, 1 - fu))
    gap = 1.0 - smooth(0.0, 0.12, np.minimum(fv, 1 - fv))
    h = camber * 0.6 + (1 - gap) * 0.4 - side * 0.3
    alb *= 1.0 - gap * 0.45 - side * 0.2
    alb *= 1.0 + (noise(70, 70, 149) - 0.5) * 0.1
    moss = smooth(0.62, 0.8, fbm(151, ((4, 0.5), (10, 0.3), (30, 0.2)))) * (0.5 + 0.5 * gap)
    return pack(alb, h, 5.0, moss * 0.75)


def wood():
    """Weathered boards on a 1.2 m tile, running along v (vertical on walls): plank widths vary, dark
    gaps, stretched grain, a few knots, greyed ends."""
    rng = random.Random(171)
    u, v = grid()
    edges = [0.0]
    while edges[-1] < S - 30:
        edges.append(edges[-1] + rng.uniform(22, 40))
    edges[-1] = float(S)
    e = np.array(edges, np.float32)
    idx = np.clip(np.searchsorted(e, u, side="right") - 1, 0, len(e) - 2)
    x0, x1 = e[idx], e[idx + 1]
    du = np.minimum(u - x0, x1 - u)
    gap = 1.0 - smooth(0.4, 1.6, du)
    tone = cell_rand(idx, 173)
    grain = noise(140, 6, 179) * 0.6 + noise(70, 3, 181) * 0.4
    rings = np.sin((u * 0.9 + noise(8, 4, 191) * 40) * 0.6) * 0.5 + 0.5
    alb = 0.88 + tone * 0.22 + (grain - 0.5) * 0.3 + (rings - 0.5) * 0.06
    knots = blobs(rng, 4, 2.5, 4.5, 193, rough=0.3)
    alb -= knots * 0.25
    alb -= gap * 0.55
    h = 0.7 - gap * 0.7 + (grain - 0.5) * 0.25 - knots * 0.1
    return pack(alb, h, 4.0)


def metal():
    """Painted steel on a 1 m tile: a faint brushed grain, orange-peel, scratches and chipped paint
    (mask: bare, rusting steel)."""
    rng = random.Random(201)
    brush = noise(4, 160, 203)
    peel = noise(90, 90, 207)
    m = fbm(209, ((3, 0.6), (8, 0.4)))
    alb = 1.0 + (brush - 0.5) * 0.06 + (m - 0.5) * 0.12
    scratches = []
    for _ in range(14):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        a = rng.uniform(0, math.pi)
        L = rng.uniform(8, 30)
        scratches.append([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)])
    sc = wrap_lines(scratches, 1)
    alb += sc * 0.12
    chips = smooth(0.66, 0.74, fbm(211, ((6, 0.4), (16, 0.35), (40, 0.25))))
    h = (peel - 0.5) * 0.2 - chips * 0.4 - sc * 0.2
    return pack(alb, h, 3.0, np.maximum(chips, sc * 0.4))


def rust():
    """Rusting iron on a 1.5 m tile: mottled oxide at several scales, pitting, flaky patches of fresh
    orange rust (mask)."""
    m = fbm(221, ((4, 0.4), (10, 0.3), (28, 0.2), (80, 0.1)))
    pits = smooth(0.82, 0.92, noise(120, 120, 223))
    alb = 1.0 + (m - 0.5) * 0.5 - pits * 0.25
    flake = smooth(0.55, 0.7, fbm(227, ((5, 0.5), (14, 0.3), (40, 0.2))))
    h = (m - 0.5) * 0.8 - pits * 0.6 + flake * 0.3
    return pack(alb, h, 3.5, flake * 0.7)


def corrugated():
    """Corrugated asbestos-cement sheets on a 1 m tile: 7 corrugations across u, dirt streaks running
    along v, lichen and soot blotches (mask), a sheet lap."""
    u, v = grid()
    ph = u / S * 7 * 2 * math.pi
    h = 0.5 + 0.5 * np.sin(ph)
    streak = noise(56, 4, 241)
    alb = 1.0 + (streak - 0.5) * 0.24 + np.cos(ph) * 0.05
    lap = 1.0 - smooth(0.0, 3.0, np.minimum(v, S - v))
    alb -= lap * 0.25
    h -= lap * 0.3
    lichen = smooth(0.64, 0.78, fbm(247, ((5, 0.5), (14, 0.3), (40, 0.2))))
    return pack(alb, h, 5.5, lichen * 0.7)


def cloth():
    """Canvas / burlap weave on a 0.4 m tile, with soft blotches."""
    u, v = grid()
    k = 2 * math.pi * 48 / S
    weave = np.sin(u * k) * np.sin(v * k)
    alb = 1.0 + weave * 0.06 + (fbm(261, ((3, 0.5), (8, 0.5))) - 0.5) * 0.18 + (noise(128, 128, 263) - 0.5) * 0.06
    h = 0.5 + weave * 0.25 + (noise(128, 128, 267) - 0.5) * 0.2
    return pack(alb, h, 2.5)


def tar():
    """Bitumen roofing felt on a 4 m tile: 1 m strips lapped over each other, a gravel scatter, blisters
    and patched repairs."""
    rng = random.Random(281)
    u, v = grid()
    sw = S / 4.0
    fv = (v / sw) % 1.0
    seam = 1.0 - smooth(0.0, 0.04, fv)
    lap = smooth(0.0, 0.05, fv) * (1 - smooth(0.05, 0.12, fv))
    grit = noise(180, 180, 283)
    alb = 1.0 + (grit - 0.5) * 0.16 + (fbm(287) - 0.5) * 0.18 - seam * 0.25
    pat = blobs(rng, 3, 10, 22, 289, rough=0.2)
    alb -= (pat > 0.5) * 0.12
    h = lap * 0.5 + (grit - 0.5) * 0.3 + pat * 0.3 - seam * 0.3
    return pack(alb, h, 3.0)


def macro():
    """Weathering noise sampled at a large scale: R soft blotches, G rain streaks (stretched along v),
    B a third noise for the ragged edges of damp."""
    r = fbm(301, ((2, 0.5), (4, 0.3), (8, 0.2)))
    g = noise(40, 3, 303) * 0.7 + noise(90, 5, 307) * 0.3
    g = (g - g.min()) / (np.ptp(g) + 1e-6)
    b = fbm(311, ((3, 0.5), (9, 0.3), (24, 0.2)))
    rgba = np.stack([r, g, b, np.ones_like(r)], -1)
    return (rgba * 255 + 0.5).astype(np.uint8)


BUILDERS = [generic, brick, plaster, concrete, stone, tiles, wood, metal, rust, corrugated, cloth, tar]


# ---------------------------------------------------------------------------
# palette classes
# ---------------------------------------------------------------------------

# explicit (matt, metal) classes; anything else is matched by name below
EXPLICIT = {
    "window": (None, None), "black": ("generic", "metal"), "white": ("generic", "metal"),
    "cream": ("generic", "metal"), "marble": ("stone", "stone"), "concrete": ("concrete", "concrete"),
    "concrete_light": ("stone", "stone"), "concrete_dark": ("stone", "stone"),
    "asphalt": ("tar", "tar"), "iron": ("rust", "rust"), "rust": ("rust", "rust"),
    "sandbag": ("cloth", "cloth"), "sandbag_dark": ("cloth", "cloth"), "rope": ("cloth", "cloth"),
    "tire": ("generic", "generic"), "rubber": ("generic", "generic"), "brown": ("wood", "metal"),
    "brown_dark": ("wood", "metal"), "leather": ("cloth", "metal"), "verdigris": ("metal", "metal"),
    "soot": ("generic", "generic"),
}
RULES = [  # (substring, matt class, metal class)
    ("glow", None, None), ("skin", None, None), ("hair", None, None), ("gore_", None, None),
    ("brick", "brick", "brick"), ("plaster", "plaster", "plaster"), ("stucco", "plaster", "plaster"),
    ("render", "plaster", "plaster"), ("roof", "tiles", "tiles"), ("tile", "tiles", "tiles"),
    ("slate", "tiles", "tiles"), ("asbestos", "corrugated", "corrugated"), ("wood", "wood", "wood"),
    ("plank", "wood", "wood"), ("timber", "wood", "wood"), ("straw", "wood", "wood"), ("concrete", "concrete", "concrete"),
    ("granite", "stone", "stone"), ("stone", "stone", "stone"), ("marble", "stone", "stone"),
    ("rust", "rust", "rust"), ("iron", "rust", "rust"), ("tar", "tar", "tar"), ("bitumen", "tar", "tar"),
    ("canvas", "cloth", "metal"), ("sand", "cloth", "cloth"), ("khaki", "cloth", "metal"),
    ("olive", "cloth", "metal"), ("camo", "cloth", "metal"), ("army", "cloth", "metal"),
    ("denim", "cloth", "metal"), ("steel", "metal", "metal"), ("gunmetal", "metal", "metal"),
    ("bronze", "metal", "metal"), ("gold", "metal", "metal"), ("copper", "metal", "metal"),
]


def palette_class(name):
    name = glb.OUTFIT_SRC.get(name, name)  # a fighter's outfit slot is still its garment's cloth
    if name in EXPLICIT:
        return EXPLICIT[name]
    for key, a, b in RULES:
        if key in name:
            return a, b
    return "generic", "metal"


def class_map():
    rows = max((len(glb.PALETTE) + glb.PAL_COLS - 1) // glb.PAL_COLS, glb._PAL_SIZE[1] // glb.PAL_CELL)
    img = np.full((rows, glb.PAL_COLS, 4), [NONE, NONE, 0, 255], np.uint8)
    for name, i in glb.PAL_INDEX.items():
        a, b = palette_class(name)
        img[i // glb.PAL_COLS, i % glb.PAL_COLS, 0] = NONE if a is None else CLASSES.index(a)
        img[i // glb.PAL_COLS, i % glb.PAL_COLS, 1] = NONE if b is None else CLASSES.index(b)
    return Image.fromarray(img, "RGBA")


def write_classes(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    class_map().save(os.path.join(out_dir, "detail_classes.png"))


def write_layers(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    tiles_ = [b() for b in BUILDERS] + [macro()]
    Image.fromarray(np.concatenate(tiles_, 0), "RGBA").save(os.path.join(out_dir, "detail_layers.png"), optimize=True)


if __name__ == "__main__":
    write_layers()
    write_classes()
    print("detail textures ->", OUT)
