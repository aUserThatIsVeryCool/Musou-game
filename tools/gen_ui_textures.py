"""Print textures for the interface (protest-poster / constructivist print look).

Writes small tileable textures to assets/textures/ui/:

- paper.png        newsprint / leaflet paper: fibres, blotches and a faint crease (near white, tinted in the game)
- grain.png        print grain: ink specks and a fine dot pattern on transparent (laid over red and black panels)
- stamp_mask.png   distress mask for ink stamps (white = ink took, dark = the paper shows through)
- hatch.png        woodcut hatching: rough parallel cuts (white on transparent)

All four tile seamlessly (the noise is made periodic with an FFT filter). The torn edges, slanted panels and
banners themselves are drawn in the game (scripts/ui/ui_kit.gd), so they can take any size.

Run:  python3 tools/gen_ui_textures.py   (needs numpy and Pillow)
"""
import os

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "textures", "ui")


def periodic_noise(size, scale, seed, aniso=(1.0, 1.0)):
    """Tileable noise in 0..1: white noise low-pass filtered in the frequency domain.
    scale = feature size in pixels; aniso stretches the features along x / y (fibres)."""
    rng = np.random.default_rng(seed)
    n = rng.normal(0.0, 1.0, (size, size))
    fy = np.fft.fftfreq(size)[:, None] * aniso[1]
    fx = np.fft.fftfreq(size)[None, :] * aniso[0]
    f = np.sqrt(fx * fx + fy * fy)
    filt = np.exp(-(f * scale) ** 2 * 6.0)
    out = np.real(np.fft.ifft2(np.fft.fft2(n) * filt))
    out -= out.min()
    out /= max(out.max(), 1e-6)
    return out


def save(a, name, mode):
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), mode).save(os.path.join(OUT, name), optimize=True)
    print("wrote", name)


def paper(size=256):
    base = 0.93 + 0.05 * (periodic_noise(size, 40.0, 1) - 0.5)            # broad unevenness
    base -= 0.045 * np.clip(periodic_noise(size, 18.0, 2) - 0.62, 0, 1) * 4  # pale blotches
    fib = periodic_noise(size, 2.2, 3, aniso=(0.25, 1.0))                     # long horizontal fibres
    fib2 = periodic_noise(size, 2.2, 4, aniso=(1.0, 0.3))                     # and a few vertical ones
    base += 0.05 * (fib - 0.5) + 0.03 * (fib2 - 0.5)
    rng = np.random.default_rng(5)
    base += rng.normal(0.0, 0.012, (size, size))                              # pulp grain
    specks = rng.random((size, size)) < 0.0016                                 # dark inclusions
    base[specks] -= 0.25
    v = np.clip(base, 0, 1) * 255
    rgb = np.stack([v, v * 0.985, v * 0.955], axis=-1)                         # a touch warm already
    save(rgb, "paper.png", "RGB")


def grain(size=256):
    rng = np.random.default_rng(11)
    clump = periodic_noise(size, 3.0, 12)
    specks = (rng.random((size, size)) * 0.6 + clump * 0.8) > 1.06
    a = np.zeros((size, size), np.float32)
    a[specks] = 0.9
    a += np.clip(periodic_noise(size, 9.0, 13) - 0.55, 0, 1) * 0.9            # worn patches
    # a faint offset-print dot screen
    yy, xx = np.mgrid[0:size, 0:size]
    dots = (np.sin(xx * np.pi * 2 / 4.0) * np.sin(yy * np.pi * 2 / 4.0)) > 0.55
    a += dots * 0.12
    a = np.clip(a, 0, 1)
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = 255
    rgba[..., 3] = a * 255
    save(rgba, "grain.png", "RGBA")


def stamp_mask(size=256):
    rng = np.random.default_rng(21)
    big = periodic_noise(size, 14.0, 22)
    small = periodic_noise(size, 2.5, 23)
    ink = 0.62 + 0.7 * (big - 0.5) + 0.55 * (small - 0.5)
    ink += rng.normal(0, 0.05, (size, size))
    gaps = rng.random((size, size)) < 0.004
    ink[gaps] = 0.0
    m = np.clip((ink - 0.3) * 4.0, 0, 1)
    save(m * 255, "stamp_mask.png", "L")


def hatch(size=128):
    """Rough diagonal cuts, as gouged into a woodblock."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    wob = periodic_noise(size, 6.0, 31) - 0.5
    period = size / 16.0     # 16 lines across, so it tiles
    phase = ((xx + yy) / period + wob * 0.6) % 1.0
    width = 0.22 + 0.18 * periodic_noise(size, 10.0, 32)
    line = np.clip(1.0 - np.abs(phase - 0.5) / (width * 0.5), 0, 1) ** 0.6
    breaks = periodic_noise(size, 4.0, 33) > 0.72
    line[breaks] *= 0.15
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = 255
    rgba[..., 3] = line * 255
    save(rgba, "hatch.png", "RGBA")


def main():
    paper()
    grain()
    stamp_mask()
    hatch()


if __name__ == "__main__":
    main()
