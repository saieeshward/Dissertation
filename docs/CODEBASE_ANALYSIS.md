# seanc-has — Deep Codebase Analysis

> Written from the perspective of a software developer and mobile app developer.  
> Covers architecture, all implemented algorithms, code flow, bugs, design issues, and improvement opportunities.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Code Flow Diagrams](#2-code-flow-diagrams)
3. [Module-by-Module Breakdown](#3-module-by-module-breakdown)
4. [All Strategies — How They Work](#4-all-strategies--how-they-work)
5. [Metrics — ARD, CER, WER](#5-metrics--ard-cer-wer)
6. [Frontend (seanc-has.html) — Full Breakdown](#6-frontend-seanc-hashtml--full-breakdown)
7. [Desktop App (app.py + PyWebView)](#7-desktop-app-apppy--pywebview)
8. [Bugs and Correctness Issues](#8-bugs-and-correctness-issues)
9. [Design and Architecture Issues](#9-design-and-architecture-issues)
10. [Mobile App Developer Perspective](#10-mobile-app-developer-perspective)
11. [What Can Be Done Nicer](#11-what-can-be-done-nicer)
12. [Priority Fix List](#12-priority-fix-list)

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        seanc-has                                    │
│                                                                     │
│  ┌──────────────────┐          ┌──────────────────────────────────┐ │
│  │   seanc-has.html │◄────────►│        app.py (PyWebView)        │ │
│  │  (Browser / App) │          │                                  │ │
│  │                  │          │  window.pywebview.api.analyze()  │ │
│  │  ┌────────────┐  │          │         │                        │ │
│  │  │ JS Layout  │  │          │         ▼                        │ │
│  │  │  Engine    │  │          │  ┌─────────────────────────┐    │ │
│  │  │ (fallback) │  │          │  │   src/layout_engine.py  │    │ │
│  │  └────────────┘  │          │  │   parse_xml_string()    │    │ │
│  └──────────────────┘          │  │   sort_lines_by_column()│    │ │
│                                │  └──────────┬──────────────┘    │ │
│                                │             │                    │ │
│                                │  ┌──────────▼──────────────┐    │ │
│                                │  │ src/column_strategies.py│    │ │
│                                │  │  histogram / center_x / │    │ │
│                                │  │  projection / overlap   │    │ │
│                                │  └─────────────────────────┘    │ │
│                                └──────────────────────────────────┘ │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              CLI Tools (standalone scripts)                  │   │
│  │  layout_engine.py --main   compare_strategies.py            │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Two Runtime Modes

| Mode | Entry Point | Layout Engine | Distribution |
|------|-------------|---------------|--------------|
| **Browser** | Open `seanc-has.html` in any browser | JavaScript (histogram only) | Single HTML file |
| **Desktop App** | `python app.py` or `dist/seanc-has.app` | Python (all 4 strategies) | PyInstaller `.app`/`.exe` |

The HTML detects `window.pywebview` at startup. If present → Python API. If absent → JS fallback.

---

## 2. Code Flow Diagrams

### 2.1 Overall Upload → Analysis → Display Flow

```mermaid
flowchart TD
    A([User drops files]) --> B{Files classified}
    B -->|Images| C[imageMap / imageGroupMap]
    B -->|XMLs| D[xmlMap / xmlGroupMap]
    C --> E[refreshUI — enable Generate]
    D --> E
    E --> F([User clicks Generate])
    F --> G[generate — read col-input, strategy-select]
    G --> H{hasPyApi?}

    H -->|Yes — Desktop App| I[processTask — read XML as text]
    H -->|No — Browser| J[processTask — parse XML in JS]

    I --> K[analyzeWithPython\nwindow.pywebview.api.analyze]
    K --> L[app.py Api.analyze\nparse_xml_string + sort_lines_by_column]
    L --> M{strategy}
    M -->|histogram| N[_detect_split_points\nhistogram coverage]
    M -->|center_x| O[_detect_split_points_center_x\ngap sort]
    M -->|projection| P[detect_splits_projection\npixel profile on scan]
    M -->|overlap_ratio| Q[overlap_ratio_sort\npairwise comparator]
    N --> R[Bucket lines → columns → sort by Y]
    O --> R
    P --> R
    Q --> S[Pairwise sort → assign columns via histogram]
    R --> T[Return sorted_lines + col_info]
    S --> T

    J --> U[parsePageXML — JS histogram]
    U --> V[sortLinesByColumn — JS]
    V --> T

    T --> W[processTask builds page object]
    W --> X[allPages.push — gallery rendered]
    X --> Y([User navigates viewer])
    Y --> Z[loadPage — render image + text + overlays]
```

### 2.2 Column Detection — Histogram Strategy (Python)

```mermaid
flowchart TD
    A([lines_data + page_width]) --> B[_spanning_threshold\nFind largest width-distribution gap]
    B --> C{Gap found?}
    C -->|Yes| D[narrow = lines with bbox.w < threshold]
    C -->|No| E[narrow = all lines]
    D --> F[Build pixel coverage Counter\nfor each x in range bbox_x to bbox_x+w]
    E --> F
    F --> G[max_coverage = max Counter value]
    G --> H[gap_threshold = max 1 or 10% of max_coverage]
    H --> I[min_gap_width = max 10px or 1% page_width]
    I --> J[Scan x from allMinX to allMaxX\ndetect zero-coverage runs]
    J --> K[Collect gap centres where run >= min_gap_width]
    K --> L[Edge filter: drop splits in outer 5% content area]
    L --> M{Multiple splits close together?}
    M -->|Yes| N[Merge splits within 15% page_width of each other]
    M -->|No| O[Return splits as-is]
    N --> O
    O --> P([split_points list])
```

### 2.3 Column Sort → Reading Order

```mermaid
flowchart TD
    A([lines_data + split_points]) --> B[_spanning_threshold]
    B --> C{split_points exist?}
    C -->|Yes| D[Separate spanning lines bbox.w >= threshold\nfrom narrow column lines]
    C -->|No| E[All lines are narrow]
    D --> F[Assign each narrow line to column bucket\nusing center_x vs split_points]
    E --> F
    F --> G[Sort each bucket by sort_y\nbaseline Y or bbox centre]
    G --> H[Flatten buckets: col0-top→bottom col1-top→bottom ...]
    H --> I[Merge spanning lines back\nat their vertical position]
    I --> J[Assign reading_order 1..n]
    J --> K([sorted_lines + col_info dict])
```

### 2.4 PyWebView Bridge

```mermaid
sequenceDiagram
    participant JS as seanc-has.html (JS)
    participant PW as PyWebView bridge
    participant PY as app.py Api
    participant LE as layout_engine.py

    JS->>JS: hasPyApi() → true
    JS->>PW: window.pywebview.api.analyze(xmlText, numCols, strategy)
    PW->>PY: Api.analyze(xml_text, num_cols, strategy)
    PY->>LE: parse_xml_string(xml_text)
    LE->>LE: ET.fromstring → _parse_page_xml_root
    LE-->>PY: lines_data, (orig_w, orig_h)
    PY->>LE: sort_lines_by_column(lines, nc, strategy)
    LE-->>PY: sorted_lines, col_info
    PY->>PY: Serialise to JSON-safe dict
    PY-->>PW: {origWidth, origHeight, lines[], colInfo{}}
    PW-->>JS: Promise resolves with result
    JS->>JS: Build page object → render gallery
```

### 2.5 Re-sort Flow (User Changes Columns)

```mermaid
flowchart TD
    A([User clicks col button in viewer]) --> B[reSort numCols]
    B --> C[savePage — persist current DOM edits]
    C --> D[read viewer-strategy-select value]
    D --> E[setPageColumns idx n strategy]
    E --> F{hasPyApi AND xmlText exists?}
    F -->|Yes| G[analyzeWithPython xmlText n strategy]
    G --> H[Python re-runs full analysis]
    H --> I[Update page object]
    F -->|No| J[sortLinesByColumn JS linesCopy n]
    J --> I
    I --> K[Update lineCoords lineSortData linePolygons]
    K --> L[Regenerate linesHtml overlayHtml tableHtml]
    L --> M[Re-render DOM panels]
    M --> N[scaleOverlayBoxes — reposition boxes]
    N --> O[setupSync — rebind contenteditable listeners]
```

---

## 3. Module-by-Module Breakdown

### `src/layout_engine.py`

The core Python engine. **638 lines.**

| Function | Purpose | Notes |
|----------|---------|-------|
| `resolve_font()` | Finds TrueType font cross-platform | Tries macOS → Linux → Windows paths; falls back to Pillow default |
| `parse_points()` | Parses PAGE XML `"x,y x,y"` point strings | Returns `list[tuple[int,int]]` |
| `get_bounding_box()` | Min-max bounding box from point list | Returns `(min_x, min_y, max_x, max_y)` |
| `find_image()` | Locates scan image alongside XML | Searches `../images/<stem>.*` |
| `_make_line()` | Constructs normalised line dict | Sets `bbox`, `center_x`, `sort_y` (baseline average or bbox centre) |
| `_parse_reading_order()` | Extracts ordered region IDs from `<ReadingOrder>` | Handles both `RegionRefIndexed` and `RegionRef` |
| `_line_reading_index()` | Parses `custom="readingOrder {index:N;}"` | Returns `int` or `None` |
| `_parse_page_xml_root()` | Shared XML→lines extractor | Used by both `load_transcription` and `parse_xml_string` |
| `parse_xml_string()` | Parse XML from raw string — PyWebView API entry | Calls `_parse_page_xml_root` |
| `load_transcription()` | Load XML or JSON from file path | Also resolves image for canvas size |
| `_infer_canvas_size()` | Fallback canvas size from line bboxes | Uses A4 as floor |
| `_spanning_threshold()` | Data-driven threshold separating full-width from column-width lines | Finds largest gap in width distribution above 20% page width |
| `_infer_splits_from_columns()` | Recover split x-coords from already-assigned column labels | Used after `overlap_ratio_sort` |
| `sort_lines_by_column()` | **Main public API** — sort lines into reading order | Dispatches to strategy, buckets, merges spanning lines |
| `_detect_split_points()` | Histogram column detection (default) | Pixel coverage profile |
| `_detect_split_points_center_x()` | Legacy center-X gap detection | Kept for comparison |
| `draw_boxes_on_image()` | Draw colour-coded bbox + reading order badges on PIL image | Used by CLI and compare_strategies |
| `draw_layout()` | Render text at original coordinates on white canvas | CLI output |
| `main()` | CLI entry point | argparse-based |

**Data contract — line dict:**

```python
{
    'text': str,                    # transcribed text
    'bbox': (x, y, w, h),          # bounding box in page coordinates
    'points': [(x,y), ...],        # original polygon points
    'baseline_points': [(x,y),...], # baseline polygon points
    'center_x': float,             # bbox centre X
    'sort_y': float,               # baseline mean Y (or bbox centre Y)
    '_ro_index': int | None,       # Transkribus readingOrder index
    'column': int,                 # assigned column (0-based), -1 = spanning
    'reading_order': int,          # final 1-based reading position
}
```

---

### `src/column_strategies.py`

Four public strategy functions + shared utilities. **252 lines.**

| Symbol | Type | Purpose |
|--------|------|---------|
| `STRATEGIES` | `tuple` | `('histogram', 'center_x', 'projection', 'overlap_ratio')` |
| `detect_splits_histogram()` | Function | Same algorithm as `layout_engine._detect_split_points` — exists separately to avoid circular imports |
| `detect_splits_center_x()` | Function | Same as `layout_engine._detect_split_points_center_x` |
| `detect_splits_projection()` | Function | Vertical pixel projection on binarised scan image (requires scipy) |
| `overlap_ratio_sort()` | Function | Pairwise geometric comparator — replaces the entire split-point pipeline |
| `_spanning_threshold_cs()` | Private | Mirror of `layout_engine._spanning_threshold` — avoids circular import |
| `_merge_nearby_splits()` | Private | Merge nearby split candidates |

> **Key architectural problem**: `_spanning_threshold` and the histogram algorithm exist verbatim in both files. Any bug fix or tuning must be applied twice.

---

### `src/metrics.py`

Evaluation metrics. **63 lines.**

| Function | Formula | Range | Notes |
|----------|---------|-------|-------|
| `reading_order_ard()` | `Σ|k - pred_pos(k)| / n` | 0 = perfect | Wang et al. EMNLP 2021 |
| `cer()` | `edit_distance(ref, hyp) / len(ref)` | 0.0–1.0+ | Character Error Rate |
| `wer()` | `edit_distance(ref_words, hyp_words) / len(ref_words)` | 0.0–1.0+ | Word Error Rate |
| `batch_cer()` | Mean CER over list | — | |
| `batch_wer()` | Mean WER over list | — | |

---

### `tests/compare_strategies.py`

CLI tool to run all 4 strategies on a PAGE XML file and print an ARD comparison table. **152 lines.**

**Flow:**
1. Load XML via `load_transcription`
2. Extract GT reading order from `_ro_index` on each loaded line
3. Run naive Y-sort baseline
4. For each strategy: deep-copy lines → `sort_lines_by_column` → compute ARD → save annotated PNG
5. Print ranked table

**Key design**: GT is built from the same loaded lines (same IDs) that predictions use, so ARD comparisons are valid.

---

### `app.py`

PyWebView desktop entry point. **84 lines.**

```python
class Api:
    def analyze(xml_text, num_cols, strategy) → dict   # JS callable
    def get_strategies() → list[str]                    # JS callable
```

Frozen-bundle path handling via `sys._MEIPASS` for PyInstaller compatibility.

---

## 4. All Strategies — How They Work

### Strategy 1: Histogram (default)

**Algorithm:**
1. Find the spanning-line threshold (largest gap in width distribution)
2. Filter out page-spanning lines (titles, headers)
3. Build a pixel coverage Counter: for each narrow line, mark every x pixel in its bbox range
4. Scan left-to-right; a "gap" = consecutive pixels where coverage ≤ 10% of peak
5. Accept gaps ≥ 1% of page width
6. Drop gaps in the outer 5% of content area (indent artefacts)
7. Merge gaps within 15% of page width of each other

**Strengths:** Works without the scan image. Robust to lines of varying width. Handles partial-width lines.

**Weaknesses:** Fails when column lines physically overlap in X (wide lines in a narrow column reach into the adjacent column's space — no gap exists). O(n×w) counter updates, slow on very wide pages.

**Best for:** Well-separated columns with consistent line widths (Wicklow newspaper format).

---

### Strategy 2: Center-X Gap (legacy baseline)

**Algorithm:**
1. Filter narrow lines (width < 60% page width)
2. Sort by center_x
3. Find gaps between consecutive center_x values > max(100px, 5% page width)
4. Remove gaps where >25% of lines straddle the gap (within 10% page width)
5. Merge nearby gaps

**Strengths:** Simple. Fast. Tolerant of slight column overlap if centers are well-separated.

**Weaknesses:** Extremely sensitive to lines that span the inter-column gap (any wide line shifts the center toward the middle). Works poorly for variable-width layouts.

**Best for:** Uniform-width lines with clear center-x bimodal distribution.

---

### Strategy 3: Projection (image-based)

**Algorithm (HAL 2021 §3.1):**
1. Load and binarise the scan image (threshold 200/255)
2. Horizontally dilate binary image with a 1×5 kernel (bridges intra-word gaps)
3. Sum ink pixels column-by-column → vertical projection profile
4. Find runs of zero-ink columns ≥ `min_gap_px` (default 15px image pixels)
5. Return gap centres as split points

**Strengths:** Works even when HTR has missed lines. Detects physical whitespace directly. Independent of coordinate quality.

**Weaknesses:** Requires the scan image (not available in browser mode or via PyWebView API since images are browser File objects). Requires scipy. Image pixel coordinates don't directly map to PAGE XML document coordinates without a scale factor — the current implementation returns image-space split points and passes them as page_width-normalised, which may be inaccurate.

**⚠ Known issue in desktop app:** `Api.analyze()` never passes `image_path`, so `sort_lines_by_column` silently falls back to histogram when `strategy='projection'`. The UI shows projection as available but it never actually runs through the API.

---

### Strategy 4: Overlap-Ratio Sort

**Algorithm (Pattern Recognition 2024 / pagexml-tools):**
1. For each pair of lines (a, b), compute horizontal overlap ratio:
   `overlap = max(0, min(ax0+aw, bx0+bw) - max(ax0, bx0))`  
   `ratio = overlap / min(aw, bw)`
2. Define comparison: if `ratio > h_threshold (0.10)` → same column, order by Y; else → different columns, order by X
3. Use `functools.cmp_to_key` to sort all lines with this comparator
4. Assign column labels using histogram split detection on the result

**Strengths:** Handles partial overlaps (inset captions, marginalia). No explicit split-point detection needed for ordering. Theoretically handles irregular column boundaries.

**Weaknesses:** The comparator is not a valid total order — it can be intransitive (A before B, B before C, but C before A), causing `sorted()` to produce inconsistent results (Python's Timsort handles this gracefully but results are unpredictable). O(n log n) comparisons but each comparison is O(1). Column label assignment after sorting re-runs histogram anyway.

**Best for:** Mixed layouts with irregular line widths, captions, marginalia.

---

## 5. Metrics — ARD, CER, WER

### Average Relative Distance (ARD)

```
ARD = (1/n) × Σ_{k=0}^{n-1} |k - pred_position(gt[k])|
```

Where:
- `n` = number of lines with ground truth reading order
- `k` = ground truth position (0-indexed)
- `pred_position(gt[k])` = where that line appears in the predicted order

Missing predictions penalised by `n` (full document length).

**Interpretation:**
- `0.000` = perfect match with GT
- `8.46` = naive heuristic baseline (ReadingBank benchmark)
- `< 4.0` = target for a good strategy

**Important caveat for this project:** Transkribus GT on DGZ documents uses row-interleaved reading order (the annotator reads across columns row by row). A naive Y-sort gets ARD=0 on these. The histogram strategy intentionally produces column-by-column order (left column top→bottom, then right column top→bottom), which diverges from the row-interleaved GT — giving high ARD. This does NOT mean the strategy is wrong; it means the GT annotation style mismatches the strategy's output style. Wicklow documents have genuine column GT and show meaningful ARD improvements (17.5 → 6.5).

### Character Error Rate (CER)

`CER = edit_distance(reference, hypothesis) / len(reference)`

Used to measure HTR transcription accuracy. Not currently used in the viewer UI but available via `src/metrics.py`.

### Word Error Rate (WER)

`WER = edit_distance(ref_words, hyp_words) / len(ref_words)`

Word-level equivalent of CER. More forgiving of minor character mistakes.

---

## 6. Frontend (seanc-has.html) — Full Breakdown

**1913 lines.** HTML + CSS (250 lines) + JavaScript (1300+ lines) in a single file.

### State Variables

| Variable | Type | Purpose |
|----------|------|---------|
| `allPages` | `Array<PageObject>` | All processed pages; persists entire session |
| `currentPageIdx` | `int\|null` | Currently viewed page index |
| `lineCoords` | `Object<id, [x,y,w,h]>` | Bbox coordinates for overlay positioning |
| `lineSortData` | `Object<id, {cx,sy}>` | Center-X and sort-Y for layout |
| `linePolygons` | `Object<id, string>` | SVG points string for each line polygon |
| `origWidth/origHeight` | `int` | Current page document dimensions |
| `selectedIndices` | `Set<int>` | Gallery selection state |
| `viewSubset` | `Array\|null` | Pages shown in viewer session |
| `galleryFolder` | `string\|null` | Active folder in gallery |
| `currentStrategy` | `string` | Active column detection strategy |
| `loadGeneration` | `int` | Guards against stale async image loads |

### Page Object Schema

```javascript
{
  title: string,           // filename stem
  group: string|null,      // folder name
  imgSrc: string|null,     // base64 data URL (null = lazy-load from imgFile)
  imgFile: File|null,      // original File for on-demand compression
  thumbSrc: string,        // 180px compressed thumb as data URL
  origWidth: int,
  origHeight: int,
  colCount: int,
  detectionLabel: string,  // 'auto-detected' | 'set manually'
  rawLines: Array,         // deep copy of parsed lines (pristine, never sorted)
  xmlText: string|null,    // full XML text (stored for Python re-analysis)
  lineCoords: Object,
  lineSortData: Object,
  linePolygons: Object,
  linesHtml: string,       // pre-rendered HTML for #text-list
  overlayHtml: string,     // pre-rendered HTML for #overlay-boxes
  tableHtml: string,       // pre-rendered HTML for #table-panel
  texts: Object,           // user text edits (unused — edits live in DOM)
  statuses: Object,        // saved review statuses
  tableEdits: Object,      // saved table cell edits
}
```

### Key JavaScript Functions

**Upload Phase:**

| Function | What it does |
|----------|-------------|
| `setUploadMode(type, mode, e)` | Toggles XML/image drop zone between Files/Folder mode |
| `addImages(files)` / `addXMLs(files)` | Stages files into maps keyed by stem; updates status bar |
| `computeMatches()` | Finds XML↔image pairs by matching filename stems |
| `refreshUI()` | Updates status bar and enables/disables Generate button |
| `generate()` | Reads options, iterates tasks, calls `processTask` for each |
| `processTask(task, forceCols)` | Core: parses XML → analyses layout → builds page object |

**PyWebView Bridge:**

| Function | What it does |
|----------|-------------|
| `hasPyApi()` | `!!(window.pywebview && window.pywebview.api)` |
| `analyzeWithPython(xmlText, numCols, strategy)` | Calls Python API, maps response to JS shape |
| `initPyWebView()` | Wires up strategy selectors, logs connection |

**Viewer Phase:**

| Function | What it does |
|----------|-------------|
| `buildViewer()` | Sets up col-btn toolbar (1–5 buttons) |
| `buildSidebar()` | Populates thumbnail sidebar for current viewSubset |
| `loadPage(idx)` | Loads page into all three panels (view/overlay/table) |
| `savePage(idx)` | Reads DOM edits back into page object |
| `navPage(delta)` | Previous/next page with wrapping |
| `setMode(mode)` | Switches between 'gallery' / 'view' / 'edit' / 'table' |
| `reSort(numCols)` | Async; saves page, calls `setPageColumns`, re-renders |
| `setPageColumns(idx, n, strategy)` | Async; re-analyses via Python or JS, updates page object |

**Gallery Phase:**

| Function | What it does |
|----------|-------------|
| `buildGallery()` | Renders either folder cards or page cards |
| `buildFolderGallery(groups)` | Renders folder cards with 3-thumbnail strip |
| `buildPageGallery(entries)` | Renders individual page cards with column buttons |
| `galSetCols(idx, n)` | Async wrapper: `setPageColumns` + rebuild gallery |
| `toggleSelect(idx)` | Toggle gallery card selection |
| `enterViewer(allPages)` | Build viewSubset from selection, switch to viewer |

**XML Parsing (JS):**

| Function | What it does |
|----------|-------------|
| `parsePageXML(text)` | Full PAGE XML parser: region order, line coords, baseline sort_y, per-line readingOrder index |
| `spanningThreshold(lines, pageWidth)` | JS port of Python `_spanning_threshold` |
| `detectSplitPoints(lines, pageWidth)` | JS port of Python histogram strategy |
| `sortLinesByColumn(lines, numColumns)` | JS port of Python `sort_lines_by_column` (histogram only) |

**Rendering:**

| Function | What it does |
|----------|-------------|
| `generateTextList(lines)` | Builds `#text-list` HTML (line cards with status badges) |
| `generateOverlayBoxes(lines)` | Builds `#overlay-boxes` HTML (positioned overlay divs) |
| `generateTableHtml(lines, numCols, ...)` | Builds table view: groups lines into row-bands by Y overlap |
| `buildTextView()` | Builds clean "reading text" view from current DOM line content |

**Image Handling:**

| Function | What it does |
|----------|-------------|
| `compressImage(file, maxWidth, quality)` | Canvas-based JPEG compression for thumbnails and full views |
| `makePlaceholderSVG(stem, w, h)` | Generates placeholder when no scan image is provided |
| `makeThumbSVG(stem)` | Mini placeholder for thumbnail strip |

**Interaction:**

| Function | What it does |
|----------|-------------|
| `zoomAt(factor, cx, cy)` | Pinch/scroll zoom centred on cursor position |
| `scaleOverlayBoxes()` | Repositions overlay divs to match current image zoom |
| `showHighlight(id)` | Shows blue highlight rect on image corresponding to hovered text line |
| `cycleStatus(id)` | Cycles line review status: unreviewed → verified → corrected → uncertain |
| `setupSync()` | Rebinds contenteditable sync between #text-list and #overlay-boxes |
| `syncFromTable()` | Pushes table cell edits back to line text |

**Export:**

| Function | What it does |
|----------|-------------|
| `exportXML()` | Generates PAGE XML from current page state |
| `downloadBook()` | Generates self-contained HTML with all pages embedded as base64 images |
| `copyAllText()` | Copies clean reading text to clipboard |

### Three View Modes

```
Side-by-Side (view-mode):
┌──────────────────┬──────────────────┐
│   Scan Image     │  Text Lines      │
│   (left-panel)   │  (right-panel)   │
│                  │  ┌────────────┐  │
│  [highlight box] │  │ Line cards │  │
│                  │  │ + statuses │  │
└──────────────────┴──────────────────┘

Overlay (edit-mode):
┌─────────────────────────────────────┐
│    Scan Image with overlay boxes    │
│  ┌──────────────────────────────┐   │
│  │ 1 ● Transcription text       │   │ ← contenteditable, position: absolute
│  └──────────────────────────────┘   │
└─────────────────────────────────────┘

Table (table-mode):
┌──────────────────┬───────────┬───────────┐
│  Scan Image      │  Col 1    │  Col 2    │
│                  ├───────────┼───────────┤
│                  │ Line text │ Line text │
│                  │ (editable)│ (editable)│
└──────────────────┴───────────┴───────────┘
```

---

## 7. Desktop App (app.py + PyWebView)

### Architecture

```
app.py
  └── webview.create_window('seanc-has', html_path, js_api=Api())
        └── loads seanc-has.html
              └── JS detects window.pywebview → initPyWebView()
                    └── every analyze call → window.pywebview.api.analyze()
                          └── Python Api.analyze() → layout_engine → strategies
```

### Frozen Bundle Layout (PyInstaller)

```
dist/seanc-has.app/
  Contents/
    MacOS/
      seanc-has              ← PyInstaller bootloader + all Python code
    Resources/
      seanc-has.html         ← bundled HTML
      src/
        layout_engine.py
        column_strategies.py
        metrics.py
    Frameworks/
      seanc-has.html         ← pywebview copies it here (expected)
      *.dylib                ← macOS WebKit frameworks
```

### Build Command

```bash
bash build.sh
# or manually:
python3 -m PyInstaller \
  --name "seanc-has" --windowed --onedir \
  --add-data "seanc-has.html:." \
  --add-data "src:src" \
  --hidden-import "webview" \
  --hidden-import "webview.platforms.cocoa" \
  --hidden-import "PIL" --hidden-import "PIL.Image" \
  --hidden-import "scipy" --hidden-import "scipy.ndimage" \
  app.py
```

---

## 8. Bugs and Correctness Issues

### Critical

**B1. `projection` strategy silently runs histogram in the desktop app.**  
`Api.analyze()` never passes `image_path`. The `sort_lines_by_column` fallback path (`logger.warning + histogram`) triggers silently. The user sees "projection" selected but histogram runs.  
→ **Fix**: Either pass a temp image path via the API, or disable projection in the UI when running via PyWebView (where images are File objects, not disk paths).

**B2. `overlap_ratio_sort` comparator is not a total order.**  
The `precedes(a, b)` relation can be intransitive. Python's Timsort doesn't guarantee stable output for comparators that violate strict weak ordering. Results may vary by input permutation.  
→ **Fix**: Replace with a two-phase approach: (1) cluster lines into columns by geometric overlap graph, (2) sort each cluster by Y. This is O(n²) but correct.

**B3. `_infer_splits_from_columns` assumes contiguous column IDs.**  
If overlap_ratio_sort assigns columns `[0, 1, 3]` (skipping 2), `cols[cid + 1]` throws `KeyError`.  
→ **Fix**: Use `sorted_col_ids = sorted(cols.keys())` and iterate pairs.

**B4. `analyzeWithPython` has no try/catch.**  
If Python raises an exception (malformed XML, scipy not installed, etc.), the Promise rejects silently. The page never renders and the user sees no error.  
→ **Fix**: Wrap in try/catch in JS; return `{'error': msg}` from Python; check in JS before using result.

**B5. `parse_xml_string` has no error handling.**  
`ET.fromstring` raises `ET.ParseError` on malformed XML. Propagates to PyWebView as unhandled exception.  
→ **Fix**: Wrap in try/except, return empty result or raise with meaningful message.

### Medium

**B6. Strategy selector shows all 4 options in browser mode, but only histogram runs.**  
In JS-only mode, `sortLinesByColumn` always runs histogram regardless of `currentStrategy`. The selector is misleading — selecting `center_x` does nothing.  
→ **Fix**: Implement center_x and overlap_ratio in JS too, or hide/disable inapplicable options in browser mode.

**B7. `galSetCols` rebuilds gallery with wrong filter when at folder root.**  
When `galleryFolder === null`, the gallery should show folder cards (not all pages). But `galSetCols` does `allPages.filter(({p}) => galleryFolder === null || p.group === galleryFolder)` which shows ALL pages directly.  
→ **Fix**: Call `buildGallery()` instead of `buildPageGallery()` inside `galSetCols`.

**B8. `exportXML` puts all lines in a single `<TextRegion>`.**  
Original multi-region structure, region IDs, region types, and metadata are lost. Importing back into Transkribus merges all regions.  
→ **Fix**: Store original region structure in page object; reconstruct per-region XML on export.

**B9. `seanc-has.html` loads Inter font from Google Fonts.**  
Fails offline. The packaged `.app` has no internet requirement assumption, but font loading fails silently with system fallback — acceptable but inconsistent.  
→ **Fix**: Bundle Inter as a base64 woff2 in the HTML `<style>` block, or use `font-display: swap` with a good system fallback stack.

**B10. `_detect_split_points` is O(n×w) in Counter updates.**  
For a 4000px wide page with 100 lines averaging 2000px wide: 200,000 Counter updates. NumPy `np.add.at` or `np.zeros(page_width); arr[x:x+w] += 1` is 100× faster.

**B11. `load_transcription` ignores canvas size for XML format.**  
For XML, `orig_w/orig_h` come from the `<Page>` element. Then `find_image` opens the image and overwrites canvas_size with actual image pixel dimensions. These should match — but if the image was rescanned at a different resolution, they diverge. The XML coordinates are always in the original document space, so `orig_w/orig_h` from XML should be authoritative, not the physical image size.

**B12. `downloadBook` embedded JS has a stale `reSort` function.**  
The self-contained downloaded HTML uses a compressed old-style `reSort` that directly manipulates DOM column classes without going through `setPageColumns`. Any future improvements to the sort logic won't propagate to downloaded books.

**B13. `document.execCommand` is deprecated.**  
Used in the `format()` function for bold/italic/underline. Works in current WebKit but is removed from the spec. Will break in future PyWebView/browser updates.  
→ **Fix**: Use `Selection` + `Range` APIs directly, or a lightweight rich-text library.

### Minor

**B14. `page_width * 0.15` merge threshold hardcoded in two places** (layout_engine and column_strategies). If tuned in one, the other is stale.

**B15. `_make_line` returns a tuple bbox `(x, y, w, h)`** but most of the code also handles list bboxes `[x, y, w, h]`. The API response converts to `list(l['bbox'])`. Mixing tuples and lists causes subtle equality failures if ever compared.

**B16. `allPages` keeps full base64 image strings in memory.** For a 100-page session, this easily exceeds 20MB in JS heap. No cleanup mechanism.

---

## 9. Design and Architecture Issues

### D1. Code Duplication Between Python Files

`_spanning_threshold` and the histogram algorithm exist twice:
- `layout_engine._spanning_threshold` / `layout_engine._detect_split_points`
- `column_strategies._spanning_threshold_cs` / `column_strategies.detect_splits_histogram`

The comment says "avoids circular import." The real fix is a `src/utils.py` or `src/geometry.py` with shared primitives that neither file imports the other for.

```
Before:                        After:
layout_engine.py               src/geometry.py
  _spanning_threshold   ─┐       _spanning_threshold
  _detect_split_points  ─┤       _merge_nearby_splits
column_strategies.py    │       _detect_split_points (canonical)
  _spanning_threshold_cs┘
  detect_splits_histogram     layout_engine.py → imports geometry
                              column_strategies.py → imports geometry
```

### D2. Single-File HTML Anti-Pattern

At 1913 lines, `seanc-has.html` is an entire application in one file. Issues:
- No linting (JS errors caught only at runtime)
- No module system (everything is global)
- The `downloadBook` function manually maintains a parallel embedded JS copy
- Finding a specific function requires searching, not navigating

Recommended structure:
```
src/frontend/
  index.html
  styles.css
  js/
    api.js          (PyWebView bridge)
    state.js        (allPages, currentPageIdx, etc.)
    viewer.js       (loadPage, setMode, reSort)
    gallery.js      (buildGallery, toggleSelect)
    parser.js       (parsePageXML, sortLinesByColumn)
    export.js       (exportXML, downloadBook)
    upload.js       (generate, processTask)
```
Built with Vite → single `seanc-has.html` output (same distribution format).

### D3. Line Dict is an Untyped Dict

The line dict has 10+ keys added at different points (`_ro_index` in XML parsing, `column` in sorting, `reading_order` at the end). Using a plain dict:
- No IDE autocomplete
- Typos silently produce `None` via `.get()`
- No validation at construction time

Better:
```python
from dataclasses import dataclass, field

@dataclass
class LineRecord:
    text: str
    bbox: tuple[int, int, int, int]
    points: list[tuple[int, int]]
    baseline_points: list[tuple[int, int]]
    center_x: float
    sort_y: float
    ro_index: int | None = None
    column: int = 0
    reading_order: int = 0
```

### D4. Strategy Pattern Should Be Formal

The 4 strategies are dispatched via if/elif. Adding a 5th strategy requires editing `sort_lines_by_column`, `column_strategies.py`, `STRATEGIES` tuple, the HTML dropdown (twice), and `build.sh`. A formal strategy registry:

```python
from typing import Protocol

class SplitStrategy(Protocol):
    def detect(self, lines: list, page_width: float, **kwargs) -> list[float]: ...

STRATEGY_REGISTRY: dict[str, SplitStrategy] = {
    'histogram': HistogramStrategy(),
    'center_x': CenterXStrategy(),
    'projection': ProjectionStrategy(),
    'overlap_ratio': OverlapRatioStrategy(),
}
```

### D5. No State Persistence

All session data lives in `allPages` in JS memory. Closing the app loses everything.  
→ For a desktop app: use `localStorage` or IndexedDB for session recovery. For `.app`: the PyWebView API could expose `save_session(json)` / `load_session()` methods backed by a local file.

### D6. No Undo/Redo

Edits to transcription text (via `contenteditable`) use browser-native undo (Ctrl+Z) which only works within the current focus session. Switching pages loses undo history.  
→ Implement a command stack in `state.js`.

---

## 10. Mobile App Developer Perspective

### Why This App Cannot Simply "Go Mobile"

`pywebview` does not support Android or iOS. The desktop app is macOS/Windows/Linux only.

For a mobile version, you'd need:

| Approach | Effort | Quality |
|----------|--------|---------|
| Capacitor (wrap HTML) | Low | Good — runs as iOS/Android WebApp |
| React Native + Python server | Medium | Native feel but requires running Python separately |
| Flutter + Python via platform channels | High | Best native feel, hardest to port |
| Progressive Web App (PWA) | Low | No Python → JS-only analysis |

### Responsiveness Issues

**Layout breaks below ~900px width:**
- `height:100vh` viewer with fixed header height leaves almost no space on phone
- `#thumb-sidebar` at 190px is 25% of a phone screen
- Drop zones at 860px max-width won't fit on 390px iPhone
- Table view with multiple columns becomes unreadable at narrow width

**Touch not handled:**
- Zoom/pan in Overlay mode uses `wheel` + `mousemove` events only
- No `touchstart`/`touchmove`/`touchend`/`gesturechange` handlers
- Pinch-to-zoom entirely absent
- Gallery card press vs. scroll conflict unresolved

**Font sizes too small:**
- `.gc-title: .72rem` → 11.5px (below the 12px legibility minimum)
- `.tv-line-num: .68rem` → 10.9px (extremely small)
- `.thumb-label: .68rem` → same

**Minimum fixes for better mobile experience:**
```css
@media (max-width: 768px) {
  #thumb-sidebar { display: none; }
  .header-top { flex-wrap: wrap; }
  h1 { max-width: 60vw; font-size: .9rem; }
  .drop-row { flex-direction: column; }
  .options-row { flex-direction: column; align-items: flex-start; }
}
```

### Memory Pressure

On mobile, JS heap is typically limited to 800MB–1.5GB (vs 4GB+ on desktop).  
- 100-page session with full images: ~20MB images + ~10MB HTML strings + rawLines arrays
- The `xmlText` stored per page adds 50–200KB per XML file
- No eviction strategy when memory is low

For mobile: implement a sliding window — keep only `N` pages fully loaded, evict others to IndexedDB.

---

## 11. What Can Be Done Nicer

### High Value (affects dissertation quality / correctness)

| # | Issue | Fix |
|---|-------|-----|
| N1 | Duplicate `_spanning_threshold` + histogram | Extract to `src/geometry.py` |
| N2 | `projection` strategy silently ignored in app | Surface the fallback in the API response; disable in UI |
| N3 | `exportXML` loses region structure | Preserve and reconstruct original regions |
| N4 | `analyzeWithPython` has no error handling | try/catch + user-visible error message |
| N5 | JS only runs histogram regardless of strategy selection | Implement center_x and overlap_ratio in JS, or label options clearly |
| N6 | `galSetCols` filter bug at root level | Call `buildGallery()` not `buildPageGallery()` |
| N7 | Pixel counter is O(n×w) | Replace with NumPy array: `profile = np.zeros(page_width); profile[x:x+w] += 1` |

### Medium Value (code quality)

| # | Issue | Fix |
|---|-------|-----|
| N8 | Untyped line dicts | `@dataclass LineRecord` |
| N9 | Strategy if/elif chain | Formal `STRATEGY_REGISTRY` dict |
| N10 | `document.execCommand` deprecated | Selection/Range API |
| N11 | Google Fonts network dependency | Bundle Inter as woff2 base64 or use system font stack |
| N12 | 1913-line single-file HTML | Extract to modular files, bundle with Vite |
| N13 | No loading indicator during async re-sort | Spinner on column buttons |
| N14 | `xmlText` stored per page wastes memory | Store only if `hasPyApi()` |

### Nice-to-Have

| # | Issue | Fix |
|---|-------|-----|
| N15 | No undo/redo | Command stack in state module |
| N16 | No session persistence | localStorage / PyWebView-backed file |
| N17 | Strategy selector visible in browser mode when options do nothing | Show only histogram in browser mode |
| N18 | Badge size (24px) too small for high-res scans | Scale badge by `page_width / 2000` |
| N19 | `downloadBook` embeds stale JS | Generate from same source modules (Vite build) |
| N20 | No touch/mobile support | Media queries + touch event handlers |
| N21 | `build.sh` doesn't pin PyInstaller version | `pyinstaller==6.20.0` in requirements |
| N22 | `requirements.txt` mixes app and research deps | Split into `requirements-app.txt` + `requirements-research.txt` |

---

## 12. Priority Fix List

In order of impact:

```
CRITICAL (correctness)
  1. B4  — Add try/catch around analyzeWithPython + Python error surfacing
  2. B1  — Fix projection strategy to either work or be clearly disabled
  3. B7  — Fix galSetCols gallery filter bug at root level
  4. B2  — Fix overlap_ratio comparator transitivity (or document its limitations)

HIGH (user experience)
  5. N5  — JS strategy selector: implement center_x or label accurately
  6. B8  — Preserve regions in exportXML
  7. N13 — Loading spinner during async re-sort
  8. B9  — Bundle Inter font (offline compatibility)

MEDIUM (maintainability / dissertation quality)
  9. N1  — src/geometry.py to eliminate duplication
  10. N8 — LineRecord dataclass
  11. N7 — NumPy histogram for performance
  12. N10 — Replace execCommand

LOW (future-proofing)
  13. N12 — Modularise HTML with Vite build pipeline
  14. N15 — Undo/redo
  15. N20 — Mobile media queries
```

---

*Analysis written: May 2026.*  
*Codebase state: branch `optiColumn`, commit after PyWebView app creation.*
