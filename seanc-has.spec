# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller spec for seanc-has.

Build:
    python -m PyInstaller --noconfirm --clean seanc-has.spec

Environment overrides:
    SEANC_VERSION      version string baked into the bundle   (default 0.0.0)
    SEANC_TARGET_ARCH  macOS only: arm64 | x86_64             (default: host arch)
"""
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

IS_MAC   = sys.platform == 'darwin'
IS_WIN   = sys.platform.startswith('win')
IS_LINUX = sys.platform.startswith('linux')

APP_NAME  = 'seanc-has'
BUNDLE_ID = 'ie.tcd.scss.seanc-has'
VERSION   = os.environ.get('SEANC_VERSION', '0.0.0')

# ── Data ────────────────────────────────────────────────────────────────────
datas = [
    ('frontend/seanc-has.html', 'frontend'),
    ('src', 'src'),
]

# ── Hidden imports ──────────────────────────────────────────────────────────
# webview/js and (on Windows) webview/lib are handled by pywebview's own
# bundled hook, auto-discovered via its `pyinstaller40` entry point.
hiddenimports = [
    'webview',
    'bottle',            # pywebview's internal HTTP server
    'proxy_tools',       # pywebview runtime dep
    'PIL', 'PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont',
    'editdistance',
    'numpy',
    'scipy', 'scipy.ndimage',   # imported lazily inside column_strategies.py
]
hiddenimports += collect_submodules('src')

# ── Excludes: baseline (things this app never uses) ──────────────────────────
excludes = [
    'tkinter', 'pytest', '_pytest', 'setuptools', 'pip', 'wheel',
    'matplotlib', 'contourpy', 'kiwisolver',
    'cryptography', 'bcrypt',          # only needed for pywebview ssl=True
    'IPython', 'notebook', 'jupyter_core', 'pandas',
    'cefpython3', 'webview.platforms.cef', 'webview.platforms.android',
]

# ── Per-platform ────────────────────────────────────────────────────────────
icon        = None
target_arch = None

if IS_MAC:
    icon = 'frontend/assets/seanc-has.icns'
    target_arch = os.environ.get('SEANC_TARGET_ARCH') or None
    excludes += [
        'gi', 'qtpy', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
        'webview.platforms.gtk', 'webview.platforms.qt',
        'webview.platforms.winforms', 'webview.platforms.edgechromium',
        'webview.platforms.mshtml', 'webview.platforms.win32',
        'clr', 'pythonnet', 'clr_loader',
    ]

elif IS_WIN:
    icon = 'frontend/assets/seanc-has.ico'   # generated — see tools/make_icons.py
    hiddenimports += ['clr', 'clr_loader', 'webview.platforms.winforms',
                      'webview.platforms.edgechromium']
    excludes += [
        'gi', 'qtpy', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
        'webview.platforms.gtk', 'webview.platforms.qt',
        'webview.platforms.cocoa',
        'objc', 'AppKit', 'Foundation', 'WebKit', 'Quartz',
    ]

elif IS_LINUX:
    # Qt route (see docs/PACKAGING.md §7). QtWebEngine ships its own Chromium
    # in the wheel, so the frozen app has no libwebkit2gtk system dependency.
    hiddenimports += ['qtpy', 'webview.platforms.qt',
                      'PyQt6.QtWebEngineWidgets', 'PyQt6.QtWebEngineCore',
                      'PyQt6.QtWebChannel', 'PyQt6.QtNetwork']
    excludes += [
        'gi', 'PyQt5', 'PySide2', 'PySide6',
        'webview.platforms.gtk', 'webview.platforms.cocoa',
        'webview.platforms.winforms', 'webview.platforms.edgechromium',
        'objc', 'AppKit', 'Foundation', 'WebKit', 'Quartz',
        'clr', 'pythonnet', 'clr_loader',
    ]

# ── Build ───────────────────────────────────────────────────────────────────
a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                      # UPX breaks macOS ad-hoc signing + trips Windows AV heuristics
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,           # PyInstaller warns against it with UI toolkits
    target_arch=target_arch,
    codesign_identity=None,         # None => PyInstaller ad-hoc signs on macOS
    entitlements_file=None,
    icon=[icon] if icon else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if IS_MAC:
    app = BUNDLE(
        coll,
        name=f'{APP_NAME}.app',
        icon=icon,
        bundle_identifier=BUNDLE_ID,
        version=VERSION,
        info_plist={
            'CFBundleName':                  APP_NAME,
            'CFBundleDisplayName':           'seanc-has',
            'CFBundleShortVersionString':    VERSION,
            'CFBundleVersion':               VERSION,
            'LSMinimumSystemVersion':        '12.0',
            'NSHighResolutionCapable':        True,
            'NSRequiresAquaSystemAppearance': False,
            'LSApplicationCategoryType':     'public.app-category.productivity',
        },
    )
