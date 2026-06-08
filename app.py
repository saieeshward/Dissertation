#!/usr/bin/env python3
"""seanc-has desktop app — PyWebView entry point.

Wraps seanc-has.html in a native window and exposes Python layout-analysis
functions to JavaScript via window.pywebview.api.

Usage:
    python app.py
    python app.py --debug
"""
from __future__ import annotations

import sys
from pathlib import Path

import webview

# When frozen by PyInstaller, __file__ is inside the bundle's executable dir.
# Resources (html, src/) are placed in sys._MEIPASS (one-dir) or next to the exe.
if getattr(sys, 'frozen', False):
    _BASE = Path(sys._MEIPASS)
else:
    _BASE = Path(__file__).parent

sys.path.insert(0, str(_BASE))

from src.layout_engine import parse_xml_string, sort_lines_by_column
from src.column_strategies import STRATEGIES


class Api:
    """Methods exposed to JavaScript via window.pywebview.api.*"""

    _dirty: bool = False  # mirrors JS isDirty; updated by set_dirty()

    def set_dirty(self, dirty: bool) -> None:
        """JS calls this whenever the unsaved-changes flag changes."""
        Api._dirty = bool(dirty)

    def analyze(self, xml_text: str, num_cols: int = 0,
                strategy: str = 'histogram', img_b64: str = '') -> dict:
        """Parse XML and sort lines into reading order.

        Args:
            xml_text:  Raw PAGE XML string.
            num_cols:  Explicit column count (0 = auto-detect).
            strategy:  One of 'histogram', 'center_x', 'projection', 'overlap_ratio'.
            img_b64:   Base64-encoded scan image (JPEG/PNG); required for 'projection'.

        Returns JSON-serialisable dict with an 'error' key on failure.
        """
        import base64
        import os
        import tempfile

        try:
            lines, (orig_w, orig_h) = parse_xml_string(xml_text)
        except Exception as exc:
            return {'error': f'XML parse error: {exc}'}

        nc = int(num_cols) if num_cols else None

        # Write image to a temp file so projection strategy can open it.
        img_path = None
        if strategy == 'projection' and img_b64:
            try:
                suffix = '.jpg'
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
                    f.write(base64.b64decode(img_b64))
                    img_path = f.name
            except Exception as exc:
                return {'error': f'Image decode error: {exc}'}

        try:
            sorted_lines, col_info = sort_lines_by_column(
                lines, num_columns=nc, strategy=strategy, image_path=img_path
            )
        except Exception as exc:
            return {'error': f'Layout analysis error: {exc}'}
        finally:
            if img_path:
                try:
                    os.unlink(img_path)
                except OSError:
                    pass

        return {
            'origWidth': orig_w,
            'origHeight': orig_h,
            'lines': [
                {
                    'text': l['text'],
                    'bbox': list(l['bbox']),
                    'points': [list(p) for p in l.get('points', [])],
                    'sort_y': l.get('sort_y', l['bbox'][1]),
                    'center_x': l.get('center_x', l['bbox'][0] + l['bbox'][2] / 2),
                    'column': max(l.get('column', 0), 0),  # -1 = spanning; display as col 0
                    'region_id': l.get('_region_id', 'tr_1'),
                }
                for l in sorted_lines
            ],
            'colInfo': {
                'numColumns': col_info['num_columns'],
                'autoDetected': col_info['auto_detected'],
                'splitPoints': col_info.get('split_points', []),
                'pageMinX': col_info.get('page_min_x', 0),
                'pageWidth': col_info.get('page_width', orig_w),
            },
        }

    def save_xml(self, abs_path: str, content: str) -> dict:
        """Write edited XML content back to the original file on disk."""
        try:
            Path(abs_path).write_text(content, encoding='utf-8')
            return {'success': True}
        except Exception as exc:
            return {'success': False, 'error': str(exc)}

    def export_png(self, img_b64: str, lines: list, orig_w: int, orig_h: int) -> dict:
        """Legacy — kept for compatibility but no longer called by the frontend."""
        return {'error': 'Use save_png_data instead'}

    def save_png_data(self, png_b64: str, filename: str) -> dict:
        """Receive a canvas-rendered PNG (base64) from JS and save it via native dialog."""
        import base64
        import io

        try:
            win = webview.windows[0]
        except IndexError:
            return {'error': 'No window available'}

        save_result = win.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=filename or 'export.png',
            file_types=('PNG image (*.png)',),
        )
        if not save_result:
            return {'cancelled': True}
        save_path = save_result[0] if isinstance(save_result, (list, tuple)) else save_result
        if not save_path.lower().endswith('.png'):
            save_path += '.png'

        try:
            from PIL import Image as PILImage
            raw = png_b64.split(',', 1)[-1]
            img = PILImage.open(io.BytesIO(base64.b64decode(raw)))
            img.save(save_path, 'PNG')
            return {'success': True, 'path': save_path}
        except Exception as exc:
            return {'error': str(exc)}

    def force_close(self) -> None:
        """Destroy the window — called from JS after the save-before-close prompt."""
        import os
        try:
            webview.windows[0].destroy()
        except Exception:
            pass
        # Ensure the Python process actually exits — webview.start() doesn't always
        # return cleanly after destroy() on macOS.
        os._exit(0)

    def get_strategies(self) -> list[str]:
        return list(STRATEGIES)

    def open_dialog(self, mode: str, accept: str = '') -> list[dict]:
        """Open a native file or folder picker dialog.

        Args:
            mode:   'folder' | 'files'
            accept: 'xml' | 'image' | '' (both)

        Returns list of {name, rel_path, is_xml, text?|content_b64?}.
        """
        import base64
        import webview

        try:
            win = webview.windows[0]
        except IndexError:
            return [{'error': 'No window available'}]

        IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp'}
        ALL_EXTS   = {'.xml'} | IMAGE_EXTS

        if mode == 'folder':
            result = win.create_file_dialog(webview.FOLDER_DIALOG)
            if not result:
                return []
            folder = Path(result[0])
            files = []
            for f in sorted(folder.rglob('*')):
                if not f.is_file():
                    continue
                ext = f.suffix.lower()
                if ext not in ALL_EXTS:
                    continue
                if accept == 'xml' and ext != '.xml':
                    continue
                if accept == 'image' and ext == '.xml':
                    continue
                try:
                    with open(f, 'rb') as fh:
                        content = fh.read()
                except OSError:
                    continue
                entry: dict = {
                    'name':     f.name,
                    'rel_path': str(f.relative_to(folder.parent)),
                    'abs_path': str(f.resolve()),
                    'is_xml':   ext == '.xml',
                }
                if ext == '.xml':
                    entry['text'] = content.decode('utf-8', errors='replace')
                else:
                    entry['content_b64'] = base64.b64encode(content).decode()
                files.append(entry)
            return files

        else:  # 'files'
            if accept == 'xml':
                file_types = ('XML files (*.xml)',)
            elif accept == 'image':
                file_types = ('Image files (*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.webp)',)
            else:
                file_types = ('All files (*.*)',)
            result = win.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=True,
                file_types=file_types,
            )
            if not result:
                return []
            files = []
            for path_str in result:
                f = Path(path_str)
                ext = f.suffix.lower()
                try:
                    with open(f, 'rb') as fh:
                        content = fh.read()
                except OSError:
                    continue
                entry = {
                    'name':     f.name,
                    'rel_path': f.name,
                    'abs_path': str(f.resolve()),
                    'is_xml':   ext == '.xml',
                }
                if ext == '.xml':
                    entry['text'] = content.decode('utf-8', errors='replace')
                else:
                    entry['content_b64'] = base64.b64encode(content).decode()
                files.append(entry)
            return files


if __name__ == '__main__':
    api = Api()
    html_path = _BASE / 'frontend' / 'seanc-has.html'
    window = webview.create_window(
        'seanc-has',
        str(html_path),
        js_api=api,
        width=1400,
        height=900,
        min_size=(900, 600),
        text_select=True,  # pywebview suppresses text selection by default
    )

    def on_closing():
        """Intercept window close — show native dialog if there are unsaved edits."""
        import os
        if not Api._dirty:
            os._exit(0)

        try:
            confirmed = window.create_confirmation_dialog(
                'Unsaved changes',
                'You have unsaved edits. Close without saving?',
            )
        except Exception:
            # Dialog backend unavailable — better to quit than strand the user.
            os._exit(0)

        if confirmed:
            os._exit(0)
        return False

    def on_closed():
        """Last-chance guarantee that the process exits once the window is gone."""
        import os
        os._exit(0)

    window.events.closing += on_closing
    window.events.closed += on_closed
    try:
        webview.start(debug='--debug' in sys.argv)
    finally:
        # Cmd+Q on macOS can make webview.start() return without firing closing.
        import os; os._exit(0)
