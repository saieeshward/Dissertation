#!/usr/bin/env python3
"""Build a column-major reading-order *reference* ("draft gold standard").

WHY THIS EXISTS
---------------
The Transkribus `readingOrder` indices embedded in the corpus PAGE XML are the
RAW, uncorrected order: top-to-bottom across the whole page, ignoring columns —
i.e. exactly the row-interleaving bug this project exists to fix. Scoring ARD
against that order rewards reproducing the broken order and penalises a strategy
for correctly re-flowing columns. To measure the metric the dissertation claims
(naive ~8.46, target < 4.0) we need a *column-major* reference instead.

METHOD (transparent + independent of the 4 strategies under test)
-----------------------------------------------------------------
For each page we cluster line x-centroids into columns by 1-D gap segmentation
(a column boundary is any gap in sorted centroids wider than `gap_frac` of the
page width, with each cluster holding >= `min_lines` lines), then order lines
column-by-column, top-to-bottom within each column. Wide "spanning" lines
(width >= `span_frac` of page width — headers/rules) are kept in document flow
by their Y so they don't distort the clustering.

This is a GAP-segmentation reference, deliberately a different mechanism from the
histogram / center_x / projection / overlap_ratio strategies it grades, so the
comparison is not circular. It is still an automatic heuristic: treat the output
as a DRAFT gold standard. A human-readable review dump is written per page so the
order can be verified/corrected by eye before the numbers are trusted.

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


def assign_columns(lines, page_w, gap_frac, min_lines, span_frac):
    """Return (col_index_per_line_id, n_cols). Spanning lines get col = -1."""
    span_w = span_frac * page_w
    # candidates = non-spanning lines, indexed by load id
    cand = [(l["_id"], l["center_x"]) for l in lines
            if l["bbox"][2] < span_w]
    if not cand:
        return {l["_id"]: 0 for l in lines}, 1

    cand.sort(key=lambda t: t[1])
    centers = [c for _, c in cand]
    # find gap boundaries
    bounds = []  # x positions where a new column starts
    for a, b in zip(centers, centers[1:]):
        if (b - a) > gap_frac * page_w:
            bounds.append((a + b) / 2)

    def col_of(cx):
        c = 0
        for bx in bounds:
            if cx > bx:
                c += 1
        return c

    col = {}
    counts = {}
    for l in lines:
        if l["bbox"][2] >= span_w:
            col[l["_id"]] = -1  # spanning; placed by Y in flow
            continue
        c = col_of(l["center_x"])
        col[l["_id"]] = c
        counts[c] = counts.get(c, 0) + 1

    # merge undersized columns into the nearest kept neighbour
    kept = sorted(c for c, n in counts.items() if n >= min_lines)
    if not kept:
        kept = sorted(counts)
    remap = {}
    for c in sorted(counts):
        remap[c] = min(kept, key=lambda k: abs(k - c))
    for lid, c in list(col.items()):
        if c >= 0:
            col[lid] = remap.get(c, c)
    # renumber columns 0..k-1 left-to-right
    final_cols = sorted({c for c in col.values() if c >= 0})
    renum = {c: i for i, c in enumerate(final_cols)}
    for lid, c in list(col.items()):
        if c >= 0:
            col[lid] = renum[c]
    return col, len(final_cols)


def order_column_major(lines, col):
    """Order line ids column-by-column, top-to-bottom; spanning lines (col=-1)
    are inserted by their Y among the first column they precede."""
    # spanning lines flow by Y across the whole page; treat them as a pseudo
    # column key derived from Y so they break the column run where they sit.
    keyed = []
    for l in lines:
        c = col[l["_id"]]
        if c < 0:
            # spanning: place before the column block at its Y — give it the
            # smallest column key but its own Y so it sorts into reading flow.
            keyed.append((-1, l["sort_y"], l["_id"]))
        else:
            keyed.append((c, l["sort_y"], l["_id"]))
    keyed.sort(key=lambda t: (t[0], t[1]))
    return [lid for _, _, lid in keyed]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="repo root")
    ap.add_argument("--corpus", default=None,
                    help="corpus dir (default: <root>/REAM_EESH/test-documents)")
    ap.add_argument("--out-json", default=None,
                    help="reference JSON (default: <root>/tests/gold/gold_reading_order.json)")
    ap.add_argument("--review-dir", default=None,
                    help="human-review dumps (default: <root>/output/gold_review)")
    ap.add_argument("--gap-frac", type=float, default=0.10)
    ap.add_argument("--min-lines", type=int, default=3)
    ap.add_argument("--span-frac", type=float, default=0.55)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))
    from src.layout_engine import load_transcription, find_image

    corpus = Path(args.corpus) if args.corpus else root / "REAM_EESH" / "test-documents"
    out_json = Path(args.out_json) if args.out_json else root / "tests" / "gold" / "gold_reading_order.json"
    review_dir = Path(args.review_dir) if args.review_dir else root / "output" / "gold_review"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    review_dir.mkdir(parents=True, exist_ok=True)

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
        col, k = assign_columns(lines, w, args.gap_frac, args.min_lines, args.span_frac)
        order = order_column_major(lines, col)
        gold[rel] = {"k": k, "n": len(lines), "order": order}

        # review dump (gitignored) — lets a human verify the order by eye
        by_id = {l["_id"]: l for l in lines}
        dump = review_dir / (xml.stem + ".txt")
        with open(dump, "w") as f:
            f.write(f"{rel}\ncolumns detected: {k}   lines: {len(lines)}\n")
            f.write("order: col | y | text\n" + "-" * 60 + "\n")
            for lid in order:
                l = by_id[lid]
                f.write(f"{col[lid]:>3} | {l['sort_y']:>6.0f} | {(l['text'] or '')[:70]}\n")
        print(f"  {rel:<70} k={k} lines={len(lines)}")

    with open(out_json, "w") as f:
        json.dump(gold, f, indent=1)
    print(f"\nWrote reference: {out_json}  ({len(gold)} pages)")
    print(f"Review dumps:    {review_dir}  (verify column-major order by eye)")


if __name__ == "__main__":
    main()
