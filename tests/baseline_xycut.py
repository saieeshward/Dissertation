#!/usr/bin/env python3
"""Classical recursive XY-cut, as an EXTERNAL comparator for the evaluation.

WHY THIS EXISTS
---------------
The dissertation's four strategies were previously scored only against a naive
top-to-bottom baseline, with the comparison to published reading-order systems
made against *their* reported figures on *their* benchmarks. That is not a
comparison. This module supplies a second, published-algorithm comparator that
runs on the same corpus, under the same reference, at the same time.

WHAT IT IS
----------
Recursive XY-cut in the Nagy & Seth (1984) formulation, applied to text-line
bounding boxes rather than to pixels -- the standard variant when a recogniser
has already supplied line geometry, and the algorithm whose ordering behaviour
Meunier (2005) diagnosed as misordering multi-column pages. At each step the
current block's boxes are projected onto both axes; the widest empty valley in
either direction is taken as the cut; the two halves recurse. A block with no
qualifying valley is a leaf and is emitted top-to-bottom.

WHAT IT IS NOT
--------------
It is not XY-Cut++ (Liu et al., 2025), which adds mask pre-processing and a
learned-free shrink/sort stage and has no released implementation this project
could run. It is the classical algorithm that XY-Cut++ descends from.

THRESHOLD CHOICE (read this before quoting the numbers)
-------------------------------------------------------
The one free parameter is the minimum valley width that counts as a cut. It is
set to the page's own MEDIAN LINE HEIGHT, in both directions, for every page.
That is a property of the type on the page rather than of this corpus, it is the
scale at which document-analysis work conventionally sets XY-cut noise
thresholds, and -- the point that matters for a fair comparison -- it was fixed
once here and never swept against the ARD figures it produces.

STRUCTURAL CAVEAT (the important one)
-------------------------------------
The column-major reference this baseline is scored against is itself built by
XY-cut (build_gold_standard.py), differing only in that its gutters come from
human inspection instead of from automatic valley detection. XY-cut is therefore
scored against a reference that shares its own ordering model, which advantages
it relative to the four strategies under test. Any result in its favour must be
read with that in mind; a result against it is correspondingly strong.

Usage: imported by run_eval.py. Standalone smoke test:
    python tests/baseline_xycut.py <page.xml>
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

# Minimum boxes in a block before a cut is attempted at all. Below this a block
# is a leaf: with two or three boxes any gap between them is the gap between
# consecutive lines of one paragraph, not a structural boundary.
MIN_BOXES_TO_CUT = 4


def _valleys(intervals: list[tuple[float, float]],
             min_width: float) -> list[tuple[float, float]]:
    """Empty runs between the merged intervals that are wider than min_width."""
    if not intervals:
        return []
    merged: list[list[float]] = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    gaps = []
    for (_, end), (start, _) in zip(merged, merged[1:]):
        if start - end > min_width:
            gaps.append((end, start))
    return gaps


def _order(boxes: list[dict], min_gap: float, depth: int = 0) -> list:
    """Recursive XY-cut over line boxes. Returns line ids in reading order."""
    if len(boxes) <= 1:
        return [b['_id'] for b in boxes]
    if len(boxes) < MIN_BOXES_TO_CUT or depth > 24:
        return [b['_id'] for b in sorted(boxes, key=lambda b: b['sort_y'])]

    xs = [(b['bbox'][0], b['bbox'][0] + b['bbox'][2]) for b in boxes]
    ys = [(b['bbox'][1], b['bbox'][1] + b['bbox'][3]) for b in boxes]

    v_gaps = _valleys(xs, min_gap)
    h_gaps = _valleys(ys, min_gap)

    widest_v = max((g[1] - g[0], g) for g in v_gaps)[1] if v_gaps else None
    widest_h = max((g[1] - g[0], g) for g in h_gaps)[1] if h_gaps else None

    # Classical rule: cut along whichever direction offers the wider valley,
    # breaking ties towards the horizontal cut (top/bottom before left/right),
    # which is what makes a spanning masthead separate from the columns below it.
    def width(g):
        return (g[1] - g[0]) if g else -1.0

    if widest_h is not None and width(widest_h) >= width(widest_v):
        cut = (widest_h[0] + widest_h[1]) / 2
        top = [b for b in boxes if b['bbox'][1] + b['bbox'][3] / 2 <= cut]
        bot = [b for b in boxes if b['bbox'][1] + b['bbox'][3] / 2 > cut]
        if not top or not bot:
            return [b['_id'] for b in sorted(boxes, key=lambda b: b['sort_y'])]
        return _order(top, min_gap, depth + 1) + _order(bot, min_gap, depth + 1)

    if widest_v is not None:
        cut = (widest_v[0] + widest_v[1]) / 2
        left = [b for b in boxes if b['center_x'] <= cut]
        right = [b for b in boxes if b['center_x'] > cut]
        if not left or not right:
            return [b['_id'] for b in sorted(boxes, key=lambda b: b['sort_y'])]
        return _order(left, min_gap, depth + 1) + _order(right, min_gap, depth + 1)

    return [b['_id'] for b in sorted(boxes, key=lambda b: b['sort_y'])]


def xycut_order(lines_data: list) -> list:
    """Reading order for one page by classical recursive XY-cut.

    Expects each line to carry '_id', 'bbox', 'center_x' and 'sort_y', i.e. the
    dictionaries load_transcription already produces. Does not mutate its input.
    """
    boxes = [l for l in lines_data if l['bbox'][2] > 0 and l['bbox'][3] > 0]
    if not boxes:
        return [l['_id'] for l in lines_data]
    heights = [b['bbox'][3] for b in boxes]
    min_gap = max(1.0, statistics.median(heights))
    ordered = _order(boxes, min_gap)
    seen = set(ordered)
    ordered.extend(l['_id'] for l in lines_data if l['_id'] not in seen)
    return ordered


if __name__ == '__main__':
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    from src.layout_engine import load_transcription

    lines, _ = load_transcription(sys.argv[1])
    for i, l in enumerate(lines):
        l['_id'] = i
    order = xycut_order(lines)
    by_id = {l['_id']: l for l in lines}
    for lid in order:
        print(f"{lid:>4} | {(by_id[lid]['text'] or '')[:70]}")
