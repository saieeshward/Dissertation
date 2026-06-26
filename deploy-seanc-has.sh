#!/bin/bash
# Deploy seanc-has to https://saieeshward.github.io/seanc-has/
# Run from the Dissertation repo root:  bash deploy-seanc-has.sh
set -euo pipefail

SRC_HTML="REAM_EESH/Evaluation/seanc-has.html"
SRC_DOCS="REAM_EESH/Evaluation/test-documents"
WORK="$(mktemp -d)"
REPO="saieeshward/saieeshward.github.io"

echo "→ cloning $REPO ..."
gh repo clone "$REPO" "$WORK/site" -- --depth 1

echo "→ staging build into seanc-has/ ..."
rm -rf "$WORK/site/seanc-has"
mkdir -p "$WORK/site/seanc-has"
cp "$SRC_HTML" "$WORK/site/seanc-has/index.html"
rsync -a --exclude '.sean' --exclude '.DS_Store' --exclude 'commits.jsonl' --exclude 'HEAD' \
  "$SRC_DOCS/" "$WORK/site/seanc-has/test-documents/"

echo "→ committing + pushing ..."
cd "$WORK/site"
git add seanc-has
git commit -m "Deploy seanc-has reading-order tool + test documents"
git push origin HEAD

echo
echo "✓ Pushed. Live in ~1 min at: https://saieeshward.github.io/seanc-has/"
echo "  (clean up temp clone: rm -rf \"$WORK\")"
