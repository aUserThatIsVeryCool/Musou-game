"""What every colour of the shared palette is made of (SurfaceShading in scripts/world/surface_shading.gd).

Every prop is coloured from the shared palette (glb.PALETTE). In the game a shader lays photo-scanned surfaces
(tools/gen_scans.py) over those flat colours; which one is chosen per palette entry: bricks on the brick colours, render
on plaster, dressed stone, roof tiles, boards, painted metal, rust, corrugated sheeting, sacking, bitumen felt, window
glass with a room behind it.

Writes (python3 tools/gen_detail_textures.py, also run by build_assets.py props):
    assets/textures/detail_classes.png  one texel per palette cell (same 16-column layout as the palette
                                        texture): R = class on matt materials, G = class on metal ones (255 = left plain:
                                        lamps, skin), B = 2 for lit window glass, 1 for boards that lie: the scan is
                                        turned by a quarter (colours ending in "_x")
Also holds the tileable noise that the character textures are made with (tools/gen_character_shading.py).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

import glb

S = 256  # size of the noise tiles in pixels
# the order of CA / CB / CC in surface_shading.gd
CLASSES = ["generic", "brick", "plaster", "concrete", "stone", "tiles", "wood", "metal", "rust", "corrugated",
           "cloth", "tar", "brick_dark", "slate", "ashlar", "masonry", "timber", "bark", "rock", "glass", "snow", "ice"]
NONE = 255
LIT_GLASS = {"glow_window"}   # panes with somebody at home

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


def wrap_lines(paths, width, seed=0):
    """Draws polylines (pixel coordinates) wrapped round the tile: a 0..1 mask."""
    img = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(img)
    for pts in paths:
        for dx in (-S, 0, S):
            for dy in (-S, 0, S):
                d.line([(x + dx, y + dy) for x, y in pts], fill=255, width=width)
    return np.asarray(img).astype(np.float32) / 255.0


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



# ---------------------------------------------------------------------------
# palette classes
# ---------------------------------------------------------------------------

# explicit (matt, metal) classes; anything else is matched by name below
EXPLICIT = {
    "window": ("glass", "glass"), "black": ("generic", "metal"), "white": ("generic", "metal"),
    "cream": ("generic", "metal"), "marble": ("stone", "stone"), "concrete": ("concrete", "concrete"),
    "concrete_light": ("stone", "stone"), "concrete_dark": ("stone", "stone"), "granite": ("ashlar", "ashlar"),
    "brick_dark": ("brick_dark", "brick_dark"), "slate": ("slate", "slate"),
    "asphalt": ("tar", "tar"), "iron": ("rust", "rust"), "rust": ("rust", "rust"),
    "sandbag": ("cloth", "cloth"), "sandbag_dark": ("cloth", "cloth"), "rope": ("cloth", "cloth"),
    "tire": ("generic", "generic"), "rubber": ("generic", "generic"), "brown": ("timber", "metal"),
    "brown_dark": ("timber", "metal"), "wood_dark": ("timber", "timber"), "leather": ("cloth", "metal"),
    "verdigris": ("metal", "metal"), "soot": ("generic", "generic"), "straw": ("cloth", "cloth"),
    "straw_dark": ("cloth", "cloth"), "leaf": ("generic", "generic"),
    "ashlar": ("ashlar", "ashlar"), "masonry": ("masonry", "masonry"), "rock": ("rock", "rock"), "zinc": ("metal", "metal"),
    "brick_raw": ("concrete", "concrete"), "brick_burnt": ("concrete", "concrete"),
    "canvas_sail": ("cloth", "cloth"), "canvas_tarp": ("cloth", "cloth"), "wood_tar": ("timber", "timber"),
    "snow": ("snow", "snow"), "snow_shade": ("snow", "snow"), "ice": ("ice", "ice"), "ice_deep": ("ice", "ice"),
    "copper": ("metal", "metal"), "copper_dark": ("metal", "metal"), "log_end": ("timber", "timber"), "shingle": ("slate", "slate"),
    "gravel_grey": ("stone", "stone"), "insulator": ("generic", "generic"), "insulator_white": ("generic", "generic"),
}
RULES = [  # (substring, matt class, metal class)
    ("lacquer", "generic", "generic"),
    ("glow", None, None), ("skin", None, None), ("hair", None, None), ("gore_", None, None),
    ("brick", "brick", "brick"), ("plaster", "plaster", "plaster"), ("stucco", "plaster", "plaster"),
    ("roof", "tiles", "tiles"), ("asbestos", "corrugated", "corrugated"), ("bark", "bark", "bark"),
    ("wood", "wood", "wood"), ("concrete", "concrete", "concrete"), ("enamel", "metal", "metal"),
    ("rust", "rust", "rust"), ("iron", "rust", "rust"), ("sand", "cloth", "cloth"), ("khaki", "cloth", "metal"),
    ("olive", "cloth", "metal"), ("camo", "cloth", "metal"), ("army", "cloth", "metal"),
    ("denim", "cloth", "metal"), ("steel", "metal", "metal"), ("gunmetal", "metal", "metal"),
    ("bronze", "metal", "metal"), ("gold", "metal", "metal"),
]


def palette_class(name):
    name = glb.OUTFIT_SRC.get(name, name)  # a fighter's outfit slot is still its garment's cloth
    name = name.removesuffix("_x")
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
        cell = img[i // glb.PAL_COLS, i % glb.PAL_COLS]
        cell[0] = NONE if a is None else CLASSES.index(a)
        cell[1] = NONE if b is None else CLASSES.index(b)
        cell[2] = 2 if name in LIT_GLASS else int(name.endswith("_x"))
    return Image.fromarray(img, "RGBA")


def write_classes(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    class_map().save(os.path.join(out_dir, "detail_classes.png"))


if __name__ == "__main__":
    write_classes()
    print("surface classes ->", OUT)
