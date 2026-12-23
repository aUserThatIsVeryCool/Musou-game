"""The rebels' slogans on the walls and the ageing of the Directorate's posters (used by gen_textures.py).

graffiti(i): slogans painted with a broad brush, letter by letter: every stroke is a bundle of bristles that runs
dry towards its end, with drips below and spatter around. The paint is grey-white; the game tints it (red on
plaster, whitewash on brick, see Level.graffiti).
aged(img): a printed sheet that has hung on a wall for a while: paste wrinkles, folds, washed-out ink, rain streaks,
torn corners with the white core of the paper along the tear and scraps of the poster before underneath.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# letters as brush strokes in a 1 x 1 box (y down); three and more points are a curve
GLYPHS = {
    "A": (0.95, [[(0, 1), (0.46, 0)], [(0.46, 0), (1, 1.02)], [(0.2, 0.67), (0.84, 0.63)]]),
    "B": (0.8, [[(0.03, 0), (0, 1)], [(0, 0.02), (0.62, 0.03), (0.8, 0.24), (0.55, 0.45), (0.05, 0.49)],
                [(0.05, 0.49), (0.72, 0.53), (0.95, 0.75), (0.62, 0.97), (0, 1)]]),
    "C": (0.8, [[(0.97, 0.17), (0.6, 0), (0.16, 0.18), (0, 0.52), (0.16, 0.85), (0.6, 1), (0.98, 0.83)]]),
    "D": (0.85, [[(0.03, 0), (0, 1)], [(0, 0.01), (0.62, 0.1), (0.96, 0.5), (0.62, 0.92), (0, 1)]]),
    "E": (0.72, [[(0.03, 0), (0, 1)], [(0, 0.02), (0.92, 0)], [(0.02, 0.5), (0.74, 0.47)], [(0, 1), (0.95, 0.96)]]),
    "F": (0.7, [[(0.03, 0), (0, 1.02)], [(0, 0.02), (0.95, 0)], [(0.02, 0.5), (0.74, 0.47)]]),
    "G": (0.88, [[(0.95, 0.15), (0.6, 0), (0.16, 0.18), (0, 0.52), (0.16, 0.86), (0.6, 1), (0.95, 0.84)],
                 [(0.95, 0.9), (0.94, 0.56)], [(0.58, 0.58), (0.98, 0.55)]]),
    "H": (0.85, [[(0.03, 0), (0, 1)], [(0.95, 0), (0.96, 1.02)], [(0, 0.53), (0.95, 0.48)]]),
    "I": (0.22, [[(0.5, 0), (0.48, 1)]]),
    "K": (0.82, [[(0.03, 0), (0, 1)], [(0.88, 0), (0.05, 0.56)], [(0.27, 0.42), (0.98, 1.02)]]),
    "L": (0.68, [[(0.03, 0), (0, 1)], [(0, 1), (0.92, 0.96)]]),
    "M": (1.1, [[(0, 1), (0.08, 0)], [(0.08, 0), (0.5, 0.66)], [(0.5, 0.66), (0.93, 0)], [(0.93, 0), (1, 1.02)]]),
    "N": (0.88, [[(0, 1), (0.03, 0)], [(0.03, 0), (0.94, 1)], [(0.94, 1), (0.96, 0)]]),
    "O": (0.92, [[(0.55, 0.01), (0.14, 0.14), (0, 0.5), (0.14, 0.87), (0.5, 1), (0.87, 0.86), (1, 0.5), (0.86, 0.13), (0.45, 0)]]),
    "P": (0.76, [[(0.03, 0), (0, 1.02)], [(0, 0.03), (0.68, 0.03), (0.92, 0.28), (0.64, 0.53), (0.03, 0.57)]]),
    "R": (0.82, [[(0.03, 0), (0, 1)], [(0, 0.03), (0.66, 0.03), (0.88, 0.26), (0.62, 0.5), (0.03, 0.54)],
                 [(0.36, 0.54), (0.98, 1.02)]]),
    "S": (0.76, [[(0.94, 0.14), (0.5, 0), (0.08, 0.14), (0.14, 0.4), (0.5, 0.5), (0.88, 0.62), (0.94, 0.86), (0.48, 1),
                  (0.02, 0.86)]]),
    "T": (0.86, [[(0.5, 0.02), (0.47, 1.02)], [(0, 0.03), (1, 0)]]),
    "U": (0.84, [[(0, 0), (0.03, 0.66), (0.24, 0.96), (0.5, 1), (0.77, 0.95), (0.94, 0.66), (0.96, 0)]]),
    "V": (0.92, [[(0, 0), (0.47, 1.01)], [(0.47, 1.01), (1, 0)]]),
    "W": (1.2, [[(0, 0), (0.25, 1)], [(0.25, 1), (0.5, 0.3)], [(0.5, 0.3), (0.76, 1)], [(0.76, 1), (1, 0)]]),
    "Y": (0.86, [[(0, 0), (0.48, 0.5)], [(1, 0), (0.48, 0.5)], [(0.48, 0.5), (0.45, 1.02)]]),
    "!": (0.2, [[(0.55, 0), (0.48, 0.68)], [(0.46, 0.92), (0.5, 0.98)]]),
    " ": (0.45, []),
}
SLOGANS = [["RISE", "UP!"], ["BREAK", "THE", "CHAINS"], None, ["FREE", "ILYA"], ["NO", "MORE", "FEAR"], ["WE ARE", "MANY"],
           ["GENERAL", "STRIKE"], ["VORN", "MUST", "FALL"], ["NO", "MORE", "LIES"]]


def _curve(pts, step=2.0):
    """Points about `step` apart along a line or a Catmull-Rom curve."""
    p = np.array(pts, np.float64)
    if len(p) == 2:
        n = max(2, int(np.linalg.norm(p[1] - p[0]) / step))
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        n = max(2, int(np.linalg.norm(q[i + 1] - q[i]) / step))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2
                          + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    return np.vstack(out + [q[-2][None]])


def _stroke(d, tone, rng, pts, w, paint=1.0):
    """One pull of the brush: a bundle of bristles. d: the mask, tone: how thick the paint lies."""
    path = _curve(pts)
    n = len(path)
    if n < 2:
        return
    wob = np.cumsum(rng.normal(0, 0.05, (n, 2)), axis=0)      # the hand isn't quite steady
    path = path + wob - np.linspace(0, 1, n)[:, None] * wob[-1] * 0.5
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nrm = np.stack([-t[:, 1], t[:, 0]], axis=1)
    s = np.linspace(0, 1, n)
    press = w * 0.5 * (0.92 + 0.13 * np.sin(s * 5 + rng.uniform(0, 6)) + 0.1 * (s < 0.06))
    bristles = 15
    load = paint * rng.uniform(0.85, 1.25)
    for k in range(bristles):
        o = (k / (bristles - 1) * 2 - 1)
        line = path + nrm * (o * press)[:, None] + np.cumsum(rng.normal(0, 0.03, n))[:, None] * nrm
        dry = load - s * rng.uniform(0.5, 1.15) - 0.25 * abs(o) ** 3 + 0.16 * np.sin(s * rng.uniform(8, 30) + rng.uniform(0, 6))
        first = int(rng.uniform(0, 0.03) * n)
        last = n - int(rng.uniform(0, 0.05) * n)
        lum = int(np.clip(205 + rng.normal(0, 20), 150, 255))
        bw = max(2, int(round(w / bristles * rng.uniform(1.15, 1.9))))
        seg = []
        for i in range(first, last):
            if dry[i] > -0.12 or rng.random() < 0.25:
                seg.append((float(line[i, 0]), float(line[i, 1])))
            elif len(seg) > 1:
                d.line(seg, fill=255, width=bw, joint="curve")
                tone.line(seg, fill=lum, width=bw, joint="curve")
                seg = []
            else:
                seg = []
        if len(seg) > 1:
            d.line(seg, fill=255, width=bw, joint="curve")
            tone.line(seg, fill=lum, width=bw, joint="curve")
    # paint runs down from where the brush was fullest
    for _ in range(rng.poisson(0.55 * paint)):
        i = int(n * rng.random() ** 1.6)
        x, y = path[min(i, n - 1)]
        x += rng.uniform(-0.35, 0.35) * w
        length = w * (0.6 + rng.exponential(1.1))
        dw = rng.uniform(0.05, 0.1) * w
        d.line([(x, y), (x + rng.uniform(-1, 1), y + length)], fill=255, width=max(2, int(dw)))
        d.ellipse([x - dw * 0.8, y + length - dw, x + dw * 0.8, y + length + dw * 1.1], fill=255)
        tone.line([(x, y), (x, y + length)], fill=225, width=max(2, int(dw)))


def graffiti(kind, size=512):
    k = 2
    n = size * k
    rng = np.random.default_rng(900 + kind * 13)
    mask, tone = Image.new("L", (n, n), 0), Image.new("L", (n, n), 210)
    d, td = ImageDraw.Draw(mask), ImageDraw.Draw(tone)
    lines = SLOGANS[kind]
    if lines is None:                                          # the three arrows in a ring
        w = n * 0.075
        c, r = n * 0.5, n * 0.4
        ring = [(c + r * math.cos(a) * (1 + 0.012 * math.sin(3 * a)), c + r * math.sin(a)) for a in np.linspace(-1.2, 5.25, 26)]
        _stroke(d, td, rng, ring, w, 1.7)
        u = np.array([-math.sqrt(0.5), math.sqrt(0.5)])       # down to the left
        v = np.array([math.sqrt(0.5), math.sqrt(0.5)])
        for o in (-1, 0, 1):
            m = np.array([c, c]) + v * o * n * 0.165
            half = n * (0.25 if o == 0 else 0.215)
            tip = m + u * half
            _stroke(d, td, rng, [tuple(m - u * half), tuple(tip)], w * 0.95, 1.4)
            for sg in (-1, 1):
                _stroke(d, td, rng, [tuple(tip), tuple(tip - u * n * 0.085 + v * sg * n * 0.085)], w * 0.8, 1.6)
    else:
        rows = len(lines)
        margin = n * 0.07
        lh = (n - 2 * margin) / rows
        for ri, text in enumerate(lines):
            h = lh * 0.74
            gap = 0.24
            total = sum(GLYPHS[c][0] for c in text) + gap * (len(text) - 1)
            sx = min((n - 2 * margin) / total, h * 0.78)
            hh = min(h, sx * 1.75)
            x = (n - total * sx) / 2 + rng.uniform(-0.02, 0.02) * n
            y0 = margin + ri * lh + (lh - hh) / 2
            tilt = rng.uniform(-0.035, 0.02)
            w = min(hh * 0.2, sx * 0.3)
            for c in text:
                gw, strokes = GLYPHS[c]
                k1 = rng.uniform(0.94, 1.06)
                dy = rng.uniform(-0.03, 0.03) * hh + (x - n / 2) * tilt
                for st in strokes:
                    _stroke(d, td, rng, [(x + px * gw * sx + rng.uniform(-0.02, 0.02) * sx,
                                          y0 + dy + py * hh * k1 + rng.uniform(-0.015, 0.015) * hh) for px, py in st], w, 1.35)
                x += (gw + gap) * sx
    for _ in range(34):                                        # spatter
        x, y = rng.uniform(0.05, 0.95, 2) * n
        r = rng.exponential(1.8) + 0.8
        d.ellipse([x - r, y - r * 1.15, x + r, y + r * 1.15], fill=255)
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(1.1)).resize((size, size), Image.LANCZOS)).astype(np.float32) / 255
    t = np.asarray(tone.filter(ImageFilter.GaussianBlur(1.0)).resize((size, size), Image.LANCZOS)).astype(np.float32) / 255
    # the wall's roughness eats into the paint
    grain = np.asarray(Image.fromarray(rng.integers(0, 256, (size, size), np.uint8)).filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32)
    grain = (grain - grain.mean()) / (grain.std() + 1e-6)
    a = np.clip(m * (0.93 + 0.1 * grain) * 1.08 - 0.05, 0, 1)
    rgb = np.clip(t * (1 + 0.05 * grain), 0, 1) * 255
    return Image.fromarray(np.dstack([rgb, rgb, rgb, a * 255]).astype(np.uint8), "RGBA")


def _noise(rng, w, h, cell):
    n = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    return np.asarray(Image.fromarray(n, "F").resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC))[cell:cell + h, cell:cell + w]


def _rough(rng, w, h):
    return _noise(rng, w, h, 96) * 0.5 + _noise(rng, w, h, 34) * 0.28 + _noise(rng, w, h, 12) * 0.15 + _noise(rng, w, h, 5) * 0.07


def aged(img, seed, tears=3):
    rng = np.random.default_rng(seed)
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    paper = np.array([0.84, 0.79, 0.68], np.float32)
    # the ink has faded and the sun has been at it, more towards the top
    fade = 0.1 + 0.1 * _rough(rng, w, h) + 0.05 * (1 - yy / h)
    a = a * (1 - fade[..., None]) + paper * 0.82 * fade[..., None]
    # wrinkles in the paste, two folds from the bundle it came in, and the slow buckling of damp paper
    shade = np.zeros((h, w), np.float32)
    worn = np.zeros((h, w), np.float32)

    def crease(cx, cy, th, length, s, k, wear):
        c, sn = math.cos(th), math.sin(th)
        u = (xx - cx) * c + (yy - cy) * sn
        v = -(xx - cx) * sn + (yy - cy) * c
        v = v + length * 0.05 * np.sin(u / length * rng.uniform(3, 7) + rng.uniform(0, 6))
        env = np.exp(-(u / length) ** 2 * 3)
        np.add(shade, env * (-v / s) * np.exp(-v * v / (2 * s * s)) * k, out=shade)
        np.add(worn, env * np.exp(-v * v / (2 * (s * 0.35) ** 2)) * wear, out=worn)

    for _ in range(30):
        crease(rng.uniform(0, w), rng.uniform(0, h), rng.normal(math.pi / 2, 0.5) if rng.random() < 0.6 else rng.uniform(0, math.pi),
               rng.uniform(0.08, 0.34) * h, rng.uniform(2.0, 6.0), rng.uniform(0.07, 0.17), rng.uniform(0.0, 0.3))
    crease(w * 0.5, h * 0.5 + rng.uniform(-6, 6), rng.normal(0, 0.008), w * 3, 3.0, 0.16, 0.42)
    crease(w * 0.5 + rng.uniform(-6, 6), h * 0.5, math.pi / 2 + rng.normal(0, 0.008), h * 3, 3.0, 0.14, 0.36)
    gx = np.gradient(_noise(rng, w, h, 110) + 0.4 * _noise(rng, w, h, 48), axis=1) * 16
    a = a * (1 + shade + np.clip(gx, -0.16, 0.16))[..., None]
    flake = np.clip(worn * (0.55 + 0.9 * _noise(rng, w, h, 7)) - 0.12, 0, 0.7)
    a = a * (1 - flake[..., None]) + paper * flake[..., None]
    # rain has drawn streaks down it, and the street has dirtied its lower edge
    cols = _noise(rng, w, 8, 14)[:1].repeat(h, 0) * 0.6 + _noise(rng, w, 8, 40)[:1].repeat(h, 0) * 0.4
    a *= (1 - 0.3 * np.clip(cols - 0.5, 0, 1) * (0.35 + 0.65 * yy / h))[..., None]
    dirt = np.clip((yy / h - 0.72) / 0.28, 0, 1) ** 1.5 * (0.35 + 0.8 * _rough(rng, w, h)) * 0.5
    a = a * (1 - dirt[..., None]) + np.array([0.2, 0.17, 0.14]) * dirt[..., None]
    a *= (1 + rng.normal(0, 0.022, (h, w)))[..., None]
    # what is left of the sheet: ragged edges, a few pieces torn off, white where the paper has split
    r = _rough(rng, w, h) - 0.5
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    left = edge - 5 + r * 26
    for _ in range(tears):
        side = rng.integers(0, 4)
        corner = rng.random() < 0.6
        cx, cy = [(0, rng.uniform(0, h)), (w, rng.uniform(0, h)), (rng.uniform(0, w), 0), (rng.uniform(0, w), h)][side]
        if corner:
            cx, cy = [(0, 0), (w, 0), (0, h), (w, h)][side]
        rad = rng.uniform(0.07, 0.19) * w
        dd = np.hypot((xx - cx) * rng.uniform(0.6, 1.4), (yy - cy) * rng.uniform(0.5, 1.2))
        left = np.minimum(left, dd - rad + r * rad * 1.5)
    core = np.clip(1 - left / 6.5, 0, 1) * (_noise(rng, w, h, 9) > 0.3)
    a = a * (1 - core[..., None] * 0.9) + np.array([0.86, 0.84, 0.79]) * core[..., None] * 0.9
    # scraps of the sheet that hung here before, where the paste still holds them
    under = (_rough(rng, w, h) > 0.47) & (edge > 4 + 10 * _noise(rng, w, h, 8))
    old = np.array([0.55, 0.51, 0.44]) * (0.8 + 0.35 * _rough(rng, w, h))[..., None]
    text = (np.sin(yy * 0.42) > 0.35) & (_noise(rng, w, h, 11) > 0.42)
    old = np.where(text[..., None], old * 0.66, old)
    on = left > 0
    rgb = np.where(on[..., None], a, old * 0.9)
    alpha = np.where(on, 255, np.where(under & (left > -40), 255, 0)).astype(np.uint8)
    out = Image.fromarray(np.dstack([np.clip(rgb, 0, 1) * 255, alpha]).astype(np.uint8), "RGBA")
    return out


if __name__ == "__main__":          # a look at everything: python3 tools/gen_street_art.py out.png
    import sys
    import gen_textures as T
    sheet = Image.new("RGB", (5 * 520, 2 * 520 + 1040), (128, 116, 104))
    for i in range(len(SLOGANS)):
        g = graffiti(i)
        red = Image.merge("RGBA", [c.point(lambda v, k=k: int(v * k)) for c, k in zip(g.split()[:3], (0.72, 0.09, 0.09))] + [g.split()[3]])
        sheet.paste(red, (i % 5 * 520, i // 5 * 520), red)
    for i in range(4):
        p = T.poster(i).resize((640, 853))
        sheet.paste(p, (i * 650, 1100), p)
    sheet.save(sys.argv[1])
