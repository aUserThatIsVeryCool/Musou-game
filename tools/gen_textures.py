"""Procedural textures: flags, banners, propaganda posters, graffiti, ground.

All artwork is generated here (fictional regime "The Directorate" and its
emblem, the rebel three-arrows flag). Run via tools/build_assets.py.
"""
import io
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation"]


def font(size, serif=False):
    names = ["DejaVuSerif-Bold.ttf"] if serif else ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def png_bytes(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


CRIMSON = (150, 18, 24)
BLACK = (18, 18, 20)
WHITE = (236, 232, 220)
REBEL_RED = (196, 28, 34)


# ---------------------------------------------------------------------------
# Emblems
# ---------------------------------------------------------------------------

def draw_gear_eye(d: ImageDraw.ImageDraw, cx, cy, r, fg=BLACK, bg=WHITE, iris=CRIMSON):
    """The Directorate emblem: a cog wheel with an all-seeing eye."""
    teeth = 12
    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4)
        rr = r if (i % 4) in (0, 1) else r * 0.80
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fg)
    d.ellipse([cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62], fill=bg)
    # eye
    w, h = r * 0.52, r * 0.30
    top = [(cx - w + 2 * w * t, cy - h * math.sin(math.pi * t)) for t in np.linspace(0, 1, 24)]
    bot = [(cx + w - 2 * w * t, cy + h * math.sin(math.pi * t)) for t in np.linspace(0, 1, 24)]
    d.polygon(top + bot, fill=fg)
    d.ellipse([cx - h * 0.85, cy - h * 0.85, cx + h * 0.85, cy + h * 0.85], fill=iris)
    d.ellipse([cx - h * 0.35, cy - h * 0.35, cx + h * 0.35, cy + h * 0.35], fill=fg)


def draw_three_arrows(d: ImageDraw.ImageDraw, cx, cy, size, color=WHITE, width=None):
    """Three parallel arrows pointing to the lower left (antifascist symbol)."""
    width = width or size * 0.09
    ang = math.radians(225)  # pointing down-left (image coords: y down)
    dx, dy = math.cos(ang), -math.sin(ang)
    nx, ny = -dy, dx
    L = size * 0.9
    for k in (-1, 0, 1):
        ox, oy = cx + nx * k * size * 0.27, cy + ny * k * size * 0.27
        sx, sy = ox - dx * L / 2, oy - dy * L / 2
        ex, ey = ox + dx * L / 2, oy + dy * L / 2
        hx, hy = ex - dx * width * 2.2, ey - dy * width * 2.2
        body = [(sx + nx * width / 2, sy + ny * width / 2), (hx + nx * width / 2, hy + ny * width / 2),
                (hx - nx * width / 2, hy - ny * width / 2), (sx - nx * width / 2, sy - ny * width / 2)]
        d.polygon(body, fill=color)
        head = [(ex, ey), (hx + nx * width * 1.5, hy + ny * width * 1.5),
                (hx - nx * width * 1.5, hy - ny * width * 1.5)]
        d.polygon(head, fill=color)


def grunge(img, amount=0.18, seed=1):
    rng = np.random.default_rng(seed)
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    n = rng.normal(0, 1, (h // 8 + 1, w // 8 + 1)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n - n.min()) / (np.ptp(n) + 1e-6) * 255).astype(np.uint8))
                   .resize((w, h), Image.BICUBIC)).astype(np.float32) / 255.0
    fine = rng.normal(0, 1, (h, w)).astype(np.float32) * 0.04
    f = 1.0 - amount * n + fine
    if a.shape[2] == 4:
        a[..., :3] *= f[..., None]
    else:
        a *= f[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), img.mode)


# ---------------------------------------------------------------------------
# Flags & banners
# ---------------------------------------------------------------------------

def flag_rebel(w=512, h=320):
    img = Image.new("RGBA", (w, h), REBEL_RED + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 22, h], fill=(120, 14, 18, 255))
    draw_three_arrows(d, w * 0.53, h * 0.5, h * 0.78)
    return grunge(img, 0.22, 3)


def flag_regime(w=512, h=320):
    img = Image.new("RGBA", (w, h), CRIMSON + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, h * 0.0, w, h * 0.12], fill=BLACK + (255,))
    d.rectangle([0, h * 0.88, w, h], fill=BLACK + (255,))
    d.ellipse([w / 2 - h * 0.34, h / 2 - h * 0.34, w / 2 + h * 0.34, h / 2 + h * 0.34], fill=WHITE + (255,))
    draw_gear_eye(d, w / 2, h / 2, h * 0.30)
    return grunge(img, 0.12, 4)


def banner_regime(w=256, h=768):
    img = Image.new("RGBA", (w, h), CRIMSON + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w * 0.1, h], fill=BLACK + (255,))
    d.rectangle([w * 0.9, 0, w, h], fill=BLACK + (255,))
    cy = h * 0.3
    d.ellipse([w / 2 - w * 0.36, cy - w * 0.36, w / 2 + w * 0.36, cy + w * 0.36], fill=WHITE + (255,))
    draw_gear_eye(d, w / 2, cy, w * 0.31)
    # swallow tail cut-out at the bottom
    d.polygon([(0, h), (w / 2, h - w * 0.35), (w, h)], fill=(0, 0, 0, 0))
    f = font(int(w * 0.13), serif=True)
    for i, ch in enumerate("ORDER"):
        tw = d.textlength(ch, font=f)
        d.text((w / 2 - tw / 2, h * 0.5 + i * w * 0.15), ch, font=f, fill=BLACK + (255,))
    return grunge(img, 0.1, 5)


def banner_rebel(w=256, h=768):
    img = Image.new("RGBA", (w, h), REBEL_RED + (255,))
    d = ImageDraw.Draw(img)
    draw_three_arrows(d, w / 2, h * 0.3, w * 0.8)
    d.polygon([(0, h), (w / 2, h - w * 0.35), (w, h)], fill=(0, 0, 0, 0))
    f = font(int(w * 0.13))
    for i, ch in enumerate("FREE"):
        tw = d.textlength(ch, font=f)
        d.text((w / 2 - tw / 2, h * 0.52 + i * w * 0.16), ch, font=f, fill=WHITE + (255,))
    return grunge(img, 0.2, 6)


# ---------------------------------------------------------------------------
# Posters & graffiti
# ---------------------------------------------------------------------------

def _centered(d, y, text, f, fill, w):
    tw = d.textlength(text, font=f)
    d.text(((w - tw) / 2, y), text, font=f, fill=fill)


def poster(kind, w=384, h=512):
    paper = (214, 202, 176)
    img = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(img)
    if kind == 0:  # OBEY
        d.rectangle([0, 0, w, h * 0.62], fill=CRIMSON)
        draw_gear_eye(d, w / 2, h * 0.31, w * 0.33, fg=BLACK, bg=paper)
        _centered(d, h * 0.65, "OBEY", font(int(w * 0.30)), BLACK, w)
    elif kind == 1:  # sees all
        d.rectangle([0, 0, w, h], fill=BLACK)
        draw_gear_eye(d, w / 2, h * 0.36, w * 0.38, fg=CRIMSON, bg=BLACK, iris=paper)
        f = font(int(w * 0.095))
        _centered(d, h * 0.70, "THE DIRECTORATE", f, paper, w)
        _centered(d, h * 0.81, "SEES ALL", font(int(w * 0.15)), CRIMSON, w)
    elif kind == 2:  # order labor loyalty
        for i in range(9):
            a0 = -math.pi / 2 + (i - 4) * 0.16
            d.polygon([(w / 2, h * 0.95), (w / 2 + math.cos(a0 - 0.05) * h * 1.2, h * 0.95 + math.sin(a0 - 0.05) * h * 1.2),
                       (w / 2 + math.cos(a0 + 0.05) * h * 1.2, h * 0.95 + math.sin(a0 + 0.05) * h * 1.2)],
                      fill=(190, 160, 120))
        f = font(int(w * 0.14), serif=True)
        for i, t in enumerate(["ORDER", "LABOR", "LOYALTY"]):
            _centered(d, h * (0.1 + i * 0.16), t, f, CRIMSON if i == 1 else BLACK, w)
        d.rectangle([0, h * 0.86, w, h], fill=CRIMSON)
        _centered(d, h * 0.885, "ONE NATION - ONE WILL", font(int(w * 0.06)), paper, w)
    elif kind == 3:  # report dissent
        d.rectangle([0, 0, w, h], fill=(60, 64, 70))
        d.polygon([(w * 0.1, h * 0.75), (w * 0.5, h * 0.15), (w * 0.9, h * 0.75)], fill=CRIMSON)
        draw_gear_eye(d, w / 2, h * 0.52, w * 0.16, fg=BLACK, bg=paper)
        _centered(d, h * 0.78, "REPORT", font(int(w * 0.16)), paper, w)
        _centered(d, h * 0.89, "ALL DISSENT", font(int(w * 0.09)), paper, w)
    img = grunge(img, 0.25, 10 + kind)
    # torn edges
    a = Image.new("L", (w, h), 255)
    da = ImageDraw.Draw(a)
    rng = random.Random(kind)
    for x in range(0, w, 6):
        da.rectangle([x, 0, x + 6, rng.randint(0, 6)], fill=0)
        da.rectangle([x, h - rng.randint(0, 6), x + 6, h], fill=0)
    img = img.convert("RGBA")
    img.putalpha(a)
    return img


def graffiti(kind, w=512, h=256):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = (210, 30, 30, 235)
    if kind == 0:
        _centered(d, h * 0.18, "RISE UP!", font(int(h * 0.48)), col, w)
    elif kind == 1:
        _centered(d, h * 0.08, "BREAK THE", font(int(h * 0.34)), col, w)
        _centered(d, h * 0.50, "CHAINS", font(int(h * 0.40)), col, w)
    else:
        img = Image.new("RGBA", (h, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([h * 0.06, h * 0.06, h * 0.94, h * 0.94], outline=col, width=int(h * 0.07))
        draw_three_arrows(d, h / 2, h / 2, h * 0.62, color=col)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    return img


# ---------------------------------------------------------------------------
# Ground textures (tileable)
# ---------------------------------------------------------------------------

def _tile_noise(size, cells, seed):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (cells, cells)).astype(np.float32)
    n = np.tile(n, (3, 3))
    img = Image.fromarray(((n - n.min()) / (np.ptp(n) + 1e-6) * 255).astype(np.uint8))
    img = img.resize((size * 3, size * 3), Image.BICUBIC)
    a = np.asarray(img).astype(np.float32)[size:2 * size, size:2 * size] / 255.0
    return a


def _fbm(size, seed, octaves=((4, 0.5), (8, 0.25), (16, 0.15), (64, 0.1))):
    """Seamless fractal noise in 0..1 from tiled value noise at several cell counts."""
    a = np.zeros((size, size), np.float32)
    tot = 0.0
    for i, (cells, w) in enumerate(octaves):
        a += _tile_noise(size, cells, seed + i * 17) * w
        tot += w
    a /= tot
    return (a - a.min()) / (np.ptp(a) + 1e-6)


def _shade(height, strength=2.2, light=(-0.6, -0.8)):
    """Directional relief shading from a (periodic) height field: 1 = flat."""
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5
    return 1.0 - strength * (gx * light[0] + gy * light[1])


def _wrap_draw(draw_fn, size):
    """Calls draw_fn(dx, dy) for the 9 periodic copies so shapes crossing an edge tile seamlessly."""
    for dx in (-size, 0, size):
        for dy in (-size, 0, size):
            draw_fn(dx, dy)


def _crack_paths(rng, size, n, length, step, x0=None, y0=None, branch=0.15, turn=0.6):
    """Random-walk crack polylines (lists of points), some branching."""
    paths = []
    for _ in range(n):
        x = rng.uniform(0, size) if x0 is None else x0
        y = rng.uniform(0, size) if y0 is None else y0
        a = rng.uniform(0, 2 * math.pi)
        pts = [(x, y)]
        for k in range(int(length / step)):
            a += rng.uniform(-turn, turn)
            x += math.cos(a) * step
            y += math.sin(a) * step
            pts.append((x, y))
            if rng.random() < branch:
                b = a + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                bp = [(x, y)]
                bx, by = x, y
                for _ in range(rng.randint(2, 6)):
                    b += rng.uniform(-0.5, 0.5)
                    bx += math.cos(b) * step * 0.8
                    by += math.sin(b) * step * 0.8
                    bp.append((bx, by))
                paths.append(bp)
        paths.append(pts)
    return paths


def _to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def cobblestone(size=1024, seed=7):
    """Granite setts in running-bond rows: irregular rounded stones with worn, lighter tops, dark sandy
    joints with grit and a little moss, per-stone colour, granite grain and large-scale dirt / damp."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    rows = 20
    rh = size / rows
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    edge = _tile_noise(size, 64, seed + 3) - 0.5
    edge2 = _tile_noise(size, 128, seed + 4) - 0.5
    r = np.floor(yy / rh).astype(np.int32) % rows
    stone_id = np.zeros((size, size), np.int32)
    ex = np.zeros((size, size), np.float32)
    base_cols = []
    for ri in range(rows):
        lens = []
        while sum(lens) < size - rh * 0.9:
            lens.append(rng.uniform(0.95, 1.6) * rh)
        scale = size / sum(lens)
        bounds = np.concatenate([[0.0], np.cumsum(np.array(lens) * scale)])
        shift = rng.uniform(0, size)
        m = r == ri
        xs = (xx[m] - shift) % size
        idx = np.clip(np.searchsorted(bounds, xs, side="right") - 1, 0, len(lens) - 1)
        stone_id[m] = len(base_cols) + idx
        ex[m] = np.minimum(xs - bounds[idx], bounds[idx + 1] - xs)
        for i in range(len(lens)):
            v = rng.gauss(98, 11)
            kind = rng.random()
            if kind < 0.12:
                tint = (12, 2, -6)      # reddish granite
            elif kind < 0.3:
                tint = (-4, 0, 6)       # bluish basalt
            elif kind < 0.42:
                tint = (6, 4, -4)       # brownish
            else:
                tint = (0, 0, 0)
            base_cols.append((v + tint[0], v + tint[1], v + tint[2]))
    ey = np.minimum(yy - np.floor(yy / rh) * rh, (np.floor(yy / rh) + 1) * rh - yy)
    cr = rh * 0.32
    dxc, dyc = np.maximum(cr - ex, 0), np.maximum(cr - ey, 0)
    e = np.where((ex < cr) & (ey < cr), cr - np.sqrt(dxc ** 2 + dyc ** 2), np.minimum(ex, ey))
    e = e + edge * 7 + edge2 * 3
    gap = 2.2
    h = np.clip((e - gap) / (rh * 0.28), 0, 1)
    h = h * (2 - h)  # rounded profile
    h = h * (0.85 + 0.3 * (_tile_noise(size, 32, seed + 5)))
    cols = np.array(base_cols, np.float32)[stone_id]
    grain = nrng.normal(0, 1, (size, size)).astype(np.float32)
    cols *= (1 + grain * 0.045)[..., None]
    cols *= (0.72 + 0.34 * h)[..., None]  # dark worn edges, polished tops
    joint = np.array([62, 56, 46], np.float32)[None, None, :] * (0.8 + 0.4 * _tile_noise(size, 128, seed + 6))[..., None]
    moss = _tile_noise(size, 16, seed + 7) > 0.68
    joint = np.where(moss[..., None], joint * np.array([0.85, 1.0, 0.75]), joint)
    joint *= (1 + grain * 0.08)[..., None]
    jm = np.clip((gap + 1.5 - e) / 2.5, 0, 1)[..., None]
    a = cols * (1 - jm) + joint * jm
    a *= _shade(h * 6.0, 0.9)[..., None]
    # large-scale variation: dirt and damp patches, tyre-polished bands are avoided (the texture tiles both ways)
    big = _fbm(size, seed + 11)
    a *= (0.9 + 0.16 * big)[..., None]
    damp = np.clip((_tile_noise(size, 6, seed + 12) - 0.6) * 3, 0, 1)
    a *= (1 - 0.1 * damp)[..., None]
    dirt = np.clip((_tile_noise(size, 10, seed + 13) - 0.55) * 2.5, 0, 1)[..., None]
    a = a * (1 - 0.22 * dirt) + np.array([88, 74, 56], np.float32) * 0.22 * dirt
    return _to_img(a)


def asphalt(size=1024, seed=9):
    """Worn road asphalt: aggregate grain, tone variation, irregular repair patches with sealed seams,
    fine branching cracks, tar-sealed crack lines, a patch of alligator cracking and faint oil stains."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    big = _fbm(size, seed)
    v = 56 + 8 * big + 5 * (_tile_noise(size, 96, seed + 1) - 0.5)
    img = _to_img(np.stack([v, v, v * 1.03], -1))
    d = ImageDraw.Draw(img)
    # repair patches: slightly darker / lighter asphalt in irregular, roughly rectangular cut-outs
    for _ in range(3):
        w, hgt = rng.uniform(110, 260), rng.uniform(70, 180)
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        ang = rng.uniform(-0.12, 0.12)
        corners = [(0, 0), (w, 0), (w, hgt), (0, hgt)]
        pts = []
        for k in range(4):
            (ax, ay), (bx, by) = corners[k], corners[(k + 1) % 4]
            for t in np.linspace(0, 1, 5)[:-1]:
                px = ax + (bx - ax) * t + rng.uniform(-5, 5)
                py = ay + (by - ay) * t + rng.uniform(-5, 5)
                pts.append((x + px * math.cos(ang) - py * math.sin(ang), y + px * math.sin(ang) + py * math.cos(ang)))
        tone = rng.choice([(57, 57, 59), (60, 60, 62), (65, 64, 63)])

        def patch(dx, dy, pts=pts, tone=tone):
            q = [(px + dx, py + dy) for px, py in pts]
            d.polygon(q, fill=tone)
            d.line(q + [q[0]], fill=(47, 47, 49), width=2)
        _wrap_draw(patch, size)
    a = np.asarray(img).astype(np.float32)
    # aggregate: light stone chips and dark voids, then grain
    n = nrng.random((size, size)).astype(np.float32)
    chips = (n > 0.972).astype(np.float32) * nrng.uniform(14, 40, (size, size)).astype(np.float32)
    a += (chips - (n < 0.04) * 10)[..., None]
    img = _to_img(a).filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(img).astype(np.float32)
    grain = nrng.normal(0, 1, (size, size)).astype(np.float32)
    a *= (1 + grain * 0.06)[..., None]
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    # tar-sealed crack lines (long, fairly straight, glossy black)
    for pts in _crack_paths(rng, size, 2, 420, 16, branch=0.0, turn=0.25):
        _wrap_draw(lambda dx, dy, pts=pts: d.line([(x + dx, y + dy) for x, y in pts], fill=(36, 36, 38), width=3),
                   size)
    # hairline / open cracks
    for pts in _crack_paths(rng, size, 8, 220, 7, branch=0.12, turn=0.45):
        col = (rng.randint(36, 44),) * 3
        wdt = rng.choice([1, 1, 2])
        _wrap_draw(lambda dx, dy, pts=pts, col=col, wdt=wdt: d.line([(x + dx, y + dy) for x, y in pts], fill=col,
                                                                    width=wdt), size)
    # alligator cracking in one area
    cx, cy = rng.uniform(0, size), rng.uniform(0, size)
    for pts in _crack_paths(rng, size, 16, 60, 6, branch=0.3):
        ox, oy = cx + rng.uniform(-80, 80) - pts[0][0], cy + rng.uniform(-60, 60) - pts[0][1]
        _wrap_draw(lambda dx, dy, pts=pts, ox=ox, oy=oy: d.line([(x + ox + dx, y + oy + dy) for x, y in pts],
                                                                fill=(42, 42, 44), width=1), size)
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    a = np.asarray(img).astype(np.float32)
    # faint oil stains and tyre grime
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    for _ in range(5):
        sx, sy = rng.uniform(0, size), rng.uniform(0, size)
        rx, ry = rng.uniform(12, 34), rng.uniform(8, 24)
        ddx = np.minimum(np.abs(xx - sx), size - np.abs(xx - sx))
        ddy = np.minimum(np.abs(yy - sy), size - np.abs(yy - sy))
        blob = np.exp(-(ddx ** 2 / (2 * rx * rx) + ddy ** 2 / (2 * ry * ry)))
        a *= (1 - 0.14 * blob)[..., None]
    dust = np.clip((_tile_noise(size, 10, seed + 4) - 0.58) * 2.5, 0, 1)[..., None]
    a = a * (1 - 0.18 * dust) + np.array([92, 86, 76], np.float32) * 0.18 * dust
    return _to_img(a)


def plaza_tiles(size=1024, seed=11):
    """Large granite / concrete paving slabs (two subtle tones), dark joints with dirt seeping into the
    slab edges, chipped corners, cracks, stains and a fine stone grain."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    n = 8
    s = size // n
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    lx, ly = xx % s, yy % s
    ix, iy = (xx // s).astype(np.int32), (yy // s).astype(np.int32)
    base = np.zeros((n, n, 3), np.float32)
    for i in range(n):
        for j in range(n):
            g = rng.gauss(150, 6)
            kind = rng.random()
            if kind < 0.5:
                base[j, i] = (g, g - 3, g - 9)          # warm grey granite
            elif kind < 0.85:
                base[j, i] = (g - 10, g - 11, g - 12)   # cool grey
            else:
                base[j, i] = (g + 8, g + 6, g)          # replacement slab, lighter
    a = base[iy, ix]
    edge = np.minimum(np.minimum(lx, s - 1 - lx), np.minimum(ly, s - 1 - ly))
    grain = nrng.normal(0, 1, (size, size)).astype(np.float32)
    speck = (nrng.random((size, size)) > 0.97) * nrng.uniform(-30, 25, (size, size))
    a = a * (1 + grain[..., None] * 0.035) + speck[..., None]
    # dirt seeping in from the joints, worn lighter centres
    seep = np.exp(-edge / 5.0) * (0.6 + 0.6 * _tile_noise(size, 64, seed + 2))
    a = a * (1 - 0.35 * seep)[..., None] + np.array([70, 62, 50], np.float32) * (0.35 * seep)[..., None]
    joint = edge < 2.0
    a[joint] = np.array([48, 44, 38], np.float32) * (0.8 + 0.4 * nrng.random((int(joint.sum()), 1)))
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    # chipped corners and cracks across some slabs
    for i in range(n):
        for j in range(n):
            if rng.random() < 0.2:
                sxn, syn = rng.choice([0, 1]), rng.choice([0, 1])
                cx, cy = (i + sxn) * s, (j + syn) * s
                ux, uy = (1 if sxn == 0 else -1), (1 if syn == 0 else -1)
                k1, k2 = rng.uniform(5, 13), rng.uniform(5, 13)
                tri = [(cx, cy), (cx + ux * k1, cy), (cx + ux * k1 * 0.4, cy + uy * k2 * 0.5), (cx, cy + uy * k2)]
                _wrap_draw(lambda dx, dy, tri=tri: d.polygon([(x + dx, y + dy) for x, y in tri], fill=(92, 86, 76)),
                           size)
            if rng.random() < 0.2:
                for pts in _crack_paths(rng, size, 1, s * 0.9, 6, x0=i * s + rng.uniform(10, s - 10),
                                        y0=j * s + rng.uniform(10, s - 10), branch=0.1):
                    _wrap_draw(lambda dx, dy, pts=pts: d.line([(x + dx, y + dy) for x, y in pts], fill=(98, 93, 86),
                                                              width=1), size)
    a = np.asarray(img).astype(np.float32)
    big = _fbm(size, seed + 5)
    a *= (0.9 + 0.16 * big)[..., None]
    stains = np.clip((_tile_noise(size, 12, seed + 6) - 0.62) * 3, 0, 1)
    a = a * (1 - 0.22 * stains)[..., None] + np.array([80, 70, 56], np.float32) * (0.22 * stains)[..., None]
    return _to_img(a)


def dirt(size=1024, seed=13):
    """Packed earth: brown base with damp and dusty patches, embedded pebbles with highlights and shadows,
    a few larger stones, dry grass tufts and twigs."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    big = _fbm(size, seed)
    fine = _tile_noise(size, 128, seed + 1)
    v = 0.7 + 0.14 * big + 0.12 * (fine - 0.5)
    a = np.stack([102 * v, 84 * v, 62 * v], -1)
    damp = np.clip((_tile_noise(size, 8, seed + 2) - 0.55) * 2.5, 0, 1)[..., None]
    a = a * (1 - 0.14 * damp)
    dust = np.clip((_tile_noise(size, 6, seed + 3) - 0.6) * 3, 0, 1)[..., None]
    a = a * (1 - 0.15 * dust) + np.array([150, 136, 112], np.float32) * 0.15 * dust
    grain = nrng.normal(0, 1, (size, size)).astype(np.float32)
    a *= (1 + grain * 0.07)[..., None]
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    # pebbles: shadow, body, highlight
    for k in range(900):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        r = rng.uniform(1.5, 4.5) if k < 820 else rng.uniform(6, 12)
        g = rng.randint(72, 128)
        body = (g, g - rng.randint(4, 14), g - rng.randint(10, 26))

        def peb(dx, dy, x=x, y=y, r=r, body=body):
            d.ellipse([x - r + 1.2 + dx, y - r * 0.8 + 1.5 + dy, x + r + 1.2 + dx, y + r * 0.8 + 1.5 + dy],
                      fill=(44, 36, 28))
            d.ellipse([x - r + dx, y - r * 0.8 + dy, x + r + dx, y + r * 0.8 + dy], fill=body)
            d.ellipse([x - r * 0.6 + dx, y - r * 0.6 + dy, x + r * 0.1 + dx, y - r * 0.05 + dy],
                      fill=tuple(min(255, c + 18) for c in body))
        _wrap_draw(peb, size)
    # dry grass tufts and twigs
    for _ in range(70):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        col = rng.choice([(104, 100, 60), (122, 110, 70), (86, 84, 50)])
        blades = [(rng.uniform(-1, 1), rng.uniform(4, 12)) for _ in range(rng.randint(5, 11))]

        def tuft(dx, dy, x=x, y=y, col=col, blades=blades):
            for bx, ln in blades:
                d.line([(x + dx, y + dy), (x + bx * ln + dx, y - ln + dy)], fill=col, width=1)
        _wrap_draw(tuft, size)
    for _ in range(25):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        a2 = rng.uniform(0, math.pi)
        ln = rng.uniform(8, 22)
        _wrap_draw(lambda dx, dy, x=x, y=y, a2=a2, ln=ln: d.line(
            [(x + dx, y + dy), (x + math.cos(a2) * ln + dx, y + math.sin(a2) * ln + dy)], fill=(58, 42, 28), width=2),
            size)
    return img


def _blit_wrapped(draw_fn, x, y, r, size):
    """draw_fn(dx, dy) once, plus the periodic copies only when the shape (radius r) crosses an edge."""
    for dx in ((-size, 0, size) if (x < r or x > size - r) else (0,)):
        for dy in ((-size, 0, size) if (y < r or y > size - r) else (0,)):
            draw_fn(dx, dy)


def _blob(size, sx, sy, rx, ry):
    """Periodic soft elliptical blob (0..1) centred at (sx, sy)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    ddx = np.minimum(np.abs(xx - sx), size - np.abs(xx - sx))
    ddy = np.minimum(np.abs(yy - sy), size - np.abs(yy - sy))
    return np.exp(-(ddx ** 2 / (2 * rx * rx) + ddy ** 2 / (2 * ry * ry)))


def concrete(size=1024, seed=15):
    """Industrial concrete floor slabs (4 x 4 per tile): per-slab tone and brushed finish, sawn joints (some
    tar-sealed), spalled slab edges and corners, aggregate speckle, cracks, oil stains with darker cores and
    drips, rust marks and large-scale wear."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    n = 4
    s = size // n
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    ix, iy = (xx // s).astype(np.int32), (yy // s).astype(np.int32)
    lx, ly = xx % s, yy % s
    tone = np.zeros((n, n), np.float32)
    brush = np.zeros((n, n), np.int32)
    for i in range(n):
        for j in range(n):
            tone[j, i] = rng.gauss(0, 4)
            brush[j, i] = rng.randint(0, 1)
    big = _fbm(size, seed)
    v = 134 + tone[iy, ix] + 16 * (big - 0.5) + 6 * (_tile_noise(size, 96, seed + 1) - 0.5)
    # brushed finish: fine streaks along x or y depending on the slab
    strx = _tile_noise(size, 512, seed + 3)
    lines_x = np.sin(yy * 0.9 + 6 * strx) * 0.5 + 0.5
    lines_y = np.sin(xx * 0.9 + 6 * strx) * 0.5 + 0.5
    v += np.where(brush[iy, ix] == 0, lines_x, lines_y) * 3.0 - 1.5
    a = np.stack([v, v * 0.985, v * 0.955], -1)
    # aggregate speckle and grain
    nn = nrng.random((size, size)).astype(np.float32)
    a += ((nn > 0.985) * nrng.uniform(-28, 22, (size, size)))[..., None]
    a *= (1 + nrng.normal(0, 1, (size, size)).astype(np.float32) * 0.03)[..., None]
    # joints: darker dirt seeping in, the sawn groove itself
    edge = np.minimum(np.minimum(lx, s - 1 - lx), np.minimum(ly, s - 1 - ly))
    seep = np.exp(-edge / 4.0) * (0.5 + 0.7 * _tile_noise(size, 64, seed + 4))
    a = a * (1 - 0.3 * seep)[..., None] + np.array([70, 66, 60], np.float32) * (0.3 * seep)[..., None]
    joint = edge < 1.6
    a[joint] = np.array([52, 50, 48], np.float32) * (0.85 + 0.3 * nrng.random((int(joint.sum()), 1)))
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    # tar-sealed joint runs
    for _ in range(3):
        horiz = rng.random() < 0.5
        k = rng.randrange(n) * s
        t0 = rng.uniform(0, size)
        ln = rng.uniform(120, 400)
        if horiz:
            pts = [(t0, k), (t0 + ln, k)]
        else:
            pts = [(k, t0), (k, t0 + ln)]
        _wrap_draw(lambda dx, dy, pts=pts: d.line([(x + dx, y + dy) for x, y in pts], fill=(30, 30, 32), width=4), size)
    # spalled edges and broken corners along the joints
    for _ in range(26):
        i, j = rng.randrange(n), rng.randrange(n)
        if rng.random() < 0.5:
            cx, cy = i * s + rng.uniform(10, s - 10), j * s
        else:
            cx, cy = i * s, j * s + rng.uniform(10, s - 10)
        r = rng.uniform(3, 11)
        pts = [(cx + math.cos(t) * r * rng.uniform(0.5, 1.2), cy + math.sin(t) * r * rng.uniform(0.5, 1.2))
               for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
        g = rng.randint(88, 104)
        _wrap_draw(lambda dx, dy, pts=pts, g=g: d.polygon([(x + dx, y + dy) for x, y in pts], fill=(g, g - 3, g - 8)),
                   size)
    # cracks: long ones across slabs, short corner cracks
    for pts in _crack_paths(rng, size, 6, 260, 7, branch=0.12, turn=0.4):
        col = (rng.randint(66, 78),) * 3
        _wrap_draw(lambda dx, dy, pts=pts, col=col: d.line([(x + dx, y + dy) for x, y in pts], fill=col, width=1),
                   size)
    for _ in range(8):
        i, j = rng.randrange(n), rng.randrange(n)
        cx, cy = i * s + rng.choice([2, s - 2]), j * s + rng.choice([2, s - 2])
        for pts in _crack_paths(rng, size, 1, rng.uniform(30, 90), 6, x0=cx, y0=cy, branch=0.2):
            _wrap_draw(lambda dx, dy, pts=pts: d.line([(x + dx, y + dy) for x, y in pts], fill=(70, 68, 66), width=1),
                       size)
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    a = np.asarray(img).astype(np.float32)
    # oil stains: broad soft halo, dark core, a few drips around
    for _ in range(7):
        sx, sy = rng.uniform(0, size), rng.uniform(0, size)
        rx, ry = rng.uniform(18, 60), rng.uniform(14, 44)
        brk = 0.45 + 0.9 * _tile_noise(size, 48, seed + 20 + _)
        halo = _blob(size, sx, sy, rx * 1.6, ry * 1.6) * brk
        core = np.clip(_blob(size, sx, sy, rx * 0.6, ry * 0.6) * brk, 0, 1)
        a *= (1 - 0.18 * halo - 0.28 * core)[..., None]
        a += (np.array([-4, -2, 3], np.float32) * core[..., None])
        for _ in range(rng.randint(2, 6)):
            ox, oy = rng.uniform(-2.5, 2.5) * rx, rng.uniform(-2.5, 2.5) * ry
            r = rng.uniform(3, 7)
            a *= (1 - 0.16 * _blob(size, (sx + ox) % size, (sy + oy) % size, r, r * 0.7))[..., None]
    # rust marks (from steel stock / machines) and large-scale wear
    for _ in range(4):
        sx, sy = rng.uniform(0, size), rng.uniform(0, size)
        rx, ry = rng.uniform(10, 40), rng.uniform(4, 16)
        b = _blob(size, sx, sy, rx, ry) * 0.35
        a = a * (1 - b)[..., None] + np.array([120, 70, 40], np.float32) * b[..., None]
    wear = np.clip((_tile_noise(size, 6, seed + 9) - 0.55) * 2.5, 0, 1)[..., None]
    a = a * (1 - 0.12 * wear) + np.array([160, 156, 148], np.float32) * 0.12 * wear
    return _to_img(a)


def gravel(size=1024, seed=17):
    """Prison-yard gravel: densely packed angular grey and buff chippings with shadows and highlights over a
    dark earthy base, thinned out in muddy patches (wet brown mud with puddle sheen and boot / wheel ruts)."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    big = _fbm(size, seed)
    mud = np.clip((_tile_noise(size, 6, seed + 1) * 0.7 + _tile_noise(size, 16, seed + 2) * 0.3 - 0.42) * 4.0, 0, 1)
    v = 0.75 + 0.15 * big
    base = np.stack([100 * v, 93 * v, 82 * v], -1)
    mudc = np.stack([66 * v, 52 * v, 38 * v], -1)
    a = base * (1 - mud[..., None]) + mudc * mud[..., None]
    a *= (1 + nrng.normal(0, 1, (size, size)).astype(np.float32) * 0.06)[..., None]
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    # chippings: skip most of them where the mud is deep
    count = 30000
    for k in range(count):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        m = mud[int(y) % size, int(x) % size]
        if rng.random() < m * 0.92:
            continue
        r = rng.uniform(2.0, 5.5) if k < count - 600 else rng.uniform(6, 10)
        kind = rng.random()
        if kind < 0.55:
            g = rng.randint(118, 168)
            body = (g, g - rng.randint(0, 6), g - rng.randint(4, 12))
        elif kind < 0.85:
            g = rng.randint(120, 160)
            body = (g, g - rng.randint(8, 16), g - rng.randint(22, 36))
        else:
            g = rng.randint(70, 100)
            body = (g, g - 2, g - 4)
        if m > 0.3:
            body = tuple(int(c * (1 - 0.35 * m)) for c in body)
        nv = rng.randint(5, 7)
        a0 = rng.uniform(0, 2 * math.pi)
        poly = [(math.cos(a0 + 2 * math.pi * i / nv) * r * rng.uniform(0.65, 1.15),
                 math.sin(a0 + 2 * math.pi * i / nv) * r * rng.uniform(0.55, 1.0)) for i in range(nv)]
        hi = tuple(min(255, c + 22) for c in body)

        def chip(dx, dy, x=x, y=y, poly=poly, body=body, hi=hi, r=r):
            d.polygon([(x + px + 1.3 + dx, y + py + 1.6 + dy) for px, py in poly], fill=(38, 34, 30))
            d.polygon([(x + px + dx, y + py + dy) for px, py in poly], fill=body)
            d.polygon([(x + px * 0.5 - r * 0.2 + dx, y + py * 0.45 - r * 0.25 + dy) for px, py in poly[:4]], fill=hi)
        _blit_wrapped(chip, x, y, r + 3, size)
    img = img.filter(ImageFilter.GaussianBlur(0.45))
    a = np.asarray(img).astype(np.float32)
    # ruts through the mud and puddle sheen in the deepest parts
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    for _ in range(2):
        y0 = rng.uniform(0, size)
        ph = rng.uniform(0, 2 * math.pi)
        for off in (0, 46):
            cy = (y0 + off + 18 * np.sin(xx / size * 2 * math.pi + ph)) % size
            dist = np.minimum(np.abs(yy - cy), size - np.abs(yy - cy))
            rut = np.exp(-(dist / 7.0) ** 2) * (0.35 + 0.65 * mud)
            a *= (1 - 0.22 * rut)[..., None]
    deep = np.clip((mud - 0.85) * 5, 0, 1) * np.clip((_tile_noise(size, 24, seed + 5) - 0.5) * 2.5, 0, 1)
    deep = np.asarray(Image.fromarray((deep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))) / 255.0
    a = a * (1 - 0.45 * deep[..., None]) + np.array([104, 108, 112], np.float32) * (0.45 * deep)[..., None]
    dust = np.clip((_tile_noise(size, 8, seed + 6) - 0.62) * 3, 0, 1)[..., None] * (1 - mud[..., None])
    a = a * (1 - 0.12 * dust) + np.array([150, 142, 128], np.float32) * 0.12 * dust
    return _to_img(a)


def _fit_font(d, text, max_w, size):
    f = font(size)
    while d.textlength(text, font=f) > max_w and size > 8:
        size -= 2
        f = font(size)
    return f


def billboard(kind, w=1024, h=512):
    """Directorate propaganda hoarding (2:1), pasted in sheets: kind 0 "ORDER IS FREEDOM", kind 1
    "WORK. OBEY. ENDURE.". Paper seams, peeled sheet corners showing older paper, rain streaks, grunge."""
    paper = (214, 202, 176)
    img = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(img)
    rng = random.Random(40 + kind)
    if kind == 0:
        cx, cy = w * 0.2, h * 0.45
        for i in range(18):  # muted ochre sunburst behind the emblem
            a0 = 2 * math.pi * i / 18
            d.polygon([(cx, cy), (cx + math.cos(a0 - 0.09) * w, cy + math.sin(a0 - 0.09) * w),
                       (cx + math.cos(a0 + 0.09) * w, cy + math.sin(a0 + 0.09) * w)], fill=(184, 158, 112))
        d.rectangle([w * 0.4, 0, w, h], fill=paper)
        d.rectangle([w * 0.4 - 8, 0, w * 0.4, h], fill=BLACK)
        draw_gear_eye(d, cx, cy, h * 0.3, fg=BLACK, bg=paper)
        x0 = w * 0.45
        d.text((x0, h * 0.08), "ORDER", font=_fit_font(d, "ORDER", w * 0.5, int(h * 0.3)), fill=BLACK)
        d.text((x0 + 4, h * 0.46), "IS FREEDOM", font=_fit_font(d, "IS FREEDOM", w * 0.5, int(h * 0.15)), fill=CRIMSON)
        d.rectangle([x0, h * 0.7, w * 0.95, h * 0.715], fill=BLACK)
        d.text((x0, h * 0.76), "THE DIRECTORATE", font=_fit_font(d, "THE DIRECTORATE", w * 0.5, int(h * 0.075)),
               fill=BLACK)
        d.rectangle([0, h * 0.88, w * 0.4 - 8, h], fill=BLACK)
    else:
        d.rectangle([0, 0, w, h], fill=BLACK)
        d.polygon([(w * 0.56, h), (w * 0.74, 0), (w, 0), (w, h)], fill=CRIMSON)
        draw_gear_eye(d, w * 0.83, h * 0.42, h * 0.3, fg=paper, bg=CRIMSON, iris=BLACK)
        f = _fit_font(d, "ENDURE.", w * 0.5, int(h * 0.2))
        for i, (t, col) in enumerate((("WORK.", paper), ("OBEY.", CRIMSON), ("ENDURE.", paper))):
            d.text((w * 0.05, h * (0.06 + i * 0.27)), t, font=f, fill=col)
        d.rectangle([w * 0.05, h * 0.88, w * 0.46, h * 0.895], fill=CRIMSON)
        t = "THE DIRECTORATE PROVIDES"
        d.text((w * 0.62, h * 0.85), t, font=_fit_font(d, t, w * 0.34, int(h * 0.055)), fill=paper)
    # pasted sheets: seams with a slight offset and a few peeled sheet corners showing older paper underneath
    a = np.asarray(img).astype(np.float32)
    cols = 4
    seams = []
    for c in range(1, cols):
        x = int(w * c / cols) + rng.randint(-4, 4)
        seams.append(x)
        a[:, x:x + 1] *= 0.72
        a[:, x + 1:x + 3] *= 1.06
    a[h // 2:h // 2 + 1, :] *= 0.8
    img = _to_img(a)
    d = ImageDraw.Draw(img)
    for _ in range(3):
        x = rng.choice(seams)
        y = rng.choice([0, h // 2])
        sz = rng.uniform(28, 64)
        sg = rng.choice([-1, 1])
        corner = [(x, y), (x + sg * sz, y), (x, y + sz * rng.uniform(0.7, 1.1))]
        d.polygon(corner, fill=rng.choice([(196, 186, 160), (172, 160, 132), (84, 90, 98)]))
        flap = [(x + sg * sz, y), (x + sg * sz * 0.55, y + sz * 0.62), (x, corner[2][1])]
        d.polygon(flap, fill=(226, 218, 196))
        d.line(flap, fill=(160, 150, 128), width=1)
    img = grunge(img, 0.28, 50 + kind)
    a = np.asarray(img).astype(np.float32)
    nrng = np.random.default_rng(60 + kind)
    for _ in range(26):  # rain streaks down from the top edge
        x = int(nrng.uniform(0, w))
        ln = int(nrng.uniform(h * 0.15, h * 0.8))
        wd = int(nrng.uniform(2, 9))
        fade = np.linspace(0.22, 0.0, ln)[:, None, None]
        a[:ln, x:x + wd] *= (1 - fade)
    a *= (1 - 0.18 * np.clip((_tile_noise(512, 6, 70 + kind) - 0.6) * 2.5, 0, 1))[
        np.ix_(np.arange(h) % 512, np.arange(w) % 512)][..., None]
    return _to_img(a)


def ui_emblems(out_dir):
    """Small icons for the HUD / menu."""
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, 248, 248], fill=REBEL_RED + (255,))
    draw_three_arrows(d, 128, 128, 170)
    img.save(os.path.join(out_dir, "icon_rebel.png"))
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, 248, 248], fill=WHITE + (255,))
    draw_gear_eye(d, 128, 128, 108)
    img.save(os.path.join(out_dir, "icon_regime.png"))
    # soft round particle
    s = 64
    yy, xx = np.mgrid[0:s, 0:s]
    r = np.sqrt((xx - s / 2 + 0.5) ** 2 + (yy - s / 2 + 0.5) ** 2) / (s / 2)
    alpha = np.clip(1 - r, 0, 1) ** 1.6
    a = np.zeros((s, s, 4), np.uint8)
    a[..., :3] = 255
    a[..., 3] = (alpha * 255).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(os.path.join(out_dir, "particle_soft.png"))
    # spark streak
    a = np.zeros((16, 64, 4), np.uint8)
    yy, xx = np.mgrid[0:16, 0:64]
    alpha = np.clip(1 - np.abs(yy - 7.5) / 8, 0, 1) * np.clip(1 - np.abs(xx - 31.5) / 32, 0, 1)
    a[..., :3] = 255
    a[..., 3] = (alpha ** 1.5 * 255).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(os.path.join(out_dir, "particle_spark.png"))
    # game icon
    img = Image.new("RGBA", (256, 256), (20, 20, 22, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 256, 256], fill=REBEL_RED + (255,))
    draw_three_arrows(d, 128, 128, 200)
    img.save(os.path.join(out_dir, "game_icon.png"))


# ---------------------------------------------------------------------------
# Particle textures for the visual effects (scripts/autoload/fx.gd)
# ---------------------------------------------------------------------------

def _uv(size):
    """Pixel-centre coordinates in -1..1 (x right, y down) and the radius."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 2 - 1
    v = (yy + 0.5) / size * 2 - 1
    return u, v, np.sqrt(u * u + v * v)


def _sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _rgba(rgb, alpha):
    a = np.zeros(alpha.shape + (4,), np.uint8)
    a[..., :3] = (np.clip(rgb, 0, 1) * 255)[..., None] if rgb.ndim == 2 else np.clip(rgb, 0, 1) * 255
    a[..., 3] = np.clip(alpha, 0, 1) * 255
    return Image.fromarray(a, "RGBA")


def _atlas(cells):
    """2x2 atlas from four equally sized RGBA images."""
    c = cells[0].size[0]
    img = Image.new("RGBA", (c * 2, c * 2), (0, 0, 0, 0))
    for i, cell in enumerate(cells):
        img.paste(cell, ((i % 2) * c, (i // 2) * c))
    return img


def _puff(size, seed):
    """A billowing smoke puff: a cluster of soft blobs broken up by noise, lit from above."""
    rng = np.random.default_rng(seed)
    u, v, r = _uv(size)
    dens = np.zeros((size, size), np.float32)
    for k in range(12):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(0.15, 0.5) if k else 0.0
        cx, cy = math.cos(ang) * dist, math.sin(ang) * dist
        br = rng.uniform(0.17, 0.27) if k else 0.36
        dens += np.exp(-((u * 0.82 - cx) ** 2 + (v * 0.82 - cy) ** 2) / (2 * br * br)) * \
            (rng.uniform(0.5, 0.9) if k else 1.0)
    dens /= dens.max()
    n = _fbm(size, seed + 3, ((4, 0.45), (8, 0.35), (16, 0.2)))
    d = dens * (0.45 + 1.0 * n)
    window = _sstep(1.0, 0.7, r)             # guarantees nothing reaches the quad's edge
    alpha = _sstep(0.04, 0.85, d) ** 1.3 * window
    # pseudo-volume: treat the density as a height field and light it from the upper left
    h = np.asarray(Image.fromarray((np.clip(d, 0, 1) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(size / 40))).astype(np.float32) / 255.0
    gx = np.gradient(h, axis=1) * size * 0.07
    gy = np.gradient(h, axis=0) * size * 0.07
    nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    lx, ly, lz = -0.35, -0.75, 0.56
    lam = np.clip((-gx * lx - gy * ly + lz) * nz, 0, 1)
    shade = 0.45 + 0.55 * lam + (n - 0.5) * 0.1
    return _rgba(np.clip(shade, 0, 1), alpha)


def _flame(size, seed):
    """A licking flame tongue, wide at the bottom, torn and pointed at the top; brighter in the core."""
    u, v, r = _uv(size)
    t = 1.0 - (v + 1.0) * 0.5                 # 0 at the bottom edge, 1 at the top
    n1 = _fbm(size, seed, ((3, 0.5), (6, 0.3), (12, 0.2)))
    n2 = _fbm(size, seed + 9, ((6, 0.5), (12, 0.3), (24, 0.2)))
    ux = u + (n1 - 0.5) * 0.7 * (0.25 + t)
    width = 0.66 * np.clip(1.0 - t, 0.0, 1.0) ** 0.65 * _sstep(0.0, 0.22, t) ** 0.35 + 1e-3
    d = np.abs(ux) / width
    body = _sstep(1.0, 0.35, d) * _sstep(0.02, 0.2, t) * _sstep(0.98, 0.7, t)
    torn = _sstep(0.25, 0.6, n2 + (1.0 - t) * 0.45)   # holes and loose wisps towards the tip
    alpha = body * torn * _sstep(1.0, 0.8, r)
    core = _sstep(0.85, 0.0, d) * _sstep(0.95, 0.15, t)
    return _rgba(0.5 + 0.5 * core, alpha)


def _star(size):
    """Bright flash: hot core, halo, four long rays and four short diagonal ones."""
    u, v, r = _uv(size)
    core = np.exp(-(r / 0.07) ** 2)
    halo = np.exp(-(r / 0.3) ** 2) * 0.42
    ray = lambda a, b, w, ln: np.exp(-(b / w) ** 2) * np.clip(1 - np.abs(a) / ln, 0, 1) ** 2.2
    rays = ray(u, v, 0.022, 1.0) + ray(v, u, 0.022, 1.0)
    du, dv = (u + v) * 0.7071, (u - v) * 0.7071
    diag = (ray(du, dv, 0.02, 0.55) + ray(dv, du, 0.02, 0.55)) * 0.5
    val = core + halo + rays * 0.95 + diag
    alpha = np.clip(val, 0, 1) * _sstep(1.0, 0.9, r)
    return _rgba(np.ones_like(r), alpha)


def _ring(size, fill_amount=0.0):
    """Soft ring (at 84 % of the radius); with fill_amount a faint shock disc glows inside it."""
    u, v, r = _uv(size)
    ring = np.exp(-((r - 0.84) / 0.05) ** 2)
    soft = np.exp(-((r - 0.82) / 0.13) ** 2) * 0.35
    fill = _sstep(0.15, 0.84, r) ** 2 * fill_amount * (r < 0.84)
    alpha = np.clip(ring + soft + fill, 0, 1) * _sstep(1.0, 0.95, r)
    return _rgba(np.ones_like(r), alpha)


def _glow(size):
    u, v, r = _uv(size)
    alpha = np.exp(-(r / 0.45) ** 2) * _sstep(1.0, 0.85, r)
    return _rgba(np.ones_like(r), alpha)


def _chip(size, seed):
    """A jagged chip of stone / plaster / wood for debris, faceted shading."""
    rng = random.Random(seed)
    k = 4
    img = Image.new("L", (size * k, size * k), 0)
    d = ImageDraw.Draw(img)
    n = rng.randint(5, 7)
    angs = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
    c = size * k / 2
    pts = [(c + math.cos(a) * c * rng.uniform(0.55, 0.92), c + math.sin(a) * c * rng.uniform(0.45, 0.85))
           for a in angs]
    d.polygon(pts, fill=255)
    mask = np.asarray(img.resize((size, size), Image.LANCZOS)).astype(np.float32) / 255.0
    u, v, _ = _uv(size)
    facet = 0.72 + 0.28 * np.sign(np.sin(u * rng.uniform(2, 4) + v * rng.uniform(2, 4) + rng.uniform(0, 6)))
    shade = np.clip(facet - v * 0.15, 0, 1)
    return _rgba(shade, mask)


def _scorch(size, seed):
    """Blackened ground left by an explosion: dark centre, ragged edge, a few streaks outwards."""
    u, v, r = _uv(size)
    n = _fbm(size, seed, ((4, 0.5), (8, 0.3), (16, 0.2)))
    ang = np.arctan2(v, u)
    streak = (np.sin(ang * 9.0 + n * 6.0) * 0.5 + 0.5) ** 4 * 0.1
    rr = r + (n - 0.5) * 0.45 - streak * r
    alpha = _sstep(0.95, 0.25, rr) * 0.92 * _sstep(1.0, 0.85, r)
    shade = 0.55 + 0.45 * n
    return _rgba(shade, alpha)


def particle_textures(out_dir):
    """Soft, noisy sprites for smoke, flames, flashes, rings, glows, debris and scorch marks."""
    os.makedirs(out_dir, exist_ok=True)
    _atlas([_puff(128, 300 + i) for i in range(4)]).save(os.path.join(out_dir, "particle_smoke.png"))
    _atlas([_flame(128, 320 + i * 5) for i in range(4)]).save(os.path.join(out_dir, "particle_flame.png"))
    _star(128).save(os.path.join(out_dir, "particle_star.png"))
    _ring(256).save(os.path.join(out_dir, "particle_ring.png"))
    _ring(256, 0.22).save(os.path.join(out_dir, "particle_shock.png"))
    _glow(64).save(os.path.join(out_dir, "particle_glow.png"))
    _atlas([_chip(32, 340 + i) for i in range(4)]).save(os.path.join(out_dir, "particle_chip.png"))
    _scorch(128, 350).save(os.path.join(out_dir, "particle_scorch.png"))


def write_world_textures(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    cobblestone().save(os.path.join(out_dir, "cobblestone.png"))
    asphalt().save(os.path.join(out_dir, "asphalt.png"))
    plaza_tiles().save(os.path.join(out_dir, "plaza_tiles.png"))
    dirt().save(os.path.join(out_dir, "dirt.png"))
    for i in range(3):
        graffiti(i).save(os.path.join(out_dir, f"graffiti_{i}.png"))
    for i in range(4):
        poster(i).save(os.path.join(out_dir, f"poster_{i}.png"))
    flag_rebel().save(os.path.join(out_dir, "flag_rebel.png"))
    flag_regime().save(os.path.join(out_dir, "flag_regime.png"))
    banner_regime().save(os.path.join(out_dir, "banner_regime.png"))
    banner_rebel().save(os.path.join(out_dir, "banner_rebel.png"))
    ui_emblems(out_dir)
    particle_textures(out_dir)
    concrete().save(os.path.join(out_dir, "concrete.png"))
    gravel().save(os.path.join(out_dir, "gravel.png"))
    for i in range(2):
        billboard(i).save(os.path.join(out_dir, f"billboard_{i}.png"))
