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
├── app.py                     PyWebView desktop entry point
├── src/
│   └── layout_engine.py       core library + CLI
├── frontend/
│   └── seanc-has.html         single-file annotation interface
├── tests/                     evaluation harness + unit tests
├── data/                      datasets (gitignored)
│   ├── One-Column-Handwritten/
│   ├── One-Column-Print/
│   ├── Two-Column-Print_new/
│   └── Three-Column-Print/
├── output/                    generated images and text (gitignored)
├── seanc-has.spec             PyInstaller build spec (macOS / Windows / Linux)
├── installer/                 Windows Inno Setup script
├── tools/                     icon-generation helper
├── install.sh / install.ps1   one-command installers — see Download, below
├── docs/INSTALL.md            end-user install guide
└── .github/workflows/         CI: builds and releases all three platforms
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

### `seanc-has` (desktop app + browser tool)

The primary interface is `seanc-has` — a viewer for reviewing and correcting reading order, with
per-line status marking, non-destructive save + version history, and PAGE XML / HTML / PNG export.
Run the desktop app with `python app.py` (or build a standalone bundle with `build.sh`); the same
`frontend/seanc-has.html` also runs standalone in a browser.

## Download — one click

**👉 [Download the latest release](https://github.com/saieeshward/Dissertation/releases/latest)** — pick the file for your OS and run it. No Python, no dependencies, nothing else to install.

| OS | File to grab | What happens |
|---|---|---|
| macOS (Apple Silicon) | `seanc-has-*-macos-arm64.dmg` | Open the DMG, drag to Applications |
| macOS (Intel) | `seanc-has-*-macos-x86_64.dmg` | Open the DMG, drag to Applications |
| Windows 10 / 11 | `seanc-has-*-windows-x64-setup.exe` | Double-click, click through the installer |
| Linux (x86_64) | `seanc-has-*-linux-x86_64.AppImage` | Mark as executable, double-click |

Your OS will show a one-time security warning on first launch, since this is an unsigned research prototype rather than a commercial release — that's expected, and the exact click-path past it (for every OS) is in [`docs/INSTALL.md`](docs/INSTALL.md).

### Prefer the terminal?

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.sh | bash
```

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.ps1 | iex
```

Both find the latest release automatically and install it — no need to open the Releases page at all.

## Running from source

```bash
pip install -r requirements.txt
python app.py
```

Requires Python 3.9+. See `build.sh` / `seanc-has.spec` to produce a local package instead of using a prebuilt release.

## License

The **source code** in this repository is licensed under the [MIT License](LICENSE).

The following are **not** covered by the MIT License:

- **Dissertation text** (`writing/`) — © Sai Eeshwar Divaakar; subject to Trinity College Dublin thesis copyright rules.
- **Historical document scans and transcriptions** (`data/`, e.g. TNA SP 63/313) — reproduced from The National Archives and other archival sources; reuse is governed by the originating archive's terms.
- **Reference material** (`docs/references/`) — third-party publications, all rights reserved by their respective authors.

Datasets and annotations created as part of this project are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
