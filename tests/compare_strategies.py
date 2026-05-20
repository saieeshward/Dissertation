#!/usr/bin/env python3
"""Compare all four column-detection strategies on a PAGE XML document.

Runs each strategy, saves annotated PNGs side by side, and prints a table
showing column count, split count, and ARD score against the Transkribus
ground-truth reading order embedded in the XML's custom attributes.

Usage:
    python tests/compare_strategies.py path/to/file.xml
    python tests/compare_strategies.py path/to/file.xml --image path/to/scan.jpg
    python tests/compare_strategies.py path/to/file.xml --output-dir results/compare/
    python tests/compare_strategies.py path/to/file.xml --strategies histogram center_x

ARD: Average Relative Distance (Wang et al., EMNLP 2021).
     Lower is better. Naive heuristic baseline ≈ 8.46.
"""
from __future__ import annotations

import argparse
import copy
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.layout_engine import load_transcription, sort_lines_by_column, find_image, draw_boxes_on_image
from src.metrics import reading_order_ard
from src.column_strategies import STRATEGIES

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")


# ─── Main comparison ──────────────────────────────────────────────────────────

def run_comparison(xml_path: str, image_path: str | None = None,
                   output_dir: str | None = None,
                   strategies: tuple[str, ...] = STRATEGIES) -> None:
    from PIL import Image

    xml_p = Path(xml_path)
    out_dir = Path(output_dir) if output_dir else xml_p.parent / 'strategy_compare'
    out_dir.mkdir(parents=True, exist_ok=True)

    lines_data, canvas_size = load_transcription(str(xml_p), image_path)
    if not lines_data:
        print("No lines found in the transcription.")
        return

    n = len(lines_data)
    # Assign stable integer IDs before any reordering.
    for i, line in enumerate(lines_data):
        line['_id'] = i

    # Ground truth: build from _ro_index stored by load_transcription on each line.
    # This correctly handles empty-line filtering (empty lines are skipped by
    # load_transcription, so their GT positions don't appear in predictions either).
    lines_with_ro = [
        (l['_ro_index'], l['_id']) for l in lines_data if l.get('_ro_index') is not None
    ]
    if lines_with_ro:
        lines_with_ro.sort(key=lambda x: x[0])
        gt_ids = [lid for _, lid in lines_with_ro]
        gt_source = f"Transkribus readingOrder ({len(gt_ids)}/{n} lines have index)"
    else:
        gt_ids = list(range(n))
        gt_source = "load order (no readingOrder attributes found)"

    resolved_image = find_image(xml_p, image_path) if not image_path else Path(image_path)

    print(f"\n{'─'*60}")
    print(f"File:         {xml_p.name}")
    print(f"Lines:        {n}")
    print(f"Image:        {resolved_image or 'not found'}")
    print(f"Ground truth: {gt_source}")
    print(f"Output dir:   {out_dir}")
    print(f"{'─'*60}")
    # Naive baseline: top-to-bottom Y sort (no column detection).
    naive_ids = [l['_id'] for l in sorted(lines_data, key=lambda l: l['sort_y'])]
    naive_ard = reading_order_ard(gt_ids, naive_ids)

    print(f"\n  {'Strategy':<16} {'Cols':>5} {'Splits':>7} {'ARD':>8}  Output file")
    print(f"  {'─'*14} {'─'*5} {'─'*7} {'─'*8}  {'─'*30}")
    print(f"  {'(naive Y-sort)':<16} {'1':>5} {'0':>7} {naive_ard:>8.3f}  (baseline)")

    results: list[dict] = []

    for strategy in strategies:
        ld = copy.deepcopy(lines_data)

        try:
            sorted_ld, col_info = sort_lines_by_column(
                ld,
                strategy=strategy,
                image_path=str(resolved_image) if resolved_image else None,
            )
        except Exception as exc:
            print(f"  {strategy:<16}  ERROR: {exc}")
            continue

        predicted_ids = [l['_id'] for l in sorted_ld]
        ard_score = reading_order_ard(gt_ids, predicted_ids)
        num_cols = col_info['num_columns']
        num_splits = len(col_info.get('split_points', []))

        out_path = out_dir / f"{xml_p.stem}_{strategy}.png"
        if resolved_image and resolved_image.exists():
            try:
                img = Image.open(resolved_image).convert('RGB')
                draw_boxes_on_image(img, sorted_ld, show_numbers=True)
                img.save(out_path)
                img_label = out_path.name
            except Exception as exc:
                img_label = f"(image error: {exc})"
        else:
            img_label = "(no source image)"

        print(f"  {strategy:<16} {num_cols:>5} {num_splits:>7} {ard_score:>8.3f}  {img_label}")
        results.append({
            'strategy': strategy, 'num_cols': num_cols,
            'ard': ard_score, 'out': out_path,
        })

    if results:
        best = min(results, key=lambda r: r['ard'])
        print(f"\n  Best strategy ARD: {best['strategy']} ({best['ard']:.3f})")

    print(f"\n  ARD lower = better. Note: Transkribus GT often uses row-interleaved order,")
    print(f"  not column-by-column — strategies that preserve load order may score near 0.")
    print(f"{'─'*60}\n")


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('xml', help='Path to PAGE XML transcription file')
    parser.add_argument('--image', default=None, help='Path to source scan image (optional)')
    parser.add_argument('--output-dir', default=None,
                        help='Directory for annotated output images (default: <xml_dir>/strategy_compare/)')
    parser.add_argument('--strategies', nargs='+', default=list(STRATEGIES),
                        choices=list(STRATEGIES),
                        help='Which strategies to run (default: all four)')
    args = parser.parse_args()
    run_comparison(args.xml, args.image, args.output_dir, tuple(args.strategies))


if __name__ == '__main__':
    main()
