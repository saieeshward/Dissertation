#!/usr/bin/env python3
"""seanc-has — evaluation launcher.

Double-click "Start seanc-has.command" (or run `python3 launch.py`). This serves
seanc-has.html with the real Python backend (layout engine, Save-to-disk, and
full version history) and opens it in your browser. "Load test documents" loads
the bundled set with no file picker, so Save and version history work out of
the box.

Requires: Python 3.9+ and the project's dependencies (`pip install -r
requirements.txt` from the repo root) — Flask is the only extra beyond them.
"""
from __future__ import annotations

import base64
import os
import sys
import threading
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                      # Evaluation -> REAM_EESH -> repo root
TESTDOCS = HERE / 'test-documents'
EXPORTS = HERE / 'exports'
PORT = 5190

# Tell the backend where the bundled test-documents live (open_test_documents).
os.environ['SEANC_TEST_DOCS'] = str(TESTDOCS)
sys.path.insert(0, str(REPO))

try:
    from flask import Flask, Response, jsonify, request
except ImportError:
    sys.exit("Flask is not installed. Run:  pip install flask")
from app import Api  # noqa: E402

app = Flask(__name__)
api = Api()

SHIM = """
<script>
(function () {
  function call(method, args) {
    return fetch('/api/' + method, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({args: args}),
    }).then(r => r.json());
  }
  window.pywebview = { api: new Proxy({}, { get: (_t, m) => (...a) => call(String(m), a) }) };
  window.addEventListener('DOMContentLoaded', () =>
    window.dispatchEvent(new Event('pywebviewready')));
})();
</script>
"""


@app.route('/')
def index():
    html = (HERE / 'seanc-has.html').read_text(encoding='utf-8')
    return Response(html.replace('<head>', '<head>' + SHIM, 1), mimetype='text/html')


def _save_png_data(png_b64, filename=''):
    try:
        EXPORTS.mkdir(parents=True, exist_ok=True)
        out = EXPORTS / (filename or 'export.png')
        out.write_bytes(base64.b64decode(png_b64.split(',', 1)[-1]))
        return {'success': True, 'path': str(out)}
    except Exception as exc:
        return {'error': str(exc)}


# Only the native-dialog methods need replacing; everything else is the real Api.
OVERRIDES = {
    'get_last_root': lambda *a, **k: {},                # always start at the front door
    'save_png_data': _save_png_data,
    'force_close':   lambda *a, **k: {'ok': True},
}


@app.route('/api/<method>', methods=['POST'])
def api_call(method):
    args = (request.get_json(force=True) or {}).get('args', [])
    fn = OVERRIDES.get(method) or (getattr(api, method, None))
    if fn is None:
        return jsonify({'error': f'no such method: {method}'})
    try:
        return jsonify(fn(*args))
    except Exception as exc:
        return jsonify({'error': f'{type(exc).__name__}: {exc}'})


if __name__ == '__main__':
    url = f'http://localhost:{PORT}/'
    print(f'\n  seanc-has → {url}\n  test-documents: {TESTDOCS}\n  (close this window to quit)\n')
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(port=PORT, debug=False, use_reloader=False)
