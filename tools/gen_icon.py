"""The game icon: a torn red banner raised over a crowd of spears.

Writes assets/textures/game_icon.svg (512 x 512, no text, so it still reads
at 16 px). project.godot points at it, and Godot makes the window and export
icons from it. Colours are the interface's palette (scripts/ui/ui_kit.gd).

    python3 tools/gen_icon.py
"""
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTURES = os.path.join(ROOT, "assets", "textures")

RED = "#CC1C17"
RED_DEEP = "#7E0D0C"
INK = "#141111"
CREAM = "#F2E8D1"


def _f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _blade(x, y, ang, length, width, col):
    """A spear blade: a leaf pointing along ang (radians) from its base (x, y)."""
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    tip = (x + dx * length, y + dy * length)
    mid = (x + dx * length * 0.38, y + dy * length * 0.38)
    a = (mid[0] + nx * width, mid[1] + ny * width)
    b = (mid[0] - nx * width, mid[1] - ny * width)
    return (f'<path d="M{_f(x)},{_f(y)} Q{_f(a[0])},{_f(a[1])} {_f(tip[0])},{_f(tip[1])} '
            f'Q{_f(b[0])},{_f(b[1])} {_f(x)},{_f(y)} Z" fill="{col}"/>')


def game_icon_svg():
    rng = random.Random(4)
    o = [f'<rect width="512" height="512" fill="{CREAM}"/>']
    # the banner, waving right from a leaning pole, torn at the fly end
    o.append(f'<path d="M206,74 C270,52 330,108 392,86 C420,76 446,70 470,74 '
             f'L452,104 L476,126 L450,146 L468,172 L440,190 L458,214 '
             f'C430,214 404,222 380,232 C318,256 262,206 198,226 Z" fill="{RED}"/>')
    # its folds
    o.append(f'<path d="M300,92 C318,100 334,104 352,100 C340,150 336,196 344,236 '
             f'C326,240 310,238 292,232 C300,190 304,140 300,92 Z" fill="{RED_DEEP}" opacity="0.55"/>')
    o.append(f'<path d="M206,74 C222,70 236,68 250,70 C244,120 244,170 248,214 '
             f'C232,214 216,218 198,226 Z" fill="{RED_DEEP}" opacity="0.35"/>')
    # the pole and its spear-head finial
    o.append(f'<path d="M196,70 L208,72 L186,512 L170,512 Z" fill="{INK}"/>')
    o.append(_blade(201, 72, -math.pi / 2 + 0.05, 46, 11, INK))
    o.append(f'<rect x="190" y="66" width="22" height="9" rx="3" fill="{INK}" transform="rotate(3 201 70)"/>')
    # the crowd: heads and shoulders, with spears raised
    crowd = []
    x = -20
    while x < 540:
        y = 432 + rng.uniform(-14, 14) + abs(x - 180) * 0.05
        r = rng.uniform(17, 23)
        crowd.append((x, y, r))
        x += rng.uniform(34, 46)
    for i, (x, y, r) in enumerate(crowd):
        if i % 3 == 1 and 0 < x < 500 and abs(x - 180) > 40:
            top = y - rng.uniform(95, 150)
            lean = rng.uniform(-12, 12)
            o.append(f'<line x1="{_f(x + 10)}" y1="{_f(y + 20)}" x2="{_f(x + 10 + lean)}" y2="{_f(top)}" '
                     f'stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')
            o.append(_blade(x + 10 + lean, top + 4, math.atan2(top - (y + 20), lean), 30, 8, INK))
    for x, y, r in crowd:
        o.append(f'<circle cx="{_f(x)}" cy="{_f(y)}" r="{_f(r)}" fill="{INK}"/>')
        o.append(f'<rect x="{_f(x - r * 1.9)}" y="{_f(y + r * 0.8)}" width="{_f(r * 3.8)}" height="140" '
                 f'rx="{_f(r * 1.2)}" fill="{INK}"/>')
    # a small banner in the crowd on the right
    o.append(f'<line x1="402" y1="452" x2="414" y2="318" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')
    o.append(f'<path d="M414,320 C436,312 452,330 478,320 L470,344 L480,364 C456,372 438,356 412,364 Z" fill="{RED}"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">\n'
            + "\n".join(o) + "\n</svg>\n")


def write_game_icon(out_dir=TEXTURES):
    path = os.path.join(out_dir, "game_icon.svg")
    with open(path, "w") as fh:
        fh.write(game_icon_svg())
    return path


if __name__ == "__main__":
    print(write_game_icon())
