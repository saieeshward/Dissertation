"""Shared geometry utilities for column split detection.

Canonical implementations imported by both layout_engine and column_strategies,
eliminating the duplication that previously existed between those modules.
"""
from __future__ import annotations

from collections import Counter


def spanning_threshold(lines_data: list, page_width: float) -> float:
    """Data-driven threshold separating column-width from page-spanning lines.

    Searches the width distribution for the largest gap whose midpoint sits
    between 20% and 90% of page width, and which is itself wider than 10% of
    page width. Needs at least 6 lines to search at all. Falls back to 60% of
    page width whenever any of those guards rejects the search.
    """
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


def merge_nearby_splits(splits: list[float], page_width: float,
                        threshold_ratio: float = 0.15) -> list[float]:
    """Merge split candidates within threshold_ratio × page_width of each other."""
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


def detect_splits_histogram(lines_data: list, page_width: float) -> list[float]:
    """Bounding-box pixel coverage histogram column split detection.

    Builds a pixel coverage profile from narrow lines and detects zero-coverage
    runs as column gaps. No image required.
    """
    span_thresh = spanning_threshold(lines_data, page_width)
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

    content_width = all_max_x - all_min_x
    edge_margin = content_width * 0.05
    splits = [s for s in splits if all_min_x + edge_margin < s < all_max_x - edge_margin]

    return merge_nearby_splits(splits, page_width)


def detect_splits_center_x(lines_data: list, page_width: float) -> list[float]:
    """Legacy center-X gap approach.

    Sorts line centres by x-coordinate and looks for gaps larger than
    max(100, 5% page_width). Kept as a regression baseline.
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

    return merge_nearby_splits(splits, page_width)
