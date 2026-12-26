"""Minimal glTF 2.0 (.glb) writer + low-poly geometry helpers.

Everything in this game is modelled in code: characters are built from
primitives (boxes, tubes, spheres), coloured through a small palette texture,
rigidly skinned to a humanoid skeleton and animated with hand-authored
keyframes. No external model files are used.
"""
import io
import json
import math
import os
import struct
from collections import defaultdict
from contextlib import contextmanager

import numpy as np

import clearance
import cloth_anim
import rope_anim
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
    # props (model pass)
    "leaf": (72, 102, 50), "leaf_dark": (44, 66, 36), "leaf_light": (110, 134, 62),
    "bark": (76, 68, 58), "bark_light": (132, 124, 104),
    "rust_light": (166, 94, 50), "rust_dark": (86, 50, 34), "dirt": (94, 82, 64), "soot": (36, 34, 32),
    "water": (40, 60, 60), "water_light": (84, 110, 108), "verdigris": (86, 122, 106), "ash": (122, 118, 112),
    "sandbag_light": (174, 154, 116), "glow_yellow": (255, 206, 96),
    # buildings (model pass)
    "stucco_grey": (150, 147, 138), "stucco_ochre": (166, 141, 104), "stucco_green": (124, 134, 116),
    "stucco_grey_dk": (128, 125, 117), "stucco_ochre_dk": (140, 118, 88), "stucco_green_dk": (102, 111, 96),
    "roof_red": (112, 62, 50), "slate": (64, 68, 76), "granite": (118, 114, 110),
    "grime": (112, 104, 92), "concrete_stain": (124, 120, 113),
    # characters (model pass)
    "eye_white": (218, 210, 198), "iris_brown": (96, 62, 38), "iris_blue": (72, 104, 138),
    "iris_green": (82, 106, 70), "iris_grey": (112, 120, 128), "pupil": (14, 12, 12), "lash": (36, 25, 21),
    "skin_crease": (190, 138, 112), "skin_dark_crease": (136, 90, 68), "skin_pale_crease": (206, 168, 150),
    "lip": (184, 116, 102), "lip_dark": (136, 80, 66), "lip_pale": (200, 138, 128), "nostril": (92, 52, 42),
    "stubble": (196, 150, 126), "stubble_dark": (146, 102, 80), "stubble_pale": (206, 180, 166),
    "hair_hi": (76, 54, 40), "hair_lo": (28, 19, 15), "hair_red_hi": (158, 64, 36), "hair_red_lo": (88, 28, 18),
    "hair_grey_hi": (190, 188, 184), "hair_grey_lo": (112, 112, 114),
    "olive_fold": (61, 68, 43), "brown_fold": (73, 49, 32), "cream_fold": (164, 154, 134),
    "denim_fold": (43, 52, 73), "khaki_fold": (111, 98, 70), "grey_fold": (73, 75, 84),
    "charcoal_fold": (31, 32, 37), "uniform_fold": (42, 45, 52), "uniform_dark_fold": (25, 26, 31),
    "red_fold": (140, 19, 24), "red_dark_fold": (90, 12, 17), "asbestos_fold": (95, 87, 74),
    "camo_fold": (55, 59, 47), "stripe_grey_fold": (77, 80, 85), "stripe_white_fold": (150, 148, 142),
    "leather_fold": (62, 40, 26), "army_fold": (52, 58, 47), "olive_dark_fold": (41, 47, 30),
    "brown_dark_fold": (46, 31, 21), "black_sheen": (50, 50, 56),
    "denim_worn": (86, 98, 120), "leather_worn": (120, 84, 56), "khaki_worn": (172, 156, 116),
    "boot_scuff": (70, 64, 60), "mud": (78, 66, 52), "steel_edge": (210, 214, 220), "tan_hi": (154, 112, 70),
    # wounds (the severed parts and stumps of tools/gen_gore.py)
    "gore_flesh": (116, 16, 20), "gore_meat": (80, 8, 12), "gore_dark": (40, 3, 6), "gore_fat": (176, 146, 104),
    "gore_bone": (218, 206, 178), "gore_marrow": (104, 26, 22),
    # Ivo Raszek's faded officer's greatcoat and riding breeches (tools/gen_recruits.py)
    "greatcoat": (80, 82, 76), "greatcoat_fold": (58, 60, 56), "greatcoat_dark": (54, 56, 52),
    "greatcoat_worn": (112, 110, 100), "breeches": (66, 58, 50), "breeches_fold": (48, 42, 36),
    # police horse (tools/gen_cavalry.py): dark bay coat, black points, mane and tail
    "horse_coat": (70, 44, 30), "horse_coat_dark": (46, 30, 22), "horse_hair": (24, 20, 19),
    "horse_muzzle": (40, 34, 32), "horse_hoof": (36, 33, 31),
    # training yard and machine-gun nest props (tools/gen_props.py)
    "straw": (196, 164, 92), "straw_dark": (150, 120, 66), "brass_shell": (190, 150, 70),
    # masks, hoods and trousers of the troops
    "rubber_mask": (78, 84, 76), "hood_dark": (58, 60, 56), "trousers": (47, 49, 55), "trousers_grey": (72, 74, 76),
    "lens_amber": (150, 78, 18), "lens_dark": (26, 30, 34),
}

# Fighter outfits: every garment colour an alternate outfit recolours has palette cells of its own, so
# the game can repaint them in a model's palette texture (tools/build_assets.py writes their indices to
# scripts/data/asset_meta.gd as OUTFIT_SLOTS / OUTFIT_SHADES). Per fighter and slot: the colour it
# starts as, and its shades (folds, trims, worn patches) as (suffix, colour). An entry starts as exactly
# the colour it stands for (OUTFIT_SRC), and tools/gen_character_shading.py gives it that colour's
# material class, so the default look is unchanged.
OUTFITS = {
    "mara": {"main": ("olive", (("fold", "olive_fold"), ("dark", "olive_dark"), ("dark_fold", "olive_dark_fold"))),
             "second": ("brown", (("fold", "brown_fold"), ("worn", "leather_worn"))),
             "accent": ("red", (("fold", "red_fold"), ("dark", "red_dark"), ("dark_fold", "red_dark_fold")))},
    "tomas": {"main": ("cream", (("fold", "cream_fold"),)),
              "second": ("brown_dark", (("fold", "brown_dark_fold"),)),
              "accent": ("red", (("fold", "red_fold"), ("dark", "red_dark"), ("dark_fold", "red_dark_fold")))},
    "vesna": {"main": ("charcoal", (("fold", "charcoal_fold"),)),
              "second": ("denim", (("fold", "denim_fold"), ("worn", "denim_worn"))),
              "accent": ("red", (("fold", "red_fold"), ("dark", "red_dark")))},
    "ivo": {"main": ("greatcoat", (("fold", "greatcoat_fold"), ("dark", "greatcoat_dark"), ("worn", "greatcoat_worn"))),
            "second": ("breeches", (("fold", "breeches_fold"),)),
            "accent": ("red", (("fold", "red_fold"), ("dark", "red_dark")))},
}
OUTFIT_SRC = {}  # outfit palette entry -> the colour it starts as
for _fid, _slots in OUTFITS.items():
    for _slot, (_base, _shades) in _slots.items():
        OUTFIT_SRC[f"{_fid}_{_slot}"] = _base
        for _suf, _src in _shades:
            OUTFIT_SRC[f"{_fid}_{_slot}_{_suf}"] = _src
for _name, _src in OUTFIT_SRC.items():
    PALETTE[_name] = PALETTE[_src]


def outfit_colors(fid):
    """Source colour -> outfit palette entry for one fighter ({"olive": "mara_main", ...})."""
    out = {}
    for slot, (base, shades) in OUTFITS[fid].items():
        out[base] = f"{fid}_{slot}"
        for suf, src in shades:
            out[src] = f"{fid}_{slot}_{suf}"
    return out

PAL_CELL = 8  # each palette colour occupies an 8x8 block
PAL_COLS = 16


# hair going grey (last, so that no other colour's cell moves)
PALETTE.update({"hair_greying": (82, 71, 62), "hair_greying_hi": (104, 95, 87)})
# more of the town (tools/gen_backdrop.py and the houses of tools/gen_props.py)
PALETTE.update({"stucco_cream": (198, 184, 152), "stucco_rose": (170, 130, 114), "stucco_blue": (118, 130, 140),
                "stucco_umber": (134, 108, 86), "zinc": (120, 126, 130), "ashlar": (150, 142, 128),
                "masonry": (112, 108, 102), "rock": (118, 110, 100),
                # car paint (tools/gen_street.py): dusty, but not chipped like the steel of the works
                "lacquer_black": (24, 24, 28), "lacquer_green": (36, 60, 48), "lacquer_red": (98, 24, 28), "lacquer_army": (66, 74, 56), "lacquer_grey": (96, 100, 106),
                "brick_raw": (150, 78, 52), "brick_burnt": (84, 52, 44)})     # single bricks (no mortar joints in the scan)
# the five fighters who joined later (tools/gen_halina.py, gen_nobody.py, gen_august.py, gen_runa.py, gen_radek.py)
PALETTE.update({
    "navy": (40, 50, 78), "navy_fold": (29, 36, 57), "navy_dark": (25, 31, 50), "navy_dark_fold": (18, 22, 36),
    "suede_sheep": (112, 78, 52), "suede_sheep_fold": (82, 57, 38), "suede_sheep_dark": (76, 52, 36),
    "fur_fleece": (206, 190, 160), "fur_fleece_dark": (168, 148, 116), "canvas_jute": (176, 148, 98), "canvas_jute_dark": (120, 98, 62),
    "canvas_owl": (128, 116, 96), "canvas_owl_fold": (94, 85, 70), "canvas_owl_dark": (80, 73, 62), "canvas_owl_light": (190, 178, 152),
    "brass_helmet": (196, 150, 66), "brass_helmet_dark": (132, 96, 42), "canvas_hose": (188, 176, 146), "canvas_hose_dark": (140, 128, 104),
    "paint_cream": (222, 212, 184), "soldier_mark": (196, 192, 180), "lens_shard": (120, 136, 138), "lens_blue": (52, 66, 82),
    "hair_blonde": (164, 126, 78), "hair_blonde_hi": (204, 168, 112), "hair_blonde_lo": (120, 88, 52),
    "hair_fair": (196, 178, 146), "hair_fair_hi": (224, 210, 182), "hair_fair_lo": (150, 132, 102)})


def _join(fid, slots):
    """Outfit slots of a fighter who joined later: like OUTFITS above, in cells at the end of the palette."""
    OUTFITS[fid] = slots
    for slot, (base, shades) in slots.items():
        for name, src in [(f"{fid}_{slot}", base)] + [(f"{fid}_{slot}_{suf}", src) for suf, src in shades]:
            OUTFIT_SRC[name] = src
            PALETTE[name] = PALETTE[src]


_RED = ("red", (("fold", "red_fold"), ("dark", "red_dark"), ("dark_fold", "red_dark_fold")))
_join("halina", {"main": ("navy", (("fold", "navy_fold"), ("dark", "navy_dark"), ("dark_fold", "navy_dark_fold"))),
                 "second": ("charcoal", (("fold", "charcoal_fold"), ("edge", "gunmetal"))), "accent": _RED})
_join("nobody", {"main": ("uniform", (("fold", "uniform_fold"), ("dark", "uniform_dark"), ("dark_fold", "uniform_dark_fold"))),
                 "second": ("trousers", (("hood", "hood_dark"),)), "accent": _RED})
_join("august", {"main": ("navy_dark", (("fold", "navy_dark_fold"),)), "second": ("charcoal", (("fold", "charcoal_fold"),)),
                 "accent": ("red_dark", (("fold", "red_dark_fold"), ("bright", "red"), ("bright_fold", "red_fold")))})
_join("runa", {"main": ("canvas_owl", (("fold", "canvas_owl_fold"), ("dark", "canvas_owl_dark"), ("light", "canvas_owl_light"))),
               "second": ("brown_dark", (("fold", "brown_dark_fold"),)), "accent": _RED})
_join("radek", {"main": ("suede_sheep", (("fold", "suede_sheep_fold"), ("dark", "suede_sheep_dark"))),
                "second": ("olive_dark", (("fold", "olive_dark_fold"),)), "accent": _RED})
# ships, boats and the harbour (tools/gen_ships.py, tools/gen_harbour.py); last again, so that no other colour's cell moves
PALETTE.update({
    "steel_ship": (98, 105, 113), "steel_ship_lt": (122, 129, 134), "steel_ship_dk": (64, 70, 77),       # the cruiser's greys
    "steel_boot": (98, 42, 34), "steel_weed": (52, 54, 42),                                             # red-brown bottom paint, slime
    "steel_hull": (36, 38, 42), "steel_buff": (190, 156, 100), "steel_white": (204, 202, 192),           # merchant ships
    "steel_lead": (140, 63, 46), "steel_green": (66, 92, 80), "asbestos_teal": (84, 108, 104), "steel_red": (142, 38, 32),                                                                          # red lead primer
    "wood_deck": (150, 130, 102), "wood_tar": (52, 43, 36),                                               # scrubbed planks, tarred piles
    "wood_teal": (50, 88, 92), "wood_ox": (108, 40, 34), "wood_white": (206, 202, 188), "wood_green": (50, 80, 60),   # painted boats
    "weed": (58, 70, 40), "canvas_sail": (116, 66, 42), "canvas_tarp": (92, 98, 82)})
for _n in ("wood", "wood_dark", "wood_deck", "wood_tar", "wood_teal", "wood_ox", "wood_white"):
    PALETTE[_n + "_x"] = PALETTE[_n]                  # the same boards lying: hull planks, decks, cases (gen_detail_textures.py)
# the Kessel Dam (tools/gen_dam.py, tools/gen_alpine.py) and its chief engineer (tools/gen_strahl.py); last again
PALETTE.update({
    "snow": (226, 233, 241), "snow_shade": (190, 203, 220), "ice": (172, 204, 220), "ice_deep": (96, 146, 172),
    "insulator": (104, 54, 36), "insulator_white": (208, 208, 200), "copper": (166, 92, 56), "copper_dark": (104, 58, 38),
    "enamel_green": (60, 86, 74), "enamel_grey": (124, 131, 130), "enamel_dark": (52, 58, 60), "enamel_yellow": (196, 152, 46),
    "wood_new": (196, 164, 118), "wood_new_x": (196, 164, 118), "log_end": (192, 156, 108), "shingle": (92, 82, 72),
    "gravel_grey": (132, 129, 122), "concrete_pale": (158, 156, 150),
    "rubber_coat": (43, 46, 44), "rubber_coat_fold": (27, 29, 28), "rubber_coat_worn": (78, 81, 77),
    "rubber_red": (132, 44, 32), "rubber_red_fold": (88, 28, 21), "apron_hide": (98, 63, 39), "apron_hide_fold": (66, 41, 26),
    "glow_arc": (150, 205, 255), "glow_arc_white": (228, 242, 255)})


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

# Tessellation: round primitives (tube, cone, sphere, lathe, capsule, loft) get enough sides for
# their size, so a thick limb or a big column is as smooth as a thin strap. Callers' side counts
# are minimums; counts below `min_round` are deliberate polygons (squares, triangles) and kept,
# and so are the sides of anything built faceted (smooth=False).
DETAIL = {"edge": 0.026, "max_sides": 32, "min_round": 6}

# Seen from afar (tools/far.py): FAR is the size in metres of what cannot be made out any more, 0 for a model seen from close
# by. While it is set, every shape is built as its own simple stand-in: round things with a few sides, boxes without
# bevels and a thin board as its two broad faces, mouldings with the few facets that show, and nothing at all for wires,
# rivets and knobs. The builders draw the same random numbers as ever, so it is the same house.
FAR = 0.0


@contextmanager
def far_off(size):
    global FAR
    old, FAR = FAR, size
    try:
        yield
    finally:
        FAR = old


def far_faces(size, faces="xXyYzZ"):
    """The faces of a box that can be made out: none of a thin bar, the broad ones of a thin board."""
    if FAR <= 0.0:
        return faces
    e = sorted(range(3), key=lambda i: abs(size[i]))
    if abs(size[e[1]]) < FAR * 0.8:
        return ""
    if abs(size[e[0]]) < FAR * 2.0:
        broad = "".join(f for f in faces if f in ("xX", "yY", "zZ")[e[0]])
        return broad or faces
    return faces


def far_line(pts, tol, closed=False):
    """Indices of the points a line needs to stay within `tol` of itself (Douglas-Peucker)."""
    P = np.array([np.asarray(p, float) for p in pts])
    n = len(P)
    if n < 3:
        return list(range(n))

    def cut(i, j):
        if j - i < 2:
            return []
        a, d = P[i], P[j % n] - P[i]
        L2 = float(d @ d)
        q = P[i + 1:j] - a
        t = np.clip(q @ d / L2, 0.0, 1.0)[:, None] if L2 > 1e-12 else np.zeros((len(q), 1))
        off = np.linalg.norm(q - t * d, axis=1)
        k = int(off.argmax())
        if off[k] <= tol:
            return []
        return cut(i, i + 1 + k) + [i + 1 + k] + cut(i + 1 + k, j)

    if not closed:
        return [0] + cut(0, n - 1) + [n - 1]
    far = int(np.linalg.norm(P - P[0], axis=1).argmax())
    return [0] + cut(0, far) + [far] + cut(far, n)


def far_colors(colors, keep):
    """The colours of the segments of a line of which only the points `keep` are left: each that of its longest stretch."""
    return None if not colors else [colors[min((a + b) // 2, len(colors) - 1)] for a, b in zip(keep[:-1], keep[1:])]


def round_sides(sides, r):
    if sides < DETAIL["min_round"]:
        return sides
    if FAR > 0.0:      # as many as keep the outline within half of what can be made out
        k = 1.0 - FAR * 0.5 / max(r, 1e-6)
        n = 4 if k <= 0.5 else int(math.ceil(math.pi / math.acos(k)))
        return min(max(4, n + n % 2), max(sides, DETAIL["max_sides"]))
    want = min(DETAIL["max_sides"], int(math.ceil(2 * math.pi * max(r, 0.0) / DETAIL["edge"])))
    n = max(sides, want)
    return n + (n % 2)  # even, so shapes stay symmetric


def _arc_steps(steps, r, angle):
    """Segments for an arc of `angle` radians and radius r (at least `steps`)."""
    if FAR > 0.0:
        return max(2, int(math.ceil(round_sides(8, r) * angle / (2 * math.pi))))
    return max(steps, min(DETAIL["max_sides"] // 2, int(math.ceil(angle * max(r, 0.0) / DETAIL["edge"]))))


def _pchip_slopes(y):
    """Fritsch-Carlson slopes (unit spacing): a smooth curve through y that never overshoots."""
    n = len(y)
    d = [y[i + 1] - y[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        m[i] = 0.0 if d[i - 1] * d[i] <= 0 else 2.0 / (1.0 / d[i - 1] + 1.0 / d[i])
    return m


def _loft_refine(secs, colors, subdiv):
    """Inserts spline-interpolated rings between loft sections (Catmull-Rom path, monotone radii)."""
    n = len(secs)
    cs = [s_[0] for s_ in secs]
    scal = [[s_[k] for s_ in secs] for k in (1, 2, 3)]
    slopes = [_pchip_slopes(v) for v in scal]
    out, ocol = [], []
    for i in range(n - 1):
        span = float(np.linalg.norm(cs[i + 1] - cs[i]))
        m = (int(np.clip(math.ceil(span / 0.035) - 1, 0, 6)) if subdiv == "auto" else int(subdiv))
        p0 = cs[max(i - 1, 0)] if i > 0 else cs[0] - (cs[1] - cs[0])
        p3 = cs[i + 2] if i + 2 < n else cs[-1] + (cs[-1] - cs[-2])
        p1, p2 = cs[i], cs[i + 1]
        for k in range(m + 1):
            t = k / (m + 1)
            t2, t3 = t * t, t * t * t
            c = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            h00, h10, h01, h11 = 2 * t3 - 3 * t2 + 1, t3 - 2 * t2 + t, -2 * t3 + 3 * t2, t3 - t2
            vals = [h00 * v[i] + h10 * sl[i] + h01 * v[i + 1] + h11 * sl[i + 1] for v, sl in zip(scal, slopes)]
            out.append((c, max(vals[0], 0.0), max(vals[1], 0.0), max(vals[2], 1.0)))
            if colors:
                ocol.append(colors[min(i, len(colors) - 1)])
    out.append(secs[-1])
    return out, (ocol or None)


def _no_triangles():
    return {"pos": [], "nrm": [], "uv": [], "jnt": []}


class Geo:
    """Collects flat-shaded triangles grouped by material.

    Each vertex stores position, normal, uv and a single joint index
    (rigid skinning). `joint` can be an int or a callable(position)->int.
    """

    def __init__(self):
        self.mats = defaultdict(_no_triangles)
        self.xf_stack = [(np.eye(3), np.zeros(3))]
        self.chunks = defaultdict(list)   # material -> meshes added whole (add_mesh)
        self.textures = {}                # material -> PNG bytes, or a function that makes them

    def add_mesh(self, mat, pos, nrm, uv, weights, cls=None, shapes=None, cuv=None, off=None):
        """Adds triangles in bulk: arrays with three rows per triangle, already in place. weights: (N,
        bones) the share every bone of the skeleton has in a vertex (smooth skinning; the four largest
        count). cls: material class per vertex that overrides the palette's (-1: none). shapes:
        {name: (moved positions, moved normals)} for the blend shapes of a face. cuv: place in the fold
        textures (kind of cloth + u, v; human.Garment); off: how far the folds move each corner, applied
        once all the gear is on (people.settle)."""
        w = np.asarray(weights, np.float64)
        top = np.argsort(-w, axis=1, kind="stable")[:, :4]
        if top.shape[1] < 4:
            top = np.pad(top, ((0, 0), (0, 4 - top.shape[1])))
            tw = np.pad(np.take_along_axis(w, top[:, :w.shape[1]], 1), ((0, 0), (0, 4 - w.shape[1])))
        else:
            tw = np.take_along_axis(w, top, 1)
        tw = np.where(tw < 0.004, 0.0, tw)
        tw = tw / np.maximum(tw.sum(1, keepdims=True), 1e-9)
        top = np.where(tw > 0, top, 0)
        n = len(pos)
        # one bone per triangle, as everywhere else (dismemberment and the class rules go by it)
        s = w.reshape(-1, 3, w.shape[1]).sum(1).argmax(1)
        self.chunks[mat].append({
            "pos": np.asarray(pos, np.float32), "nrm": np.asarray(nrm, np.float32),
            "uv": np.broadcast_to(np.asarray(uv, np.float32), (n, 2)).copy(), "jnt": np.repeat(s, 3).astype(np.int32),
            "joints": top.astype(np.uint8), "weights": tw.astype(np.float32),
            "cls": np.full(n, -1, np.int32) if cls is None else np.broadcast_to(np.asarray(cls, np.int32), (n,)).copy(),
            "shapes": shapes or {}, "cuv": None if cuv is None else np.asarray(cuv, np.float32),
            "off": None if off is None else np.asarray(off, np.float64)})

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
        show = far_faces(size)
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
        if "y" in show:
            self.poly([b[0], b[1], b[2], b[3]], col("-y"), joint, mat)
        if "Y" in show:
            self.poly([t[3], t[2], t[1], t[0]], col("+y"), joint, mat)
        if "Z" in show:
            self.poly([b[3], b[2], t[2], t[3]], col("+z"), joint, mat)
        if "z" in show:
            self.poly([b[1], b[0], t[0], t[1]], col("-z"), joint, mat)
        if "X" in show:
            self.poly([b[2], b[1], t[1], t[2]], col("+x"), joint, mat)
        if "x" in show:
            self.poly([b[0], b[3], t[3], t[0]], col("-x"), joint, mat)

    def tube(self, p0, p1, r0, r1, color, joint=0, mat="cloth", sides=6, caps=True,
             phase=0.0, scale_u=1.0, smooth=None):
        """Prism from p0 to p1 with radii r0, r1 (scale_u stretches one axis).
        Round tubes (6+ sides) are tessellated for their size and shaded smooth (caps stay flat);
        smooth=False keeps the facets."""
        if FAR > 0.0:
            wide, long_ = 2 * max(r0, r1) * max(scale_u, 1.0), float(np.linalg.norm(v3(p1) - v3(p0)))
            if wide < FAR or (wide < 4 * FAR and long_ < FAR * 1.01):
                return
        if smooth is None:
            smooth = sides >= DETAIL["min_round"]
        if smooth:  # a faceted tube keeps exactly the sides it asked for (an octagon stays an octagon)
            sides = round_sides(sides, max(r0, r1) * max(scale_u, 1.0))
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
               colors_fn=None, smooth=True):
        c = v3(center)
        rx, ry, rz = radii if hasattr(radii, "__len__") else (radii, radii, radii)
        if FAR > 0.0 and 2 * max(rx, ry, rz) < FAR * 1.5:
            return
        if FAR > 0.0 and max(rx, ry, rz) < FAR * 3:
            rings, segs = 2, 4
        if segs >= DETAIL["min_round"]:
            segs = round_sides(segs, max(rx, rz))
            rings = max(rings, _arc_steps(rings, max(rx, ry, rz), math.pi), segs // 2 - 2) if FAR <= 0.0 \
                else max(2, segs // 2)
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

    def cone(self, base, tip, r, color, joint=0, mat="cloth", sides=6, smooth=None):
        if FAR > 0.0 and (2 * r < FAR or float(np.linalg.norm(v3(tip) - v3(base))) < FAR):
            return
        if smooth is None:
            smooth = sides >= DETAIL["min_round"]
        if smooth:
            sides = round_sides(sides, r)
        base, tip = v3(base), v3(tip)
        u, w, a = basis_from_axis(tip - base)
        L = float(np.linalg.norm(tip - base))
        dirs = [u * math.cos(2 * math.pi * i / sides) + w * math.sin(2 * math.pi * i / sides) for i in range(sides)]
        ring = [base + d * r for d in dirs]
        for i in range(sides):
            j = (i + 1) % sides
            if smooth:
                nrm = lambda d: normalize(d * L + a * r)
                mid = normalize(dirs[i] + dirs[j])
                self.tri(ring[i], ring[j], tip, color, joint, mat,
                         normals=(nrm(dirs[i]), nrm(dirs[j]), nrm(mid)))
            else:
                self.tri(ring[i], ring[j], tip, color, joint, mat)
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
             colors=None, rounded=True):
        """Box with bevelled edges, which catch the light like real edges do.
        rounded=True shades the bevels as round fillets (their normals turn from one face to the
        next) while the faces stay flat; rounded=False leaves hard chamfers.
        colors: optional dict face->color for the six main faces (+x,-x,+y,-y,+z,-z); the
        bevels take the colour of `color`."""
        if FAR > 0.0:
            self.box(center, size, color, joint, mat, rot, taper, colors)
            return
        c = v3(center)
        hx, hy, hz = [x / 2 for x in size]
        bv = min(bevel, hx * 0.9, hy * 0.9, hz * 0.9)
        R = np.eye(3) if rot is None else np.array(rot)
        tx, tz = taper

        def P(x, y, z):  # local point -> tapered, rotated, placed
            f = (y + hy) / (2 * hy) if hy > 0 else 0.0
            return R @ v3(x * (1 + (tx - 1) * f), y, z * (1 + (tz - 1) * f)) + c

        col = lambda f: (colors or {}).get(f, color)
        face_n = {}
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
                fn = np.cross(pts[1] - pts[0], pts[2] - pts[0]) + np.cross(pts[2] - pts[0], pts[3] - pts[0])
                fn = normalize(fn) if np.linalg.norm(fn) > 1e-12 else normalize(out(*d))
                face_n[(ax, sg)] = fn if np.dot(fn, out(*d)) >= 0 else -fn
                self._oriented(pts, out(*d), col(("+" if sg > 0 else "-") + key), joint, mat)
        if bv <= 1e-6:
            return
        # a vertex V[(sx, sy, sz, k)] lies on the main face of axis k: as a fillet it takes that normal
        vnorm = (lambda key: face_n[(key[3], key[key[3]])]) if rounded else (lambda key: None)
        # edge chamfers
        for ax in range(3):  # edge runs along axis `ax`
            o = [i for i in range(3) if i != ax]
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    keys = []
                    for sa in (-1, 1):
                        sgn = [0, 0, 0]
                        sgn[ax] = sa
                        sgn[o[0]] = s1
                        sgn[o[1]] = s2
                        keys.append((sgn[0], sgn[1], sgn[2], o[0]))
                    for sa in (1, -1):
                        sgn = [0, 0, 0]
                        sgn[ax] = sa
                        sgn[o[0]] = s1
                        sgn[o[1]] = s2
                        keys.append((sgn[0], sgn[1], sgn[2], o[1]))
                    d = [0, 0, 0]
                    d[o[0]] = s1
                    d[o[1]] = s2
                    self._oriented([V[k] for k in keys], out(*d), color, joint, mat,
                                   normals=[vnorm(k) for k in keys] if rounded else None)
        # corner triangles
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    keys = [(sx, sy, sz, 0), (sx, sy, sz, 1), (sx, sy, sz, 2)]
                    self._oriented([V[k] for k in keys], out(sx, sy, sz), color, joint, mat,
                                   normals=[vnorm(k) for k in keys] if rounded else None)

    def lathe(self, base, axis, profile, color, joint=0, mat="cloth", sides=10, smooth=True,
              caps=True, phase=0.0, crease=50.0, colors=None):
        """Surface of revolution around `axis` through `base`. profile: [(radius, height), ...]
        along the axis. Smooth shading except at creases sharper than `crease` degrees.
        colors: optional list with one colour per profile segment."""
        if FAR > 0.0:
            if 2 * max(r for r, _ in profile) < FAR:
                return
            keep = far_line(profile, FAR * 0.5)
            profile, colors = [profile[i] for i in keep], far_colors(colors, keep)
        if smooth:  # faceted lathes keep their exact side count
            sides = round_sides(sides, max(r for r, _ in profile))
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
        rings = _arc_steps(rings, max(r0, r1), math.pi / 2)
        prof = []
        for i in range(rings + 1):  # bottom cap, pole to equator
            t = math.pi / 2 * i / rings
            prof.append((r0 * math.sin(t), -r0 * math.cos(t)))
        for i in range(rings + 1):  # top cap, equator to pole
            t = math.pi / 2 * i / rings
            prof.append((r1 * math.cos(t), L + r1 * math.sin(t)))
        self.lathe(p0, p1 - p0, prof, color, joint, mat, sides=sides, smooth=True, caps=False,
                   phase=phase, crease=89.0)

    def loft(self, sections, color, joint=0, mat="cloth", sides=12, caps="flat", side=(1, 0, 0),
             colors=None, smooth=True, cap_depth=None, subdiv="auto"):
        """Organic tube through a list of cross-sections - torsos, limbs with muscle, boots, stocks.

        sections: [(center, rx, rz) or (center, rx, rz, power), ...] along a path. Each ring is a
        superellipse perpendicular to the path: power 2 = ellipse, 3-5 = rounded rectangle, large
        = box. rx lies along `side` (made perpendicular to the path), rz across it.
        caps: "flat", "round" (domed ends), None (open), or a pair like ("round", "flat").
        colors: optional list with one colour per segment between sections.
        joint: int or callable(position) -> int, e.g. to split a torso between hips and chest.
        Normals come from the surface itself, so every shape shades smooth. The path and radii are
        spline-interpolated between the given sections (subdiv: extra rings per span, or "auto")."""
        secs = []
        for sct in sections:
            c, rx, rz = v3(sct[0]), float(sct[1]), float(sct[2])
            secs.append((c, rx, rz, float(sct[3]) if len(sct) > 3 else 2.0))
        n = len(secs)
        if n < 2:
            return
        if colors:
            colors = list(colors)
        if FAR > 0.0:
            if 2 * max(max(s_[1], s_[2]) for s_ in secs) < FAR:
                return
            keep = far_line([(*s_[0], s_[1], s_[2]) for s_ in secs], FAR * 0.5)
            secs, colors, subdiv = [secs[i] for i in keep], far_colors(colors, keep), 0
            n = len(secs)
        if n > 2 and subdiv != 0:
            secs, colors = _loft_refine(secs, colors, subdiv)
            n = len(secs)
        sides = round_sides(sides, max(max(s_[1], s_[2]) for s_ in secs))
        cs = [s_[0] for s_ in secs]
        tang = []
        for i in range(n):
            d = cs[min(i + 1, n - 1)] - cs[max(i - 1, 0)]
            tang.append(normalize(d) if np.linalg.norm(d) > 1e-9 else v3(0, 1, 0))
        sd = v3(side)
        cap0, cap1 = (caps, caps) if not isinstance(caps, (tuple, list)) else caps
        cols = list(colors) if colors else [color] * (n - 1)

        def frame(t):
            x = sd - t * np.dot(sd, t)
            if np.linalg.norm(x) < 1e-6:
                alt = v3(0, 0, 1) if abs(t[2]) < 0.9 else v3(1, 0, 0)
                x = alt - t * np.dot(alt, t)
            x = normalize(x)
            return x, np.cross(t, x)

        def ring(c, t, rx, rz, pw):
            x, z = frame(t)
            pts = []
            for j in range(sides):
                th = 2 * math.pi * j / sides
                cth, sth = math.cos(th), math.sin(th)
                e = 2.0 / pw
                cx = math.copysign(abs(cth) ** e, cth)
                sz = math.copysign(abs(sth) ** e, sth)
                pts.append(c + x * rx * cx + z * rz * sz)
            return pts

        rows = [ring(c, t, rx, rz, pw) for (c, rx, rz, pw), t in zip(secs, tang)]
        seg_col = list(cols)
        poles = [None, None]
        # domed ends: extra shrinking rings past the end sections
        for end, cap in ((0, cap0), (1, cap1)):
            if cap != "round":
                continue
            c, rx, rz, pw = secs[0] if end == 0 else secs[-1]
            t = tang[0] if end == 0 else tang[-1]
            dirn = -t if end == 0 else t
            depth = cap_depth if cap_depth is not None else min(rx, rz) * 0.9
            k = max(3, _arc_steps(3, min(rx, rz), math.pi / 2)) if FAR <= 0.0 else 2
            extra = []
            for m in range(1, k):
                ph = math.pi / 2 * m / k
                extra.append(ring(c + dirn * depth * math.sin(ph), t, rx * math.cos(ph), rz * math.cos(ph), pw))
            pole = c + dirn * depth
            extra.append([pole] * sides)
            if end == 0:
                rows = list(reversed(extra)) + rows
                seg_col = [seg_col[0]] * k + seg_col
                poles[0] = -t
            else:
                rows = rows + extra
                seg_col = seg_col + [seg_col[-1]] * k
                poles[1] = t
        nr = len(rows)
        centers = [np.mean(r, axis=0) for r in rows]
        # surface normals from neighbouring points (around x along), pointing away from the axis
        nrm = []
        for i in range(nr):
            row_n = []
            for j in range(sides):
                if (i == 0 and poles[0] is not None) or (i == nr - 1 and poles[1] is not None):
                    row_n.append(poles[0] if i == 0 else poles[1])
                    continue
                du = rows[i][(j + 1) % sides] - rows[i][(j - 1) % sides]
                dv = rows[min(i + 1, nr - 1)][j] - rows[max(i - 1, 0)][j]
                nn = np.cross(du, dv)
                if np.linalg.norm(nn) < 1e-12:
                    nn = rows[i][j] - centers[i]
                nn = normalize(nn)
                if np.dot(nn, rows[i][j] - centers[i]) < 0:
                    nn = -nn
                row_n.append(nn)
            nrm.append(row_n)
        for i in range(nr - 1):
            col = seg_col[min(i, len(seg_col) - 1)]
            for j in range(sides):
                k = (j + 1) % sides
                pts = [rows[i][j], rows[i][k], rows[i + 1][k], rows[i + 1][j]]
                nq = [nrm[i][j], nrm[i][k], nrm[i + 1][k], nrm[i + 1][j]]
                outward = nq[0] + nq[1] + nq[2] + nq[3]
                if smooth:
                    # split so a collapsed (pole) edge leaves one clean triangle
                    if np.linalg.norm(pts[0] - pts[1]) < 1e-9:
                        self._oriented([pts[0], pts[2], pts[3]], outward, col, joint, mat, normals=[nq[0], nq[2], nq[3]])
                    elif np.linalg.norm(pts[2] - pts[3]) < 1e-9:
                        self._oriented([pts[0], pts[1], pts[2]], outward, col, joint, mat, normals=[nq[0], nq[1], nq[2]])
                    else:
                        self._oriented(pts, outward, col, joint, mat, normals=nq)
                else:
                    self._oriented(pts, outward, col, joint, mat)
        if cap0 == "flat":
            self._oriented(rows[0], -tang[0], cols[0], joint, mat)
        if cap1 == "flat":
            self._oriented(rows[-1], tang[-1], cols[-1], joint, mat)

    def quad_textured(self, corners, uvs, joint=0, mat="flag", double=True):
        a, b, c, d = [v3(p) for p in corners]
        self.poly([a, b, c, d], None, joint, mat, uvs=list(uvs))
        if double:
            self.poly([d, c, b, a], None, joint, mat, uvs=list(reversed(uvs)))

    # -- export arrays --------------------------------------------------------
    def arrays(self):
        """{material: (positions, normals, uvs, bone)}, three rows per triangle: the single triangles
        first, then the meshes added whole."""
        out = {}
        for mat in list(self.mats) + [m for m in self.chunks if m not in self.mats]:
            m = self.mats[mat] if mat in self.mats else {"pos": []}
            parts = []
            if m["pos"]:
                parts.append((np.array(m["pos"], np.float32), np.array(m["nrm"], np.float32),
                              np.array(m["uv"], np.float32), np.array(m["jnt"], np.int32)))
            parts += [(c["pos"], c["nrm"], c["uv"], c["jnt"]) for c in self.chunks.get(mat, ())]
            if parts:
                out[mat] = tuple(np.concatenate(x) for x in zip(*parts)) if len(parts) > 1 else parts[0]
        return out

    def _chunk_rows(self, mat):
        """(first row, chunk) of the meshes added whole, in the order of arrays()."""
        o = len(self.mats[mat]["pos"]) if mat in self.mats else 0
        for c in self.chunks.get(mat, ()):
            yield o, c
            o += len(c["pos"])

    def smooth_weights(self, mat, joints, weights):
        """Puts the weights of the meshes added whole over those worked out for the single triangles."""
        for o, c in self._chunk_rows(mat):
            joints[o:o + len(c["pos"])] = c["joints"]
            weights[o:o + len(c["pos"])] = c["weights"]
        return joints, weights

    def classes(self, mat, n):
        """Material class given with a mesh per vertex, -1 where the palette decides."""
        out = np.full(n, -1, np.int32)
        for o, c in self._chunk_rows(mat):
            out[o:o + len(c["pos"])] = c["cls"]
        return out

    def cloth_uv(self, mat, n):
        """Place in the fold textures per vertex, (0, 0) where there are none."""
        out = np.zeros((n, 2), np.float32)
        for o, c in self._chunk_rows(mat):
            if c["cuv"] is not None:
                out[o:o + len(c["pos"])] = c["cuv"]
        return out

    def edge_light(self, mat, n):
        """How much of the edge light a vertex takes (1: all of it; loose cloth less, tailor.Tailor.grid)."""
        out = np.ones(n, np.float32)
        for o, c in self._chunk_rows(mat):
            if "rim" in c:
                out[o:o + len(c["pos"])] = c["rim"]
        return out

    def blend_shapes(self, mat, n):
        """{name: (position offsets, normal offsets)} over all rows of a material."""
        out = {}
        for o, c in self._chunk_rows(mat):
            for name, (dp, dn) in c["shapes"].items():
                a, b = out.setdefault(name, (np.zeros((n, 3), np.float32), np.zeros((n, 3), np.float32)))
                a[o:o + len(dp)], b[o:o + len(dn)] = dp, dn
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
    "glass": dict(metal=0.0, rough=0.12),   # bottles (tools/gen_pickups.py)
    "wash": dict(metal=0.0, rough=0.9),     # washing on a line (tools/gen_street.py): moves in the wind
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
    def sparse_vec3(self, arr):
        """A float VEC3 accessor that only stores the rows that are not zero (blend shape offsets)."""
        arr = np.ascontiguousarray(arr, np.float32)
        nz = np.nonzero(np.abs(arr).max(1) > 1e-7)[0]
        if len(nz) == 0:
            nz = np.array([0])
        acc = {"componentType": FLOAT, "count": len(arr), "type": "VEC3",
               "min": [float(x) for x in arr.min(0)], "max": [float(x) for x in arr.max(0)],
               "sparse": {"count": len(nz),
                          "indices": {"bufferView": self._view(nz.astype(np.uint32).tobytes()), "componentType": UINT},
                          "values": {"bufferView": self._view(arr[nz].tobytes())}}}
        self.j["accessors"].append(acc)
        return len(self.j["accessors"]) - 1

    def mesh(self, name, geo, textures=None, skinned=False, skin_fn=None, extra=None, only=None, shapes=None,
             opaque=()):
        """textures: dict material_name -> png bytes for textured materials.
        skin_fn(mat, pos, jnt) -> (joints[N,4], weights[N,4]) replaces rigid one-bone skinning.
        extra: dict material_name -> {attribute: (N, k) float array} of more vertex attributes, in the
        order of geo.arrays() (COLOR_0 is stored as normalised bytes, anything else as floats).
        only: write just these materials. shapes: {material: {name: (position, normal offsets)}} blend
        shapes, the same names for every material. opaque: textured materials without cut-outs."""
        textures = textures or {}
        extra = extra or {}
        prims = []
        names = sorted({n for m in (shapes or {}).values() for n in m})
        for mat, (pos, nrm, uv, jnt) in geo.arrays().items():
            if only is not None and mat not in only:
                continue
            more = extra.get(mat, {})
            if skinned:
                if skin_fn is not None:
                    joints, weights = skin_fn(mat, pos, jnt)
                else:
                    joints = np.zeros((len(pos), 4), np.uint8)
                    joints[:, 0] = jnt
                    weights = np.zeros((len(pos), 4), np.float32)
                    weights[:, 0] = 1.0
            # weld vertices that are identical in every attribute: smaller files, and smooth
            # surfaces become connected meshes that Godot's LOD generator can simplify
            cols = [np.round(pos * 1e5), np.round(nrm * 1e4), np.round(uv * 1e6)]
            if skinned:
                cols += [joints.astype(np.float64), np.round(weights * 1e4)]
            cols += [np.round(np.asarray(more[k], np.float64) * 1e4) for k in sorted(more)]
            sh = (shapes or {}).get(mat, {})
            cols += [np.round(sh[k][0] * 1e5) for k in sorted(sh)]
            key = np.ascontiguousarray(np.concatenate(cols, axis=1).astype(np.int64))
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            inv = np.asarray(inv).reshape(-1)
            pos, nrm, uv = pos[first], nrm[first], uv[first]
            idx = inv.astype(np.uint32)
            attrs = {
                "POSITION": self.accessor(pos, FLOAT, "VEC3", ARRAY_BUFFER, minmax=True),
                "NORMAL": self.accessor(nrm, FLOAT, "VEC3", ARRAY_BUFFER),
                "TEXCOORD_0": self.accessor(uv, FLOAT, "VEC2", ARRAY_BUFFER),
            }
            for k in sorted(more):
                a = np.asarray(more[k])[first]
                if k.startswith("COLOR_"):
                    acc = self.accessor(np.ascontiguousarray(np.round(np.clip(a, 0, 1) * 255), np.uint8), UBYTE,
                                        "VEC4" if a.shape[1] == 4 else "VEC3", ARRAY_BUFFER)
                    self.j["accessors"][acc]["normalized"] = True
                else:
                    acc = self.accessor(np.ascontiguousarray(a, np.float32), FLOAT, ("SCALAR", "VEC2", "VEC3",
                                                                                      "VEC4")[a.shape[1] - 1],
                                        ARRAY_BUFFER)
                attrs[k] = acc
            if skinned:
                attrs["JOINTS_0"] = self.accessor(np.ascontiguousarray(joints[first], np.uint8), UBYTE, "VEC4",
                                                  ARRAY_BUFFER)
                attrs["WEIGHTS_0"] = self.accessor(np.round(np.clip(weights[first], 0, 1) * 65535).astype(np.uint16),
                                                   USHORT, "VEC4", ARRAY_BUFFER)
                self.j["accessors"][attrs["WEIGHTS_0"]]["normalized"] = True
            if mat in textures:
                solid = mat in opaque
                mi = self.material(mat, png=textures[mat], double=not solid, alpha=not solid)
            else:
                mi = self.material(mat)
            prims.append({"attributes": attrs,
                          "indices": self.accessor(idx.astype(np.uint16), USHORT, "SCALAR", ELEMENT_ARRAY_BUFFER)
                          if len(first) < 65535 else self.accessor(idx, UINT, "SCALAR", ELEMENT_ARRAY_BUFFER),
                          "material": mi})
            if names:
                zero = np.zeros((len(first), 3), np.float32)
                prims[-1]["targets"] = [{"POSITION": self.sparse_vec3(sh[n][0][first] if n in sh else zero),
                                         "NORMAL": self.sparse_vec3(sh[n][1][first] if n in sh else zero)}
                                        for n in names]
        self.j["meshes"].append({"name": name, "primitives": prims})
        if names:
            self.j["meshes"][-1]["extras"] = {"targetNames": names}
            self.j["meshes"][-1]["weights"] = [0.0] * len(names)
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
        self.sparse = False  # True: a channel gets a key only where a key names it (nothing carried forward)
        self.tail = 0.0  # seconds the clip runs on after `length`, while the player may already do something else
        self.ends = None  # set on export: the length without the tail (what the game goes by)

    def with_tail(self):
        """Counts the tail to the clip (once): from then on `length` is all of it and `ends` what the game goes by."""
        if self.ends is None:
            self.ends = self.length
            self.length += self.tail
        return self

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
                elif self.sparse and len(tr):
                    continue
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


SPECIAL_TRACKS = ("weapon@aim", "ikL", "ikL@pole", "weaponL@aim", "openL", "openR", "shield@aim", "shield@at", "shield@pole")
# "scale:<bone>" tracks (value (s, -, -)) key a uniform scale on that bone, e.g. to show an item in a hand.
# "shield@at" / "shield@aim": a shield (bone "shield_L", child of the left hand, modelled standing upright with its face
# to +Z and its upright grip through the bone) is held at a place measured from the left shoulder, x to the left, y up,
# z forward as the hips face, in metres of the mannequin; the aim (yaw, pitch, roll) turns its face like weapon@aim.


HAND_BEND = math.radians(42.0)    # how far a hand leans over towards what it holds
HAND_TWIST = math.radians(125.0)  # and how far the forearm turns with it


def _rot(axis, ang):
    x, y, z = normalize(v3(axis))
    c, s = math.cos(ang), math.sin(ang)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def _hand_on(f, shaft, base):
    """Rotation of a hand that grips a shaft (its own Z axis lies along it, its fingers point down -Y) at
    the end of a forearm pointing along f; base: the hand's rotation if it just followed the forearm.
    The hand stays in line with the forearm as far as the shaft allows. Returns (rotation, twist)."""
    a = normalize(shaft)
    sn = float(np.dot(f, a))
    d = f - a * sn
    if np.linalg.norm(d) < 0.05:  # the shaft runs along the arm
        d = -base[:, 1] - a * float(np.dot(-base[:, 1], a))
    d = normalize(d)
    # d leans away from f by asin(sn): only so far
    lean = math.asin(max(-1.0, min(1.0, sn)))
    if abs(lean) > HAND_BEND:
        q = normalize(np.cross(f, a))
        d = _rot(q, math.copysign(abs(lean) - HAND_BEND, lean)) @ d
        z = normalize(a - d * float(np.dot(a, d)))
    else:
        z = a
    y = -d
    R = np.column_stack([np.cross(y, z), y, z])
    # the turn about the forearm between the two
    e = align(d, f) @ R
    rel = base.T @ e
    tw = math.atan2(rel[0, 2] - rel[2, 0], rel[0, 0] + rel[2, 2])
    return R, tw


def _set_hand(skel, local, G, side, R, tw):
    """Turns the hand of `side` to the global rotation R; half of the turn about the forearm goes into the
    forearm, as in life, so no wrist is wrung out."""
    fa, hd = f"forearm_{side}", f"hand_{side}"
    rest = normalize(skel.gpos[hd] - skel.gpos[fa])
    if abs(tw) > HAND_TWIST:  # past what an arm can do the grip slips
        f = G[fa] @ rest
        R = _rot(f, -math.copysign(abs(tw) - HAND_TWIST, tw) * (-1.0 if rest[1] < 0 else 1.0)) @ R
        tw = math.copysign(HAND_TWIST, tw)
    half = _rot(rest, -0.5 * tw if rest[1] < 0 else 0.5 * tw)
    local[fa] = local[fa] @ half
    G[fa] = G[fa] @ half
    local[hd] = G[fa].T @ R
    G[hd] = R
    return R


def _hold(skel, local, G, side, Gw, bone="weapon"):
    """The hand that carries a weapon turns with it. Where that is more than a wrist can do, the weapon turns back with the
    hand - unless the skeleton says `aims`: then the hand slips on the grip and the weapon points where it was told to."""
    fa, hd = f"forearm_{side}", f"hand_{side}"
    rest = normalize(skel.gpos[hd] - skel.gpos[fa])
    R, tw = _hand_on(G[fa] @ rest, Gw[:, 2], G[fa])
    real = _set_hand(skel, local, G, side, R, tw)
    local[bone] = (real if getattr(skel, "aims", False) else R).T @ Gw


def _bring(skel, local, G, P, move):
    """Moves the right hand (and the weapon in it) by `move`, the elbow staying where it points."""
    ua, fa, hd = "upperarm_R", "forearm_R", "hand_R"
    S, E, W = P[ua], P[fa], P[hd]
    l1, l2 = float(np.linalg.norm(E - S)), float(np.linalg.norm(W - E))
    Gw = G["weapon"].copy()
    d_vec = W + move - S
    d = min(max(float(np.linalg.norm(d_vec)), abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    n = normalize(d_vec)
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    out = E - S
    out = out - n * float(np.dot(out, n))
    out = normalize(out) if np.linalg.norm(out) > 1e-4 else normalize(np.cross(n, v3(0, 0, 1)))
    E2, W2 = S + n * a + out * h, S + n * d
    Gua = align(E - S, E2 - S) @ G[ua]
    Gfa = align(W - E, W2 - E2) @ G[fa]
    local[ua] = G[skel.parent[ua]].T @ Gua
    local[fa] = Gua.T @ Gfa
    Gh = Gfa @ local[hd]
    local["weapon"] = Gh.T @ Gw


def _reach(skel, local, G, S, target, shaft, w, pole, hips_aim, probe=False, ways=(1.0, -1.0)):
    """The left hand takes hold of a shaft at `target`: the arm is solved for the wrist, the hand closes
    round the shaft. probe: only say how the wrist would have to move to be in reach (None: it is).
    ways: which way round it may hold on (1: the thumb towards the shaft's end); skel.ways says it for all of a
    figure's moves, so that the hand never changes its grip halfway through one."""
    ua, fa, hd = "upperarm_L", "forearm_L", "hand_L"
    l1 = float(np.linalg.norm(skel.gpos[fa] - skel.gpos[ua]))
    l2 = float(np.linalg.norm(skel.gpos[hd] - skel.gpos[fa]))
    g = getattr(skel, "grip", 0.09)
    rest_ua = normalize(skel.gpos[fa] - skel.gpos[ua])
    rest_fa = normalize(skel.gpos[hd] - skel.gpos[fa])
    ways = getattr(skel, "ways", None) or ways
    pole_dir = v3(0.7, -1.0, -0.4) if pole is None or not np.any(pole) else v3(pole)
    pole_dir = hips_aim @ pole_dir
    Gp = G[skel.parent[ua]]
    f = normalize(target - S)
    Gfa = align(rest_fa, f)
    for _ in range(5):
        base = Gfa
        best = None
        for sg in ways:
            R, tw = _hand_on(f, shaft * sg, base)
            if best is None or abs(tw) < abs(best[1]) - 0.35:
                best = (R, tw)
        R, tw = best
        W = target + R[:, 1] * g
        d_vec = W - S
        d = min(max(float(np.linalg.norm(d_vec)), abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
        n = normalize(d_vec)
        a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        perp = normalize(pole_dir - n * np.dot(pole_dir, n))
        E = S + n * a + perp * h
        T = S + n * d
        Gua = align(rest_ua, E - S)
        Gfa = Gua @ align(rest_fa, Gua.T @ (T - E))
        f = normalize(T - E)
    if probe:
        far = float(np.linalg.norm(W - S)) - (l1 + l2) * 0.975
        return normalize(S - W) * far if far > 1e-3 else None
    want = {ua: Gp.T @ Gua, fa: Gua.T @ Gfa}
    L2 = dict(local)
    L2.update(want)
    G2 = dict(G)
    G2[ua], G2[fa] = Gua, Gfa
    _set_hand(skel, L2, G2, "L", R, tw)
    for bone in (ua, fa, hd):
        local[bone] = quat_to_mat(slerp(mat_to_quat(local[bone]), mat_to_quat(L2[bone]), w))


def _slide(skel, local, G, S, grip, shaft, dist, w, pole, hips_aim):
    """Where along a shaft the left hand takes hold: at `dist` from the right hand if it can reach that far, else
    it slides towards the right hand (down to skel.slide), as the upper hand does when a hammer goes up."""
    lo = getattr(skel, "slide", None)
    if not lo or abs(dist) <= lo:
        return dist
    sg = 1.0 if dist > 0 else -1.0

    def short(q):
        e = _reach(skel, local, G, S, grip + shaft * (q * sg), shaft, w, pole, hips_aim, probe=True)
        return 0.0 if e is None else float(np.linalg.norm(e))
    far = short(abs(dist))
    if far == 0.0:
        return dist
    qs = np.linspace(abs(dist), lo, 9)[1:]
    es = [short(q) for q in qs]
    ok = next((i for i, e in enumerate(es) if e == 0.0), None)
    if ok is None:  # out of reach everywhere: at the nearest place
        i = int(np.argmin(es))
        return sg * float(qs[i])
    a, b = float(qs[ok]), float(qs[ok - 1]) if ok else abs(dist)   # a: in reach, b: not
    for _ in range(6):
        m = (a + b) / 2
        a, b = (m, b) if short(m) == 0.0 else (a, m)
    return sg * a


def open_hands(skel, tracks, local, t, times=None):
    """Sets the finger bones (People._finger_bones): 0 closed round a grip .. 1 flat. The tracks "openL" and
    "openR" say how far; without one the left hand closes as it takes hold of a weapon ("ikL") and hangs
    half open otherwise."""
    for S, (a, b, v) in getattr(skel, "open", {}).items():
        at = lambda c: Anim.sample(tracks[c], times.get(c, t) if times else t)
        if f"open{S}" in tracks:
            o = float(at(f"open{S}")[0])
        else:
            w = min(1.0, max(0.0, float(at("ikL")[0]))) if S == "L" and "ikL" in tracks else (0.0 if S == "L" else 1.0)
            o = 0.62 * (1.0 - w)
        ang = float(np.linalg.norm(v))
        local[f"fingers_{S}"] = rot_z(a * o)
        local[f"fingertips_{S}"] = rot_z(b * min(1.0, o * 0.92))
        local[f"thumb_{S}"] = _rot(v / max(ang, 1e-9), ang * min(1.0, o * 1.15)) if ang > 1e-6 else np.eye(3)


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
    real = getattr(skel, "real_hands", False)  # fingers that close round a grip: they follow what they hold
    if real and "weapon" in skel.parent:
        _hold(skel, local, G, "R", G["weapon"])
        G, P = globals_()
    if real and "weapon_L" in skel.parent and "weaponL@aim" in eul:
        _hold(skel, local, G, "L", G["weapon_L"], "weapon_L")
        G, P = globals_()
    if "shield@at" in eul and "shield_L" in skel.parent:
        y, x, z = eul["shield@aim"] if "shield@aim" in eul else (0.0, 0.0, 0.0)
        Gs = hips_aim @ euler_deg(x, y, z)
        S = P["upperarm_L"]
        size = float(skel.gpos["foot_L"][1]) / 0.10
        pole = eul.get("shield@pole", None)
        _reach(skel, local, G, S, S + hips_aim @ (eul["shield@at"] * size), Gs[:, 1], 1.0,
               v3(1.0, -0.9, -0.1) if pole is None or not np.any(pole) else pole, hips_aim, ways=(1.0,))   # thumb up
        G, P = globals_()
        local["shield_L"] = G["hand_L"].T @ Gs
    if "ikL" in eul and eul["ikL"][0] > 0.01 and "hand_L" in skel.parent:
        w, dist, out = eul["ikL"]
        w = min(1.0, w)
        target = P["weapon"] + G["weapon"] @ v3(0, 0, dist)
        S = P["upperarm_L"]
        if real:
            pole = eul.get("ikL@pole", None)
            dist = _slide(skel, local, G, S, P["weapon"], G["weapon"][:, 2], dist, w, pole, hips_aim)
            target = P["weapon"] + G["weapon"] @ v3(0, 0, dist)
            for _ in range(3):  # out of reach: the right hand brings the weapon closer
                short = _reach(skel, local, G, S, target, G["weapon"][:, 2], w, pole, hips_aim, probe=True)
                if short is None:
                    break
                _bring(skel, local, G, P, short * w)
                G, P = globals_()
                _hold(skel, local, G, "R", G["weapon"])
                G, P = globals_()
                target = P["weapon"] + G["weapon"] @ v3(0, 0, dist)
            _reach(skel, local, G, S, target, G["weapon"][:, 2], w, pole, hips_aim)
            return local, root_off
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
    "weapon": 1.0, "weapon_L": 1.0, "shield_L": 1.0, "scarf_1": 0.75, "scarf_2": 1.0,
}
DOG_PHASE = {"neck": 0.35, "head": 0.6, "jaw": 0.8, "tail_1": 0.4, "tail_2": 0.75,
             "horse_neck": 0.3, "horse_head": 0.55}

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
    loose = cloth_anim.bones(skel) if getattr(skel, "real_hands", False) else ()  # those are simulated
    bones = [b for b in skel.names if b in SPRINGS and skel.parent[b] and b not in loose]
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


HULL_BONES = {"hips", "spine", "chest", "neck", "head"} | {f"{b}_{s}" for b in ("upperarm", "forearm", "hand", "thigh", "shin", "foot") for s in "LR"}
HULL_REACH = {"head": ((0.0, 0.10, 0.01), 0.150), "hips": ((0.0, 0.0, 0.0), 0.225), "thigh_L": ((0.0, -0.20, 0.0), 0.30), "thigh_R": ((0.0, -0.20, 0.0), 0.30)}


def hull(skel, geo, dirs=60):
    """The outermost points of the body and its kit, bone by bone (what a fallen body lies on): {bone: points seen from it}. Nobody lies propped
    up on the brim of a cap or on a scabbard: they give way (HULL_REACH: middle and radius of what counts, for a figure of 1.85 m)."""
    arrs = geo.arrays()
    pos = np.concatenate([a[0] for a in arrs.values()]).astype(np.float64)
    jnt = np.concatenate([a[3] for a in arrs.values()])
    k = float(skel.gpos["head"][1]) / 1.57 if "head" in skel.gpos else 1.0
    q = np.arange(dirs) + 0.5
    y, a = 1 - 2 * q / dirs, q * math.pi * (1 + 5 ** 0.5)
    D = np.stack([np.cos(a) * np.sqrt(1 - y * y), y, np.sin(a) * np.sqrt(1 - y * y)], 1)
    out = {}
    skel.reach = {}                         # how far what is in the hands goes along its own axis: {bone: (behind the fist, ahead of it)}
    for ji, b in enumerate(skel.names):
        if b in ("weapon", "weapon_L") and (jnt == ji).any():
            z = pos[jnt == ji][:, 2] - skel.gpos[b][2]
            skel.reach[b] = float(z.min()), float(z.max())
        if b not in HULL_BONES:
            continue
        m = jnt == ji
        if m.sum() > 3:
            p = pos[m] - skel.gpos[b]
            if b in HULL_REACH:
                mid, r = HULL_REACH[b]
                near = np.linalg.norm(p - np.array(mid) * k, axis=1) < r * k
                if near.sum() > 3:
                    p = p[near]
            out[b] = p[np.unique((p @ D.T).argmax(0))]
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
    if an.loop and hasattr(loco, "legs_at") and "thigh_L" in skel.parent:
        import footwork
        return footwork.run(skel, frames, an, loco, feet)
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


# --- soft skinning -----------------------------------------------------------------------------
# Rigid one-bone skinning makes knees and elbows fold like two pipes. Near each limb joint the
# vertices are shared between the two bones instead (at most half and half right at the joint),
# so the surface bends in a curve. The blend zone grows with the bones' length and only reaches
# as far out as the limb is thick, measured from its own vertices, so a pouch or a coat skirt
# beside the joint keeps to its bone.
SOFT_CHILDREN = ("spine", "chest", "neck", "upperarm", "forearm", "hand", "thigh", "shin", "foot",
                 "front_upper", "front_lower", "front_paw", "back_upper", "back_lower", "back_paw",
                 "tail_2", "scarf_2", "scarf_3", "scarf_4", "cloth_",
                 "front_pastern", "back_pastern", "horse_hind", "horse_neck", "horse_head")
SOFT_PARENTS = ("hips", "spine", "chest", "neck", "upperarm", "forearm", "thigh", "shin",
                "front_upper", "front_lower", "back_upper", "back_lower", "tail_1", "scarf_1", "scarf_2", "scarf_3", "cloth_",
                "front_pastern", "back_pastern", "horse")


def _soft_pair(parent, child):
    return parent is not None and child.startswith(SOFT_CHILDREN) and parent.startswith(SOFT_PARENTS)


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def soft_skin(skel, pos, jnt, max_share=0.75):
    pos = np.asarray(pos, np.float64)
    jnt = np.asarray(jnt)
    n, nb = len(pos), len(skel.names)
    other = np.zeros((n, nb))
    kids = {b: [c for c in skel.names if skel.parent[c] == b] for b in skel.names}
    for ci, c in enumerate(skel.names):
        p = skel.parent[c]
        if not _soft_pair(p, c):
            continue
        pi = skel.idx(p)
        mc, mp = jnt == ci, jnt == pi
        if not mc.any():
            continue
        K = skel.gpos[c]
        ch = [k for k in kids[c] if _soft_pair(c, k)] or kids[c]
        a = (skel.gpos[ch[0]] - K) if ch else (K - skel.gpos[p])
        L = float(np.linalg.norm(a))
        Lp = float(np.linalg.norm(K - skel.gpos[p]))
        if L < 1e-6:
            continue
        a = a / L
        R = float(np.clip(0.22 * min(L, Lp if Lp > 1e-6 else L), 0.015, 0.08))
        rel = pos - K
        sa = rel @ a
        radial = np.linalg.norm(rel - sa[:, None] * a, axis=1)
        near = mc & (sa > 0.0) & (sa < 2.5 * R)
        if near.sum() < 8:
            near = mc
        r_in = float(np.percentile(radial[near], 80)) * 1.15
        fr = 1.0 - _smoothstep(r_in, r_in * 1.5, radial)
        wc = _smoothstep(-R, R, sa)  # how much this spot belongs to the child
        other[mc, pi] += np.minimum(0.5, 1.0 - wc[mc]) * fr[mc]
        other[mp, ci] += np.minimum(0.5, wc[mp]) * fr[mp]
    tot = other.sum(axis=1)
    scale = np.where(tot > max_share, max_share / np.maximum(tot, 1e-9), 1.0)
    other *= scale[:, None]
    full = other
    full[np.arange(n), jnt] += 1.0 - other.sum(axis=1)
    order = np.argsort(-full, axis=1)[:, :4]
    w = np.take_along_axis(full, order, axis=1)
    w[w < 0.02] = 0.0
    w /= w.sum(axis=1, keepdims=True)
    order = np.where(w > 0.0, order, 0)
    if order.shape[1] < 4:   # fewer than four bones in all (a thrown shield)
        more = ((0, 0), (0, 4 - order.shape[1]))
        order, w = np.pad(order, more), np.pad(w, more)
    return order.astype(np.uint8), w.astype(np.float32)


def _spread(bad, n, loop, wide):
    """The stretches of frames (a, b) over which sudden turns at the steps `bad` are spread, `wide` frames more on
    either side; stretches that touch become one."""
    out = []
    for f in bad:
        a, b = f - wide, f + 1 + wide
        if not loop:
            a, b = max(a, 0), min(b, n - 1)
        if out and a < out[-1][1]:
            out[-1][1] = b
        else:
            out.append([a, b])
    if loop and len(out) > 1 and out[-1][1] - n > out[0][0]:
        out[-1][1] = max(out[-1][1], out.pop(0)[1] + n)
    return [(a, min(b, a + n)) for a, b in out]


def steady_arms(skel, frames, loop, most=70.0):
    """Between two frames every bone is turned the straight way on its own. An arm that rolls over or a fist that turns
    round on its grip from one frame to the next is therefore drawn wrongly in between: its bones go by half each, not
    always the same way round, and for a moment the blade points anywhere. Such turns are spread over a few frames, in one
    direction. What the hand holds stays exactly where it was in every frame."""
    if len(frames) < 4:
        return frames
    out = [(dict(l), o) for l, o in frames]
    n = len(frames) - 1 if loop else len(frames)         # a loop's last frame repeats the first
    Gs = [_globals(skel, l) for l, _ in out[:n]]
    steps = range(n if loop else n - 1)
    touched = False
    for s in "LR":
        ua, fa, hd = f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"
        if hd not in skel.parent:
            continue
        things = [c for c in skel.names if skel.parent[c] == hd and c.startswith(("weapon", "shield"))]
        # the roll of the upper and the lower arm about their own length
        for b, e in ((ua, fa), (fa, hd)):
            rest = normalize(skel.gpos[e] - skel.gpos[b])
            ax = [normalize(G[b] @ rest) for G in Gs]
            roll = np.zeros(n + 1)
            for f in steps:
                g = (f + 1) % n
                R = (align(ax[f], ax[g]) @ Gs[f][b]).T @ Gs[g][b]
                q = mat_to_quat(R)
                d = 2 * math.degrees(math.atan2(float(np.dot(q[:3], rest)), float(q[3])))
                roll[f + 1] = roll[f] + (d + 180.0) % 360.0 - 180.0
            at = lambda i: roll[i % n] + (roll[n] * (i // n) if loop else 0.0)
            new = [at(i) for i in range(n)]
            for wide in (1, 2, 3, 4):
                bad = [f for f in steps if abs((new[(f + 1) % n] + (roll[n] if f + 1 == n else 0.0)) - new[f]) > most]
                if not bad:
                    break
                new = [at(i) for i in range(n)]
                for x, y in _spread(bad if wide == 1 else [f for f in steps if abs(roll[f + 1] - roll[f]) > most], n, loop, wide):
                    for i in range(x + 1, y):
                        new[i % n] = at(x) + (at(y) - at(x)) * (i - x) / (y - x) - (roll[n] * (i // n) if loop else 0.0)
            for f in range(n):
                d = new[f] - roll[f]
                if abs(d) > 0.01:
                    Gs[f][b] = Gs[f][b] @ _rot(rest, math.radians(d))
                    touched = True
        # the hand on its grip
        t = things[0] if things else None
        base = (lambda G: G[t]) if t else (lambda G: G[fa])
        Q0 = [mat_to_quat(base(G).T @ G[hd]) for G in Gs]
        Q = list(Q0)
        gap = lambda a, b: 2 * math.degrees(math.acos(min(1.0, abs(float(np.dot(a, b))))))
        worst = [f for f in steps if gap(Q0[f], Q0[(f + 1) % n]) > most]
        for wide in (1, 2, 3):
            if not [f for f in steps if gap(Q[f], Q[(f + 1) % n]) > most]:
                break
            Q = list(Q0)
            for x, y in _spread(worst, n, loop, wide):
                for i in range(x + 1, y):
                    Q[i % n] = slerp(Q0[x % n], Q0[y % n], (i - x) / (y - x))
        for f in range(n):
            if Q[f] is not Q0[f]:
                Gs[f][hd] = base(Gs[f]) @ quat_to_mat(Q[f])
                touched = True
    if not touched:
        return frames
    for f in range(n):
        local, G = out[f][0], Gs[f]
        was = {h: _globals(skel, local)[h] for h in ("hand_L", "hand_R") if h in skel.parent} if any(c.startswith("at:") for c in local) else {}
        for s in "LR":
            for b in (f"upperarm_{s}", f"forearm_{s}", f"hand_{s}"):
                if b in local:
                    local[b] = G[skel.parent[b]].T @ G[b]
        for c in skel.names:
            if c.startswith(("weapon", "shield")) and skel.parent[c] in ("hand_L", "hand_R"):
                h = skel.parent[c]
                local[c] = G[h].T @ G[c]
                if "at:" + c in local:                          # (a grip that has slid along a haft: seen from the hand as it is turned now)
                    local["at:" + c] = G[h].T @ (was[h] @ np.asarray(local["at:" + c], float))
    if loop:
        out[-1] = (dict(out[0][0]), frames[-1][1])
    return out


def _strays(skel, frames, limit=30.0):
    """Whether a hand is drawn wrong between two frames. The game turns every joint the short way by itself there, and where
    several of them turn far at once the hand ends up somewhere else for a moment."""
    ends = [b for b in ("weapon", "weapon_L", "hand_R", "hand_L") if b in skel.parent]
    G, H = {}, {}
    ang = lambda a, b: np.degrees(np.arccos(np.clip((np.einsum("fij,fij->f", a, b) - 1.0) / 2.0, -1.0, 1.0)))
    for e in ends:
        chain = []
        while e is not None and e not in G:
            chain.append(e)
            e = skel.parent[e]
        for b in reversed(chain):
            R = np.array([f[0].get(b, np.eye(3)) for f in frames], float)
            U, _, V = np.linalg.svd(R[:-1] + R[1:])                       # half way from one frame to the next
            U[:, :, 2] *= np.linalg.det(U @ V)[:, None]
            up = skel.parent[b]
            G[b], H[b] = (R, U @ V) if up is None else (G[up] @ R, H[up] @ (U @ V))
    for b in ends:
        a, e, h = G[b][:-1], G[b][1:], H[b]
        if (np.maximum(ang(a, h), ang(e, h)) - ang(a, e) / 2.0).max() > limit:
            return True
    return False


def _anim_frames(skel, an, phases, feet, solid, fps):
    """_frames_at; twice as many frames where the hands are too quick for `fps`."""
    own = getattr(an, "fps", None)
    out = _frames_at(skel, an, phases, feet, solid, own or fps)
    if own is None and fps <= 30 and getattr(skel, "real_hands", False) and _strays(skel, out[3]):
        out = _frames_at(skel, an, phases, feet, solid, fps * 2)
    return out


def _frames_at(skel, an, phases, feet, solid, fps):
    """One animation worked out frame by frame: (times, names of the scale tracks, {track: scales}, [(local rotations, root
    offset)], speed over the ground)."""
    tracks = an.resolved(list(skel.names) + [s for s in SPECIAL_TRACKS
                                             if s in an.base or any(s in k[1] for k in an.keys)])
    scaled = sorted({k for k in list(an.base) + [k for key in an.keys for k in key[1]]
                     if k.startswith("scale:") and k[6:] in skel.parent})
    if scaled:
        tracks.update(an.resolved(scaled))
    n = max(2, int(round(an.length * fps)) + 1)
    times = np.linspace(0, an.length, n).astype(np.float32)
    if hasattr(an, "solve"):                # keyed by hands and hips (tools/moves.py)
        scales = {**{k: [[float(Anim.sample(tracks[k], float(t))[0])] * 3 for t in times] for k in scaled}, **an.scaled(times)}
        frames = an.solve(skel, times)
        if getattr(an, "lays", None):       # somebody lies there with his weapon in his hand
            import moves
            frames = moves.laid(an, skel, frames, times)
        return _finish(skel, an, times, sorted(scales), scales, frames, feet, solid)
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
        if getattr(skel, "open", None):
            open_hands(skel, tracks, frames[-1][0], float(t), tt)
    return _finish(skel, an, times, scaled, scales, frames, feet, solid)


def _finish(skel, an, times, scaled, scales, frames, feet, solid):
    """What the body and what it wears do by themselves: feet on the ground, weapons out of the body, cloth, ropes and chains."""
    if getattr(an, "limbs", None):          # feet that stand still, hands that hold on to something (anchor_anim)
        frames = an.limbs(skel, frames, an)
    import footwork
    frames = footwork.apply(skel, frames, an)
    frames = apply_springs(skel, frames, an)
    frames, ground_speed = ground_frames(skel, frames, an, feet)
    if getattr(skel, "real_hands", False):
        shown = {k[6:]: [v[0] for v in scales[k]] for k in scaled}
        own = getattr(getattr(skel, "chain", None), "apply", None)
        if own:
            shown.update(skel.chain.shown(an, times))
        for b in getattr(an, "lost", ()):               # (a weapon that is falling by itself keeps out of nobody's way)
            shown[b] = [0.001] * len(times)
        frames = (getattr(an, "clear", None) or clearance.apply)(skel, frames, an, solid, shown)     # (haft.py: hands that slide along a haft)
        import moves
        frames = moves.calm(skel, frames, times, an.loop)
        frames = cloth_anim.apply(skel, frames, an, ground_speed)
        frames = steady_arms(skel, frames, an.loop)
        frames = rope_anim.apply(skel, frames, an, shown)
        if own:
            frames = own(skel, frames, an)
        elif getattr(skel, "chain", None):
            import chain_anim
            frames = chain_anim.apply(skel, frames, an)
    return times, scaled, scales, frames, ground_speed


_WORK = None        # what the helpers of _all_frames work on (they are copies of this process, so nothing has to be sent to them)


def _work_on(i):
    skel, anims, *rest = _WORK
    return _anim_frames(skel, anims[i], *rest)


def _all_frames(skel, anims, phases, feet, solid, fps):
    """_anim_frames for all animations, several at a time ($GLB_JOBS, else as many as there are processors)."""
    global _WORK
    import multiprocessing as mp
    jobs = min(int(os.environ.get("GLB_JOBS") or os.cpu_count() or 1), len(anims))
    if jobs < 2 or len(anims) < 3 or mp.current_process().daemon or "fork" not in mp.get_all_start_methods():
        return [_anim_frames(skel, an, phases, feet, solid, fps) for an in anims]
    _WORK = (skel, anims, phases, feet, solid, fps)
    order = sorted(range(len(anims)), key=lambda i: -anims[i].length)          # the long ones first
    try:
        with mp.get_context("fork").Pool(jobs) as pool:
            got = dict(zip(order, pool.map(_work_on, order, chunksize=1)))
    finally:
        _WORK = None
    return [got[i] for i in range(len(anims))]


def write_character(path, skel: Skeleton, geo: Geo, anims, textures=None, fps=30, soft=True, shade=True):
    """shade: add the characters' shading data (baked occlusion, material class overrides and the
    rest pose for the detail; tools/gen_character_shading.py) - off for flags and animated props."""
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
    extra = None
    if hasattr(geo, "host"):
        import people
        people.settle(geo, skel)
    if shade:
        import gen_character_shading
        extra = gen_character_shading.attributes(skel, geo)
    tex = dict(textures or {})
    tex.update({m: (t() if callable(t) else t) for m, t in geo.textures.items()})

    def skin_fn(mat, pos, jnt):
        if soft:
            j, w = soft_skin(skel, pos, jnt)
        else:
            j, w = np.zeros((len(pos), 4), np.uint8), np.zeros((len(pos), 4), np.float32)
            j[:, 0], w[:, 0] = jnt, 1.0
        if hasattr(geo, "host"):
            import people
            j, w = people.follow_host(geo, skel, mat, pos, jnt, j, w)
        return geo.smooth_weights(mat, j, w)
    mats = [m for m in geo.arrays()]
    face = [m for m in mats if m.startswith("face")]  # a mesh of its own: it carries the expressions
    mesh = g.mesh("body", geo, textures=tex, skinned=True, skin_fn=skin_fn, extra=extra,
                  only=[m for m in mats if m not in face], opaque=tuple(geo.textures))
    g.node("body", root, mesh=mesh, skin=0)
    if face:
        n = {m: len(geo.arrays()[m][0]) for m in face}
        mesh = g.mesh("face", geo, textures=tex, skinned=True, skin_fn=skin_fn, extra=extra, only=face,
                      shapes={m: geo.blend_shapes(m, n[m]) for m in face}, opaque=tuple(geo.textures))
        g.node("face", root, mesh=mesh, skin=0)

    meta = {}
    hips = skel.names[0]
    phases = chain_phases(skel)
    feet = _foot_verts(skel, geo)
    solid = clearance.Body(skel, geo) if getattr(skel, "real_hands", False) else None
    anims = [an.with_tail() for an in anims]
    skel.hull = hull(skel, geo)
    done = _all_frames(skel, anims, phases, feet, solid, fps)
    loose = [b for b in ("weapon", "weapon_L") if any(b in getattr(an, "lost", ()) for an in anims)]      # may leave the hand
    for an, (times, scaled, scales, frames, ground_speed) in zip(anims, done):
        if ground_speed and an.loop:
            an.meta["ground_speed"] = round(ground_speed, 3)
        t_acc = g.accessor(times, FLOAT, "SCALAR", minmax=True)
        quats = {b: [] for b in skel.names}
        trans = []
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
            Q = np.array(quats[b], np.float32)
            if np.abs(np.abs(Q[:, 3]) - 1.0).max() < 1e-6:
                # a bone that stays at rest all through: Godot drops such a track on import, and the bone would keep the
                # pose of whatever was played before. A hair's breadth (0.06 degrees) keeps it.
                Q[0] = (0.0005, 0.0, 0.0, 1.0)
            out = g.accessor(Q, FLOAT, "VEC4")
            samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": joint_nodes[b], "path": "rotation"}})
        for k in scaled:
            K = np.array(scales[k], np.float32)
            if np.abs(K - 1.0).max() < 1e-6:
                K[0] = 1.0005
            out = g.accessor(K, FLOAT, "VEC3")
            samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1,
                             "target": {"node": joint_nodes[k[6:]], "path": "scale"}})
        out = g.accessor(np.array(trans, np.float32), FLOAT, "VEC3")
        samplers.append({"input": t_acc, "output": out, "interpolation": "LINEAR"})
        channels.append({"sampler": len(samplers) - 1,
                         "target": {"node": joint_nodes[hips], "path": "translation"}})
        for b in loose:
            K = np.array([local.get("at:" + b, skel.local(b)) for local, _ in frames], np.float32)
            at = t_acc
            if np.abs(K - K[:1]).max() < 1e-5:                  # it stays in the hand
                K, at = np.array([K[0] + np.float32(0.0005), K[0]]), g.accessor(times[[0, -1]], FLOAT, "SCALAR", minmax=True)
            samplers.append({"input": at, "output": g.accessor(K, FLOAT, "VEC3"), "interpolation": "LINEAR"})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": joint_nodes[b], "path": "translation"}})
        for b in getattr(skel, "flat", ()):                     # bones with a place and a size of their own (chain_anim)
            for kind, key, rest in (("translation", "at:", skel.local(b)), ("scale", "size:", 1.0)):
                K = np.array([np.ones(3) * local.get(key + b, rest) for local, _ in frames], np.float32)
                if np.abs(K - rest).max() < 1e-6:
                    K[0] += 0.0005
                samplers.append({"input": t_acc, "output": g.accessor(K, FLOAT, "VEC3"), "interpolation": "LINEAR"})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": joint_nodes[b], "path": kind}})
        g.j["animations"].append({"name": an.name, "samplers": samplers, "channels": channels})
        meta[an.name] = {"length": round(an.ends, 4), "hits": [round(h, 4) for h in an.hits],
                         "loop": an.loop, **({"clip": round(an.length, 4)} if an.length > an.ends + 1e-6 else {}), **an.meta}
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
    return write_character(path, skel, geo, anims, textures=textures, shade=False)
