"""Shared parts of the concept figures (mockups for a fifth fighter), made with the game's own character generator.
The finished figures go to build/concepts (or $CONCEPTS_OUT)."""
import inspect
import math
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.abspath(os.environ.get("CONCEPTS_OUT") or os.path.join(ROOT, "build", "concepts"))
os.makedirs(os.path.join(OUT, "glb"), exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np  # noqa: E402

import glb  # noqa: E402

# colours only these figures need (the others are in glb.PALETTE; appended, so that no other colour's cell moves)
glb.PALETTE.update({
    "rubber_red": (112, 38, 30), "glass_serum": (110, 170, 90), "glass_clear": (170, 190, 195),
    "blood_dry": (96, 14, 16), "coat_white": (214, 210, 200), "coat_white_dark": (170, 166, 156), "silk_black": (26, 26, 32),
})
glb.PAL_INDEX.update(glb._palette_index())
glb._PAL_PNG, glb._PAL_SIZE = glb.palette_png()

import faces  # noqa: E402
import gen_character_shading as CS  # noqa: E402
import gen_characters as C  # noqa: E402
import gen_characters_extra as X  # noqa: E402
import gen_recruits as N  # noqa: E402
import gen_roster as V  # noqa: E402
import tailor  # noqa: E402
from gen_characters import (Body, armband, bandolier, buckle, canteen, collar, frame, holster, lapels, make_skeleton, mask_case, merge,  # noqa: E402,F401
                            place, pouch, sect, torso_strap, weapon_origin, wrap, blade_sec, edged, SINGLE_EDGE, DOUBLE_EDGE, diamond,
                            breathe_overlay, LEGS_STANCE, LEGS_WIDE, LEGS_SQUAT, sweep_arm, kerchief, shoulder_boards, collar_tabs)
from fighter_parts import DIGITS, PAINT, blob, even, fleece, links, lumpy, ring, service_rifle, spline, stencil, wool  # noqa: E402,F401
from gen_roster import posed, whistle, twisted_bun  # noqa: E402,F401
from glb import Anim, normalize, rot_x, rot_y, rot_z, v3, write_character  # noqa: E402,F401
from hair import direction  # noqa: E402,F401

CS.class_map().save(os.path.join(OUT, "classes.png"))


def still(name, pose, breathe=1.4, length=1.0):
    a = Anim(name, length, pose, loop=True)
    a.chain = None
    if breathe:
        a.overlay(breathe_overlay(length, amt=breathe))
    return a


def save(name, sk, b, pose, breathe=1.4):
    path = os.path.join(OUT, "glb", name + ".glb")
    write_character(path, sk, b.g, [still("pose", pose, breathe)])
    print(name, "->", path, sum(len(a[0]) for a in b.g.arrays().values()) // 3, "tris", flush=True)


def main(name, build, poses, breathe=1.4, clear=True):
    """Builds the poses named on the command line (or all of them). clear=False: the pose stays exactly as written (props stand in its world)."""
    if not clear:
        import clearance
        clearance.apply = lambda skel, frames, *a, **k: frames
    want = [a for a in sys.argv[1:] if a in poses] or list(poses)
    for w in want:
        sk, b = build(w)
        save(f"{name}_{w}", sk, b, poses[w], breathe)
