# seanc-has — Evaluation Walkthrough Video

*A ~50 s task-oriented orientation clip for the participant form: shows exactly
how to complete the two evaluation tasks on the **deployed browser build**
(github.io/seanc-has), captioned, no voiceover required. Deliberately an
orientation, not a full feature showcase — it should be enough to get through
the form tasks without biasing usability findings.*

The clip is generated automatically so it always tracks the latest build:

```bash
npm i playwright && npx playwright install chromium
(cd REAM_EESH/Evaluation && python3 -m http.server 8765)   # serve deployed build
node scripts/record-walkthrough.mjs                         # -> out/*.webm
ffmpeg -y -i out/*.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart writing/walkthrough.mp4
```

The output (`writing/walkthrough.mp4`) is gitignored — attach it directly to the
Microsoft Form, or host it (unlisted YouTube) and link it in the form intro.

---

## Beat list (matches `REAM_EESH/Evaluation/historian-task-list.md`)

| Caption on screen | What it shows |
|---|---|
| seanc-has — how to complete the two evaluation tasks | Title card on the home screen |
| **1.** Click "Load test documents" | The home card |
| Nothing is uploaded — everything stays on your computer | Data-safety reassurance (lazy-user principle) |
| **Task 1** — open a one-column page | Side-by-side: scan left, transcription right, lines numbered |
| Each line is numbered in reading order | The core concept |
| Overlay view — numbers on the scan | `setMode('edit')` |
| Table view — columns as a grid | `setMode('table')` |
| Click a line's tag to mark it | Status chip: Unreviewed → Verified → Corrected → Uncertain |
| Column buttons (1–5) change the reading order | `#col-btns` |
| **Task 2** — open a two-column page | The two-column Dublin Gazette |
| Fix the order with the column buttons | Reading-order correction — the human-in-the-loop step |
| Fix a transcription error — click the text and edit | Inline `contenteditable` edit |
| Save — kept safely in your browser | `triggerSave()` (IndexedDB) |
| Version history — restore the original, then your latest | Non-destructive history |
| Export — image, web page, or corrected file | Export menu |
| That's both tasks — then answer the form questions. Thank you! | Closing card |

---

## Notes
- Records the **deployed browser build** (what participants use), not the desktop
  app. The two engines are verified equivalent (see `tests/EVAL_README.md`), so the
  reading-order behaviour on camera matches the evaluated engine.
- Uses the bundled `test-documents/` (State Papers one-column, Dublin Gazette 1800
  two-column) — the same set participants get.
- Fresh browser context each run, so history starts at "Original (imported)".
- Do **not** feature the `projection` column strategy on camera — it is a known
  tooling limitation (falls back to load order); the default handles the demo.
