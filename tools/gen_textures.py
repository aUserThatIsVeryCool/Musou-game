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


def cobblestone(size=1024, seed=7):
    rng = random.Random(seed)
    base = np.zeros((size, size, 3), np.float32)
    img = Image.new("RGB", (size, size), (46, 44, 42))
    d = ImageDraw.Draw(img)
    rows = 16
    rh = size / rows
    for r in range(rows):
        off = (r % 2) * 0.5
        cols = 12
        cw = size / cols
        for c in range(-1, cols + 1):
            x0 = (c + off) * cw + rng.uniform(-3, 3)
            y0 = r * rh + rng.uniform(-2, 2)
            g = rng.randint(78, 120)
            tint = (g + rng.randint(-6, 6), g - rng.randint(0, 6), g - rng.randint(4, 12))
            box = [x0 + 3, y0 + 3, x0 + cw - 3, y0 + rh - 3]
            for dx in (-size, 0, size):
                d.rounded_rectangle([box[0] + dx, box[1], box[2] + dx, box[3]], radius=int(rh * 0.3), fill=tint)
    a = np.asarray(img).astype(np.float32)
    n1 = _tile_noise(size, 16, seed)
    n2 = _tile_noise(size, 64, seed + 1)
    a *= (0.8 + 0.3 * n1 + 0.15 * n2)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def asphalt(size=512, seed=9):
    n1 = _tile_noise(size, 8, seed)
    n2 = _tile_noise(size, 128, seed + 1)
    v = 50 + 18 * n1 + 22 * n2
    a = np.stack([v, v, v * 1.04], -1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def plaza_tiles(size=1024, seed=11):
    img = Image.new("RGB", (size, size), (120, 116, 108))
    d = ImageDraw.Draw(img)
    n = 8
    s = size / n
    rng = random.Random(seed)
    for i in range(n):
        for j in range(n):
            g = rng.randint(150, 176)
            col = (g, g - 4, g - 12) if (i + j) % 2 == 0 else (g - 30, g - 34, g - 40)
            d.rectangle([i * s + 2, j * s + 2, (i + 1) * s - 2, (j + 1) * s - 2], fill=col)
    a = np.asarray(img).astype(np.float32)
    a *= (0.85 + 0.25 * _tile_noise(size, 16, seed))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def dirt(size=512, seed=13):
    n1 = _tile_noise(size, 8, seed)
    n2 = _tile_noise(size, 96, seed + 1)
    v = 0.6 + 0.3 * n1 + 0.25 * n2
    a = np.stack([96 * v, 80 * v, 60 * v], -1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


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
