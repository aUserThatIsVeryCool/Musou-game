"""Title cards for the trailer, drawn with PIL as transparent 1920x1080 PNGs.

Fonts: Bebas Neue and Oswald (SIL Open Font License, see trailer/fonts/).
The logo is typographic only - no emblem."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import os

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
RED = (196, 30, 32, 255)
WHITE = (242, 236, 226, 255)
GREY = (200, 192, 182, 255)


def font(name: str, size: int, weight: str = "") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    if weight:
        f.set_variation_by_name(weight)
    return f


def bebas(size):
    return font("BebasNeue-Regular.ttf", size)


def oswald(size, weight="Regular"):
    return font("Oswald.ttf", size, weight)


def _spaced(draw, xy, text, f, fill, spacing, anchor="la"):
    """Draws text with extra letter spacing; returns its width. anchor: la (left) or ma (centred)."""
    widths = [draw.textlength(c, font=f) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x, y = xy
    if anchor == "ma":
        x -= total / 2
    for c, w in zip(text, widths):
        draw.text((x, y), c, font=f, fill=fill)
        x += w + spacing
    return total


def _shadowed(layer: Image.Image, radius=10, opacity=150) -> Image.Image:
    """A soft dark glow under the text, so it reads on bright footage."""
    a = layer.split()[3]
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, v * opacity // 100)))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.alpha_composite(sh)
    out.alpha_composite(layer)
    return out


def statement(lines, size=118, y=None, sub=None, bg=False):
    """Centred trailer statement in capitals, optional smaller line under it."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255 if bg else 0))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = bebas(size)
    lh = int(size * 0.98)
    total = lh * len(lines) + (int(size * 0.55) if sub else 0)
    y0 = (H - total) // 2 if y is None else y
    for i, line in enumerate(lines):
        _spaced(d, (W / 2, y0 + i * lh), line, f, WHITE, size * 0.06, "ma")
    if sub:
        fs = oswald(int(size * 0.30), "Medium")
        _spaced(d, (W / 2, y0 + lh * len(lines) + int(size * 0.12)), sub.upper(), fs, RED, size * 0.05, "ma")
    im.alpha_composite(_shadowed(layer, 12, 170))
    return im


def name_card(name, title, side="left"):
    """Lower-third fighter card: a red bar, the name and the nickname."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fn = bebas(132)
    ft = oswald(40, "Medium")
    x = 120 if side == "left" else W - 120
    y = 760
    wn = d.textlength(name, font=fn) + 0.05 * 132 * (len(name) - 1)
    wt = d.textlength(title.upper(), font=ft) + 9 * (len(title) - 1)
    width = max(wn, wt)
    bx = x if side == "left" else x - width
    d.rectangle([bx, y - 18, bx + 90, y - 8], fill=RED)
    _spaced(d, (bx, y), name, fn, WHITE, 0.05 * 132)
    _spaced(d, (bx + 4, y + 128), title.upper(), ft, RED, 9)
    im.alpha_composite(_shadowed(layer, 10, 160))
    return im


def logo(tagline="One against a thousand.", footer=""):
    """The end card: RED BANNER / UPRISING on black."""
    im = Image.new("RGBA", (W, H), (6, 5, 6, 255))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = bebas(300)
    word1, word2 = "RED ", "BANNER"
    w1 = d.textlength(word1, font=f)
    w2 = d.textlength(word2, font=f)
    x = (W - (w1 + w2)) / 2
    y = 250
    d.text((x, y), word1, font=f, fill=RED)
    d.text((x + w1, y), word2, font=f, fill=WHITE)
    fs = oswald(64, "SemiBold")
    sub = "UPRISING"
    sw = _spaced(d, (W / 2, y + 300), sub, fs, WHITE, 34, "ma")
    ly = y + 300 + 46
    d.rectangle([W / 2 - sw / 2 - 260, ly - 2, W / 2 - sw / 2 - 40, ly + 2], fill=RED)
    d.rectangle([W / 2 + sw / 2 + 40, ly - 2, W / 2 + sw / 2 + 260, ly + 2], fill=RED)
    ft = oswald(40, "Light")
    d.text((W / 2, y + 430), tagline, font=ft, fill=GREY, anchor="ma")
    if footer:
        d.text((W / 2, H - 90), footer, font=oswald(26, "Light"), fill=(150, 142, 134, 255), anchor="ma")
    im.alpha_composite(layer)
    return im


def credits_card(lines):
    """Small-print music / sound credits at the very end."""
    im = Image.new("RGBA", (W, H), (6, 5, 6, 255))
    d = ImageDraw.Draw(im)
    f = oswald(30, "Light")
    fh = oswald(34, "Medium")
    y = H / 2 - len(lines) * 23
    for line in lines:
        head = line.startswith("#")
        d.text((W / 2, y), line.lstrip("# "), font=fh if head else f, fill=WHITE if head else GREY, anchor="ma")
        y += 50 if head else 44
    return im


def poster(frame: Image.Image) -> Image.Image:
    """README thumbnail: a frame of the trailer, darkened at the bottom, with the title and a play button."""
    im = frame.convert("RGBA").resize((W, H))
    shade = Image.new("L", (1, H))
    for y in range(H):
        shade.putpixel((0, y), int(215 * max(0.0, (y - H * 0.45) / (H * 0.55)) ** 1.3))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    dark.putalpha(shade.resize((W, H)))
    im.alpha_composite(dark)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = bebas(190)
    w1 = d.textlength("RED ", font=f)
    w2 = d.textlength("BANNER", font=f)
    x, y = (W - (w1 + w2)) / 2, H - 330
    d.text((x, y), "RED ", font=f, fill=RED)
    d.text((x + w1, y), "BANNER", font=f, fill=WHITE)
    _spaced(d, (W / 2, y + 196), "UPRISING  ·  TRAILER", oswald(44, "SemiBold"), WHITE, 18, "ma")
    cx, cy, r = W / 2, H * 0.36, 92
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0, 120), outline=WHITE, width=6)
    d.polygon([(cx - 30, cy - 46), (cx - 30, cy + 46), (cx + 50, cy)], fill=WHITE)
    im.alpha_composite(_shadowed(layer, 12, 170))
    return im.convert("RGB")


if __name__ == "__main__":
    out = os.path.join(HERE, "_preview")
    os.makedirs(out, exist_ok=True)
    statement(["FOURTEEN YEARS", "UNDER THE DIRECTORATE"]).save(f"{out}/statement.png")
    name_card("MARA KADE", "The Red Banner").save(f"{out}/name.png")
    logo(footer="Made with Godot 4").save(f"{out}/logo.png")
    print("saved previews in", out)
