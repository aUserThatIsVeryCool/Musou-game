"""Ground textures with depth, for the ground shader (scripts/world/ground_shading.gd).

For every kind of ground: `<kind>.png` (albedo in RGB, height in A: 0 = the bottom of a joint, 1 = the top of
a stone) and `<kind>_n.png` (tangent-space normals: x along the image's columns, y down its rows). Also the
world-scale variation map (`ground_macro.png`) and the atlas of small things lying on the ground
(`ground_decals.png`: leaves, leaflets, newspaper, oil, cracks, a manhole cover, a drain grate ...).

Run via tools/build_assets.py (gen_textures.write_world_textures calls write_ground).
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

import gen_textures as T

SIZE = 1024
# kind: (nominal tile in metres, relief in metres) - how steep the normal map's slopes are
RELIEF = {"cobblestone": (5.0, 0.05), "asphalt": (6.0, 0.006), "plaza_tiles": (8.0, 0.025),
          "dirt": (6.0, 0.02), "concrete": (8.0, 0.012), "gravel": (5.0, 0.03)}


def _blur(a, sigma):
    """Gaussian blur of a periodic array (in the frequency domain, so it tiles seamlessly)."""
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.fftfreq(a.shape[1])[None, :]
    g = np.exp(-2.0 * math.pi * math.pi * sigma * sigma * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)


def _lum(img):
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
    return a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11


def _hp(img, sigma, gain):
    """High-passed brightness: light grains stand up, dark cracks and voids sink in."""
    lum = _lum(img)
    return (lum - _blur(lum, sigma)) * gain


def _sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normal_map(h, tile, depth):
    """Normals from a periodic height field (0..1 = `depth` metres over a `tile` metre texture)."""
    k = depth / (tile / h.shape[0])
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * k
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * k
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return Image.fromarray(np.clip((n * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8))


def _save(out_dir, kind, img, h):
    h = np.clip(h, 0.0, 1.0)
    rgba = np.dstack([np.asarray(img.convert("RGB")), (h * 255.0 + 0.5).astype(np.uint8)])
    Image.fromarray(rgba, "RGBA").save(os.path.join(out_dir, kind + ".png"))
    tile, depth = RELIEF[kind]
    normal_map(h, tile, depth).save(os.path.join(out_dir, kind + "_n.png"))


# --- paving slabs -----------------------------------------------------------------------------------------

def plaza_slabs(size=SIZE, seed=11):
    """Granite paving slabs laid in running bond: rows of different depths, slabs of different lengths, each
    a little tilted or sunk, with rounded arrises, dark gritty joints, chipped corners, cracks, worn lighter
    centres, stains and grain. Returns (albedo, height)."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rows = []
    while sum(rows) < size - 70:
        rows.append(rng.choice([96.0, 128.0, 128.0, 160.0]))
    rows = np.array(rows, np.float32) * size / sum(rows)
    rb = np.concatenate([[0.0], np.cumsum(rows)])
    ri = np.clip(np.searchsorted(rb, yy, side="right") - 1, 0, len(rows) - 1)
    ey = np.minimum(yy - rb[ri], rb[ri + 1] - yy)
    ly = (yy - rb[ri]) / rows[ri]
    slab = np.zeros((size, size), np.int32)
    ex = np.zeros((size, size), np.float32)
    lx = np.zeros((size, size), np.float32)
    cols, tilt, off = [], [], []
    for r in range(len(rows)):
        lens = []
        while sum(lens) < size - rows[r] * 0.9:
            lens.append(rng.uniform(1.0, 1.9) * rows[r])
        bnd = np.concatenate([[0.0], np.cumsum(np.array(lens) * size / sum(lens))])
        shift = rng.uniform(0, size)
        m = ri == r
        xs = (xx[m] - shift) % size
        idx = np.clip(np.searchsorted(bnd, xs, side="right") - 1, 0, len(lens) - 1)
        slab[m] = len(cols) + idx
        ex[m] = np.minimum(xs - bnd[idx], bnd[idx + 1] - xs)
        lx[m] = (xs - bnd[idx]) / (bnd[idx + 1] - bnd[idx])
        for _ in lens:
            g = rng.gauss(146, 7)
            kind = rng.random()
            if kind < 0.45:
                cols.append((g, g - 3, g - 9))           # warm grey granite
            elif kind < 0.82:
                cols.append((g - 10, g - 11, g - 12))    # cool grey
            elif kind < 0.92:
                cols.append((g + 10, g + 7, g))          # replacement slab, lighter and cleaner
            else:
                cols.append((g - 22, g - 24, g - 22))    # dark, oil-soaked
            tilt.append((rng.gauss(0, 0.1), rng.gauss(0, 0.1)))
            off.append(rng.gauss(0, 0.06) - (0.12 if rng.random() < 0.08 else 0.0))   # a few have sunk
    cols = np.array(cols, np.float32)
    tilt = np.array(tilt, np.float32)
    off = np.array(off, np.float32)
    # height: the slab's own plane, a rounded arris down into the joint
    e = np.minimum(ex, ey) + (T._tile_noise(size, 96, seed + 3) - 0.5) * 3.0
    gap = 2.0
    top = 0.74 + off[slab] + tilt[slab, 0] * (lx - 0.5) + tilt[slab, 1] * (ly - 0.5)
    top += 0.04 * (1.0 - ((lx - 0.5) ** 2 + (ly - 0.5) ** 2) * 4.0)    # worn slightly domed
    h = 0.04 + (top - 0.04) * _sstep(gap, gap + 6.0, e)
    a = cols[slab]
    grain = nrng.normal(0, 1, (size, size)).astype(np.float32)
    speck = (nrng.random((size, size)) > 0.975) * nrng.uniform(-26, 22, (size, size))
    a = a * (1 + grain[..., None] * 0.035) + speck[..., None]
    h += grain * 0.006 + speck / 255.0 * 0.05
    # worn lighter centres, dirt seeping in from the joints
    a *= (0.95 + 0.08 * _sstep(0.0, 0.6, 1.0 - np.maximum(np.abs(lx - 0.5), np.abs(ly - 0.5)) * 2.0))[..., None]
    seep = np.exp(-np.maximum(e - gap, 0) / 6.0) * (0.55 + 0.6 * T._tile_noise(size, 64, seed + 2))
    a = a * (1 - 0.4 * seep)[..., None] + np.array([66, 58, 46], np.float32) * (0.4 * seep)[..., None]
    joint = (e < gap + 0.8)[..., None]
    grit = np.array([46, 42, 36], np.float32) * (0.75 + 0.5 * nrng.random((size, size, 1)))
    moss = (T._tile_noise(size, 24, seed + 4) > 0.7)[..., None]
    grit = np.where(moss, grit * np.array([0.8, 1.0, 0.7], np.float32), grit)
    a = np.where(joint, grit, a)
    # chipped corners and cracks (drawn into a colour layer and a depth layer)
    img = T._to_img(a)
    d = ImageDraw.Draw(img)
    dent = Image.new("L", (size, size), 0)
    dd = ImageDraw.Draw(dent)
    for _ in range(60):
        # a chip somewhere along a joint: find a pixel next to one
        for _try in range(20):
            px, py = rng.randrange(size), rng.randrange(size)
            if gap + 1.0 < min(ex[py, px], ey[py, px]) < gap + 3.0:
                break
        rr = rng.uniform(4, 12)
        pts = [(px + math.cos(t) * rr * rng.uniform(0.5, 1.2), py + math.sin(t) * rr * rng.uniform(0.5, 1.2))
               for t in np.linspace(0, 2 * math.pi, 8)[:-1]]
        g = rng.randint(100, 120)
        T._wrap_draw(lambda dx, dy, pts=pts, g=g: d.polygon([(x + dx, y + dy) for x, y in pts], fill=(g, g - 4, g - 10)),
                     size)
        T._wrap_draw(lambda dx, dy, pts=pts: dd.polygon([(x + dx, y + dy) for x, y in pts], fill=140), size)
    for _ in range(14):
        for pts in T._crack_paths(rng, size, 1, rng.uniform(60, 160), 6, branch=0.12, turn=0.45):
            T._wrap_draw(lambda dx, dy, pts=pts: d.line([(x + dx, y + dy) for x, y in pts], fill=(70, 66, 60),
                                                        width=1), size)
            T._wrap_draw(lambda dx, dy, pts=pts: dd.line([(x + dx, y + dy) for x, y in pts], fill=255, width=2),
                         size)
    a = np.asarray(img).astype(np.float32)
    h -= np.asarray(dent).astype(np.float32) / 255.0 * 0.35
    # relief shading baked in lightly (the normal map does the rest), stains and large-scale variation
    a *= T._shade(h * 4.0, 0.5)[..., None]
    big = T._fbm(size, seed + 5)
    a *= (0.92 + 0.13 * big)[..., None]
    stains = np.clip((T._tile_noise(size, 12, seed + 6) - 0.6) * 3, 0, 1)
    a = a * (1 - 0.24 * stains)[..., None] + np.array([78, 68, 54], np.float32) * (0.24 * stains)[..., None]
    return T._to_img(a), h


# --- the others: albedo from gen_textures, height from what is drawn ------------------------------------

def _cobble():
    img, h = T.cobblestone(with_height=True)
    hh = 0.05 + 0.95 * h + _hp(img, 2.0, 0.6)
    return img, hh


def _asphalt():
    img = T.asphalt()
    h = 0.6 + _hp(img, 2.5, 2.6) + 0.12 * (T._tile_noise(SIZE, 8, 91) - 0.5)
    return img, h


def _dirt():
    img = T.dirt()
    h = 0.5 + _hp(img, 4.0, 2.0) + 0.3 * (T._fbm(SIZE, 77) - 0.5)
    return img, h


def _concrete():
    img = T.concrete()
    n = 2
    s = SIZE // n
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    lx, ly = xx % s, yy % s
    edge = np.minimum(np.minimum(lx, s - 1 - lx), np.minimum(ly, s - 1 - ly))
    rng = np.random.default_rng(15)
    slab_off = rng.normal(0, 0.05, (n, n)).astype(np.float32)
    h = 0.72 + slab_off[(yy // s).astype(np.int32), (xx // s).astype(np.int32)] + _hp(img, 3.0, 1.6)
    h += 0.12 * (T._fbm(SIZE, 88) - 0.5)
    h = np.minimum(h, 0.15 + edge * 0.2)   # the sawn joints
    return img, h


def _gravel():
    img = T.gravel()
    lum = _lum(img)
    h = 0.55 + _hp(img, 2.5, 3.0) + (_blur(lum, 24.0) - lum.mean()) * 1.6   # muddy hollows sit lower
    return img, h


# --- world-scale variation and scattered details ----------------------------------------------------------

def macro(size=512):
    """R: broad light / dark, G: finer variation, B: dirt / damp patches, A: fine break-up (all tile)."""
    r = T._fbm(size, 301)
    g = T._fbm(size, 302, octaves=((8, 0.5), (16, 0.3), (32, 0.2)))
    b = T._tile_noise(size, 6, 303) * 0.7 + T._tile_noise(size, 24, 305) * 0.3
    b = (b - b.min()) / (np.ptp(b) + 1e-6)
    a = T._tile_noise(size, 24, 304)
    return Image.fromarray((np.dstack([r, g, b, a]) * 255).astype(np.uint8), "RGBA")


CELL = 256
# atlas cells (4 x 4): 0-2 leaves, 3 leaflet, 4 newspaper, 5 poster scraps, 6-7 oil, 8-9 cracks, 10 manhole,
# 11 drain grate, 12 soot, 13 damp stain, 14 litter, 15 mud splash
DECALS = 16


def _leaf(d, rng, x, y, ln, ang, col):
    w = ln * rng.uniform(0.32, 0.45)
    pts = []
    for t in np.linspace(0, 1, 9):
        pts.append((t * ln, math.sin(t * math.pi) * w * (1 - 0.3 * t)))
    for t in np.linspace(1, 0, 9):
        pts.append((t * ln, -math.sin(t * math.pi) * w * (1 - 0.3 * t)))
    ca, sa = math.cos(ang), math.sin(ang)
    q = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
    shade = tuple(max(0, c - 40) for c in col)
    d.polygon([(px + 1.5, py + 2) for px, py in q], fill=shade + (110,))
    d.polygon(q, fill=col + (255,))
    d.line([(x - ln * 0.15 * ca, y - ln * 0.15 * sa), (x + ln * 0.9 * ca, y + ln * 0.9 * sa)],
           fill=tuple(max(0, c - 30) for c in col) + (255,), width=1)


def _soft_blob(rng, size, n, rmin, rmax, col, alpha, ring=0.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    acc = np.zeros((size, size), np.float32)
    for _ in range(n):
        cx, cy = size * 0.5 + rng.uniform(-0.18, 0.18) * size, size * 0.5 + rng.uniform(-0.18, 0.18) * size
        rx, ry = rng.uniform(rmin, rmax) * size, rng.uniform(rmin, rmax) * size
        acc = np.maximum(acc, np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) * 2.2))
    nz = np.asarray(Image.fromarray((np.random.default_rng(rng.randint(0, 9999)).random((32, 32)) * 255)
                                    .astype(np.uint8)).resize((size, size), Image.BICUBIC)).astype(np.float32) / 255
    m = np.clip((acc * (0.75 + 0.5 * nz) - 0.25) * 2.0, 0, 1)
    if ring > 0:
        m = m * (1 - ring) + ring * np.clip(1 - np.abs(acc * (0.75 + 0.5 * nz) - 0.33) * 12, 0, 1)
    out = np.zeros((size, size, 4), np.float32)
    out[..., :3] = col
    out[..., 3] = m * alpha
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def _decal(i, rng):
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = CELL * 0.5
    if i in (0, 1, 2):
        pal = [[(128, 70, 30), (150, 96, 36), (104, 60, 34), (170, 120, 40)],
               [(196, 150, 52), (180, 120, 40), (150, 140, 60), (200, 170, 70)],
               [(84, 56, 36), (70, 48, 30), (96, 70, 40), (60, 50, 34)]][i]
        for _ in range([9, 6, 12][i]):
            r = rng.uniform(0.05, 0.34) * CELL
            a = rng.uniform(0, 2 * math.pi)
            _leaf(d, rng, c + math.cos(a) * r, c + math.sin(a) * r, rng.uniform(26, 44), rng.uniform(0, 2 * math.pi),
                  rng.choice(pal))
    elif i == 3:    # a regime leaflet, trodden on
        w, h = 150, 200
        sheet = Image.new("RGBA", (w, h), (226, 218, 196, 255))
        sd = ImageDraw.Draw(sheet)
        sd.rectangle([0, 0, w, 36], fill=(150, 34, 30, 255))
        for k in range(12):
            y = 50 + k * 12
            sd.rectangle([14, y, 14 + rng.randint(80, 122), y + 5], fill=(90, 86, 80, 255))
        prints = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pd = ImageDraw.Draw(prints)
        for _ in range(3):   # dirty boot prints
            x0, y0 = rng.randint(0, w - 60), rng.randint(40, h - 80)
            pd.ellipse([x0, y0, x0 + rng.randint(30, 60), y0 + rng.randint(40, 80)], fill=(110, 96, 76, 80))
        sheet.alpha_composite(prints)
        sheet = sheet.rotate(rng.uniform(-30, 30), expand=True, resample=Image.BICUBIC)
        im.alpha_composite(sheet, (int(c - sheet.width / 2), int(c - sheet.height / 2)))
    elif i == 4:    # a newspaper page, folded
        w, h = 190, 140
        sheet = Image.new("RGBA", (w, h), (200, 196, 182, 255))
        sd = ImageDraw.Draw(sheet)
        sd.rectangle([8, 6, w - 8, 22], fill=(60, 58, 54, 255))
        for col in range(4):
            for k in range(14):
                y = 30 + k * 7
                sd.rectangle([8 + col * 45, y, 8 + col * 45 + rng.randint(28, 40), y + 3], fill=(110, 106, 98, 255))
        sd.line([(w // 2, 0), (w // 2, h)], fill=(150, 146, 134, 255), width=3)
        sheet = sheet.rotate(rng.uniform(0, 360), expand=True, resample=Image.BICUBIC)
        im.alpha_composite(sheet, (int(c - sheet.width / 2), int(c - sheet.height / 2)))
    elif i == 5:    # torn poster scraps
        for _ in range(6):
            x, y = rng.uniform(40, 216), rng.uniform(40, 216)
            pts = [(x + math.cos(t) * rng.uniform(10, 30), y + math.sin(t) * rng.uniform(10, 30))
                   for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
            d.polygon(pts, fill=rng.choice([(166, 40, 34), (220, 206, 176), (40, 36, 34), (190, 60, 40)]) + (255,))
    elif i in (6, 7):   # oil: a dark core, a halo, drips
        im = _soft_blob(rng, CELL, 3 if i == 6 else 1, 0.12 if i == 6 else 0.05, 0.3 if i == 6 else 0.1,
                        (18, 16, 14), 215)
        dd = ImageDraw.Draw(im)
        for _ in range(8 if i == 7 else 5):
            x, y = rng.uniform(30, 226), rng.uniform(30, 226)
            r = rng.uniform(3, 10)
            dd.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(16, 14, 12, 190))
    elif i in (8, 9):   # cracks
        for pts in T._crack_paths(rng, CELL, 3 if i == 8 else 1, 140 if i == 8 else 220, 6,
                                  x0=c if i == 8 else 20, y0=c if i == 8 else c, branch=0.25 if i == 8 else 0.1,
                                  turn=0.5 if i == 8 else 0.3):
            d.line([(min(max(x, 4), CELL - 4), min(max(y, 4), CELL - 4)) for x, y in pts], fill=(22, 20, 18, 235),
                   width=rng.choice([1, 2, 2]))
    elif i == 10:   # a manhole cover: iron, rim, a ring of studs and a cross grid
        r = 110
        d.ellipse([c - r - 8, c - r - 8, c + r + 8, c + r + 8], fill=(70, 68, 64, 255))
        d.ellipse([c - r, c - r, c + r, c + r], fill=(46, 44, 42, 255))
        for k in range(-5, 6):
            y = c + k * 18
            half = math.sqrt(max(r * r - (k * 18) ** 2, 0)) - 12
            d.line([(c - half, y), (c + half, y)], fill=(66, 63, 58, 255), width=5)
        for k in range(24):
            a = 2 * math.pi * k / 24
            x, y = c + math.cos(a) * (r - 8), c + math.sin(a) * (r - 8)
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(84, 80, 72, 255))
        d.ellipse([c - 30, c - 30, c + 30, c + 30], outline=(70, 66, 60, 255), width=5)
        rust = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
        rd = ImageDraw.Draw(rust)
        for _ in range(5):
            x, y = rng.uniform(c - 80, c + 80), rng.uniform(c - 80, c + 80)
            rr = rng.uniform(8, 20)
            rd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(96, 56, 34, 90))
        im.alpha_composite(rust)
    elif i == 11:   # a drain grate in its frame
        d.rectangle([20, 52, 236, 204], fill=(72, 70, 66, 255))
        d.rectangle([32, 64, 224, 192], fill=(14, 13, 12, 255))
        for k in range(10):
            x = 40 + k * 19
            d.rectangle([x, 64, x + 9, 192], fill=(58, 55, 50, 255))
        d.rectangle([32, 124, 224, 132], fill=(58, 55, 50, 255))
    elif i == 12:   # soot
        im = _soft_blob(rng, CELL, 4, 0.12, 0.3, (14, 12, 11), 200)
    elif i == 13:   # a damp stain with a tide mark
        im = _soft_blob(rng, CELL, 3, 0.15, 0.32, (40, 38, 36), 120, ring=0.5)
    elif i == 14:   # litter: cigarette ends, bottle caps, splinters, scraps of paper
        for _ in range(9):
            x, y = rng.uniform(30, 226), rng.uniform(30, 226)
            a = rng.uniform(0, math.pi)
            d.line([(x, y), (x + math.cos(a) * 12, y + math.sin(a) * 12)], fill=(220, 210, 190, 255), width=4)
            d.line([(x + math.cos(a) * 9, y + math.sin(a) * 9), (x + math.cos(a) * 12, y + math.sin(a) * 12)],
                   fill=(180, 120, 60, 255), width=4)
        for _ in range(4):
            x, y = rng.uniform(30, 226), rng.uniform(30, 226)
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=rng.choice([(150, 140, 120), (160, 40, 30), (90, 110, 120)])
                      + (255,))
        for _ in range(5):
            x, y = rng.uniform(30, 226), rng.uniform(30, 226)
            a = rng.uniform(0, math.pi)
            ln = rng.uniform(14, 30)
            d.line([(x, y), (x + math.cos(a) * ln, y + math.sin(a) * ln)], fill=(110, 84, 56, 255), width=3)
        for _ in range(4):
            x, y = rng.uniform(30, 226), rng.uniform(30, 226)
            pts = [(x + math.cos(t) * rng.uniform(5, 13), y + math.sin(t) * rng.uniform(5, 13))
                   for t in np.linspace(0, 2 * math.pi, 6)[:-1]]
            d.polygon(pts, fill=(214, 206, 186, 255))
    else:           # mud splash
        im = _soft_blob(rng, CELL, 4, 0.1, 0.26, (66, 52, 36), 200)
        dd = ImageDraw.Draw(im)
        for _ in range(30):
            x, y = rng.uniform(16, 240), rng.uniform(16, 240)
            r = rng.uniform(1.5, 5)
            dd.ellipse([x - r, y - r, x + r, y + r], fill=(60, 48, 34, 220))
    return im


def decal_atlas():
    rng = random.Random(4242)
    atlas = Image.new("RGBA", (CELL * 4, CELL * 4), (0, 0, 0, 0))
    for i in range(DECALS):
        atlas.alpha_composite(_decal(i, rng), ((i % 4) * CELL, (i // 4) * CELL))
    # colour under the transparent parts: the cell's own average, so filtering does not bleed black in
    a = np.asarray(atlas).astype(np.float32)
    for i in range(DECALS):
        y0, x0 = (i // 4) * CELL, (i % 4) * CELL
        cell = a[y0:y0 + CELL, x0:x0 + CELL]
        w = cell[..., 3:4] / 255.0
        avg = (cell[..., :3] * w).sum((0, 1)) / max(w.sum(), 1.0)
        cell[..., :3] = cell[..., :3] * w + avg * (1 - w)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def write_ground(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for kind, fn in [("cobblestone", _cobble), ("asphalt", _asphalt), ("plaza_tiles", plaza_slabs),
                     ("dirt", _dirt), ("concrete", _concrete), ("gravel", _gravel)]:
        img, h = fn()
        _save(out_dir, kind, img, h)
        print("  ground:", kind)
    macro().save(os.path.join(out_dir, "ground_macro.png"))
    decal_atlas().save(os.path.join(out_dir, "ground_decals.png"))


if __name__ == "__main__":
    import sys
    write_ground(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets",
                                                                        "textures"))
