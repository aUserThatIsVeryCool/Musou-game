"""The atlas of small things lying on the ground (`ground_decals.png`): leaves, leaflets, scraps of paper, oil, cracks, mud,
drain grates (scripts/world/street_dressing.gd). The ground itself is photo-scanned: tools/gen_scans.py.
"""
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw
import gen_textures as T
CELL = 256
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
    decal_atlas().save(os.path.join(out_dir, "ground_decals.png"))


if __name__ == "__main__":
    import sys
    write_ground(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets",
                                                                    "textures"))
