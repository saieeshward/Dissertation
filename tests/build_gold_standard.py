#!/usr/bin/env python3
"""Build a column-major reading-order *reference* (gold standard).

WHY THIS EXISTS
---------------
The Transkribus `readingOrder` indices embedded in the corpus PAGE XML are the
RAW, uncorrected order: top-to-bottom across the whole page, ignoring columns —
i.e. exactly the row-interleaving bug this project exists to fix. Scoring ARD
against that order rewards reproducing the broken order and penalises a strategy
for correctly re-flowing columns. To measure the metric the dissertation claims
(naive ~8.46, target < 4.0) we need a *column-major* reference instead.

HOW THE REFERENCE IS BUILT
--------------------------
Column layout is taken from tests/gold/verified_columns.json — per-page column
counts and gutter x-positions VERIFIED BY EYE against the page scans (a separate,
human step; not derived from the strategies under test, so the comparison is not
circular). Pages absent from that file fall back to automatic gap segmentation of
line x-centroids and are flagged 'auto' (not part of the reported table).

Given the column gutters, lines are ordered by recursive XY-cut:
  * "spanning" lines (width >= span_frac of page width — mastheads, rules,
    full-width footers) split the page into horizontal BANDS;
  * within each multi-column band, lines read column-by-column, top-to-bottom;
  * spanning lines read in document flow at their own Y (so a top masthead reads
    first and a bottom printer's footer reads last).

OUTPUT
------
  tests/gold/gold_reading_order.json   committed; indices only (no archival text)
  output/gold_review/<page>.txt        gitignored; ordered text for eyeballing
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")


def auto_gutters(lines, page_w, gap_frac, span_frac):
    """Fallback: infer gutters from gaps in non-spanning line x-centroids."""
    span_w = span_frac * page_w
    cx = sorted(l["center_x"] for l in lines if l["bbox"][2] < span_w)
    if len(cx) < 2:
        return []
    gutters = [(a + b) / 2 for a, b in zip(cx, cx[1:]) if (b - a) > gap_frac * page_w]
    return gutters


def column_of(center_x, gutters):
    return sum(1 for g in gutters if center_x > g)


def order_xy_cut(lines, gutters, page_w, span_frac):
    """Recursive XY-cut order: spanning lines delimit horizontal bands; each band
    reads column-by-column, top-to-bottom. Returns ordered list of line ids."""
    span_w = span_frac * page_w
    spanning = sorted((l for l in lines if l["bbox"][2] >= span_w),
                      key=lambda l: l["sort_y"])
    body = [l for l in lines if l["bbox"][2] < span_w]

    # band boundaries = Y of each spanning line
    cuts = [s["sort_y"] for s in spanning]

    def band_index(y):
        return sum(1 for c in cuts if y > c)

    order = []
    n_bands = len(cuts) + 1
    span_by_band = {}
    for i, s in enumerate(spanning):
        span_by_band.setdefault(i, s)  # spanning line i opens the gap after band i

    for b in range(n_bands):
        # body lines in this band, ordered column-then-Y
        band_lines = [l for l in body if band_index(l["sort_y"]) == b]
        band_lines.sort(key=lambda l: (column_of(l["center_x"], gutters), l["sort_y"]))
        order.extend(l["_id"] for l in band_lines)
        # the spanning line that closes this band (reads after the band's columns)
        if b < len(spanning):
            order.append(spanning[b]["_id"])
    return order


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="repo root")
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--spec", default=None,
                    help="verified column spec (default: tests/gold/verified_columns.json)")
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--review-dir", default=None)
    ap.add_argument("--gap-frac", type=float, default=0.10)
    ap.add_argument("--min-lines", type=int, default=3)
    ap.add_argument("--span-frac", type=float, default=0.55)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))
    from src.layout_engine import load_transcription, find_image

    corpus = Path(args.corpus) if args.corpus else root / "REAM_EESH" / "test-documents"
    spec_path = Path(args.spec) if args.spec else root / "tests" / "gold" / "verified_columns.json"
    out_json = Path(args.out_json) if args.out_json else root / "tests" / "gold" / "gold_reading_order.json"
    review_dir = Path(args.review_dir) if args.review_dir else root / "output" / "gold_review"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    review_dir.mkdir(parents=True, exist_ok=True)

    spec = {}
    if spec_path.exists():
        spec = {k: v for k, v in json.loads(spec_path.read_text()).items() if not k.startswith("_")}

    gold = {}
    for xml in sorted(corpus.rglob("transcript/*.xml")):
        rel = str(xml.relative_to(corpus))
        img = find_image(xml)
        try:
            lines, (w, _) = load_transcription(str(xml), str(img) if img else None)
        except Exception as exc:
            print(f"  SKIP {rel}: {exc}")
            continue
        if not lines:
            continue
        for i, l in enumerate(lines):
            l["_id"] = i

        if rel in spec:
            gutters = list(spec[rel]["gutters"])
            source = "verified"
        else:
            gutters = auto_gutters(lines, w, args.gap_frac, args.span_frac)
            source = "auto"
        k = len(gutters) + 1
        order = order_xy_cut(lines, gutters, w, args.span_frac)
        gold[rel] = {"k": k, "n": len(lines), "source": source,
                     "gutters": [round(g) for g in gutters], "order": order}

        by_id = {l["_id"]: l for l in lines}
        with open(review_dir / (xml.stem + ".txt"), "w") as f:
            f.write(f"{rel}\nsource={source}  columns={k}  gutters={[round(g) for g in gutters]}  lines={len(lines)}\n")
            f.write("order: col | y | text\n" + "-" * 64 + "\n")
            for lid in order:
                l = by_id[lid]
                c = column_of(l["center_x"], gutters) if l["bbox"][2] < args.span_frac * w else "span"
                f.write(f"{str(c):>4} | {l['sort_y']:>6.0f} | {(l['text'] or '')[:70]}\n")
        print(f"  [{source:<8}] {rel:<66} k={k} lines={len(lines)}")

    with open(out_json, "w") as f:
        json.dump(gold, f, indent=1)
    n_ver = sum(1 for v in gold.values() if v["source"] == "verified")
    print(f"\nWrote reference: {out_json}  ({len(gold)} pages, {n_ver} verified)")
    print(f"Review dumps:    {review_dir}")


if __name__ == "__main__":
    main()
