"""Four column-detection / reading-order strategies for layout_engine.

All split-detection strategies share the same signature:
    detect_splits_*(lines_data, page_width, ...) -> list[float]

The overlap_ratio_sort strategy replaces the split-point + bucket pipeline
entirely and returns lines with 'column' labels already assigned.

Use via sort_lines_by_column(..., strategy='<name>'):
    'histogram'    (default) bounding-box pixel coverage histogram
    'center_x'     legacy center-X gap sort — kept as regression baseline
    'projection'   vertical pixel projection profile on the scan image
    'overlap_ratio' pairwise horizontal overlap comparator
"""
from __future__ import annotations

import functools
import logging
from collections import Counter
from pathlib import Path

logger = logging.getLogger(__name__)

STRATEGIES = ('histogram', 'center_x', 'projection', 'overlap_ratio')


# ─── Strategy 1: Coverage Histogram (default) ────────────────────────────────

def detect_splits_histogram(lines_data: list, page_width: float) -> list[float]:
    """Projection profile from bounding-box pixel coverage.

    Counts how many line bboxes cover each x-pixel column. A gap is any
    zero-coverage run of ≥ gap_threshold pixels. Strictly better than
    center-X sort when lines in the same column have very different widths.

    No image or extra dependencies required.
    """
    # Pre-filter spanning lines so they don't fill in inter-column gaps.
    span_thresh = _spanning_threshold_cs(lines_data, page_width)
    narrow = [item for item in lines_data if item['bbox'][2] < span_thresh and item['text'].strip()]
    if not narrow:
        narrow = [item for item in lines_data if item['text'].strip()]
    if not narrow:
        narrow = lines_data

    pixel_dist: Counter = Counter()
    for item in narrow:
        x, y, w, h = item['bbox']
        pixel_dist.update(range(x, x + w + 1))

    if not pixel_dist:
        return []

    all_min_x = min(item['bbox'][0] for item in narrow)
    all_max_x = max(item['bbox'][0] + item['bbox'][2] for item in narrow)
    max_coverage = max(pixel_dist.values())
    gap_count_threshold = max(1, int(max_coverage * 0.10))
    min_gap_width = max(10, int(page_width * 0.01))

    in_gap = False
    gap_start = 0
    splits: list[float] = []
    for x in range(all_min_x, all_max_x + 1):
        is_gap = pixel_dist.get(x, 0) <= gap_count_threshold
        if is_gap and not in_gap:
            in_gap, gap_start = True, x
        elif not is_gap and in_gap:
            if (x - gap_start) >= min_gap_width:
                splits.append((gap_start + x) / 2)
            in_gap = False

    # Drop splits within the outermost 5% of content area (margin indents, not column gaps).
    content_width = all_max_x - all_min_x
    edge_margin = content_width * 0.05
    splits = [s for s in splits if all_min_x + edge_margin < s < all_max_x - edge_margin]

    return _merge_nearby_splits(splits, page_width)


# ─── Strategy 2: Center-X Gap (legacy baseline) ──────────────────────────────

def detect_splits_center_x(lines_data: list, page_width: float) -> list[float]:
    """Original center-X sort approach.

    Sorts line centers by x-coordinate and looks for gaps larger than
    max(100, page_width * 5%). Kept as a regression baseline to measure
    how much the histogram strategy improves ARD.
    """
    max_narrow_width = page_width * 0.6
    narrow = [
        item for item in lines_data
        if item['bbox'][2] < max_narrow_width and len(item['text'].strip()) >= 3
    ]
    if not narrow:
        narrow = [item for item in lines_data if item['text'].strip()]
    if not narrow:
        narrow = lines_data

    sorted_by_x = sorted(narrow, key=lambda item: item['center_x'])
    gap_threshold = max(100, page_width * 0.05)
    splits: list[float] = []
    for i in range(1, len(sorted_by_x)):
        prev, curr = sorted_by_x[i - 1], sorted_by_x[i]
        if curr['center_x'] - prev['center_x'] > gap_threshold:
            splits.append((prev['center_x'] + curr['center_x']) / 2)

    straddle_zone = page_width * 0.10
    n = len(narrow)
    splits = [
        s for s in splits
        if sum(1 for item in narrow if abs(item['center_x'] - s) < straddle_zone) < n * 0.25
    ]

    return _merge_nearby_splits(splits, page_width)


# ─── Strategy 3: Image Projection Profile (HAL 2021) ─────────────────────────

def detect_splits_projection(image_path: str | Path, page_width: float,
                              min_gap_px: int = 15) -> list[float]:
    """Vertical projection profile on the binarised scan image.

    Detects whitespace columns even where HTR has missed lines entirely —
    more robust than coordinate-based methods for degraded historical scans.

    Requires: scipy  (pip install scipy)

    Args:
        image_path:  path to the source scan (grayscale or RGB).
        page_width:  page width in document coordinates (used only for merging).
        min_gap_px:  minimum zero-ink run (in image pixels) to count as a column gap.
    """
    import numpy as np
    from PIL import Image as _PILImage

    try:
        from scipy.ndimage import binary_dilation
    except ImportError:
        raise ImportError("scipy is required for the projection strategy: pip install scipy")

    img = np.array(_PILImage.open(image_path).convert('L'))
    binary = (img < 200).astype(np.uint8)  # 1 = ink, 0 = paper

    # Horizontal dilation with a 1×5 kernel bridges intra-word gaps before
    # column gap detection, preventing short white spaces from being reported
    # as column boundaries (approach from HAL 2021 §3.1).
    dilated = binary_dilation(binary, structure=np.ones((1, 5)))
    profile = dilated.sum(axis=0)

    in_gap = False
    gap_start = 0
    splits: list[float] = []
    for x, count in enumerate(profile):
        if count == 0 and not in_gap:
            in_gap, gap_start = True, x
        elif count > 0 and in_gap:
            if (x - gap_start) >= min_gap_px:
                splits.append((gap_start + x) / 2)
            in_gap = False

    return _merge_nearby_splits(splits, page_width, threshold_ratio=0.10)


# ─── Strategy 4: Overlap-Ratio Sort (Pattern Recognition 2024) ───────────────

def overlap_ratio_sort(lines_data: list, h_threshold: float = 0.10) -> list[dict]:
    """Reading-order sort via pairwise horizontal overlap ratio.

    Replaces the split-point + bucket pipeline entirely. Two lines sharing
    more than h_threshold of their narrower width are treated as co-column
    and ordered by Y; otherwise they are different columns and ordered by X.

    Handles partial overlaps (inset captions, marginalia) that bucket
    assignment misses. 'column' labels are assigned by left-X clustering.

    Based on the geometric relation approach in Pattern Recognition 2024 literature
    and pagexml-tools' PageXMLRegion.__lt__ comparator.

    Args:
        lines_data:   list of line dicts (must have 'bbox').
        h_threshold:  overlap ratio above which two lines are considered co-column.
    """
    def precedes(a: dict, b: dict) -> bool:
        ax0, ay0, aw, _ = a['bbox']
        bx0, by0, bw, _ = b['bbox']
        overlap = max(0.0, min(ax0 + aw, bx0 + bw) - max(ax0, bx0))
        ratio = overlap / min(aw, bw) if min(aw, bw) > 0 else 0.0
        return (ay0 < by0) if ratio > h_threshold else (ax0 < bx0)

    sorted_lines = sorted(
        lines_data,
        key=functools.cmp_to_key(
            lambda a, b: -1 if precedes(a, b) else (1 if precedes(b, a) else 0)
        ),
    )

    if not sorted_lines:
        return sorted_lines

    # Assign column IDs by clustering line centers into the histogram splits.
    # This is more stable than pairwise increment (which can cascade on short lines).
    all_min_x = min(l['bbox'][0] for l in sorted_lines)
    all_max_x = max(l['bbox'][0] + l['bbox'][2] for l in sorted_lines)
    page_width = max(all_max_x - all_min_x, 1)
    splits = detect_splits_histogram(sorted_lines, page_width)

    for item in sorted_lines:
        col = len(splits)
        for i, sp in enumerate(splits):
            if item['bbox'][0] + item['bbox'][2] / 2 < sp:
                col = i
                break
        item['column'] = col

    return sorted_lines


# ─── Shared utility ───────────────────────────────────────────────────────────

def _spanning_threshold_cs(lines_data: list, page_width: float) -> float:
    """Mirrors layout_engine._spanning_threshold — avoids circular import."""
    widths = sorted(item['bbox'][2] for item in lines_data if item['bbox'][2] > 0)
    if len(widths) < 6:
        return page_width * 0.6
    min_midpoint = page_width * 0.20
    gaps = [
        (widths[i + 1] - widths[i], (widths[i] + widths[i + 1]) / 2)
        for i in range(len(widths) - 1)
        if (widths[i] + widths[i + 1]) / 2 > min_midpoint
    ]
    if not gaps:
        return page_width * 0.6
    best_gap, midpoint = max(gaps, key=lambda g: g[0])
    if best_gap > page_width * 0.10 and page_width * 0.20 <= midpoint <= page_width * 0.90:
        return midpoint
    return page_width * 0.6


def _merge_nearby_splits(splits: list[float], page_width: float,
                          threshold_ratio: float = 0.15) -> list[float]:
    """Merges split points within threshold_ratio × page_width of each other."""
    if len(splits) <= 1:
        return splits
    threshold = page_width * threshold_ratio
    merged = [splits[0]]
    for s in splits[1:]:
        if s - merged[-1] < threshold:
            merged[-1] = (merged[-1] + s) / 2
        else:
            merged.append(s)
    return merged
