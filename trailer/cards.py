"""The third trailer's title cards. They look like the game's own menus: cream letters knocked out of a slanted red
block, ink on torn paper, a rubber stamp - and they move: they slam, slide and drift with the music.

A card is a list of layers, each a small picture with a place on the 1920x1080 frame and a way to come in; frames()
draws it picture by picture. Fonts and textures are the game's (Oswald, SIL Open Font License; assets/textures/ui)."""
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(HERE, "..", "assets", "textures", "ui")
W, H, FPS = 1920, 1080, 30
RED = (204, 28, 23)
INK = (19, 17, 17)
CREAM = (242, 232, 209)
GOLD = (255, 199, 71)

_fonts = {}


def oswald(size, weight="Bold"):
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(os.path.join(HERE, "fonts", "Oswald.ttf"), size)
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


def text_size(s, f, track=0.0):
    return sum(f.getlength(c) for c in s) + track * (len(s) - 1)


def write(d, x, y, s, f, fill, track=0.0):
    """Letters one by one, `track` pixels apart; y is the top of a capital letter."""
    top = f.getbbox("H")[1]
    for c in s:
        d.text((x, y - top), c, font=f, fill=fill)
        x += f.getlength(c) + track


def cap(f):
    b = f.getbbox("H")
    return b[3] - b[1]


def _tile(name, size, mode):
    t = Image.open(os.path.join(UI, name + ".png")).convert(mode)
    out = Image.new(mode, size)
    for y in range(0, size[1], t.height):
        for x in range(0, size[0], t.width):
            out.paste(t, (x, y))
    return out


def _smooth(shape, size):
    """A polygon as a mask with soft edges."""
    m = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(m).polygon([(x * 4, y * 4) for x, y in shape], fill=255)
    return m.resize(size, Image.LANCZOS)


def red_block(words, px, pad=(0.55, 0.36), slant=0.30, grain=0.35, track=0.0):
    """Cream letters on a slanted red block worn by print grain."""
    f = oswald(px)
    ch = cap(f)
    tw = text_size(words, f, track)
    s = int(ch * slant * 1.6)
    w, h = int(tw + 2 * pad[0] * px + s), int(ch + 2 * pad[1] * px)
    shape = [(s, 0), (w, 0), (w - s, h), (0, h)]
    im = Image.new("RGBA", (w, h), RED + (255,))
    g = _tile("grain", (w, h), "RGBA")
    im.paste(INK, (0, 0), g.split()[3].point(lambda v: int(v * grain)))
    write(ImageDraw.Draw(im), (w - tw) / 2, (h - ch) / 2, words, f, CREAM, track)
    im.putalpha(_smooth(shape, (w, h)))
    return im


def paper(words, px, pad=(0.7, 0.42), track=None, seed=4, color=INK):
    """Ink on a strip of torn paper."""
    f = oswald(px, "SemiBold")
    track = px * 0.12 if track is None else track
    ch = cap(f)
    tw = text_size(words, f, track)
    w, h = int(tw + 2 * pad[0] * px), int(ch + 2 * pad[1] * px)
    rng = random.Random(seed)
    step, amp = 11.0, max(3.0, px * 0.07)
    pts = []
    for a, b, inward in [((0, 0), (w, 0), (0, 1)), ((w, 0), (w, h), (-1, 0)), ((w, h), (0, h), (0, -1)), ((0, h), (0, 0), (1, 0))]:
        n = max(1, int((abs(b[0] - a[0]) + abs(b[1] - a[1])) / step))
        for i in range(n):
            k = i / n
            o = rng.uniform(0, amp) * (2.0 if rng.random() < 0.12 else 1.0) if i else 0.0
            pts.append((a[0] + (b[0] - a[0]) * k + inward[0] * o, a[1] + (b[1] - a[1]) * k + inward[1] * o))
    im = _tile("paper", (w, h), "RGB")
    im = ImageChops.multiply(im, Image.new("RGB", (w, h), (246, 236, 212))).convert("RGBA")
    write(ImageDraw.Draw(im), (w - tw) / 2, (h - ch) / 2, words, f, color, track)
    im.putalpha(_smooth(pts, (w, h)))
    return im


def plain(words, px, color=CREAM, track=0.0, weight="Bold", glow=0.75):
    """Letters alone, with a soft dark glow behind them so that they read on bright pictures."""
    f = oswald(px, weight)
    m = int(px * 0.45)
    w, h = int(text_size(words, f, track)) + 2 * m, cap(f) + 2 * m
    letters = Image.new("RGBA", (w, h), color + (0,))
    write(ImageDraw.Draw(letters), m, m, words, f, color + (255,), track)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    a = letters.split()[3].filter(ImageFilter.GaussianBlur(px * 0.11)).point(lambda v: min(255, int(v * 1.9 * glow)))
    out.putalpha(a)
    out.alpha_composite(letters)
    return out


def stamp(words, px, sub="", color=RED, turn=-4.0):
    """A rubber stamp in worn ink."""
    f = oswald(px)
    fs = oswald(int(px * 0.34), "SemiBold")
    ch, cs = cap(f), cap(fs) if sub else 0
    tw = max(text_size(words, f), text_size(sub, fs, px * 0.03) if sub else 0)
    p = int(px * 0.34)
    w, h = int(tw + 2 * p), int(ch + (cs + px * 0.22 if sub else 0) + 2 * p)
    im = Image.new("RGBA", (w, h), color + (0,))
    d = ImageDraw.Draw(im)
    b = max(4, int(px * 0.055))
    d.rectangle([0, 0, w - 1, h - 1], outline=color + (255,), width=b)
    d.rectangle([b * 2, b * 2, w - 1 - b * 2, h - 1 - b * 2], outline=color + (255,), width=max(2, b // 3))
    write(d, (w - text_size(words, f)) / 2, p, words, f, color + (255,))
    if sub:
        write(d, (w - text_size(sub, fs, px * 0.03)) / 2, p + ch + px * 0.22, sub, fs, color + (255,), px * 0.03)
    worn = _tile("stamp_mask", (w, h), "L")
    im.putalpha(ImageChops.multiply(im.split()[3], worn))
    return im.rotate(turn, resample=Image.BICUBIC, expand=True)


# --- how things move ---------------------------------------------------------------------------------------------------

def out_cubic(t):
    return 1.0 - (1.0 - min(max(t, 0.0), 1.0)) ** 3


def out_back(t, k=1.6):
    t = min(max(t, 0.0), 1.0) - 1.0
    return t * t * ((k + 1) * t + k) + 1.0


class Layer:
    """`image` with its middle at (x, y). `how`: slam (from big to its size), slide (from the left; negative `far`: from
    the right), rise, fade or cut; it starts `wait` seconds into the card and takes `take` seconds. `drift`: how much it
    grows until the card is over."""

    def __init__(self, image, x, y, how="fade", wait=0.0, take=0.2, far=900, drift=0.0, dim=1.0):
        self.image, self.x, self.y, self.how, self.wait, self.take = image, x, y, how, wait, take
        self.far, self.drift, self.dim = far, drift, dim

    def draw(self, canvas, t, dur, leave):
        t -= self.wait
        if t < 0.0:
            return
        k = min(1.0, t / self.take) if self.take > 0 else 1.0
        x, y, size, alpha = self.x, self.y, 1.0, 1.0
        if self.how == "slam":
            size = 1.0 + 0.55 * (1.0 - out_cubic(k))
            alpha = min(1.0, k * 2.5)
        elif self.how == "slide":
            x -= self.far * (1.0 - out_back(k, 0.9))
            alpha = min(1.0, k * 3.0)
        elif self.how == "rise":
            y += 46 * (1.0 - out_cubic(k))
            alpha = k
        elif self.how == "fade":
            alpha = k
        size *= 1.0 + self.drift * (t / max(dur, 0.01))
        left = dur - self.wait - t
        if leave > 0 and left < leave:
            alpha *= max(0.0, left / leave)
        alpha *= self.dim
        if alpha <= 0.003:
            return
        im = self.image
        if abs(size - 1.0) > 0.0005:
            im = im.resize((max(1, round(im.width * size)), max(1, round(im.height * size))), Image.BICUBIC)
        if alpha < 0.997:
            im = im.copy()
            im.putalpha(im.split()[3].point(lambda v: int(v * alpha)))
        px, py = round(x - im.width / 2), round(y - im.height / 2)
        if px >= W or py >= H or px + im.width <= 0 or py + im.height <= 0:
            return
        cx, cy = max(0, -px), max(0, -py)
        canvas.alpha_composite(im, (max(0, px), max(0, py)), (cx, cy))


class Card:
    """Layers that belong together; the last `leave` seconds they fade out (0: they are cut)."""

    def __init__(self, layers, leave=0.25, back=None):
        self.layers, self.leave, self.back = layers, leave, back

    def frame(self, t, dur):
        im = Image.new("RGBA", (W, H), self.back or (0, 0, 0, 0))
        for l in self.layers:
            l.draw(im, t, dur, self.leave)
        return im

    def frames(self, dur):
        for i in range(round(dur * FPS)):
            yield self.frame(i / FPS, dur)


# --- the kinds of cards ------------------------------------------------------------------------------------------------

def _left(im, x, y, **kw):
    """A layer whose left edge is at x."""
    return Layer(im, x + im.width / 2, y, **kw)


def statement(words, y=860, px=92, dur=4.0):
    """A sentence the story tells: letters that drift apart, a red line drawn under them."""
    im = plain(words, px, track=px * 0.10)
    line = Image.new("RGBA", (190, 7), RED + (255,))
    return Card([Layer(im, W / 2, y, "fade", 0.0, 0.7, drift=0.05), Layer(line, W / 2, y + px * 0.86, "slide", 0.35, 0.5, far=120)],
                leave=0.6)


def stage(number, name, sub):
    head = paper("STAGE %d" % number, 34, seed=number)
    block = red_block(name, 104)
    line = plain(sub, 32, track=2.0, weight="Medium")
    x, y = 96, 852
    return Card([_left(block, x, y, how="slide", take=0.24, far=1100),
                 _left(head, x + 34, y - block.height / 2 - 8, how="slide", wait=0.10, take=0.22, far=700),
                 _left(line, x + 4, y + block.height / 2 + 40, how="fade", wait=0.30, take=0.3)], leave=0.18)


def tyrant(name, rank):
    """A boss: one word, slammed onto the beat."""
    block = red_block(name, 168, pad=(0.42, 0.30))
    head = paper(rank, 38, seed=len(name))
    x, y = W / 2, 866
    return Card([Layer(block, x, y, "slam", 0.0, 0.13, drift=0.035), Layer(head, x, y - block.height / 2 - 6, "slam", 0.07, 0.12)], leave=0.0)


def fighter(name, title, right=False):
    block = red_block(name, 96)
    strip = paper(title.upper(), 34, seed=len(title))
    y = 868
    if right:
        x = W - 96 - block.width
        return Card([Layer(block, x + block.width / 2, y, "slide", 0.0, 0.2, far=-1000),
                     Layer(strip, x + block.width - 40 - strip.width / 2, y + block.height / 2 + 14, "slide", 0.1, 0.2, far=-700)], leave=0.12)
    return Card([_left(block, 96, y, how="slide", take=0.2, far=1000),
                 _left(strip, 96 + 26, y + block.height / 2 + 14, how="slide", wait=0.1, take=0.2, far=700)], leave=0.12)


def shout(words, y=150, px=88, how="slam"):
    """A short claim on a red block at the top or the bottom of the picture."""
    return Card([Layer(red_block(words, px), W / 2, y, how, 0.0, 0.16 if how == "slam" else 0.24, far=1500, drift=0.03)], leave=0.15)


def whisper(words, y=930, px=60):
    return Card([Layer(plain(words, px, track=px * 0.22, weight="SemiBold"), W / 2, y, "fade", 0.0, 0.5, drift=0.04)], leave=0.12)


def logo(tagline="", footer="", at=0.0):
    """The game's title as on its front page, large, on near black."""
    block = red_block("RED BANNER", 256, pad=(0.32, 0.26), slant=0.24, grain=0.4)
    strip = paper("UPRISING", 80, track=42, seed=4)
    y = 452
    left = W / 2 - block.width / 2
    ls = [Layer(block, W / 2, y, "slam", at, 0.16, drift=0.03),
          Layer(strip, left + 60 + strip.width / 2, y + block.height / 2 + 34, "slam", at + 0.14, 0.14, drift=0.03)]
    if tagline:
        ls.append(Layer(plain(tagline, 50, track=9.0, weight="Medium"), W / 2, y + block.height / 2 + 210, "fade", at + 1.1, 0.6))
    if footer:
        ls.append(Layer(plain(footer, 30, color=(170, 162, 148), weight="Regular"), W / 2, H - 72, "fade", at + 1.6, 0.6))
    return Card(ls, leave=0.0)


def credits(lines):
    """Small print at the very end: headings in cream, the rest a little darker."""
    y = H / 2 - len(lines) * 30 - sum(s.startswith("#") for s in lines) * 16
    ls = []
    for s in lines:
        head = s.startswith("#")
        y += 34 if head else 0
        ls.append(Layer(plain(s.lstrip("# "), 40 if head else 36, CREAM if head else (190, 182, 166), weight="SemiBold" if head else "Regular", glow=0.0),
                        W / 2, y, "fade", 0.0, 0.5))
        y += 64 if head else 58
    return Card(ls, leave=0.7)


def poster(frame, note="TRAILER"):
    """The picture for the README: a moment of the trailer, the title and a play button."""
    im = frame.convert("RGBA").resize((W, H), Image.LANCZOS)
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    dark.putalpha(Image.linear_gradient("L").resize((W, H)).point(lambda v: int(190 * max(0.0, (v / 255 - 0.5) * 2) ** 1.4)))
    im.alpha_composite(dark)
    block = red_block("RED BANNER", 168, pad=(0.32, 0.26), slant=0.24, grain=0.4)
    strip = paper("UPRISING", 54, track=26, seed=4)
    x, y = 84, H - 96 - strip.height - block.height
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 190), (x + 8, y + 12), block.split()[3])
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(16)))
    im.alpha_composite(block, (x, y))
    im.alpha_composite(strip, (x + 34, y + block.height - 14))
    big = Image.new("RGBA", (640, 640), (0, 0, 0, 0))           # drawn large, for smooth edges
    d = ImageDraw.Draw(big)
    d.ellipse([20, 20, 620, 620], fill=(0, 0, 0, 130), outline=CREAM + (255,), width=30)
    d.polygon([(235, 175), (235, 465), (480, 320)], fill=CREAM + (255,))
    im.alpha_composite(big.resize((184, 184), Image.LANCZOS), (W - 184 - 110, y + 8))
    w = plain(note, 46, track=8.0, weight="SemiBold")
    im.alpha_composite(w, (W - 110 - 92 - w.width // 2, y + 8 + 184 - 2))
    return im.convert("RGB")


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n, c, t in [("statement", statement("THEY TOOK THE CITY"), 2.0), ("stage", stage(4, "THE HARBOUR", "Docks of Kaldor, noon"), 1.0),
                    ("tyrant", tyrant("KREUTZ", "COLONEL"), 0.6), ("fighter", fighter("NO. 307", "The Nobody"), 1.0),
                    ("shout", shout("HUNDREDS OF SOLDIERS"), 1.0), ("whisper", whisper("ONE AGAINST A THOUSAND"), 1.0),
                    ("logo", logo("FIVE STAGES.  NINE FIGHTERS.  ONE UPRISING.", "Made with Godot 4.8"), 3.0)]:
        c.frame(t, 4.0).save(os.path.join(out, n + ".png"))
