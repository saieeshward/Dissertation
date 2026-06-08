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
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

# Ensure project root on sys.path so src.geometry is importable.
_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from src.geometry import (
    spanning_threshold as _spanning_threshold_cs,
    detect_splits_histogram,
    detect_splits_center_x,
    merge_nearby_splits as _merge_nearby_splits,
)

STRATEGIES = ('histogram', 'center_x', 'projection', 'overlap_ratio')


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

    # Splits are in image-pixel x; rescale into document coordinate space, which
    # can be smaller than the scan when transcription used a downscaled copy.
    img_width = img.shape[1]
    if img_width and abs(img_width - page_width) > 1:
        splits = [s * page_width / img_width for s in splits]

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


