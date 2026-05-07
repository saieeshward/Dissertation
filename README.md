# Dissertation: Historical Document Layout Analysis & Annotation

A Python toolkit for reconstructing and annotating column-based reading order from Transkribus PAGE XML / JSON transcriptions of historical documents.

## Overview

Historical documents — newspapers, ledgers, registers — are transcribed line-by-line by Transkribus, but the reading order it produces ignores multi-column layouts. This project:

1. **Detects columns** from bounding-box geometry (auto or manual column count)
2. **Reconstructs reading order** top-down per column, using baseline Y for vertical sorting
3. **Visualises the layout** as a reconstructed image with colour-coded column boxes
4. **Generates an interactive annotation interface** (HTML) for human correction and PAGE XML export

## Dataset Structure

Each dataset folder follows this layout:

```
<DatasetName>/
  images/       original scans (.jpg)
  json/         Transkribus JSON transcriptions
  transcript/   Transkribus PAGE XML transcriptions
```

Three document types are included:

| Folder | Type | Columns |
|--------|------|---------|
| `One-Column-Handwritten/` | Handwritten | 1 |
| `One-Column-Print/` | Printed | 1 |
| `Two-Column-Print_new/` | Printed | 2 |
| `Three-Column-Print/` | Printed | 3 |

## Scripts

### `layout_engine.py`

Core library. Also runnable as a CLI tool:

```bash
python layout_engine.py <input.json|xml> <output.png> \
  [--image-path path/to/scan.jpg] \
  [--columns N] \
  [--show-boxes] \
  [--export-text output.txt]
```

- `--columns N` — override auto-detection; divide page into N equal-width columns
- `--show-boxes` — overlay colour-coded bounding boxes on the source scan
- `--export-text` — write reordered plain text to a file

### `annotation_viz.py`

Generates a self-contained HTML annotation interface embedding the scan image and transcription side-by-side.

```bash
python annotation_viz.py <input.json|xml> <output.html> \
  --image-path path/to/scan.jpg \
  [--columns N]
```

The interface supports:
- Side-by-side and overlay editing modes
- Per-line status badges (Unreviewed / Verified / Corrected / Uncertain)
- Client-side column re-sorting
- Export to PAGE XML

### `batch_processor.py`

Runs `layout_engine` over all JSON and XML files under a directory:

```bash
python batch_processor.py [--root .] [--output batch_output]
```

Outputs reconstructed images and plain-text reading order to `<output>/images/` and `<output>/text/`.

## Installation

```bash
pip install -r requirements.txt
```

Requires Python 3.9+.
