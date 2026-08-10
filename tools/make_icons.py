#!/usr/bin/env python3
"""Generate .ico / .png app icons from frontend/assets/seanc-has.icns.

    python tools/make_icons.py --ico frontend/assets/seanc-has.ico
    python tools/make_icons.py --png frontend/assets/seanc-has-256.png --size 256
"""
import argparse
from pathlib import Path

from PIL import Image

SRC = Path(__file__).resolve().parents[1] / 'frontend' / 'assets' / 'seanc-has.icns'
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def load_master() -> Image.Image:
    img = Image.open(SRC)
    # Ask the ICNS reader for the largest available representation. Pillow's
    # multi-frame plugins (ICNS/ICO/TIFF) use this attribute assignment to pick
    # a specific decoded frame; it isn't in the public type stubs but is the
    # documented mechanism, and is verified working against the real .icns here.
    img.size = max(img.info.get('sizes', [(1024, 1024)]))  # type: ignore[attr-defined]
    img.load()
    return img.convert('RGBA')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ico')
    ap.add_argument('--png')
    ap.add_argument('--size', type=int, default=256)
    args = ap.parse_args()

    master = load_master()

    if args.ico:
        Path(args.ico).parent.mkdir(parents=True, exist_ok=True)
        master.save(args.ico, format='ICO', sizes=ICO_SIZES)
        print(f'wrote {args.ico}')

    if args.png:
        Path(args.png).parent.mkdir(parents=True, exist_ok=True)
        master.resize((args.size, args.size), Image.Resampling.LANCZOS).save(args.png, format='PNG')
        print(f'wrote {args.png} ({args.size}px)')


if __name__ == '__main__':
    main()
