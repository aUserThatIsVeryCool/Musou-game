"""Shading data of the characters (CharShading in scripts/units/char_shading.gd).

Every character is coloured from the shared palette (glb.PALETTE) and shaded in the game by one
small shader. This file decides what each palette colour is made of and writes the data the shader
reads:

    assets/textures/char_classes.png  one texel per palette cell (same 16-column layout as the palette
                                      texture): R = material class on matt surfaces, G = on metal ones.
    assets/textures/char_detail.png   one 256 x 256 tileable tile per detail layer, stacked vertically:
                                      R / G tangent normal (u / v), B albedo multiplier (0.5 = x1),
                                      A roughness offset (0.5 = +0). All four average out to neutral,
                                      so far off (mipmaps, the crowd) a surface keeps its class values.

and, through attributes(), the vertex data glb.write_character adds to every character:

    COLOR_0     rgb: baked ambient occlusion and cavity (tools/char_ao.py); a: a class override for
                this triangle (0 = none, else class + 1), from the mesh: black leather on the feet
                and shins is a polished boot, dark colours on the hands are leather gloves.
    TEXCOORD_1  rest-pose position x, y (UV2)  } the detail is projected on the rest pose, so it
    TEXCOORD_2  rest-pose z, packed rest normal } never swims (Godot imports TEXCOORD_2 as CUSTOM0)

Classes are matched by palette name: EXPLICIT entries first, then RULES (substrings, also after
dropping shade suffixes such as _fold / _worn / _hi), then the default (cloth on matt surfaces,
painted metal on metal ones). Colours added to the palette later get a class by the same rules.
"""
import math
import os

import numpy as np
from PIL import Image

import glb
import gen_detail_textures as D

# the order is the shader's (CharShading.SHADER: CLS arrays) - append only
CLASSES = ["skin", "hair", "cloth", "knit", "denim", "canvas", "leather", "boot", "rubber", "steel", "brass",
           "gunmetal", "glass", "glow", "wood", "paint", "eye", "matte", "mouth", "fur", "coat"]
C = {n: i for i, n in enumerate(CLASSES)}
# detail layers (char_detail.png), in this order
LAYERS = ["weave", "knit", "denim", "canvas", "leather", "brushed", "wood", "matte", "hair"]
S = 256

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")

# (matt class, metal class) by exact palette name
EXPLICIT = {
    "black": ("cloth", "paint"), "black_sheen": ("cloth", "paint"), "charcoal": ("cloth", "paint"),
    "white": ("cloth", "paint"), "cream": ("cloth", "paint"), "grey": ("cloth", "paint"),
    "grey_light": ("cloth", "paint"), "uniform": ("cloth", "paint"), "uniform_dark": ("cloth", "paint"),
    "olive": ("knit", "paint"), "olive_dark": ("canvas", "paint"),
    "brown": ("cloth", "wood"), "brown_dark": ("leather", "wood"), "tan_hi": ("leather", "wood"),
    "boot_scuff": ("leather", "leather"), "mud": ("matte", "matte"), "rope": ("canvas", "canvas"),
    "filter": ("rubber", "paint"), "tire": ("rubber", "rubber"), "window": ("glass", "glass"),
    "iron": ("gunmetal", "gunmetal"), "rust": ("matte", "matte"), "yellow": ("cloth", "paint"),
    "steel_dark": ("gunmetal", "gunmetal"), "hood_dark": ("canvas", "canvas"),
    "lash": ("hair", "hair"), "nostril": ("skin", "skin"), "steel_edge": ("steel", "steel"),
    # wounds: wet meat glistens, fat takes the light like skin, bone is a dull ivory
    "gore_flesh": ("eye", "eye"), "gore_meat": ("eye", "eye"), "gore_dark": ("eye", "eye"),
    "gore_marrow": ("eye", "eye"), "gore_fat": ("skin", "skin"), "gore_bone": ("paint", "paint"),
    # the police horse: a short glossy coat, bare dark skin on the muzzle, horn hooves
    "horse_coat": ("hair", "hair"), "horse_muzzle": ("skin", "skin"), "horse_hoof": ("leather", "leather"),
    "brass_shell": ("brass", "brass"), "straw": ("canvas", "canvas"),
}
RULES = [  # (substring, matt class, metal class)
    ("rubber_", "rubber", "rubber"), ("apron_hide", "leather", "leather"), ("copper", "brass", "brass"),
    ("glow", "glow", "glow"), ("skin", "skin", "skin"), ("lip", "skin", "skin"), ("stubble", "skin", "skin"),
    ("hair", "hair", "hair"), ("fur", "hair", "hair"),
    ("eye", "eye", "eye"), ("iris", "eye", "eye"), ("pupil", "eye", "eye"),
    ("glass", "glass", "glass"), ("lens", "glass", "glass"),
    ("denim", "denim", "denim"), ("knit", "knit", "knit"), ("wool", "knit", "knit"),
    ("khaki", "canvas", "paint"), ("camo", "canvas", "paint"), ("canvas", "canvas", "canvas"),
    ("sand", "canvas", "canvas"), ("asbestos", "canvas", "canvas"), ("webbing", "canvas", "canvas"),
    ("boot", "boot", "boot"), ("leather", "leather", "leather"), ("belt", "leather", "leather"),
    ("strap", "leather", "leather"),
    ("rubber", "rubber", "rubber"), ("tire", "rubber", "rubber"),
    ("wood", "wood", "wood"), ("bark", "wood", "wood"),
    ("gunmetal", "gunmetal", "gunmetal"), ("iron", "gunmetal", "gunmetal"),
    ("steel", "steel", "steel"), ("chrome", "steel", "steel"), ("silver", "steel", "steel"),
    ("gold", "brass", "brass"), ("brass", "brass", "brass"), ("bronze", "brass", "brass"),
    ("copper", "brass", "brass"),
    ("rust", "matte", "matte"), ("mud", "matte", "matte"), ("dirt", "matte", "matte"), ("soot", "matte", "matte"),
]
SUFFIXES = ("_fold", "_worn", "_hi", "_lo", "_crease", "_sheen", "_light", "_dark", "_bright", "_dk")


def palette_class(name):
    """(matt class, metal class) of a palette colour (a fighter's outfit colour: the colour it starts as)."""
    base = glb.OUTFIT_SRC.get(name, name)
    while True:
        if base in EXPLICIT:
            return EXPLICIT[base]
        for key, a, b in RULES:
            if key in base:
                return a, b
        for suf in SUFFIXES:
            if base.endswith(suf):
                base = base[: -len(suf)]
                break
        else:
            return "cloth", "paint"


# ---------------------------------------------------------------------------
# per-vertex data
# ---------------------------------------------------------------------------

ON_FEET = {"cloth", "leather"}        # what a boot upper / jackboot shaft of these colours is
DARK_ON_FEET = ("black", "black_sheen", "brown_dark", "brown_dark_fold", "leather", "leather_fold", "brown",
                "charcoal")
GLOVES = ("black", "black_sheen", "brown_dark", "brown_dark_fold", "brown", "leather", "leather_fold", "charcoal")


def _override(names, parent, pal_names, mat, jnt):
    """Class override (or -1) per triangle from the mesh: which bone it is on and the skeleton."""
    out = np.full(len(jnt), -1, np.int32)
    if mat != "cloth":
        return out
    for t, (pn, j) in enumerate(zip(pal_names, jnt)):
        if pn is None:
            continue
        pn = glb.OUTFIT_SRC.get(pn, pn)  # an outfit colour behaves as the colour it starts as
        bone = names[j] if 0 <= j < len(names) else ""
        if bone.startswith("foot") and pn in DARK_ON_FEET:
            out[t] = C["boot"]
        elif bone.startswith("shin") and pn in ("black", "black_sheen"):
            out[t] = C["boot"]
        elif bone.startswith("hand") and pn in GLOVES:
            out[t] = C["leather"]
    return out


def _pack_normal(n):
    """Octahedral normal in one float: two 11-bit halves, exact in float32."""
    n = n / np.maximum(np.abs(n).sum(1, keepdims=True), 1e-9)
    x, y, z = n[:, 0], n[:, 1], n[:, 2]
    ox = np.where(z >= 0, x, (1 - np.abs(y)) * np.where(x >= 0, 1.0, -1.0))
    oy = np.where(z >= 0, y, (1 - np.abs(x)) * np.where(y >= 0, 1.0, -1.0))
    a = np.round((ox * 0.5 + 0.5) * 2047)
    b = np.round((oy * 0.5 + 0.5) * 2047)
    return (a * 2048 + b).astype(np.float32)


RIM_CELL = 0.015   # m: the normal is compared with the surface's around it, in a box of 3 cells


def rim_mask(pos, nrm, grp):
    """1 where the surface is broad, toward 0 on small ridges (seams, piping, folds, straps): how well
    each corner's normal agrees with the area-weighted normal of the surface round it. The rim light
    uses it, so it follows the silhouette instead of drawing every seam."""
    tri = pos.reshape(-1, 3, 3)
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 6.0
    wn = nrm * np.repeat(area, 3)[:, None]
    cell = np.floor(pos / RIM_CELL).astype(np.int64) + 512   # keys need 0..1023 per axis
    key = ((grp.astype(np.int64) * 1024 + cell[:, 0]) * 1024 + cell[:, 1]) * 1024 + cell[:, 2]
    uk, inv = np.unique(key, return_inverse=True)
    inv = inv.reshape(-1)
    sums = np.zeros((len(uk), 3))
    np.add.at(sums, inv, wn)
    wsum = np.zeros(len(uk))
    np.add.at(wsum, inv, np.repeat(area, 3))
    box = np.zeros_like(sums)
    wbox = np.zeros_like(wsum)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                nk = uk + (dx * 1024 + dy) * 1024 + dz
                i = np.clip(np.searchsorted(uk, nk), 0, len(uk) - 1)
                hit = uk[i] == nk
                box[hit] += sums[i[hit]]
                wbox[hit] += wsum[i[hit]]
    b = box[inv]
    ln = np.linalg.norm(b, axis=1)
    coherent = ln > 0.35 * wbox[inv]          # opposite sides of thin cloth cancel out: leave those be
    d = np.einsum("ij,ij->i", nrm, b / np.maximum(ln, 1e-12)[:, None])
    t = np.clip((d - 0.55) / 0.3, 0.0, 1.0)
    return np.where(coherent, t * t * (3 - 2 * t), 1.0)


def calm(pos, occ, times=2):
    """Evens the occlusion out over the mesh (three rows a triangle): on an animal's broad skin a single dark corner
    beside a strap would show as a star."""
    _, at = np.unique(np.round(pos * 5e3).astype(np.int64), axis=0, return_inverse=True)
    at = np.asarray(at).reshape(-1)
    n = at.max() + 1
    mean = lambda v, i: np.bincount(i, v, n) / np.maximum(np.bincount(i, minlength=n), 1)
    q = mean(occ, at)
    t = at.reshape(-1, 3)
    for _ in range(times):
        q = 0.5 * q + 0.5 * mean(((q[t].sum(1, keepdims=True) - q[t]) / 2).ravel(), t.ravel())
    return q[at]


def attributes(skel, geo):
    """Extra vertex attributes for glb.GLTF.mesh, per material: {mat: {attr: (N, k) array}}.
    COLOR_0: rgb the baked occlusion; alpha the class override (class + 1, 0 = the palette's) plus
    32 x (7 - the rim mask in eighths)."""
    import char_ao
    arrays = geo.arrays()
    mats = list(arrays)
    pos = np.concatenate([arrays[m][0] for m in mats]).astype(np.float64)
    nrm = np.concatenate([arrays[m][1] for m in mats]).astype(np.float64)
    jnt = np.concatenate([arrays[m][3] for m in mats])
    grp = char_ao.groups(skel.names, skel.parent)[np.clip(jnt, 0, len(skel.names) - 1)]
    ao, cav, feet = char_ao.bake(pos, nrm, grp)
    occ = char_ao.shade(ao, cav, feet)
    o = 0
    for m in mats:
        k = len(arrays[m][0])
        if m == "face_coat":
            occ[o:o + k] = calm(pos[o:o + k], occ[o:o + k])
        o += k
    lit = np.concatenate([geo.edge_light(m, len(arrays[m][0])) for m in mats])
    rim = 7 - np.round(rim_mask(pos, nrm, grp) * lit * 7)
    names = list(glb.PALETTE.keys())
    w, h = glb._PAL_SIZE
    out = {}
    o = 0
    for m in mats:
        p, n, uv, j = arrays[m]
        k = len(p)
        # palette colour and bone of each triangle (all three corners share them)
        cell = (np.floor(uv[0::3, 1] * h / glb.PAL_CELL) * glb.PAL_COLS + np.floor(uv[0::3, 0] * w / glb.PAL_CELL))
        cell = cell.astype(np.int64)
        pal = [names[c] if 0 <= c < len(names) else None for c in cell]
        ov = _override(skel.names, skel.parent, pal, m, j[0::3])
        given = geo.classes(m, k)[0::3]  # a mesh that names its material itself (faces)
        ov = np.where(given >= 0, given, ov)
        mouth = np.repeat(ov == C["mouth"], 3)  # dark in there even when it opens (it is baked closed)
        a = (np.repeat(np.where(ov >= 0, ov + 1, 0), 3) + 32 * np.where(mouth, 7, rim[o:o + k])) / 255.0
        col = np.stack([np.where(mouth, 0.42, occ[o:o + k])] * 3 + [a], 1).astype(np.float32)
        rest = p.astype(np.float32)
        out[m] = {"COLOR_0": col,
                  "TEXCOORD_1": rest[:, :2].copy(),
                  "TEXCOORD_2": np.stack([rest[:, 2], _pack_normal(n.astype(np.float64))], 1).astype(np.float32)}
        cuv = geo.cloth_uv(m, k)  # clothes: their place in the fold textures
        if cuv.any():
            out[m]["TEXCOORD_3"] = cuv
        o += k
    return out


# ---------------------------------------------------------------------------
# the class map
# ---------------------------------------------------------------------------

def class_map():
    rows = max((len(glb.PALETTE) + glb.PAL_COLS - 1) // glb.PAL_COLS, glb._PAL_SIZE[1] // glb.PAL_CELL)
    img = np.full((rows, glb.PAL_COLS, 4), [C["cloth"], C["paint"], 255, 255], np.uint8)
    for name, i in glb.PAL_INDEX.items():
        a, b = palette_class(name)
        img[i // glb.PAL_COLS, i % glb.PAL_COLS, 0] = C[a]
        img[i // glb.PAL_COLS, i % glb.PAL_COLS, 1] = C[b]
    return Image.fromarray(img, "RGBA")


# ---------------------------------------------------------------------------
# detail layers (256 px tiles; the shader sets each class' tile size in metres)
# ---------------------------------------------------------------------------

def _grid():
    v, u = np.mgrid[0:S, 0:S].astype(np.float32)
    return u, v


def _norm(x):
    return (x - x.mean()) / (x.std() + 1e-6)


def _pack(h, nstrength, alb=None, rough=None):
    """h: height; alb: albedo variation (x around 0, +-0.5 = x0.5 .. x1.5); rough: roughness offset."""
    nx, ny = D.normal_from_height(h, nstrength)
    alb = np.zeros_like(h) if alb is None else alb - alb.mean()
    rough = np.zeros_like(h) if rough is None else rough - rough.mean()
    rgba = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, 0.5 + alb, 0.5 + rough], -1)
    return (np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8)


def weave():
    """Wool / cotton twill (6 cm tile): fine diagonal ribs, a soft lumpy nap, faint mottling."""
    u, v = _grid()
    k = 2 * math.pi * 40 / S
    twill = np.sin((u + v) * k) * 0.5 + 0.5
    nap = D.noise(24, 24, 401, S)
    mott = D.fbm(403, ((3, 0.6), (6, 0.4)), size=S)
    h = twill * 0.35 + nap * 0.65 + (D.noise(96, 96, 405, S) - 0.5) * 0.3
    return _pack(h, 2.2, alb=_norm(mott) * 0.035 + (twill - 0.5) * 0.04, rough=_norm(nap) * 0.04)


def knit():
    """Knitted wool (8 cm tile): ten columns of V stitches, fourteen courses, deep grooves between
    the columns, a little fuzz."""
    u, v = _grid()
    cw, ch = S / 10.0, S / 14.0
    cu = (u % cw) / cw              # 0..1 across a column
    cv = (v % ch) / ch              # 0..1 along a course
    side = np.where(cu < 0.5, cu * 2, (1 - cu) * 2)          # 0 at the groove, 1 in the middle
    leg = (cv + np.abs(cu - 0.5) * 1.1) % 1.0                  # the chevron of each stitch
    loop = np.sin(leg * math.pi) ** 0.7
    h = np.sqrt(np.clip(side, 0, 1)) * (0.55 + 0.45 * loop) + (D.noise(64, 64, 411, S) - 0.5) * 0.15
    groove = 1.0 - D.smooth(0.0, 0.25, side)
    return _pack(h, 5.0, alb=-groove * 0.16 + (loop - 0.5) * 0.06 + (D.noise(32, 32, 413, S) - 0.5) * 0.05,
                 rough=groove * 0.06)


def denim():
    """Denim (5 cm tile): a steep right-hand twill, slubby warp streaks along v, a faded wash."""
    u, v = _grid()
    k = 2 * math.pi * 44 / S
    twill = np.sin((u * 2.0 + v) * k / 2.0) * 0.5 + 0.5
    slub = D.noise(48, 3, 421, S)
    wash = D.fbm(423, ((2, 0.6), (5, 0.4)), size=S)
    h = twill * 0.6 + (slub - 0.5) * 0.4 + (D.noise(128, 128, 425, S) - 0.5) * 0.15
    return _pack(h, 2.6, alb=(slub - 0.5) * 0.14 + (twill - 0.5) * 0.06 + _norm(wash) * 0.04,
                 rough=(slub - 0.5) * 0.06)


def canvas():
    """Cotton duck / drill (5 cm tile): a plain over-under weave, thick and thin threads, mottling."""
    u, v = _grid()
    k = 2 * math.pi * 36 / S
    a, b = np.sin(u * k), np.sin(v * k)
    over = np.where(np.sin(u * k / 2) * np.sin(v * k / 2) > 0, a * 0.5 + 0.5, b * 0.5 + 0.5)
    slub = D.noise(36, 5, 431, S) * 0.5 + D.noise(5, 36, 433, S) * 0.5
    h = (np.abs(a) + np.abs(b)) * 0.35 + over * 0.3 + (slub - 0.5) * 0.3
    mott = D.fbm(435, ((3, 0.6), (7, 0.4)), size=S)
    return _pack(h, 2.8, alb=(slub - 0.5) * 0.1 + _norm(mott) * 0.04, rough=(slub - 0.5) * 0.05)


def leather():
    """Leather (8 cm tile): a fine, even grain, a few soft wrinkles and faint rubbed patches - low
    contrast, so a big apron reads as worn leather, not as stains or studs."""
    grain = D.noise(64, 64, 447, S) * 0.6 + D.noise(128, 128, 449, S) * 0.4
    wrinkle = D.wrap_lines(D.T_cracks(__import__("random").Random(443), 5), 1)
    rub = D.fbm(445, ((1, 0.6), (2, 0.4)), size=S)
    h = grain * 0.35 - wrinkle * 0.12
    return _pack(h, 1.6, alb=_norm(rub) * 0.03 - wrinkle * 0.02, rough=_norm(rub) * 0.07 + wrinkle * 0.03)


def brushed():
    """Brushed / worn steel (12 cm tile): streaks along u, a few scratches, uneven polish."""
    rng = __import__("random").Random(451)
    u, v = _grid()
    streak = D.noise(3, 160, 453, S) * 0.6 + D.noise(6, 90, 455, S) * 0.4
    sc = []
    for _ in range(20):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        a = rng.uniform(-0.5, 0.5)
        L = rng.uniform(10, 50)
        sc.append([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)])
    scr = D.wrap_lines(sc, 1)
    polish = D.fbm(457, ((2, 0.6), (5, 0.4)), size=S)
    h = (streak - 0.5) * 0.5 - scr * 0.4
    return _pack(h, 1.6, alb=(streak - 0.5) * 0.08 + scr * 0.1 + _norm(polish) * 0.03,
                 rough=(streak - 0.5) * 0.12 + _norm(polish) * 0.06 - scr * 0.1)


def wood():
    """Oiled wood (20 cm tile): grain along v, rings, pores."""
    u, v = _grid()
    grain = D.noise(70, 4, 461, S) * 0.6 + D.noise(140, 6, 463, S) * 0.4
    rings = np.sin((u * 0.35 + D.noise(6, 3, 465, S) * 30) * 0.9) * 0.5 + 0.5
    pores = D.smooth(0.75, 0.9, D.noise(160, 30, 467, S))
    h = grain * 0.5 + rings * 0.2 - pores * 0.4
    return _pack(h, 2.5, alb=(grain - 0.5) * 0.18 + (rings - 0.5) * 0.08 - pores * 0.1,
                 rough=(grain - 0.5) * 0.08 + pores * 0.1)


def matte():
    """Paint, rubber, dried mud (6 cm tile): orange peel and small dents."""
    peel = D.noise(48, 48, 471, S)
    dent = D.smooth(0.8, 0.95, D.noise(20, 20, 473, S))
    mott = D.fbm(475, ((3, 0.6), (7, 0.4)), size=S)
    h = (peel - 0.5) * 0.5 - dent * 0.5
    return _pack(h, 2.0, alb=_norm(mott) * 0.04, rough=_norm(mott) * 0.06 + dent * 0.05)


def hair():
    """Hair and fur (5 cm tile): strands along v, clumps, lighter and darker strands."""
    strands = D.noise(120, 3, 481, S) * 0.6 + D.noise(60, 2, 483, S) * 0.4
    clump = D.noise(12, 2, 485, S)
    h = strands * 0.6 + clump * 0.4
    return _pack(h, 2.4, alb=(strands - 0.5) * 0.3 + (clump - 0.5) * 0.12, rough=(0.5 - strands) * 0.1)


BUILDERS = {"weave": weave, "knit": knit, "denim": denim, "canvas": canvas, "leather": leather,
            "brushed": brushed, "wood": wood, "matte": matte, "hair": hair}


def write_classes(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    class_map().save(os.path.join(out_dir, "char_classes.png"))


def write_detail(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    tiles = [BUILDERS[n]() for n in LAYERS]
    Image.fromarray(np.concatenate(tiles, 0), "RGBA").save(os.path.join(out_dir, "char_detail.png"), optimize=True)


if __name__ == "__main__":
    write_detail()
    write_classes()
    print("character shading textures ->", OUT)
