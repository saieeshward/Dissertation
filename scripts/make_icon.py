#!/usr/bin/env python3
"""Generate the seanc-has macOS app icon (.icns) from the logo design.

Draws the manuscript-leaf mark (drop-cap S + two-column text lines) with PIL
at 1024px, emits an .iconset, and compiles it with iconutil.

Usage:  python3 scripts/make_icon.py
Output: frontend/assets/seanc-has.icns
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_ICNS = ROOT / 'frontend' / 'assets' / 'seanc-has.icns'

# Palette (matches frontend :root tokens)
PAPER = '#fcf9f1'
INK = '#211d16'
OXBLOOD = '#8c2f1b'

# Geometry maps the 64-unit logo viewBox onto a 1024px canvas (scale 16).
S = 16


def find_serif_font(size: int) -> ImageFont.FreeTypeFont:
    """Pick a bold book serif from the system; prefer the faces the app uses."""
    candidates = [
        '/System/Library/Fonts/Supplemental/Iowan Old Style.ttc',
        '/System/Library/Fonts/Supplemental/Baskerville.ttc',
        '/System/Library/Fonts/Supplemental/Georgia Bold.ttf',
        '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf',
    ]
    for path in candidates:
        if not Path(path).exists():
            continue
        # .ttc collections: scan indices for a Bold face
        for idx in range(8):
            try:
                font = ImageFont.truetype(path, size, index=idx)
            except OSError:
                break
            style = (font.getname()[1] or '').lower()
            if 'bold' in style and 'italic' not in style:
                return font
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    sys.exit('No usable serif font found')


def rounded_line(draw: ImageDraw.ImageDraw, x1: float, y: float, x2: float, w: float, fill: str):
    """Horizontal stroke with round caps (PIL lines have no linecap)."""
    r = w / 2
    draw.rounded_rectangle([x1 - r, y - r, x2 + r, y + r], radius=r, fill=fill)


def draw_logo() -> Image.Image:
    img = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Paper card with ink border (4.5..59.5 in logo units)
    border_w = int(2.4 * S)
    d.rounded_rectangle(
        [4.5 * S, 4.5 * S, 59.5 * S, 59.5 * S],
        radius=12 * S, fill=PAPER, outline=INK, width=border_w,
    )

    # Drop-cap S, baseline at y=33 logo units
    font = find_serif_font(int(27 * S))
    d.text((12 * S, 33.6 * S), 'S', font=font, fill=OXBLOOD, anchor='ls')

    # Text lines: three beside the cap, then two rows split into two columns
    lw = 2.6 * S
    ink_soft = INK
    for x1, y, x2 in [
        (33, 17.5, 50), (33, 24.5, 50), (33, 31.5, 45),
        (14, 40, 28.5), (35.5, 40, 50),
        (14, 47, 28.5), (35.5, 47, 50),
    ]:
        rounded_line(d, x1 * S, y * S, x2 * S, lw, ink_soft)

    return img


def main() -> None:
    logo = draw_logo()
    OUT_ICNS.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        iconset = Path(td) / 'icon.iconset'
        iconset.mkdir()
        for pt in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                px = pt * scale
                name = f'icon_{pt}x{pt}' + ('@2x' if scale == 2 else '') + '.png'
                logo.resize((px, px), Image.Resampling.LANCZOS).save(iconset / name)
        subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(OUT_ICNS)], check=True)

    print(f'Wrote {OUT_ICNS} ({OUT_ICNS.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
