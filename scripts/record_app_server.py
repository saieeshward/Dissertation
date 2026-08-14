"""Records-harness: serves frontend/seanc-has.html with the FULL desktop Api shimmed
(incl. folder manifest, lazy reads, et-has history) so the desktop app's real code
paths run recordably. SEANC_TEST_DOCS points 'Load test documents' at the demo folder."""
import base64, sys
from pathlib import Path
from flask import Flask, Response, jsonify, request

REPO = Path('/Users/saieeshwar/Projects/College/Dissertation')
sys.path.insert(0, str(REPO))
from app import Api

app = Flask(__name__)
api = Api()

METHODS = ['analyze','save_xml','save_png_data','get_strategies','set_dirty','force_close',
           'open_test_documents','list_folder','read_text_file','read_image_b64',
           'get_page_history','get_page_diff','get_page_version','restore_page_version',
           'pages_with_history','get_last_root']

SHIM_CALLS = ",\n      ".join(
    f"{m}: (...a) => call('{m}', a)" for m in METHODS)
SHIM = f"""
<script>
(function () {{
  function call(method, args) {{
    return fetch('/api/' + method, {{ method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(args || []) }}).then(r => r.json());
  }}
  window.pywebview = {{ api: {{
      {SHIM_CALLS}
  }} }};
  window.addEventListener('DOMContentLoaded', () => window.dispatchEvent(new Event('pywebviewready')));
}})();
</script>
"""

@app.route('/')
def index():
    html = (REPO / 'frontend' / 'seanc-has.html').read_text(encoding='utf-8')
    return Response(html.replace('<head>', '<head>' + SHIM, 1), mimetype='text/html')

@app.route('/api/<method>', methods=['POST'])
def route(method):
    if method not in METHODS:
        return jsonify({'error': f'unknown method {method}'}), 404
    args = request.get_json(force=True) or []
    try:
        return jsonify(getattr(api, method)(*args))
    except Exception as e:
        return jsonify({'error': str(e)})

if __name__ == '__main__':
    app.run(port=5112, debug=False)
