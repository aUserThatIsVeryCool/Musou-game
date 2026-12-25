"""Photographed skies for the sky shader (scripts/world/stage_sky.gd).

Source: HDR panoramas from Poly Haven (CC0, https://polyhaven.com/hdris), 4K Radiance files (`<id>_4k.hdr`).
They are too big for the repository, so only the packed result is kept in assets/textures/sky/:

- the sky from a little below the horizon up to the zenith (the ground half is thrown away), HDR packed into an
  8-bit JPEG: stored = (colour / RANGE) ^ (1 / GAMMA), with the whole sky scaled to a mean brightness of 1. The shader
  undoes that. The blinding core of the sun is clipped: the game draws its own;
- a panorama with houses, hills or lamps in it is retouched: `clean` gives, round the horizon, how high they reach;
  the sky above that line is stretched down over them (see SKYLINE), thin posts are painted over first (POSTS);
- the numbers the game needs (where the sun or the moon stands, the colour at the horizon and at the top) are printed as a
  GDScript table for StageSky.SKIES.

    python3 tools/gen_skies.py <folder with the .hdr files>
"""
import math
import os
import sys

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "textures", "sky")
W, FULL_H = 4096, 2048
LOW = -4.21875      # degrees: the panorama's lowest row (1072 rows, a multiple of 4 for the texture compression)
RANGE = 14.0
GAMMA = 2.4
# name in the game: Poly Haven id
SKIES = {
    "fire": "the_sky_is_on_fire",
    "belfast": "belfast_sunset_puresky",
    "morning": "kloppenheim_06_puresky",
    "moon_clouds": "kloppenheim_07_puresky",
    "overcast": "overcast_soil_puresky",
    "evening": "evening_road_01_puresky",
    "rose": "citrus_orchard_road_puresky",
    "noon": "kloofendal_48d_partly_cloudy_puresky",
    "alpine": "table_mountain_1_puresky",
}
# (column of the 4096, degrees above the horizon that houses and hills reach there)
SKYLINE = {
    "fire": [(0, 13.0), (120, 11.5), (150, 17.0), (430, 17.0), (520, 14.0), (780, 15.0), (800, 17.5), (1000, 17.5),
             (1010, 14.5), (1250, 14.2), (1480, 10.5), (1530, 12.0), (1600, 12.0), (1700, 9.0), (1760, 8.0),
             (1900, 4.0), (2048, 1.8), (2200, 1.0), (3500, 1.5), (3640, 7.5), (3700, 7.5), (3800, 13.0),
             (3870, 13.0), (3960, 13.0), (4096, 13.0)],
}
# (first column, last column, first row, last row) of lamp posts that reach far into the sky
POSTS = {"fire": [(905, 995, 655, 1024)]}
STRETCH = 48.0      # degrees: above this the panorama is left alone


def read_hdr(path):
    """Radiance RGBE (new-style run-length encoding) -> float32 RGB."""
    b = open(path, "rb").read()
    i = b.index(b"\n\n") + 2
    j = b.index(b"\n", i)
    dims = b[i:j].split()
    h, w = int(dims[1]), int(dims[3])
    buf = np.frombuffer(b, np.uint8)
    p = j + 1
    out = np.empty((h, 4, w), np.uint8)
    for y in range(h):
        p += 4
        for c in range(4):
            x = 0
            row = out[y, c]
            while x < w:
                n = b[p]
                if n > 128:
                    n -= 128
                    row[x:x + n] = b[p + 1]
                    p += 2
                else:
                    row[x:x + n] = buf[p + 1:p + 1 + n]
                    p += 1 + n
                x += n
    rgb = out[:, :3].transpose(0, 2, 1).astype(np.float32)
    e = np.ldexp(np.float32(1.0), out[:, 3].astype(np.int32) - 136).astype(np.float32)
    return rgb * e[..., None]


def lum(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def paint_over(a, x0, x1, y0, y1):
    """Replaces a thin upright post by what lies left and right of it."""
    k = 10
    left = a[y0:y1, x0 - k:x0].mean(1, keepdims=True)
    right = a[y0:y1, x1:x1 + k].mean(1, keepdims=True)
    f = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[None, :, None]
    # the grain and the wisps of the sky beside it, so the patch does not look ironed
    w = x1 - x0
    near = a[y0:y1, x0 - w:x0][:, ::-1]
    grain = near - near.mean(1, keepdims=True)
    a[y0:y1, x0:x1] = left * (1.0 - f) + right * f + grain * (1.0 - f) * 0.7


def skyline(name):
    """Per column: up to how many degrees something stands in front of the sky (smooth, wraps round)."""
    pts = SKYLINE.get(name)
    if not pts:
        return np.full(W, 0.4, np.float32)
    x = np.arange(W)
    c = np.interp(x, [p[0] for p in pts], [p[1] for p in pts])
    c = np.max([np.roll(c, d) for d in range(-60, 61, 6)], axis=0)
    fx = np.fft.rfftfreq(W)
    return np.fft.irfft(np.fft.rfft(c) * np.exp(-2.0 * (math.pi * 45.0 * fx) ** 2), W).astype(np.float32) + 0.6


def pack(name, src):
    a = read_hdr(src)
    h = a.shape[0]
    for post in POSTS.get(name, []):
        paint_over(a, *post)
    rows = int(round((90.0 - LOW) / 180.0 * FULL_H))
    el = (90.0 - (np.arange(rows) + 0.5) * 180.0 / FULL_H)[:, None]           # our elevation of every row
    c = skyline(name)[None, :]
    top = np.where(c > 1.0, STRETCH, 4.0)
    el = np.where(el >= top, el, c + np.maximum(el, 0.0) * (top - c) / top)
    y = (90.0 - el) / 180.0 * h - 0.5
    y0 = np.clip(np.floor(y).astype(int), 0, h - 2)
    f = np.clip(y - y0, 0.0, 1.0).astype(np.float32)[..., None]
    cols = np.arange(W)[None, :]
    s = a[y0, cols] * (1.0 - f) + a[y0 + 1, cols] * f
    # what lies below the horizon is only seen in reflections: smear it sideways so it has no streaks
    low = int(90.0 / 180.0 * FULL_H)
    fx = np.fft.rfftfreq(W)
    g = np.exp(-2.0 * (math.pi * 60.0 * fx) ** 2)[None, :, None]
    s[low:] = np.maximum(np.fft.irfft(np.fft.rfft(s[low:], axis=1) * g, W, axis=1), 0.0).astype(np.float32)
    if s.shape[1] != W:
        raise SystemExit("%s: expected a %d wide panorama" % (src, W))
    l = lum(s)
    # where the light comes from: the centre of the brightest spot (blurred a little)
    k = 8
    small = l[: rows // k * k, :].reshape(rows // k, k, W // k, k).mean((1, 3))
    iy, ix = np.unravel_index(int(np.argmax(small)), small.shape)
    az = (ix + 0.5) * k / W * 360.0
    sun_el = 90.0 - (iy + 0.5) * k * 180.0 / FULL_H
    above = rows - int(4.0 / 180.0 * FULL_H)
    cosw = np.sin(np.radians(np.linspace(0.0, 90.0, above)))[:, None]
    mean = float((np.minimum(l[:above], np.percentile(l, 99.0)) * cosw).sum() / (cosw.sum() * W))
    s = s / mean
    enc = np.clip(s / RANGE, 0.0, 1.0) ** (1.0 / GAMMA)
    rng = np.random.default_rng(1)
    img = np.clip(enc * 255.0 + rng.random(enc.shape, np.float32), 0, 255).astype(np.uint8)
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, name + ".jpg")
    Image.fromarray(img).save(dst, quality=91, subsampling=0, optimize=True)
    band = np.minimum(s[int((90 - 6) / 180 * FULL_H):above], RANGE).mean((0, 1))
    top = np.minimum(s[: int(45 / 180 * FULL_H)], RANGE).mean((0, 1))
    print('\t"%s": {"sun": %.1f, "el": %.1f, "horizon": Vector3(%.2f, %.2f, %.2f), "top": Vector3(%.2f, %.2f, %.2f)},   # %d KB'
          % (name, az, sun_el, *band, *top, os.path.getsize(dst) // 1024))


if __name__ == "__main__":
    folder = sys.argv[1]
    only = sys.argv[2:]
    for nm, pid in SKIES.items():
        p = os.path.join(folder, pid + "_4k.hdr")
        if os.path.exists(p) and (not only or nm in only):
            pack(nm, p)
