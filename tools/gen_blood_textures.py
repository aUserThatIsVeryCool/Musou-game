#!/usr/bin/env python3
"""Blood on the ground: the decal textures of Gore (scripts/fx/gore.gd).

    python3 tools/gen_blood_textures.py

Writes assets/textures/blood_<shape>.png (colour and coverage), blood_<shape>_n.png (normal map: the
rounded, raised edge of a film of liquid, so lamps and the searchlights catch it) and
blood_<shape>_orm.png (occlusion / roughness / metal: glossy where the blood lies thick, duller on the
thin film at the edges). Shapes:
    splat_1..3   round splashes with satellite droplets (a drop that hit the ground, a blow)
    spray_1..2   a directed spray along +X (droplets thinning out and stretching the further they flew)
    pool_1..2    the pool that spreads under a body
"""
import math
import os

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")

# sRGB: thick blood is nearly black-red, the thin film at the edges a deeper crimson
THICK = np.array([0.18, 0.006, 0.012], np.float32)
THIN = np.array([0.38, 0.02, 0.03], np.float32)


def _grid(size):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    return (x + 0.5) / size * 2.0 - 1.0, (y + 0.5) / size * 2.0 - 1.0


def _value_noise(size, cells, rng):
    n = rng.random((cells + 1, cells + 1)).astype(np.float32)
    img = Image.fromarray((n * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
    return np.asarray(img).astype(np.float32) / 255.0


def _fbm(size, rng, octaves=((3, 0.5), (6, 0.3), (12, 0.15), (24, 0.05))):
    a = np.zeros((size, size), np.float32)
    for cells, w in octaves:
        a += _value_noise(size, cells, rng) * w
    return a / sum(w for _, w in octaves)


def _blob(x, y, cx, cy, r, rng, wobble=0.25, lobes=7):
    """An irregular disc (radius r, edge wobbling by `wobble` of r): signed distance in units of r."""
    ang = np.arctan2(y - cy, x - cx)
    rr = np.full_like(x, r)
    for k in range(2, 2 + lobes):
        rr += r * wobble / k * np.sin(ang * k + rng.random() * math.tau) * rng.random()
    d = np.hypot(x - cx, y - cy)
    return (d - rr) / max(r, 1e-4)


def _drop(cov, x, y, cx, cy, r, stretch=1.0, ang=0.0):
    """Adds an (optionally stretched) droplet to the coverage field."""
    ca, sa = math.cos(ang), math.sin(ang)
    lx = ((x - cx) * ca + (y - cy) * sa) / stretch
    ly = -(x - cx) * sa + (y - cy) * ca
    d = np.hypot(lx, ly) / max(r, 1e-4)
    np.maximum(cov, np.clip((1.0 - d) * 6.0, 0.0, 1.0), out=cov)


def _finish(name, cov, thick, size, rough_thick=0.14, rough_thin=0.55):
    """Writes the colour, normal and ORM maps from coverage (0..1) and thickness (0..1)."""
    cov = np.clip(cov, 0.0, 1.0)
    thick = np.clip(thick, 0.0, 1.0) * cov
    col = THIN[None, None, :] * (1.0 - thick[..., None]) + THICK[None, None, :] * thick[..., None]
    alpha = np.clip(cov * (0.78 + 0.22 * thick), 0.0, 1.0)
    rgba = np.dstack([col, alpha])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"blood_{name}.png"))
    # height: a film that rises steeply at its edge and stays flat on top (surface tension)
    h = Image.fromarray((np.clip(cov, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size / 180.0))
    h = np.asarray(h).astype(np.float32) / 255.0
    h = np.sqrt(np.clip(h, 0.0, 1.0)) + thick * 0.15
    s = size / 64.0
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * s
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * s
    n = np.dstack([-gx, gy, np.ones_like(h)])   # OpenGL convention (green up)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    nrm = np.dstack([n * 0.5 + 0.5, np.ones_like(h)])
    Image.fromarray((nrm * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"blood_{name}_n.png"))
    rough = rough_thin + (rough_thick - rough_thin) * np.clip(thick * 1.6, 0.0, 1.0)
    orm = np.dstack([np.ones_like(h), rough, np.zeros_like(h), np.ones_like(h)])
    Image.fromarray((orm * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"blood_{name}_orm.png"))


def splat(i, size=256):
    rng = np.random.default_rng(700 + i)
    x, y = _grid(size)
    cov = np.zeros((size, size), np.float32)
    thick = np.zeros((size, size), np.float32)
    # the main splash: a lumpy disc, thicker in the middle
    r0 = 0.3 + 0.06 * rng.random()
    sd = _blob(x, y, 0.0, 0.0, r0, rng, 0.5, 9)
    core = np.clip(-sd * 12.0 + 0.5, 0.0, 1.0)
    cov = np.maximum(cov, core)
    thick = np.maximum(thick, np.clip(-sd * 1.6, 0.0, 1.0))
    # fingers flung out of the splash, each ending in a droplet
    for _ in range(9 + i * 3):
        a = rng.random() * math.tau
        length = r0 * (1.0 + rng.random() * 1.3)
        w = r0 * (0.07 + 0.1 * rng.random())
        for t in np.linspace(0.55, 1.0, 10):
            _drop(cov, x, y, math.cos(a) * length * t, math.sin(a) * length * t, w * (1.5 - t * 1.1), 2.2, a)
        if rng.random() < 0.5:
            _drop(cov, x, y, math.cos(a) * length * 1.12, math.sin(a) * length * 1.12, w * 0.7, 1.4, a)
    # satellite droplets
    for _ in range(40 + i * 10):
        a = rng.random() * math.tau
        d = r0 * (1.2 + rng.random() ** 0.6 * 1.9)
        if d > 0.95:
            continue
        r = 0.006 + 0.03 * rng.random() ** 2.5
        _drop(cov, x, y, math.cos(a) * d, math.sin(a) * d, r, 1.0 + rng.random() * 1.5, a)
    edge = np.clip((0.98 - np.hypot(x, y)) * 12.0, 0.0, 1.0)
    _finish(f"splat_{i + 1}", cov * edge, thick + cov * 0.25, size)


def spray(i, size=256):
    """A spray flung along +X: a wet smear where it starts, then streaks and droplets thinning out."""
    rng = np.random.default_rng(760 + i)
    x, y = _grid(size)
    cov = np.zeros((size, size), np.float32)
    thick = np.zeros((size, size), np.float32)
    sd = _blob(x, y, -0.62, 0.0, 0.16, rng, 0.45, 7)
    cov = np.maximum(cov, np.clip(-sd * 12.0 + 0.5, 0.0, 1.0))
    thick = np.maximum(thick, np.clip(-sd * 1.3, 0.0, 1.0))
    for _ in range(70 + i * 20):
        t = rng.random() ** 0.8
        px = -0.62 + t * 1.5
        if px > 0.92:
            continue
        py = (rng.random() - 0.5) * (0.1 + t * 0.7) * (0.6 + 0.6 * rng.random())
        r = (0.045 * (1.0 - t) + 0.008) * (0.4 + rng.random())
        ang = math.atan2(py * 0.5, 1.0) + (rng.random() - 0.5) * 0.3
        _drop(cov, x, y, px, py, r, 1.0 + t * 3.0 * rng.random(), ang)
    # a few long streaks along the throw
    for _ in range(5 + i * 2):
        py = (rng.random() - 0.5) * 0.3
        w = 0.012 + 0.02 * rng.random()
        for t in np.linspace(0.0, 0.5 + 0.4 * rng.random(), 10):
            _drop(cov, x, y, -0.5 + t, py * (0.4 + t), w * (1.0 - t * 0.7), 2.0)
    edge = np.clip((0.98 - np.abs(x)) * 12.0, 0.0, 1.0) * np.clip((0.98 - np.abs(y)) * 12.0, 0.0, 1.0)
    _finish(f"spray_{i + 1}", cov * edge, thick + cov * 0.15, size)


def pool(i, size=512):
    """A pool: one lumpy, smooth-edged body of blood that has spread over uneven ground."""
    rng = np.random.default_rng(800 + i)
    x, y = _grid(size)
    n = _fbm(size, rng)
    # the ground is never flat: the noise pushes the edge in and out (coordinates warped, not the radius)
    wx = x + (_fbm(size, rng) - 0.5) * 0.22
    wy = y + (n - 0.5) * 0.22
    sd = np.hypot(wx, wy) / 0.48 - 1.0
    for _ in range(5 + i):
        a = rng.random() * math.tau
        d = 0.28 + 0.24 * rng.random()
        r = 0.16 + 0.1 * rng.random()
        b = np.hypot(wx - math.cos(a) * d, wy - math.sin(a) * d) / r - 1.0
        b *= r / 0.48
        k = 0.25   # smooth union: lobes flow into the body without corners
        hh = np.clip(0.5 + 0.5 * (b - sd) / k, 0.0, 1.0)
        sd = b * (1 - hh) + sd * hh - k * hh * (1 - hh)
    cov = np.clip(-sd * 28.0 + 0.5, 0.0, 1.0)
    thick = np.clip(-sd * 1.6 + 0.15, 0.0, 1.0)
    edge = np.clip((0.96 - np.hypot(x, y)) * 10.0, 0.0, 1.0)
    _finish(f"pool_{i + 1}", cov * edge, thick, size, 0.12, 0.4)


def main():
    os.makedirs(OUT, exist_ok=True)
    for i in range(3):
        splat(i)
    for i in range(2):
        spray(i)
    for i in range(2):
        pool(i)


if __name__ == "__main__":
    main()
