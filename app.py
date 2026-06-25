#!/usr/bin/env python3
"""seanc-has desktop app — PyWebView entry point.

Wraps seanc-has.html in a native window and exposes Python layout-analysis
functions to JavaScript via window.pywebview.api.

Usage:
    python app.py
    python app.py --debug
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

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
from src import history

# File extensions the folder scanner recognises (shared by dialog + resume paths).
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp'}
ALL_EXTS = {'.xml'} | IMAGE_EXTS


def _app_support_dir() -> Path:
    """Per-user app-support dir for machine-local state (not portable)."""
    if sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    elif sys.platform.startswith('win'):
        base = Path(os.environ.get('APPDATA') or Path.home())
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or (Path.home() / '.config'))
    d = base / 'seanc-has'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _state_path() -> Path:
    return _app_support_dir() / 'state.json'


class Api:
    """Methods exposed to JavaScript via window.pywebview.api.*"""

    _dirty: bool = False  # mirrors JS isDirty; updated by set_dirty()
    _work_root: Optional[str] = None  # absolute path of the open working folder

    def set_dirty(self, dirty: bool) -> None:
        """JS calls this whenever the unsaved-changes flag changes."""
        Api._dirty = bool(dirty)

    # ── Working folder + session/version state ───────────────
    def _rel_to_root(self, abs_path: str) -> Optional[str]:
        """Path of abs_path relative to the working root (posix), or None if outside."""
        if not Api._work_root:
            return None
        try:
            return Path(abs_path).resolve().relative_to(Path(Api._work_root).resolve()).as_posix()
        except (ValueError, OSError):
            return None

    def set_work_root(self, path: str) -> dict:
        """Establish (creating if needed) the working folder and remember it.

        Used both when opening a folder and when a single-file session needs a
        home for its .sean history. Persists the path as last_root.
        """
        try:
            root = Path(path).expanduser()
            root.mkdir(parents=True, exist_ok=True)
            Api._work_root = str(root.resolve())
            self._save_last_root(Api._work_root)
            return {'root': Api._work_root}
        except Exception as exc:
            return {'error': str(exc)}

    def _save_last_root(self, path: str) -> None:
        try:
            _state_path().write_text(json.dumps({'last_root': path}), encoding='utf-8')
        except OSError:
            pass

    def get_last_root(self) -> dict:
        """Return the previously-used working folder so launch can auto-reopen it.

        {} when none saved or the folder no longer exists. Deliberately does NOT
        walk the tree to count files — that made launch slow on large archives;
        the manifest is fetched lazily by list_folder when reopening.
        """
        try:
            data = json.loads(_state_path().read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        path = data.get('last_root')
        if not path or not Path(path).is_dir():
            return {}
        name = Path(path).name
        return {'path': path, 'name': name}

    def read_session(self) -> dict:
        """Read .sean/session.json from the working root (frontend owns its shape)."""
        if not Api._work_root:
            return {}
        try:
            return json.loads((Path(Api._work_root) / '.sean' / 'session.json').read_text('utf-8'))
        except (OSError, ValueError):
            return {}

    def write_session(self, data: dict) -> dict:
        """Persist the frontend session blob into .sean/session.json."""
        if not Api._work_root:
            return {'error': 'No working folder'}
        try:
            sean = Path(Api._work_root) / '.sean'
            sean.mkdir(parents=True, exist_ok=True)
            (sean / 'session.json').write_text(json.dumps(data), encoding='utf-8')
            return {'success': True}
        except Exception as exc:
            return {'error': str(exc)}

    # ── Version history (et-has via src.history) ─────────────
    def get_page_history(self, abs_path: str) -> list[dict]:
        rel = self._rel_to_root(abs_path)
        if not rel:
            return []
        return history.page_history(Api._work_root, rel)

    def get_page_diff(self, abs_path: str, from_id: str = '', to_id: str = '') -> dict:
        rel = self._rel_to_root(abs_path)
        if not rel:
            return {'diff': None}
        return {'diff': history.page_diff(Api._work_root, rel, from_id or None, to_id or None)}

    def get_page_version(self, abs_path: str, commit_id: str) -> dict:
        rel = self._rel_to_root(abs_path)
        if not rel:
            return {'content': None}
        return {'content': history.read_version(Api._work_root, rel, commit_id)}

    def restore_page_version(self, abs_path: str, commit_id: str) -> dict:
        rel = self._rel_to_root(abs_path)
        if not rel:
            return {'success': False, 'error': 'File is outside the working folder'}
        ok = history.restore_page(Api._work_root, rel, commit_id)
        return {'success': ok}

    def pages_with_history(self) -> list[str]:
        """Working-folder-relative keys (posix) that already have ≥1 commit.

        The frontend uses this at open time to decide which pages load
        faithfully (their last-saved state) versus which are fresh imports
        that still get the layout engine run on them. Empty when no folder.
        """
        if not Api._work_root:
            return []
        return history.tracked_pages(Api._work_root)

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

    def save_xml(self, abs_path: str, content: str, model_metadata: Optional[dict] = None) -> dict:
        """Write edited XML to disk, then snapshot it into .sean/ history.

        History is best-effort: a save always succeeds even if the snapshot
        fails or the file lives outside the working folder. model_metadata is
        the seam for prompt #3 (model name/tier/metrics) — passed through but
        not yet persisted.

        The first time a page is saved, the pristine on-disk content is
        snapshotted as "Original (imported)" *before* the edit is written, so
        the un-edited import is always restorable as version 0.
        """
        rel = self._rel_to_root(abs_path)

        # Capture the pristine import as a baseline BEFORE the first edit overwrites
        # it. This is the one snapshot that must not be best-effort: if it fails we
        # refuse the save rather than destroy the only copy of the original. (Later
        # edit-saves below stay best-effort — losing one autosnapshot is recoverable,
        # losing the irreplaceable import is not.)
        if rel and Path(abs_path).is_file() and not history.page_history(Api._work_root, rel):
            try:
                history.commit_page(Api._work_root, rel, message="Original (imported)")
            except Exception as exc:
                return {'success': False,
                        'error': f'Could not snapshot the original before saving: {exc}'}

        try:
            Path(abs_path).write_text(content, encoding='utf-8')
        except Exception as exc:
            return {'success': False, 'error': str(exc)}

        result: dict = {'success': True, 'committed': False}
        if rel:
            try:
                commit = history.commit_page(
                    Api._work_root, rel,
                    message=f"Save {Path(abs_path).name}",
                    metadata=model_metadata,
                )
                if commit:
                    result['committed'] = True
                    result['commit_id'] = commit['commit_id']
            except Exception as exc:  # snapshot failure must not block saving
                result['history_error'] = str(exc)
        return result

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

    def _scan_folder(self, folder: Path, accept: str = '',
                     manifest_only: bool = False) -> list[dict]:
        """List recognised files under folder as frontend entries.

        rel_path is relative to folder.parent (so it carries the folder name,
        matching the frontend's tree-building); abs_path drives history keys.

        When ``manifest_only`` (the folder-open path), file *bytes are not read* —
        only metadata is returned, so opening a folder is O(file count), not
        O(total bytes). This is what keeps the app responsive on archives with
        tens of thousands of pages; content is fetched lazily per page via
        :meth:`read_text_file` / :meth:`read_image_b64`. When False (the small
        two-zone loose-file fallback) content is embedded as before.
        """
        import base64

        files: list[dict] = []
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
            entry: dict = {
                'name':     f.name,
                'rel_path': str(f.relative_to(folder.parent)),
                'abs_path': str(f.resolve()),
                'is_xml':   ext == '.xml',
            }
            if not manifest_only:
                try:
                    with open(f, 'rb') as fh:
                        content = fh.read()
                except OSError:
                    continue
                if ext == '.xml':
                    entry['text'] = content.decode('utf-8', errors='replace')
                else:
                    entry['content_b64'] = base64.b64encode(content).decode()
            files.append(entry)
        return files

    def open_folder_dialog(self, accept: str = '') -> dict:
        """Show the native folder picker and return a manifest (no file bytes).

        Establishes the working root. Returns {root, files:[manifest]} or
        {cancelled:True}. The frontend builds lightweight page stubs from the
        manifest and fetches each page's content lazily.
        """
        try:
            win = webview.windows[0]
        except IndexError:
            return {'error': 'No window available'}
        result = win.create_file_dialog(webview.FOLDER_DIALOG)
        if not result:
            return {'cancelled': True}
        folder = Path(result[0])
        Api._work_root = str(folder.resolve())
        self._save_last_root(Api._work_root)
        return {'root': Api._work_root,
                'files': self._scan_folder(folder, accept, manifest_only=True)}

    def open_test_documents(self, accept: str = '') -> dict:
        """Load the bundled evaluation 'test-documents' folder with NO picker.

        Establishes the working root so Save + version history behave exactly
        like a normally-opened folder (this is the seam the 'Load test
        documents' card uses when a backend is present). Searches a few known
        locations plus the SEANC_TEST_DOCS env override so it works in the
        packaged desktop app and in the served evaluation launcher alike.
        """
        candidates = []
        env = os.environ.get('SEANC_TEST_DOCS')
        if env:
            candidates.append(Path(env).expanduser())
        candidates += [
            _BASE / 'test-documents',
            _BASE / 'frontend' / 'test-documents',
            Path.cwd() / 'test-documents',
        ]
        folder = next((p for p in candidates if p.is_dir()), None)
        if not folder:
            return {'error': "Could not find a 'test-documents' folder"}
        Api._work_root = str(folder.resolve())
        self._save_last_root(Api._work_root)
        return {'root': Api._work_root,
                'files': self._scan_folder(folder, accept, manifest_only=True)}

    def list_folder(self, path: str, accept: str = '') -> list[dict]:
        """Resume path: manifest for a known folder without the picker (no bytes)."""
        folder = Path(path).expanduser()
        if not folder.is_dir():
            return []
        Api._work_root = str(folder.resolve())
        self._save_last_root(Api._work_root)
        return self._scan_folder(folder, accept, manifest_only=True)

    def read_text_file(self, abs_path: str) -> dict:
        """On-demand read of one XML file's text (lazy page load).

        Restricted to the working folder — refuses paths outside it.
        """
        if self._rel_to_root(abs_path) is None:
            return {'error': 'File is outside the working folder'}
        try:
            return {'text': Path(abs_path).read_text(encoding='utf-8', errors='replace')}
        except Exception as exc:
            return {'error': str(exc)}

    def read_image_b64(self, abs_path: str) -> dict:
        """On-demand read of one image file as base64 (lazy thumb / full view).

        Restricted to the working folder — refuses paths outside it.
        """
        import base64
        if self._rel_to_root(abs_path) is None:
            return {'error': 'File is outside the working folder'}
        try:
            return {'content_b64': base64.b64encode(Path(abs_path).read_bytes()).decode()}
        except Exception as exc:
            return {'error': str(exc)}

    def open_folder_by_path(self, path: str, accept: str = '') -> list[dict]:
        """Legacy content-bearing folder load (kept for the two-zone fallback)."""
        folder = Path(path).expanduser()
        if not folder.is_dir():
            return []
        Api._work_root = str(folder.resolve())
        self._save_last_root(Api._work_root)
        return self._scan_folder(folder, accept)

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

        if mode == 'folder':
            result = win.create_file_dialog(webview.FOLDER_DIALOG)
            if not result:
                return []
            folder = Path(result[0])
            Api._work_root = str(folder.resolve())
            self._save_last_root(Api._work_root)
            return self._scan_folder(folder, accept)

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
