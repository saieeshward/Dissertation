#!/usr/bin/env python3
"""Batch ARD evaluation across the test corpus.

Runs the naive Y-sort baseline + all four column strategies on every PAGE XML
under the corpus, computes ARD for each, and aggregates mean/SD by category x
strategy. Two reference ("ground truth") modes:

  --gt transkribus   ARD vs the readingOrder indices embedded in the XML.
                     NOTE: in this corpus that order is row-major (uncorrected),
                     so it rewards reproducing the bug — see build_gold_standard.py.
  --gt gold          ARD vs the column-major reference built by
                     build_gold_standard.py (tests/gold/gold_reading_order.json).

Usage:
  python tests/run_eval.py                         # transkribus GT (default)
  python tests/run_eval.py --gt gold               # column-major reference
  python tests/run_eval.py --root . --output-dir tests/results

ARD: Average Relative Distance (Wang et al., EMNLP 2021). Lower = better.
Reference points: naive heuristic ~8.46, LayoutReader 1.31, dissertation target < 4.0.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import logging
import statistics
import sys
from pathlib import Path

logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")

CATEGORY = {
    "one-column": "1-col",
    "two-column": "2-col",
    "three-column": "3-col",
    "more-examples": "more (caveats)",
}


def gt_naive(lines, gold_order=None):
    """Return (gt_ids, naive_ids, gt_coverage, n).

    Two reference-free orderings are produced for every page: the naive
    top-to-bottom y-sort (the layout-blind floor), and classical recursive
    XY-cut (an external published comparator; see baseline_xycut.py, including
    the caveat that the reference shares XY-cut's ordering model).
    """
    n = len(lines)
    for i, l in enumerate(lines):
        l["_id"] = i
    if gold_order is not None:
        gt = [i for i in gold_order if 0 <= i < n]
        cov = len(gt)
    else:
        ro = [(l["_ro_index"], l["_id"]) for l in lines if l.get("_ro_index") is not None]
        if ro:
            ro.sort(key=lambda x: x[0])
            gt = [lid for _, lid in ro]
            cov = len(gt)
        else:
            gt, cov = list(range(n)), 0
    naive = [l["_id"] for l in sorted(lines, key=lambda l: l["sort_y"])]
    return gt, naive, cov, n


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="repo root")
    ap.add_argument("--corpus", default=None,
                    help="corpus dir (default: <root>/REAM_EESH/test-documents)")
    ap.add_argument("--gt", choices=["transkribus", "gold"], default="transkribus")
    ap.add_argument("--gold-file", default=None,
                    help="gold JSON (default: <root>/tests/gold/gold_reading_order.json)")
    ap.add_argument("--verified-only", action="store_true",
                    help="with --gt gold, restrict to pages whose gold source is 'verified'")
    ap.add_argument("--output-dir", default=None,
                    help="results dir (default: <root>/tests/results)")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))
    from src.layout_engine import load_transcription, sort_lines_by_column, find_image
    from src.metrics import reading_order_ard
    from src.column_strategies import STRATEGIES
    from tests.baseline_xycut import xycut_order
    from tests.roundtrip import check_page

    corpus = Path(args.corpus) if args.corpus else root / "REAM_EESH" / "test-documents"
    out_dir = Path(args.output_dir) if args.output_dir else root / "tests" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    gold = None
    if args.gt == "gold":
        gf = Path(args.gold_file) if args.gold_file else root / "tests" / "gold" / "gold_reading_order.json"
        if not gf.exists():
            print(f"gold file not found: {gf}\nRun: python tests/build_gold_standard.py --root {root}")
            return
        gold = json.loads(gf.read_text())

    strategies = ["naive", "xycut"] + list(STRATEGIES)
    rows = []
    rt_rows = []
    for xml in sorted(corpus.rglob("transcript/*.xml")):
        rel = xml.relative_to(corpus)
        cat = CATEGORY.get(rel.parts[0], rel.parts[0])
        doc = rel.parts[1] if len(rel.parts) > 2 else rel.parts[0]
        img = find_image(xml)
        try:
            lines, page_size = load_transcription(str(xml), str(img) if img else None)
        except Exception as exc:
            print(f"  SKIP {xml.name}: {exc}")
            continue
        if not lines:
            continue
        gentry = gold.get(str(rel), {}) if gold else {}
        gold_order = gentry.get("order")
        if args.gt == "gold" and gold_order is None:
            continue  # no reference for this page
        if args.verified_only and gentry.get("source") != "verified":
            continue
        gt, naive, cov, n = gt_naive(lines, gold_order)

        rows.append(dict(cat=cat, doc=doc, page=xml.stem, strategy="naive",
                         cols="", ard=reading_order_ard(gt, naive), lines=n, gt_cov=cov))
        try:
            xy = xycut_order(copy.deepcopy(lines))
            xy_ard = reading_order_ard(gt, xy)
        except Exception as exc:
            xy_ard = float("nan")
            print(f"  ERR {xml.name} [xycut]: {exc}")
        rows.append(dict(cat=cat, doc=doc, page=xml.stem, strategy="xycut",
                         cols="", ard=xy_ard, lines=n, gt_cov=cov))
        for strat in STRATEGIES:
            ld = copy.deepcopy(lines)
            sld = None
            try:
                sld, info = sort_lines_by_column(ld, strategy=strat,
                                                 image_path=str(img) if img else None)
                ard = reading_order_ard(gt, [l["_id"] for l in sld])
                cols = info["num_columns"]
            except Exception as exc:
                ard, cols = float("nan"), ""
                print(f"  ERR {xml.name} [{strat}]: {exc}")
            rows.append(dict(cat=cat, doc=doc, page=xml.stem, strategy=strat,
                             cols=cols, ard=ard, lines=n, gt_cov=cov))
            # Content-preservation check on the default strategy only: the
            # round-trip is a property of the parser/emitter pair, not of which
            # order the lines were put in before serialisation.
            if strat == "histogram":
                try:
                    if sld is None:
                        raise RuntimeError("strategy failed; nothing to serialise")
                    rt = check_page(lines, sld, page_size)
                except Exception as exc:
                    rt = dict(n_src=n, n_out=0, lines_preserved=False,
                              byte_identical=False, cer=float("nan"),
                              wer=float("nan"))
                    print(f"  ERR {xml.name} [roundtrip]: {exc}")
                rt_rows.append(dict(cat=cat, doc=doc, page=xml.stem, **rt))

    suffix = args.gt
    per_page = out_dir / f"ard_per_page_{suffix}.csv"
    with open(per_page, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cat", "doc", "page", "strategy", "cols", "ard", "lines", "gt_cov"])
        w.writeheader()
        for r in rows:
            rr = dict(r); rr["ard"] = "" if rr["ard"] != rr["ard"] else f"{rr['ard']:.3f}"
            w.writerow(rr)

    def agg(sub):
        vals = [r["ard"] for r in sub if r["ard"] == r["ard"]]
        if not vals:
            return None, None, 0
        return statistics.mean(vals), (statistics.pstdev(vals) if len(vals) > 1 else 0.0), len(vals)

    cats = []
    for r in rows:
        if r["cat"] not in cats:
            cats.append(r["cat"])

    print("\n" + "=" * 80)
    print(f"ARD by category x strategy   (GT = {args.gt}; mean +/- SD; lower = better)")
    print("=" * 80)
    head = f"{'category':<16}" + "".join(f"{s:>13}" for s in strategies)
    print(head); print("-" * len(head))
    agg_rows = []
    for cat in cats + ["ALL"]:
        sel = (lambda r: True) if cat == "ALL" else (lambda r, c=cat: r["cat"] == c)
        line = f"{cat:<16}"
        for s in strategies:
            m, sd, k = agg([r for r in rows if sel(r) and r["strategy"] == s])
            line += f"{('  n/a' if m is None else f'{m:.2f}±{sd:.2f}'):>13}"
            if m is not None:
                agg_rows.append(dict(cat=cat, strategy=s, mean=m, sd=sd, n=k))
        if cat == "ALL":
            print("-" * len(head))
        print(line)
    print("=" * 80)
    print("Reference: naive heuristic 8.46, LayoutReader 1.75 (Wang et al. 2021,")
    print("ReadingBank; not directly comparable across corpora), target < 4.0.")
    print("xycut = classical recursive XY-cut, external comparator (baseline_xycut.py).")

    if rt_rows:
        ok = [r for r in rt_rows if r["lines_preserved"] and r["byte_identical"]]
        bad = [r for r in rt_rows if r not in ok]
        cers = [r["cer"] for r in rt_rows if r["cer"] == r["cer"]]
        wers = [r["wer"] for r in rt_rows if r["wer"] == r["wer"]]
        print("\n" + "=" * 80)
        print("PAGE XML round-trip content preservation (parse -> sort -> emit -> re-parse)")
        print("=" * 80)
        print(f"  pages checked        : {len(rt_rows)}")
        print(f"  lines preserved      : {len(ok)}/{len(rt_rows)} pages byte-identical")
        print(f"  CER (mean over pages): {statistics.mean(cers) if cers else float('nan'):.6f}")
        print(f"  WER (mean over pages): {statistics.mean(wers) if wers else float('nan'):.6f}")
        for r in bad:
            print(f"  FAIL {r['doc']}/{r['page']}: "
                  f"n {r['n_src']}->{r['n_out']} cer={r['cer']:.4f} wer={r['wer']:.4f}")
        rt_csv = out_dir / f"roundtrip_{suffix}.csv"
        with open(rt_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rt_rows[0].keys()))
            w.writeheader()
            for r in rt_rows:
                w.writerow(r)
        print(f"\n  wrote {rt_csv}")

    agg_csv = out_dir / f"ard_aggregate_{suffix}.csv"
    with open(agg_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cat", "strategy", "mean", "sd", "n"]); w.writeheader()
        for r in agg_rows:
            w.writerow({**r, "mean": f"{r['mean']:.3f}", "sd": f"{r['sd']:.3f}"})
    print(f"\nWrote:\n  {per_page}\n  {agg_csv}\n  ({len(rows)} rows)")


if __name__ == "__main__":
    main()
