#!/usr/bin/env python3
"""
Browser-based test harness for seanc-has.

Serves frontend/seanc-has.html over HTTP and shims window.pywebview.api
so the real layout engine runs without PyWebView. open_dialog returns
pre-loaded files from data/ so testers can immediately load documents.

Usage:
    pip install flask
    python test_server.py
    open http://localhost:5111
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

from flask import Flask, Response, jsonify, request

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app import Api

app = Flask(__name__)
api = Api()

# ── Pre-load test documents so open_dialog works without a native picker ──────

def _load_folder(folder: Path) -> list[dict]:
    IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp'}
    entries = []
    for f in sorted(folder.rglob('*')):
        if not f.is_file():
            continue
        ext = f.suffix.lower()
        if ext not in {'.xml'} | IMAGE_EXTS:
            continue
        try:
            content = f.read_bytes()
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
        entries.append(entry)
    return entries


# One folder per document type available for testing
TEST_FOLDERS = {
    'two-column (Wicklow Gazette 1819)':
        ROOT / 'data' / 'two-column' / 'wicklowca-gj-ap-2-1-1819-2',
    'one-column (handwritten)':
        ROOT / 'data' / 'one-column' / 'handwritten',
    'IMC Drennan-McTier letters':
        ROOT / 'data' / 'IMC_1998_DrennanMcTier 2',
}

# ── JS shim injected into the HTML ────────────────────────────────────────────

SHIM = """
<script>
/* seanc-has test-server shim — replaces window.pywebview.api with fetch calls */
(function () {
  const BASE = '/api';

  function call(method, args) {
    return fetch(BASE + '/' + method, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(args),
    }).then(r => r.json());
  }

  window.pywebview = {
    api: {
      analyze:      (xml, cols, strat, img) => call('analyze',      { xml_text: xml, num_cols: cols, strategy: strat, img_b64: img }),
      save_xml:     (path, content)         => call('save_xml',     { abs_path: path, content }),
      save_png_data:(b64, filename)         => call('save_png_data',{ png_b64: b64, filename }),
      force_close:  ()                      => call('force_close',  {}),
      get_strategies: ()                    => call('get_strategies',{}),
      open_dialog:  (mode, accept)          => call('open_dialog',  { mode, accept }),
      set_dirty:    (dirty)                 => call('set_dirty',    { dirty }),
    }
  };

  /* pywebview fires this event when the DOM is ready — fire it immediately */
  window.addEventListener('DOMContentLoaded', () => {
    window.dispatchEvent(new Event('pywebviewready'));
  });

  console.log('[shim] pywebview.api ready — backed by Flask test server');
})();
</script>
"""

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    html = (ROOT / 'frontend' / 'seanc-has.html').read_text(encoding='utf-8')
    # Inject shim right after <head>
    html = html.replace('<head>', '<head>' + SHIM, 1)
    return Response(html, mimetype='text/html')


@app.route('/api/analyze', methods=['POST'])
def route_analyze():
    d = request.get_json(force=True)
    result = api.analyze(
        d.get('xml_text', ''),
        d.get('num_cols', 0),
        d.get('strategy', 'histogram'),
        d.get('img_b64', ''),
    )
    return jsonify(result)


@app.route('/api/save_xml', methods=['POST'])
def route_save_xml():
    d = request.get_json(force=True)
    return jsonify(api.save_xml(d.get('abs_path', ''), d.get('content', '')))


@app.route('/api/save_png_data', methods=['POST'])
def route_save_png_data():
    d = request.get_json(force=True)
    # In test mode: save to output/ without a native dialog
    try:
        raw = d['png_b64'].split(',', 1)[-1]
        out = ROOT / 'output' / (d.get('filename') or 'export.png')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(raw))
        return jsonify({'success': True, 'path': str(out)})
    except Exception as e:
        return jsonify({'error': str(e)})


@app.route('/api/force_close', methods=['POST'])
def route_force_close():
    return jsonify({'ok': True})


@app.route('/api/get_strategies', methods=['POST'])
def route_get_strategies():
    return jsonify(api.get_strategies())


@app.route('/api/open_dialog', methods=['POST'])
def route_open_dialog():
    d = request.get_json(force=True)
    mode = d.get('mode', 'folder')

    if mode == 'folder':
        # Return a picker page listing available test folders
        # The client calls open_dialog once — return the first available folder
        # Cycle through folders based on a query param so testers can switch
        folder_key = request.args.get('folder', list(TEST_FOLDERS.keys())[0])
        folder_path = TEST_FOLDERS.get(folder_key, list(TEST_FOLDERS.values())[0])
        if folder_path.exists():
            return jsonify(_load_folder(folder_path))
        return jsonify([])

    else:  # files
        accept = d.get('accept', '')
        files = []
        for folder in TEST_FOLDERS.values():
            if not folder.exists():
                continue
            for f in sorted(folder.rglob('*')):
                if not f.is_file():
                    continue
                ext = f.suffix.lower()
                if accept == 'xml' and ext != '.xml':
                    continue
                if accept == 'image' and ext == '.xml':
                    continue
                try:
                    content = f.read_bytes()
                except OSError:
                    continue
                entry: dict = {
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
        return jsonify(files[:20])  # cap to avoid huge payloads in tests


@app.route('/api/set_dirty', methods=['POST'])
def route_set_dirty():
    d = request.get_json(force=True)
    api.set_dirty(bool(d.get('dirty', False)))
    return jsonify({'ok': True})


@app.route('/api/test_folders', methods=['GET'])
def route_test_folders():
    """Meta-endpoint: list available test folders for the test harness."""
    return jsonify(list(TEST_FOLDERS.keys()))


if __name__ == '__main__':
    port = 5111
    print(f'\n  seanc-has test server → http://localhost:{port}')
    print(f'  Test folders available:')
    for name, path in TEST_FOLDERS.items():
        status = '✓' if path.exists() else '✗ (missing)'
        print(f'    {status}  {name}')
    print()
    app.run(port=port, debug=False)
