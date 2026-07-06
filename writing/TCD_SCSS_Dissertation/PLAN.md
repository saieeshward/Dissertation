# Dissertation Completion Plan

**Goal:** finish the dissertation so that the only thing left to insert is the historian
usability data (SUS / PSSUQ / qualitative themes), which is still being collected.
Everything else gets written, aligned, and compiled now.

---

## 1. Where the paper stands (audited 6 Jul 2026)

| Chapter | State | Words |
|---|---|---|
| Abstract | Drafted — but **pre-claims usability results** not yet collected; mentions "three-column" corpus that was excluded | ~310 |
| 1 Introduction | **Complete.** Objectives crisp; no explicit RQ/hypotheses | ~1,490 |
| 2 Background | **Complete** (9 sections, 18 cites, ARD < 4.0 target set) | ~3,260 |
| 3 Concepts | **Complete** (incl. ARD worked example) | ~2,200 |
| 4 Design | Complete except 3 stale forward-looking phrases (session format "to be confirmed", "two to three historians", ethics "before recruitment") | ~3,250 |
| 5 Implementation | **Complete** — references `app:source` appendix which is empty | ~3,440 |
| 6 Evaluation | Quantitative half (6.1–6.4) **complete with real numbers**; usability half = 4 `\todo` stubs awaiting data; before/after figure missing | ~2,890 |
| 7 Conclusion | **Stub** — three `\todo` boxes only | ~90 |
| Appendices | **All five are stubs** (PAGE XML example, task list, questionnaires, study results, source code) | ~10 |

Cross-cutting: 0 broken refs, 0 broken cites, 4 dead bib entries (LLM leftovers),
**zero figures in the body**, acknowledgments has "Eamonn (TODO: full name)".
Current body ≈ 16.5k words; target after completion ≈ 19–21k.

## 2. What the code actually supports (claims audit)

Safe to claim: 4 geometric strategies (histogram / centre-X / projection / overlap-ratio);
spanning-line separation + XY-cut gold builder; PAGE XML round-trip preserving
namespace, ReadingOrder, Baseline, per-line statuses; two runtimes with verified
engine parity (identical orders for histogram/centre-X on 37/37 pages); `.sean/`
content-addressed linear version store (vendored from the sibling et-has project +
facade); ARD results — 2-col n=16 across two titles: histogram **0.34**, centre-X 3.34,
projection 3.16, overlap 4.10, naive 22.49; ALL n=22 histogram **0.48**.

Must NOT claim: no neural/LLM component; CER/WER implemented but **not** part of the
reported evaluation (round-trip losslessness only); projection is Python-only
(scipy + image) and its degraded-scan niche is unevaluated; overlap-ratio comparator
is non-transitive; N=22 → descriptive statistics only; ARD not comparable across
corpora (no head-to-head vs LayoutReader); three-column Gazette 1771 excluded per
supervisor decision; web build sends one aggregate visit-count beacon (desktop fully
local) — privacy claims must be qualified accordingly.

## 3. Truth-alignment fixes (Phase A, do now)

1. **Abstract** — replace "one-, two-, and three-column" with the corpus actually
   reported; soften the results sentence so the usability claim reads as *method*
   until data lands (final wording pass in Phase B).
2. **Introduction, Objective 3** — same column-count alignment.
3. **Introduction** — add an explicit Research Question + four hypotheses:
   - **H1** geometric strategies reach ARD < 4.0 on multi-column pages (answerable now: supported)
   - **H2** no single strategy dominates across document classes (answerable now: supported)
   - **H3** historians can verify and correct reading order unaided (pending data)
   - **H4** perceived usability clears the SUS benchmark (pending data)
4. **Design ch.** — session format is now decided (remote, unmoderated, anonymous
   Microsoft Form; no recording); fix participant-count phrasing; fix ethics tense;
   add one sentence qualifying the web build's aggregate visit counter vs the fully
   local desktop app.
5. **Acknowledgments** — "Eamonn Kenny".
6. **Bibliography** — repurpose 1–2 dead LLM entries as future-work citations,
   prune the rest.

## 4. New writing (Phase A, do now — no historian data needed)

- **Ch.7 Conclusion (full chapter, ~1,200 words).** Contribution (two artefacts +
  the methodological piece: ground-truth correction + mixed-methods design);
  Future Work (LLM context-aware correction — the originally-scoped module — as the
  natural next step; neural reading-order as a fifth strategy with the historian as
  arbiter; wider Irish-language corpus per Ó Raghallaigh); closing statement.
  One clearly-marked insertion point for the usability headline once data lands.
- **Appendix A** — annotated PAGE XML example: one region/lines snippet from the
  corpus, before/after `readingOrder` correction.
- **Appendix B** — the evaluation task list, verbatim from
  `REAM_EESH/Evaluation/historian-task-list.md`.
- **Appendix C** — SUS + PSSUQ instruments as administered (from the Forms build
  guide / Questionnaire-as-Administered), plus the consent flow in brief.
- **Appendix E** — source availability: repository layout, commit hash at
  submission, licence (MIT), "available on request" vs public URL — **decision
  needed from you** (repo is currently private; pre-public checklist in memory).
- **The missing figure** (eval §6.1) — generate the before/after reading-order
  figure from a two-column Dublin Gazette page using the engine's own
  `draw_boxes_on_image` renderer: left = embedded Transkribus (row-major) numbering,
  right = corrected column-major numbering. This becomes the dissertation's single
  most important visual and fixes the "zero body figures" gap.
- **Compile pass** — pdflatex + bibtex clean; confirm only the deliberate
  pending-data `\todo` boxes remain.

## 5. Pending historian data (Phase B, when results arrive)

1. §6.5.1 Participants & Procedure (procedure text can be pre-drafted now; numbers
   filled at the end).
2. §6.5.2 SUS results — per-participant scores, mean/SD, benchmark comparison
   (descriptive, per the small-N rule).
3. §6.5.3 PSSUQ — subscale scores (SysUse / InfoQual / IntQual / Overall).
4. §6.5.4 Qualitative themes from open-text answers.
5. §6.6 Limitations — extend with study limitations.
6. Appendix D — detailed per-participant results.
7. Final abstract wording; conclusion insertion point; H3/H4 verdicts; final compile.

**Important analysis note:** response #11 in the Forms results is my own test
submission (4 Jul) — exclude it; only responses after 4 Jul count (your cutoff).

## 6. Voice guardrails (how it stays *your* paper)

Matched from Chapters 1–5: formal third person ("this dissertation argues"), never
first person; long layered sentences with em-dash asides; British spelling
(digitise / recogniser / organised); concrete mechanistic walkthroughs (the A1→B1→C1
interleaving example); parallel rhetorical constructions; claims always tethered to
a citation, a table, or the artefact; limitations stated plainly, not buried.
Avoid: bullet-point prose in chapters, "delve/moreover/furthermore" filler,
uniform paragraph rhythm, empty topic sentences.

## 7. Execution order

1. ~~Audit paper + codebase~~ ✅ (done)
2. Truth-alignment fixes (§3) — small, surgical edits
3. Conclusion chapter — written by hand in the house voice
4. Figure generation + eval §6.1 figure text
5. Appendices A/B/C/E
6. Compile + consistency pass; report back with the PDF state
7. *(hold)* Phase B on your signal when historian responses are in
