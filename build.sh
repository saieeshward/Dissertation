#!/usr/bin/env bash
# Build seanc-has.app — run from the project root.
set -euo pipefail

python3 -m PyInstaller \
  --noconfirm \
  --name "seanc-has" \
  --windowed \
  --onedir \
  --icon "frontend/assets/seanc-has.icns" \
  --add-data "frontend/seanc-has.html:frontend" \
  --add-data "src:src" \
  --hidden-import "webview" \
  --hidden-import "webview.platforms.cocoa" \
  --hidden-import "PIL" \
  --hidden-import "PIL.Image" \
  app.py

echo ""
echo "Build complete → dist/seanc-has.app"
echo "Run:  open dist/seanc-has.app"
