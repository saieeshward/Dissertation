#!/usr/bin/env bash
# seanc-has installer — downloads and installs the latest release for macOS or Linux.
#   curl -fsSL https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.sh | bash
set -euo pipefail

REPO="saieeshward/Dissertation"
API="https://api.github.com/repos/${REPO}/releases/latest"

say()  { printf '\033[1;34m==>\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$1" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$1" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "'$1' is required but not found."; }
need curl

OS="$(uname -s)"; ARCH="$(uname -m)"

case "$OS" in
  Darwin)
    case "$ARCH" in
      arm64)  ASSET_SUFFIX="macos-arm64.dmg" ;;
      x86_64) ASSET_SUFFIX="macos-x86_64.dmg" ;;
      *) die "Unsupported macOS architecture: $ARCH" ;;
    esac ;;
  Linux)
    case "$ARCH" in
      x86_64) ASSET_SUFFIX="linux-x86_64.AppImage" ;;
      *) die "Unsupported Linux architecture: $ARCH (only x86_64 builds are published)" ;;
    esac ;;
  *) die "Unsupported OS: $OS. On Windows, use install.ps1 (see docs/INSTALL.md)." ;;
esac

say "Looking up the latest seanc-has release..."
RELEASE_JSON="$(curl -fsSL -H 'Accept: application/vnd.github+json' "$API")" \
  || die "Could not reach the GitHub Releases API."

if command -v python3 >/dev/null 2>&1; then
  read -r VERSION ASSET_URL <<PYOUT
$(printf '%s' "$RELEASE_JSON" | python3 -c '
import json, sys
data = json.load(sys.stdin)
suffix = "'"$ASSET_SUFFIX"'"
tag = data.get("tag_name", "")
url = next((a["browser_download_url"] for a in data.get("assets", [])
            if a.get("name", "").endswith(suffix)), "")
print(tag, url)
')
PYOUT
else
  VERSION="$(printf '%s' "$RELEASE_JSON" | grep -m1 '"tag_name"' | sed -E 's/.*"tag_name": *"([^"]+)".*/\1/')"
  ASSET_URL="$(printf '%s' "$RELEASE_JSON" | grep -o "\"browser_download_url\": *\"[^\"]*${ASSET_SUFFIX}\"" | head -n1 | sed -E 's/.*"([^"]+)"$/\1/')"
fi

[ -n "${VERSION:-}" ]   || die "Could not determine the latest version."
[ -n "${ASSET_URL:-}" ] || die "No release asset found for '$ASSET_SUFFIX'. The latest release may not build your platform yet."

say "Latest version: $VERSION"
say "Downloading $(basename "$ASSET_URL")..."

WORKDIR="$(mktemp -d)"; trap 'rm -rf "$WORKDIR"' EXIT
ASSET_PATH="$WORKDIR/$(basename "$ASSET_URL")"
curl -fsSL -o "$ASSET_PATH" "$ASSET_URL" || die "Download failed."

# Optional checksum verification against SHA256SUMS.txt, if published.
SUMS_URL="$(printf '%s' "$RELEASE_JSON" | grep -o '"browser_download_url": *"[^"]*SHA256SUMS.txt"' | head -n1 | sed -E 's/.*"([^"]+)"$/\1/' || true)"
if [ -n "${SUMS_URL:-}" ] && command -v shasum >/dev/null 2>&1; then
  if curl -fsSL -o "$WORKDIR/SHA256SUMS.txt" "$SUMS_URL" 2>/dev/null; then
    EXPECTED="$(grep " $(basename "$ASSET_PATH")\$" "$WORKDIR/SHA256SUMS.txt" | awk '{print $1}')"
    ACTUAL="$(shasum -a 256 "$ASSET_PATH" | awk '{print $1}')"
    if [ -n "$EXPECTED" ] && [ "$EXPECTED" != "$ACTUAL" ]; then
      die "Checksum mismatch (expected $EXPECTED, got $ACTUAL). Aborting."
    fi
    say "Checksum verified."
  fi
fi

case "$OS" in
  Darwin)
    say "Mounting disk image..."
    MOUNT_POINT="$(hdiutil attach -nobrowse "$ASSET_PATH" | awk -F'\t' '/\/Volumes\// {print $NF}' | tail -1)"
    [ -d "$MOUNT_POINT" ] || die "Could not mount the DMG. Open it manually: $ASSET_PATH"

    APP_SRC="$(find "$MOUNT_POINT" -maxdepth 1 -name '*.app' | head -n1)"
    [ -n "$APP_SRC" ] || { hdiutil detach "$MOUNT_POINT" -quiet || true; die "No .app found in the DMG."; }

    say "Installing to /Applications..."
    ditto "$APP_SRC" "/Applications/$(basename "$APP_SRC")" || {
      hdiutil detach "$MOUNT_POINT" -quiet || true
      die "Copy to /Applications failed. See docs/INSTALL.md for manual steps."
    }
    hdiutil detach "$MOUNT_POINT" -quiet || true

    # curl downloads (unlike browser downloads) do not set com.apple.quarantine,
    # so this is normally a no-op — stripped defensively anyway, same as Homebrew Cask.
    xattr -dr com.apple.quarantine "/Applications/$(basename "$APP_SRC")" 2>/dev/null || true

    say "Installed. Launching seanc-has..."
    open "/Applications/$(basename "$APP_SRC")" || warn "Open it manually from Applications."
    say "If macOS still warns on first launch, see docs/INSTALL.md#macos"
    ;;
  Linux)
    INSTALL_DIR="${SEANC_INSTALL_DIR:-$HOME/.local/bin}"
    mkdir -p "$INSTALL_DIR"
    TARGET="$INSTALL_DIR/seanc-has"
    cp "$ASSET_PATH" "$TARGET"
    chmod +x "$TARGET"
    say "Installed to $TARGET"

    DESKTOP_DIR="$HOME/.local/share/applications"
    mkdir -p "$DESKTOP_DIR"
    cat > "$DESKTOP_DIR/seanc-has.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=seanc-has
Comment=Historical document layout analysis and annotation
Exec=$TARGET
Icon=seanc-has
Categories=Office;Graphics;
Terminal=false
DESKTOP
    say "Desktop entry created."

    case ":$PATH:" in
      *":$INSTALL_DIR:"*) : ;;
      *) warn "$INSTALL_DIR is not on your PATH. Add: export PATH=\"$INSTALL_DIR:\$PATH\"" ;;
    esac
    say "Run it with: $TARGET"
    ;;
esac

say "Done. seanc-has $VERSION installed."
