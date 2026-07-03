# Quantitative layout-recovery evaluation (ARD)

Reproducible tooling and results for the reading-order accuracy half of the
Evaluation chapter. ARD = Average Relative Distance (Wang et al., EMNLP 2021);
lower is better. Published reference points: naive heuristic ≈ 8.46,
LayoutReader 1.31, dissertation target < 4.0.

## Run it

```bash
python tests/build_gold_standard.py --root .          # build column-major reference
python tests/run_eval.py --root . --gt gold --verified-only   # the reported table
python tests/run_eval.py --root . --gt transkribus    # contrast: row-major GT
```

Corpus lives in `REAM_EESH/test-documents/` (gitignored archival data). Results
are written to `tests/results/` (committed); per-page review dumps to
`output/gold_review/` (gitignored, contains transcript text).

## The ground-truth problem (why there are two GT modes)

The `readingOrder` indices embedded in the corpus PAGE XML are the **raw,
uncorrected Transkribus order**: top-to-bottom across the whole page, ignoring
columns — the exact row-interleaving error this tool exists to fix. Verified
empirically: on a 2-column page the stored order is monotonic in Y with zero
column resets, and the naive Y-sort scores **ARD ≈ 1.0** against it (not ~8.46).
Scoring against that order therefore *rewards reproducing the bug*. It is not
valid ground truth.

The reported table instead uses a **column-major reference** whose column count
and gutter positions were **verified by eye** against the page scans
(`tests/gold/verified_columns.json`). Lines are then ordered by recursive XY-cut:
full-width spanning lines (mastheads, rules, printers' footers) delimit
horizontal bands; each multi-column band reads column-by-column, top-to-bottom.
Column layout comes from human inspection, **not** from the strategies under
test, so the comparison is not circular.

## Scope

- **1-column** (6 pages: handwritten State Papers, printed Registry of Deeds) —
  here the Transkribus row order is already correct, so the reference is a single
  column ordered by Y.
- **2-column** (3 pages: Dublin Gazette 1800) — reference verified by eye.
- **3-column** Dublin Gazette 1771 is **excluded** (dense/tabular anomaly,
  dropped per supervisor decision). `more-examples/` use auto-detected columns
  and are excluded from the reported table (`--verified-only`).

Small N → report descriptively, not as inferential statistics.

## Result (GT = verified column-major reference; mean ARD ± SD)

| category | naive | histogram | center_x | projection | overlap_ratio |
|----------|------:|----------:|---------:|-----------:|--------------:|
| 1-col (n=6) | 0.00 ± 0.00 | 0.87 ± 1.07 | 3.36 ± 4.14 | 2.12 ± 4.60 | 2.12 ± 4.55 |
| 2-col (n=3) | 27.65 ± 6.64 | **1.15 ± 1.10** | **1.30 ± 1.14** | 15.42 ± 11.05 | 2.09 ± 1.69 |
| ALL (n=9) | 9.22 ± 13.59 | **0.96 ± 1.09** | 2.67 ± 3.58 | 6.55 ± 9.70 | 2.11 ± 3.84 |

### Findings

1. **The geometric strategies meet the target on multi-column pages.** On 2-col,
   `histogram` (1.15), `center_x` (1.30) and `overlap_ratio` (2.09) all beat the
   < 4.0 target, while the naive baseline collapses to 27.65 — far worse than the
   published 8.46, because this dense 2-column newspaper interleaves badly. This is
   the headline accuracy result. (For context, neural models report low-single-digit
   ARD on their *own* benchmarks; ARD is not comparable across corpora, so this is a
   range comparison, not a head-to-head.)
2. **No single strategy wins both document classes.** `histogram`/`center_x`/
   `overlap_ratio` over-segment some single-column pages (ARD 0.87 / 3.36 / 2.12),
   whereas the coordinate-free strategies leave clean 1-col pages nearly untouched.
   `histogram` is the best all-round (0.96 overall).
3. **`projection` is functional but the weakest strategy on this corpus.** After
   fixing its binarisation (adaptive Otsu threshold instead of a fixed `< 200`
   cutoff, which had classified the whole toned scan as ink) it now detects a
   column gutter where the scan contains a clean whitespace channel (e.g. Dublin
   Gazette p003 → ~0 ARD) and abstains where the columns are tight or the scan is
   noisy (p001/p004), scoring 15.42 on 2-col. This reflects the designed division of
   labour — projection targets *degraded/faded* scans where line coverage is
   incomplete, not clean printed columns where the coordinate strategies are
   stronger. A representative evaluation of projection's intended niche (faded
   handwritten material) is future work.

### Engine parity (browser vs Python)

The desktop app runs the Python engine; the deployed browser build runs a JS
reimplementation. These were verified line-for-line on the corpus: after porting
the spanning-line separation into the JS `sortLinesByColumn`, the two engines
produce **identical** reading orders for `histogram` and `center_x` (37/37 pages)
and identical ARD on every reported page for all three strategies. So the ARD
table above describes both the evaluated engine and the tool participants use.
(`overlap_ratio` still differs on 4 excluded auto-detected pages by ≤1.57 ARD,
due to its non-transitive pairwise comparator being sort-order sensitive; it is
identical on all reported pages.)

### Caveats

- Column count and gutter x-positions are eye-verified; within-column line order
  is mechanical (column, then Y), correct by construction for single-flow text.
  Residual error sources: placement of centered sub-headers near the gutter and
  of narrow centered lines (e.g. page numbers) not caught by the width-based
  spanning test. Effect is at most one or two lines per page.
- N is small and the corpus is one newspaper title for 2-col; treat as a
  formative accuracy check, triangulated with the per-page CSVs in `tests/results/`.
