# seanc-has — Walkthrough Video Shooting Script

*One versatile master recording (~4 min). Examiner-grade, but the first 60–90 s
doubles as a recruitment teaser. Captioned (on-screen text per step) with optional
light voiceover — record clean, trim after.*

---

## 0. Pre-flight checklist (do before hitting record)

**Clean install (simulate a first-time user — this is what participants/examiners see):**
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
If anything errors here, fix it *before* recording — a failed install on camera undermines the whole demo.

**Stage the environment:**
- [ ] **Reset state** so the app opens to the clean empty state, not your last folder:
      `rm "$HOME/Library/Application Support/seanc-has/state.json"`
- [ ] **Pick the demo folder:** `data/two-column/DGZ_1800_7045` (small, clean two-column print — reading-order recovery is visually obvious).
- [ ] **Pre-pick a "hero page"** where auto reading order has an obvious flaw to correct on camera (scout this first; note the filename).
- [ ] Window at 1400×900 (default). Hide desktop clutter, set Do Not Disturb, plug in power.
- [ ] Bump system font scaling / zoom so captions/text read on a compressed video.
- [ ] Have a second, **huge** folder ready off-screen (`IMC_1972_DanielOConnell`, 3,624 pages) for the "scales to real archives" beat.

**Recording tool:**
- Simplest: **`Cmd+Shift+5`** → "Record Selected Portion" → frame the window. Trim in QuickTime/Photos after.
- More control (zoom-to-cursor, captions, clean cuts): install **Screen Studio** (paid) or **OBS** (free). Worth it for the polished middle ground you want.

---

## 1. Shooting script (timestamps approximate)

| Time | On screen | Caption / narration |
|------|-----------|---------------------|
| 0:00–0:10 | App launches → empty state, "📂 Open a document folder" | **"seanc-has — correcting reading order in HTR transcriptions of historical documents."** (This is the teaser hook — keep it tight.) |
| 0:10–0:25 | Click *Open a document folder* → pick `DGZ_1800_7045` → gallery of page thumbnails appears | "Open a folder of PAGE-XML transcriptions. The tool loads the archive — pages are read lazily, so it stays responsive whether it's 10 pages or thousands." |
| 0:25–0:35 | (Optional teaser beat) flash-open the 3,624-page `IMC` folder, scroll the gallery, then close back | "Same workflow scales from a handful of pages to a full archive." |
| 0:35–0:55 | Open the hero page → **Side-by-Side** view: scan left, transcription right, lines numbered in reading order | "Each page shows the scan beside the transcription, with the automatically reconstructed reading order numbered." |
| 0:55–1:15 | Toggle **Overlay** (numbers on the scan) and **Table** views | "Three ways to read it: side-by-side, numbered overlay on the scan, or a table for line-by-line editing." |
| 1:15–1:40 | Open **column strategy** dropdown; show auto-detect; set **Columns: 2** manually; watch numbering update | "Columns are detected automatically from the page geometry — or set the count by hand when a page is unusual." |
| 1:40–2:10 | **The core task:** find a mis-ordered line, drag/correct it into the right reading order | "Where the automatic order is wrong, the historian corrects it directly — this is the human-in-the-loop step the tool is built for." |
| 2:10–2:35 | Click a line's status chip to cycle **Unreviewed → Verified → Corrected → Uncertain** | "Each line carries a review status, so a reviewer can track exactly what's been checked, fixed, or flagged as uncertain." |
| 2:35–2:50 | Press **⌘S** to Save | "Saving writes the corrected PAGE XML back — without overwriting the original import." |
| 2:50–3:20 | Open **version history** → show the list (incl. "Original (imported)") → **Restore** an earlier version → show it revert | "Every save is snapshotted. The original import is always preserved, and any prior version can be restored — the full edit history travels with the folder." |
| 3:20–3:45 | **Export ▾** → Export PNG and/or Download HTML | "Finished work exports as a rendered image or a self-contained HTML page." |
| 3:45–4:00 | Return to gallery, slow pan | **"seanc-has — geometric layout recovery plus a human-in-the-loop correction interface for historical multi-column HTR."** (closing card) |

---

## 2. Caption/title cards (for the silent or lightly-narrated cut)

Drop these as full-screen or lower-third cards at each section boundary:
1. *Open a folder of transcriptions*
2. *Automatic reading order*
3. *Three views: side-by-side · overlay · table*
4. *Detect or set columns*
5. *Correct the reading order*
6. *Track review status per line*
7. *Non-destructive save + full version history*
8. *Export PNG / HTML*

---

## 3. Clipping for the three audiences (one master → three uses)

- **Recruitment teaser:** export 0:00–0:35 + the correction beat (1:40–2:10). ~60–75 s, benefit-focused, attach to recruitment email.
- **Participant onboarding:** the full master, lean on sections 5–7 (correct → status → save). Plain language, no jargon.
- **Examiner / appendix:** the full master, keep the column-strategy (1:15) and version-history (2:50) beats — they show the research contribution.

---

## 4. Common gotchas to avoid on camera

- Don't record against your dev folder with `.sean/` history already present — it'll show stale versions. Use a fresh copy of the demo folder so "Original (imported)" is genuinely the first snapshot.
- The **projection** column strategy is effectively disabled in the desktop app (falls back to histogram) — don't select it on camera; stick to the default.
- A malformed XML currently fails silently (blank gallery). Confirm every page in the demo folder loads *before* recording.
