# Dissertation: Historical Document Layout Analysis & Annotation

A Python toolkit for reconstructing and annotating column-based reading order from Transkribus PAGE XML / JSON transcriptions of historical documents.

## Overview

Historical documents — newspapers, ledgers, registers — are transcribed line-by-line by Transkribus, but the reading order it produces ignores multi-column layouts. This project:

1. **Detects columns** from bounding-box geometry (auto or manual column count)
2. **Reconstructs reading order** top-down per column, using baseline Y for vertical sorting
3. **Visualises the layout** as a reconstructed image with colour-coded column boxes
4. **Generates an interactive annotation interface** (HTML) for human correction and PAGE XML export

## Repository Structure

```
.
├── src/
│   ├── layout_engine.py       core library + CLI
│   ├── annotation_viz.py      HTML annotation interface generator
│   └── batch_processor.py     batch runner
├── data/                      datasets (gitignored)
│   ├── One-Column-Handwritten/
│   ├── One-Column-Print/
│   ├── Two-Column-Print_new/
│   └── Three-Column-Print/
└── output/                    generated images and text (gitignored)
```

Each dataset folder follows this layout:

```
data/<DatasetName>/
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
python src/layout_engine.py <input.json|xml> <output.png> \
  [--image-path path/to/scan.jpg] \
  [--columns N] \
  [--show-boxes] \
  [--export-text output.txt]

# Example
python src/layout_engine.py \
  data/Two-Column-Print_new/DGZ_1800_7045/transcript/DGZ_1800_7045_001.xml \
  output/DGZ_1800_7045_001.png \
  --show-boxes
```

- `--columns N` — override auto-detection; divide page into N equal-width columns
- `--show-boxes` — overlay colour-coded bounding boxes on the source scan
- `--export-text` — write reordered plain text to a file

### `annotation_viz.py`

Generates a self-contained HTML annotation interface embedding the scan image and transcription side-by-side.

```bash
python src/annotation_viz.py <input.json|xml> <output.html> \
  --image-path path/to/scan.jpg \
  [--columns N]

# Example
python src/annotation_viz.py \
  data/Two-Column-Print_new/DGZ_1800_7045/transcript/DGZ_1800_7045_001.xml \
  output/annotation.html \
  --image-path data/Two-Column-Print_new/DGZ_1800_7045/images/DGZ_1800_7045_001.jpg
```

The interface supports:
- Side-by-side and overlay editing modes
- Per-line status badges (Unreviewed / Verified / Corrected / Uncertain)
- Client-side column re-sorting
- Export to PAGE XML

### `batch_processor.py`

Runs `layout_engine` over all JSON and XML files under a directory:

```bash
python src/batch_processor.py [--root data] [--output output]

# Example — process the two-column dataset
python src/batch_processor.py --root data/Two-Column-Print_new --output output
```

Outputs reconstructed images and plain-text reading order to `<output>/images/` and `<output>/text/`.

## Installation

```bash
pip install -r requirements.txt
```

Requires Python 3.9+.

## License

The **source code** in this repository is licensed under the [MIT License](LICENSE).

The following are **not** covered by the MIT License:

- **Dissertation text** (`writing/`) — © Sai Eeshwar Divaakar; subject to Trinity College Dublin thesis copyright rules.
- **Historical document scans and transcriptions** (`data/`, e.g. TNA SP 63/313) — reproduced from The National Archives and other archival sources; reuse is governed by the originating archive's terms.
- **Reference material** (`docs/references/`) — third-party publications, all rights reserved by their respective authors.

Datasets and annotations created as part of this project are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
