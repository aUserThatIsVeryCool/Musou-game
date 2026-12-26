"""Photo-scanned surfaces for the ground (scripts/world/ground_shading.gd) and for the walls, roofs, wood and metal of
every prop (scripts/world/surface_shading.gd).

Source: Poly Haven (CC0, https://polyhaven.com/textures), 1K maps. The originals are not in the repository, only the
packed results in assets/textures/scans/:

    python3 tools/gen_scans.py fetch <folder>      # download the source maps (diffuse, normal, ARM, displacement)
    python3 tools/gen_scans.py ground <folder>     # -> <name>.webp, <name>_n.jpg for every GROUND entry
    python3 tools/gen_scans.py noise               # -> weather.png: large soft noise for wear and dirt
    python3 tools/gen_scans.py walls <folder>      # -> walls.webp, walls_n.jpg: one atlas, COLS x ROWS tiles, that Godot
                                                     #    imports as a texture array (one layer per tile, WALLS order)

Ground:  <name>.webp    RGB colour (sRGB, brought to a common brightness), A height (0 joints .. 1 tops)
         <name>_n.jpg  R, G normal (u, v down the rows), B roughness
Walls:   walls.webp     RGB = sqrt(ratio / 3): the colour divided by the tile's average colour, so that the palette colour of a
                        wall gives the hue and the scan everything else. A is 1, except in the two damage tiles (plaster
                        fallen off the bricks, paint flaked off the rust): the real colour where A = 1, the ratio where A = 0
         walls_n.jpg   R, G normal (u, v up), B roughness
The shadow in joints and cracks (the scans' ambient occlusion) is worked into the colours.
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures", "scans")
S = 1024
KEYS = {"diff": ["Diffuse"], "nor": ["nor_gl"], "arm": ["arm"], "disp": ["Displacement"]}

# name: (Poly Haven id, average brightness (linear), saturation)
GROUND = {
    "setts": ("cobblestone_floor_08", 0.24, 0.9),            # rounded setts, light and mixed
    "setts_fan": ("floor_pattern_02", 0.2, 0.9),             # small setts laid in arcs
    "setts_dark": ("cobblestone_floor_02", 0.15, 0.85),      # sooty setts with old cement in the joints
    "setts_moss": ("mossy_cobblestone", 0.16, 0.8),          # worn setts, moss in the joints
    "slabs": ("large_grey_tiles", 0.23, 0.85),               # big old flagstones
    "slabs_square": ("large_square_pattern_01", 0.21, 0.9),  # square slabs, gravel between them
    "asphalt": ("asphalt_02", 0.12, 0.8),
    "concrete": ("concrete_floor_02", 0.18, 0.7),
    "gravel": ("gravel_floor_02", 0.2, 0.8),
    "stones": ("brown_mud_rocks_01", 0.13, 0.8),             # trodden earth full of small stones
    "earth": ("dry_mud_field_001", 0.14, 0.85),
    "clods": ("brown_mud_dry", 0.15, 0.75),
    "grass": ("leafy_grass", 0.13, 0.9),
    "rubble": ("rubble", 0.2, 0.7),
    "snow": ("snow_02", 0.6, 0.6),                           # powder, untouched
    "snow_trodden": ("snow_01", 0.52, 0.6),                  # full of tracks
    "snow_mud": ("snow_03", 0.40, 0.75, 0.55),               # trampled down to the earth (calmed: the clods are nearly black)
}

# layer order of the wall atlas: (Poly Haven id, kind)
COLS, ROWS = 4, 5
WALLS = [
    ("medieval_red_brick", ""), ("brick_wall_001", ""), ("painted_plaster_wall", ""), ("concrete_layers_02", ""),
    ("white_plaster_02", ""), ("medieval_blocks_03", ""), ("rustic_stone_wall", ""), ("clay_roof_tiles_03", ""),
    ("grey_roof_tiles_02", ""), ("old_planks_02", ""), ("rough_wood", ""), ("green_metal_rust", ""),
    ("rusty_metal_05", ""), ("corrugated_iron_02", ""), ("hessian_380", ""), ("bitumen", ""),
    ("bark_brown_02", ""), ("marble_cliff_06", ""), ("damaged_plaster", "plaster"), ("rusty_metal_04", "rust"),
]


# --- sources ------------------------------------------------------------------------------------------------------

def curl(url, dst):
    subprocess.run(["curl", "-sS", "-m", "180", "--retry", "3", "-o", dst, url], check=True)


def fetch_one(job):
    pid, folder = job
    d = os.path.join(folder, pid)
    os.makedirs(d, exist_ok=True)
    fj = os.path.join(d, "files.json")
    if not os.path.exists(fj):
        curl("https://api.polyhaven.com/files/" + pid, fj)
    files = json.load(open(fj))
    for m, names in KEYS.items():
        dst = os.path.join(d, m + "_1k.jpg")
        k = next((n for n in names if n in files), None)
        if k and not os.path.exists(dst):
            curl(files[k]["1k"]["jpg"]["url"], dst)


def fetch(folder):
    ids = sorted({v[0] for v in GROUND.values()} | {w[0] for w in WALLS})
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch_one, [(i, folder) for i in ids]))


def load(folder, pid):
    """Linear colour, normal (0..1), ambient occlusion, roughness, height (0..1), each S x S."""
    def rd(m, mode):
        im = Image.open(os.path.join(folder, pid, m + "_1k.jpg")).convert(mode)
        if im.size != (S, S):
            im = im.resize((S, S), Image.LANCZOS)
        return np.asarray(im).astype(np.float32) / 255.0
    c = rd("diff", "RGB")
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    arm = rd("arm", "RGB")
    h = rd("disp", "L")
    lo, hi = np.percentile(h, [1.0, 99.0])
    h = np.clip((h - lo) / max(hi - lo, 1e-3), 0.0, 1.0)
    return lin, rd("nor", "RGB"), arm[..., 0], arm[..., 1], h


def srgb(a):
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def lum(a):
    return (a * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)


def save(name, a, quality):
    os.makedirs(OUT, exist_ok=True)
    normal = name.endswith("_n")                   # JPEG: WebP would halve the resolution of the normals' two channels
    p = os.path.join(OUT, name + (".jpg" if normal else ".webp"))
    img = Image.fromarray((np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8))
    if normal:
        img.save(p, quality=quality, subsampling=0, optimize=True)
    else:
        img.save(p, quality=quality, alpha_quality=60, method=6, exact=True)
    print("%-22s %5d KB" % (name, os.path.getsize(p) // 1024), flush=True)


# --- the ground ----------------------------------------------------------------------------------------------------

def ground_one(job):
    name, folder = job
    pid, bright, sat = GROUND[name][:3]
    calm = (GROUND[name] + (0.0,))[3]              # how much less light and dark, high and low there is than in the scan
    c, n, ao, rough, h = load(folder, pid)
    c = c * (0.35 + 0.65 * ao[..., None])          # the shadow in the joints
    if calm:
        m = lum(c).mean()
        c = c * (np.maximum(lum(c), 1e-3) / m) ** -calm
        n = 0.5 + (n - 0.5) * (1.0 - 0.9 * calm)
    g = lum(c)
    c = np.maximum(g + (c - g) * sat, 0.0)
    c *= bright / float(lum(c).mean())
    save(name, np.concatenate([srgb(c), h[..., None]], -1), 82)
    save(name + "_n", np.stack([n[..., 0], 1.0 - n[..., 1], rough], -1), 82)


def ground(folder, only):
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(ground_one, [(n, folder) for n in GROUND if not only or n in only]))


# --- the walls ------------------------------------------------------------------------------------------------------

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wall_tile(job):
    (pid, kind), folder = job
    c, n, ao, rough, h = load(folder, pid)
    MEANS[pid] = c.mean((0, 1))
    a = np.ones_like(h)
    c = c * (0.4 + 0.6 * ao[..., None])
    if kind:
        red = (c[..., 0] - c[..., 2]) / (c[..., 0] + 1e-3)      # bricks and rust are red, plaster and paint are not
        a = smooth(0.6, 0.72, red) if kind == "plaster" else smooth(0.4, 0.7, red)
        keep = a < 0.05
        mean = c[keep].mean(0)
        c = np.where(a[..., None] > 0.5, c, c / mean)
    else:
        c = c / c.mean((0, 1))
    c = np.sqrt(np.clip(c / 3.0, 0.0, 1.0))
    return np.concatenate([c, a[..., None]], -1), np.stack([n[..., 0], n[..., 1], rough], -1)


MEANS = {}


def walls(folder):
    with ThreadPoolExecutor(4) as ex:
        tiles = list(ex.map(wall_tile, [(w, folder) for w in WALLS]))
    for k, (name, q) in enumerate((("walls", 76), ("walls_n", 78))):
        img = np.zeros((ROWS * S, COLS * S, tiles[0][k].shape[-1]), np.float32)
        for i, t in enumerate(tiles):
            y, x = i // COLS * S, i % COLS * S
            img[y:y + S, x:x + S] = t[k]
        save(name, img, q)
    print("MEANS for surface_shading.gd:")
    print(", ".join("Vector3(%.3f, %.3f, %.3f)" % tuple(MEANS[w[0]]) for w in WALLS))


# --- wear and dirt ----------------------------------------------------------------------------------------------------

def value_noise(cu, cv, seed, size):
    """Tileable value noise with cu x cv cells, 0..1."""
    rng = np.random.default_rng(seed)
    big = np.tile(rng.random((cv, cu)).astype(np.float32), (3, 3))
    img = Image.fromarray(big, "F").resize((size * 3, size * 3), Image.BICUBIC)
    return np.asarray(img)[size:2 * size, size:2 * size]


def fbm(seed, octaves, size, stretch=(1, 1)):
    a = sum(value_noise(c * stretch[0], c * stretch[1], seed + 31 * i, size) * w for i, (c, w) in enumerate(octaves))
    lo, hi = np.percentile(a, [0.5, 99.5])
    return np.clip((a - lo) / (hi - lo), 0.0, 1.0)


def noise():
    """R soft drifts, G rain streaks (long down the image), B ragged noise; every channel spread evenly over 0..1, so a
    threshold in the shaders is also the share of the surface."""
    n = 512
    r = fbm(301, ((2, 0.5), (4, 0.3), (8, 0.15), (16, 0.08)), n)
    g = fbm(303, ((1, 0.4), (3, 0.35), (6, 0.2)), n, (24, 2))
    b = fbm(311, ((3, 0.5), (7, 0.3), (17, 0.2), (41, 0.12), (90, 0.08)), n)
    out = []
    for a in (r, g, b):
        order = np.argsort(np.argsort(a, None))
        even = order.reshape(a.shape) / (a.size - 1.0)
        out.append(even)
    os.makedirs(OUT, exist_ok=True)
    img = (np.stack(out, -1) * 255.0 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT, "weather.png"), optimize=True)


if __name__ == "__main__":
    what, src = sys.argv[1], (sys.argv + [""])[2]
    if what == "fetch":
        fetch(src)
    elif what == "ground":
        ground(src, sys.argv[3:])
    elif what == "walls":
        walls(src)
    elif what == "noise":
        noise()
