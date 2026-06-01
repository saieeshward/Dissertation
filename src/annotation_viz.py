import argparse
import base64
import html as html_module
import io
import json
import logging
from pathlib import Path

from PIL import Image as _PILImage
from src.layout_engine import load_transcription, sort_lines_by_column

_LANCZOS = getattr(_PILImage, "Resampling", _PILImage).LANCZOS

logger = logging.getLogger(__name__)

def image_to_base64(image_path):
    """Converts image to base64 string for embedding"""
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode('utf-8')
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Image not found: {image_path}. Check --image-path argument."
        ) from None

def generate_html(lines_data, image_path, output_path, title="Annotation Interface", column_info=None):
    img_b64 = image_to_base64(image_path)
    img_ext = Path(image_path).suffix.replace('.', '')
    img_src = f"data:image/{img_ext};base64,{img_b64}"

    if column_info is None:
        column_info = {'num_columns': 1, 'auto_detected': True, 'split_points': [], 'page_min_x': 0, 'page_width': 1}

    col_count = column_info['num_columns']
    detection_label = "auto-detected" if column_info['auto_detected'] else "set manually"

    col_buttons = ""
    for n in range(1, 6):
        active = "active-col" if n == col_count else ""
        col_buttons += f'<button class="col-btn {active}" onclick="reSort({n})">{n}</button> '

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg: #f4f4f5; --surface: #ffffff; --border: #e4e4e7;
            --text: #18181b; --muted: #71717a;
            --primary: #3b82f6; --primary-hover: #2563eb;
            --success: #10b981; --success-bg: #d1fae5;
            --warning: #f59e0b; --warning-bg: #fef3c7;
            --info: #3b82f6; --info-bg: #dbeafe;
            --unreviewed: #d4d4d8; --unreviewed-bg: #f4f4f5;
            --col-0: #3b82f6; --col-1: #10b981; --col-2: #ef4444;
            --col-3: #f59e0b; --col-4: #8b5cf6; --col-5: #06b6d4;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Inter', sans-serif; background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden; }}
        header {{ background: var(--surface); border-bottom: 1px solid var(--border); padding: 16px 24px; z-index: 100; display: flex; flex-direction: column; gap: 16px; flex-shrink: 0; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
        .header-top {{ display: flex; justify-content: space-between; align-items: center; }}
        h1 {{ font-size: 1.25rem; font-weight: 600; }}
        .controls-group {{ display: flex; gap: 12px; align-items: center; }}
        .btn-tabs {{ display: flex; background: var(--bg); border-radius: 8px; padding: 4px; border: 1px solid var(--border); }}
        .btn-tabs button {{ padding: 6px 16px; border: none; background: transparent; border-radius: 4px; font-size: 0.875rem; font-weight: 600; color: var(--muted); cursor: pointer; transition: 0.2s; }}
        .btn-tabs button.active {{ background: var(--surface); color: var(--primary); box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
        .btn-primary {{ background: var(--primary); color: white; border: none; padding: 8px 16px; border-radius: 8px; font-weight: 600; font-size: 0.875rem; cursor: pointer; transition: 0.2s; }}
        .btn-primary:hover {{ background: var(--primary-hover); }}
        
        .toolbar-row {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }}
        .toolbar {{ display: flex; gap: 4px; padding: 4px; background: var(--bg); border-radius: 8px; border: 1px solid var(--border); }}
        .toolbar button {{ background: transparent; border: none; padding: 6px 12px; font-size: 0.875rem; font-weight: 600; cursor: pointer; border-radius: 4px; color: var(--text); }}
        .toolbar button:hover {{ background: var(--border); }}
        .toolbar .sep {{ width: 1px; background: var(--border); height: 20px; margin: 0 4px; }}
        .toolbar-tip {{ font-size: 0.8rem; color: var(--muted); }}
        
        .col-banner {{ display: flex; align-items: center; gap: 12px; font-size: 0.875rem; background: var(--info-bg); padding: 6px 12px; border-radius: 8px; border: 1px solid #bfdbfe; }}
        .col-banner .label {{ font-weight: 500; color: #1e3a8a; }}
        .col-btn {{ width: 28px; height: 28px; border: 1px solid #93c5fd; background: white; color: #1e40af; border-radius: 4px; cursor: pointer; font-weight: 600; transition: 0.2s; }}
        .col-btn:hover {{ background: #eff6ff; }}
        .col-btn.active-col {{ background: var(--primary); color: white; border-color: var(--primary); }}

        #workspace {{ flex: 1; display: flex; overflow: hidden; background: var(--bg); padding: 16px; gap: 16px; }}
        .panel {{ background: var(--surface); border-radius: 12px; border: 1px solid var(--border); overflow: auto; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
        
        /* Modals / Views */
        .view-mode #left-panel, .view-mode #right-panel {{ display: block; flex: 1; }}
        .view-mode #overlay-container {{ display: none; }}
        .edit-mode #left-panel, .edit-mode #right-panel {{ display: none; }}
        .edit-mode #overlay-container {{ display: block; width: 100%; height: 100%; position: relative; }}
        
        .image-container {{ position: relative; display: inline-block; line-height: 0; margin: 16px; overflow: hidden; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        .image-container img {{ max-width: 100%; height: auto; display: block; }}
        
        .highlight-box {{ position: absolute; background: rgba(59,130,246,0.2); border: 2px solid var(--primary); border-radius: 4px; pointer-events: none; display: none; z-index: 10; transition: all 0.15s ease; }}

        #right-panel {{ padding: 0; scroll-behavior: smooth; }}
        .rp-header {{ position: sticky; top: 0; z-index: 10; background: var(--surface); border-bottom: 1px solid var(--border); padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; }}
        .rp-toggle {{ display: flex; gap: 3px; padding: 3px; background: var(--bg); border-radius: 7px; border: 1px solid var(--border); }}
        .rp-toggle button {{ padding: 4px 14px; border: none; background: transparent; border-radius: 4px; font-size: 0.8rem; font-weight: 600; color: var(--muted); cursor: pointer; transition: 0.15s; }}
        .rp-toggle button.active {{ background: var(--surface); color: var(--primary); box-shadow: 0 1px 2px rgba(0,0,0,0.08); }}
        .rp-hint {{ font-size: 0.72rem; color: var(--muted); }}
        #text-list {{ padding: 8px 16px 16px; }}
        #text-view {{ display: none; padding: 16px; }}
        .tv-header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 1px solid var(--border); }}
        .tv-label {{ font-size: 0.72rem; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }}
        .tv-copy-btn {{ font-size: 0.8rem; font-weight: 600; padding: 5px 14px; background: var(--primary); color: white; border: none; border-radius: 6px; cursor: pointer; transition: background 0.2s; }}
        .tv-copy-btn:hover {{ background: var(--primary-hover); }}
        .tv-copy-btn.copied {{ background: var(--success); }}
        .tv-cols {{ display: flex; gap: 0; align-items: flex-start; }}
        .tv-col {{ flex: 1; min-width: 0; padding: 0 16px; border-left: 1px solid var(--border); }}
        .tv-col:first-child {{ padding-left: 0; border-left: none; }}
        .tv-col-header {{ font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 12px; padding-bottom: 5px; border-bottom: 2px solid; }}
        .tv-col.col-0 .tv-col-header {{ border-color: var(--col-0); color: var(--col-0); }}
        .tv-col.col-1 .tv-col-header {{ border-color: var(--col-1); color: var(--col-1); }}
        .tv-col.col-2 .tv-col-header {{ border-color: var(--col-2); color: var(--col-2); }}
        .tv-col.col-3 .tv-col-header {{ border-color: var(--col-3); color: var(--col-3); }}
        .tv-col.col-4 .tv-col-header {{ border-color: var(--col-4); color: var(--col-4); }}
        .tv-col.col-5 .tv-col-header {{ border-color: var(--col-5); color: var(--col-5); }}
        .tv-line-row {{ display: flex; gap: 8px; align-items: baseline; margin-bottom: 3px; }}
        .tv-line-num {{ user-select: none; font-size: 0.68rem; color: var(--muted); min-width: 20px; text-align: right; flex-shrink: 0; font-variant-numeric: tabular-nums; opacity: 0.6; }}
        .tv-line-text {{ font-family: 'Times New Roman', serif; font-size: 1rem; line-height: 1.55; margin: 0; cursor: text; }}
        .text-line {{ display: flex; gap: 16px; padding: 12px 16px; margin-bottom: 8px; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; border-left-width: 6px; transition: 0.2s; }}
        .text-line:hover {{ box-shadow: 0 4px 6px rgba(0,0,0,0.05); border-color: #d4d4d8; transform: translateY(-1px); }}
        .text-line.active-line {{ background: #f0fdfa; border-color: var(--success) !important; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }}
        
        .line-meta {{ display: flex; flex-direction: column; align-items: flex-start; gap: 8px; min-width: 90px; flex-shrink: 0; }}
        .line-num {{ font-size: 0.75rem; font-weight: 600; color: var(--muted); background: var(--bg); padding: 2px 8px; border-radius: 12px; }}
        
        .line-content {{ flex: 1; font-family: 'Times New Roman', serif; font-size: 1.125rem; line-height: 1.5; outline: none; }}
        .line-content[contenteditable]:focus {{ background: #fefce8; padding: 4px 8px; margin: -4px -8px; border-radius: 4px; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}

        .status-badge {{ font-size: 0.7rem; font-weight: 600; padding: 4px 8px; border-radius: 12px; cursor: pointer; user-select: none; text-transform: uppercase; border: 1px solid transparent; transition: filter 0.2s; }}
        .status-badge:hover {{ filter: brightness(0.95); }}
        [data-status="unreviewed"] {{ background: var(--unreviewed-bg); color: var(--muted); border-color: var(--unreviewed); }}
        [data-status="verified"] {{ background: var(--success-bg); color: var(--success); border-color: #a7f3d0; }}
        [data-status="corrected"] {{ background: var(--info-bg); color: var(--info); border-color: #bfdbfe; }}
        [data-status="uncertain"] {{ background: var(--warning-bg); color: var(--warning); border-color: #fde68a; }}

        #overlay-wrapper {{ position: relative; display: block; width: fit-content; line-height: 0; margin: 16px auto; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1); border-radius: 8px; }}
        .overlay-box {{ position: absolute; background: rgba(255,255,255,0.82); border: 2px solid transparent; border-radius: 4px; color: #000; font-family: 'Times New Roman', serif; white-space: nowrap; overflow: hidden; cursor: text; padding: 0 6px; box-sizing: border-box; display: flex; align-items: center; transition: background 0.2s, box-shadow 0.2s, border-color 0.2s; }}
        .overlay-box:hover {{ background: rgba(255,255,255,0.18); z-index: 50; overflow: visible; }}
        .overlay-box:focus-within {{ background: #fff; z-index: 51; box-shadow: 0 10px 15px rgba(0,0,0,0.1); overflow: visible; white-space: normal; }}
        #overlay-boxes.boxes-hidden .overlay-box {{ visibility: hidden; pointer-events: none; }}
        .overlay-text {{ outline: none; width: 100%; }}
        
        .overlay-order {{ position: absolute; top: -10px; left: -10px; width: 22px; height: 22px; border-radius: 50%; font-size: 0.75rem; font-weight: 600; color: white; display: flex; align-items: center; justify-content: center; z-index: 2; box-shadow: 0 1px 2px rgba(0,0,0,0.2); }}
        .overlay-status {{ position: absolute; top: -8px; right: -8px; width: 16px; height: 16px; border-radius: 50%; border: 2px solid white; cursor: pointer; z-index: 3; box-shadow: 0 1px 2px rgba(0,0,0,0.2); transition: transform 0.2s; }}
        .overlay-status:hover {{ transform: scale(1.2); }}

        [data-status="unreviewed"].overlay-status {{ background: var(--muted); }}
        [data-status="verified"].overlay-status {{ background: var(--success); }}
        [data-status="corrected"].overlay-status {{ background: var(--info); }}
        [data-status="uncertain"].overlay-status {{ background: var(--warning); }}

        .col-0 {{ border-color: var(--col-0); }} .text-line.col-0 {{ border-left-color: var(--col-0); }} .order-col-0 {{ background: var(--col-0); }}
        .col-1 {{ border-color: var(--col-1); }} .text-line.col-1 {{ border-left-color: var(--col-1); }} .order-col-1 {{ background: var(--col-1); }}
        .col-2 {{ border-color: var(--col-2); }} .text-line.col-2 {{ border-left-color: var(--col-2); }} .order-col-2 {{ background: var(--col-2); }}
        .col-3 {{ border-color: var(--col-3); }} .text-line.col-3 {{ border-left-color: var(--col-3); }} .order-col-3 {{ background: var(--col-3); }}
        .col-4 {{ border-color: var(--col-4); }} .text-line.col-4 {{ border-left-color: var(--col-4); }} .order-col-4 {{ background: var(--col-4); }}
        .col-5 {{ border-color: var(--col-5); }} .text-line.col-5 {{ border-left-color: var(--col-5); }} .order-col-5 {{ background: var(--col-5); }}

        .zoom-controls {{ display: none; align-items: center; gap: 6px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 4px 8px; }}
        .edit-mode .zoom-controls {{ display: flex; }}
        .zoom-controls button {{ background: transparent; border: none; width: 28px; height: 28px; border-radius: 4px; cursor: pointer; font-size: 1.1rem; font-weight: 700; color: var(--text); line-height: 1; }}
        .zoom-controls button:hover {{ background: var(--border); }}
        .zoom-controls .zoom-fit-btn {{ width: auto; padding: 0 8px; font-size: 0.8rem; font-weight: 600; }}
        .zoom-display {{ font-size: 0.8rem; color: var(--muted); min-width: 42px; text-align: center; font-weight: 500; font-variant-numeric: tabular-nums; }}
        .zoom-hint {{ font-size: 0.75rem; color: var(--muted); white-space: nowrap; }}
        .edit-mode #overlay-container {{ cursor: grab; }}
        .edit-mode #overlay-container.panning {{ cursor: grabbing; }}
        .edit-mode #overlay-container.panning .overlay-box {{ cursor: grabbing; }}
    </style>
</head>
<body class="view-mode">
    <header>
        <div class="header-top">
            <h1>{title}</h1>
            <div class="controls-group">
                <div class="btn-tabs">
                    <button id="btn-view" onclick="setMode('view')" class="active">Side-by-Side</button>
                    <button id="btn-edit" onclick="setMode('edit')">Overlay</button>
                </div>
                <button onclick="exportXML()" class="btn-primary">Export PAGE XML</button>
            </div>
        </div>
        <div class="toolbar-row">
            <div class="toolbar">
                <button onclick="format('bold')" title="Bold"><b>B</b></button>
                <button onclick="format('italic')" title="Italic"><i>I</i></button>
                <button onclick="format('underline')" title="Underline"><u>U</u></button>
                <span class="sep"></span>
                <button onclick="format('formatBlock', 'H1')">H1</button>
                <button onclick="format('formatBlock', 'H2')">H2</button>
                <button onclick="format('formatBlock', 'P')">P</button>
                <span class="sep"></span>
                <button class="toolbar-tip" disabled>Tip: Hover a line to highlight it on the image</button>
            </div>
            <div class="col-banner">
                <span class="label" id="col-label">{col_count} columns ({detection_label}) &mdash; changes:</span>
                <div>{col_buttons}</div>
            </div>
            <div class="zoom-controls">
                <button onclick="changeZoom(-0.25)" title="Zoom out (-)">&#8722;</button>
                <span class="zoom-display" id="zoom-display">&#8212;</span>
                <button onclick="changeZoom(0.25)" title="Zoom in (+)">+</button>
                <button class="zoom-fit-btn" onclick="resetZoom()" title="Fit page to screen (0)">Fit</button>
                <button class="zoom-fit-btn" onclick="zoomTo1x()" title="Actual image size (1)">1:1</button>
                <span class="zoom-hint">Scroll to zoom &middot; drag to pan</span>
                <span style="width:1px;background:var(--border);height:20px;margin:0 4px;"></span>
                <button class="zoom-fit-btn" id="toggle-boxes-btn" onclick="toggleBoxes()" title="Show/hide text boxes (H)">Hide boxes</button>
            </div>
        </div>
    </header>

    <div id="workspace">
        <!-- View Mode: Left Image -->
        <div id="left-panel" class="panel">
            <div class="image-container">
                <div id="highlight-rect" class="highlight-box"></div>
                <img id="main-image" src="{img_src}" alt="Scan">
            </div>
        </div>
        
        <!-- View Mode: Right Text -->
        <div id="right-panel" class="panel">
            <div class="rp-header">
                <div class="rp-toggle">
                    <button id="btn-lines" onclick="setRightMode('lines')" class="active">Lines</button>
                    <button id="btn-textview" onclick="setRightMode('text')">Text</button>
                </div>
                <span class="rp-hint">Select text to copy</span>
            </div>
            <div id="text-list">
                {generate_text_list(lines_data)}
            </div>
            <div id="text-view"></div>
        </div>
        
        <!-- Edit Mode: Overlay Container -->
        <div id="overlay-container" class="panel">
            <div id="overlay-wrapper">
                <img src="{img_src}" class="overlay-img" id="overlay-image">
                <div id="overlay-boxes">
                    {generate_overlay_boxes(lines_data)}
                </div>
            </div>
        </div>
    </div>

    <script>
        const STATUS_CYCLE = ['unreviewed', 'verified', 'corrected', 'uncertain'];
        const STATUS_LABELS = {{'unreviewed': 'Unreviewed', 'verified': 'Verified', 'corrected': 'Corrected', 'uncertain': 'Uncertain'}};
        const lineCoords = {{ {generate_js_coords(lines_data)} }};
        const lineSortData = {{ {generate_js_sort_data(lines_data)} }};
        const linePolygons = {{ {generate_js_polygons(lines_data)} }};

        let zoomLevel = null;

        function getFitZoom() {{
            const container = document.getElementById('overlay-container');
            const img = document.getElementById('overlay-image');
            if (!img.naturalWidth) return 1.0;
            return Math.min(1.0, (container.clientWidth - 32) / img.naturalWidth);
        }}

        function applyZoom() {{
            const img = document.getElementById('overlay-image');
            if (!img.naturalWidth) return;
            if (zoomLevel === null) zoomLevel = getFitZoom();
            img.style.width = (img.naturalWidth * zoomLevel) + 'px';
            img.style.height = 'auto';
            scaleOverlayBoxes();
            updateZoomDisplay();
        }}

        function updateZoomDisplay() {{
            const el = document.getElementById('zoom-display');
            if (el && zoomLevel !== null) el.textContent = Math.round(zoomLevel * 100) + '%';
        }}

        // Zoom anchored to a screen point (focusX, focusY) relative to the container viewport.
        function zoomAt(delta, focusX, focusY) {{
            if (zoomLevel === null) zoomLevel = getFitZoom();
            const oldZoom = zoomLevel;
            const newZoom = Math.min(4.0, Math.max(0.1, oldZoom + delta));
            if (newZoom === oldZoom) return;

            const container = document.getElementById('overlay-container');
            const img = document.getElementById('overlay-image');
            const wrapper = document.getElementById('overlay-wrapper');
            const cr = container.getBoundingClientRect();
            const wr = wrapper.getBoundingClientRect();

            // Position of the wrapper's top-left corner in container content coords.
            const wrapperLeft = wr.left - cr.left + container.scrollLeft;
            const wrapperTop  = wr.top  - cr.top  + container.scrollTop;

            // What image point (natural px) is currently under the focus point?
            const imageX = (container.scrollLeft + focusX - wrapperLeft) / oldZoom;
            const imageY = (container.scrollTop  + focusY - wrapperTop)  / oldZoom;

            zoomLevel = newZoom;
            applyZoom();

            // Recompute wrapper left after zoom (wrapper recenters when smaller than container).
            const cw = container.clientWidth;
            const newWrapperWidth = img.naturalWidth * newZoom;
            const newWrapperLeft  = newWrapperWidth < cw ? (cw - newWrapperWidth) / 2 : 0;

            container.scrollLeft = Math.max(0, imageX * newZoom + newWrapperLeft - focusX);
            container.scrollTop  = Math.max(0, imageY * newZoom + wrapperTop     - focusY);
        }}

        function changeZoom(delta) {{
            const c = document.getElementById('overlay-container');
            zoomAt(delta, c.clientWidth / 2, c.clientHeight / 2);
        }}

        function resetZoom() {{
            const container = document.getElementById('overlay-container');
            zoomLevel = getFitZoom();
            applyZoom();
            container.scrollLeft = 0;
            container.scrollTop  = 0;
        }}

        function zoomTo1x() {{
            const c = document.getElementById('overlay-container');
            const oldZoom = zoomLevel || getFitZoom();
            const delta = 1.0 - oldZoom;
            zoomAt(delta, c.clientWidth / 2, c.clientHeight / 2);
        }}

        function setMode(mode) {{
            document.body.className = mode + '-mode';
            document.getElementById('btn-view').className = mode === 'view' ? 'active' : '';
            document.getElementById('btn-edit').className = mode === 'edit' ? 'active' : '';
            if (mode === 'edit') requestAnimationFrame(applyZoom);
        }}

        const overlayContainer = document.getElementById('overlay-container');
        const rightPanel = document.getElementById('right-panel');
        const highlightRect = document.getElementById('highlight-rect');
        const mainImage = document.getElementById('main-image');

        rightPanel.addEventListener('mouseover', e => {{
            const line = e.target.closest('.text-line');
            if (line) {{
                showHighlight(line.dataset.id);
                document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
                line.classList.add('active-line');
            }}
        }});
        rightPanel.addEventListener('mouseleave', () => {{
            highlightRect.style.display = 'none';
            document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
        }});

        function showHighlight(id) {{
            if (!lineCoords[id] || !mainImage.naturalWidth) return;
            const [x, y, w, h] = lineCoords[id];
            const ratio = mainImage.clientWidth / mainImage.naturalWidth;
            highlightRect.style.display = 'block';
            highlightRect.style.left = (x * ratio) + 'px';
            highlightRect.style.top = (y * ratio) + 'px';
            highlightRect.style.width = (w * ratio) + 'px';
            highlightRect.style.height = (h * ratio) + 'px';
            
            // Auto scroll left panel to keep highlight in view
            const leftPanel = document.getElementById('left-panel');
            const targetY = (y * ratio) - (leftPanel.clientHeight / 2) + (h * ratio / 2);
            leftPanel.scrollTo({{ top: Math.max(0, targetY + 16), behavior: 'smooth' }});
        }}

        function scaleOverlayBoxes() {{
            const overlayImg = document.getElementById('overlay-image');
            const overlayBoxes = document.getElementById('overlay-boxes');
            if (!overlayImg.naturalWidth) return;
            const ratio = overlayImg.clientWidth / overlayImg.naturalWidth;
            overlayBoxes.style.position = 'absolute';
            overlayBoxes.style.top = '0';
            overlayBoxes.style.left = '0';
            overlayBoxes.style.width = overlayImg.clientWidth + 'px';
            overlayBoxes.style.height = (overlayImg.naturalHeight * ratio) + 'px';
            overlayBoxes.style.transform = '';
            document.querySelectorAll('.overlay-box').forEach(box => {{
                const id = box.dataset.id;
                if (!lineCoords[id]) return;
                const [x, y, w, h] = lineCoords[id];
                box.style.left = (x * ratio) + 'px';
                box.style.top = (y * ratio) + 'px';
                box.style.width = (w * ratio) + 'px';
                const scaledH = h * ratio;
                box.style.height = scaledH + 'px';
                const fontSize = Math.max(8, Math.round(scaledH * 0.6));
                box.style.fontSize = fontSize + 'px';
                box.style.lineHeight = scaledH + 'px';
                const textEl = box.querySelector('.overlay-text');
                if (textEl) textEl.style.lineHeight = scaledH + 'px';
            }});
        }}
        window.addEventListener('resize', () => {{ if (document.body.className === 'edit-mode') applyZoom(); }});
        window.addEventListener('load', () => {{ if (document.body.className === 'edit-mode') applyZoom(); }});

        // Scroll to zoom (no modifier needed), anchored to cursor position.
        overlayContainer.addEventListener('wheel', (e) => {{
            if (document.body.className !== 'edit-mode') return;
            e.preventDefault();
            const rect = overlayContainer.getBoundingClientRect();
            const delta = e.deltaY < 0 ? 0.12 : -0.12;
            zoomAt(delta, e.clientX - rect.left, e.clientY - rect.top);
        }}, {{ passive: false }});

        // Drag to pan.
        let isPanning = false, panStart = {{}};
        overlayContainer.addEventListener('mousedown', e => {{
            if (document.body.className !== 'edit-mode') return;
            if (e.target.closest('.overlay-box')) return;
            isPanning = true;
            panStart = {{ x: e.clientX, y: e.clientY, sl: overlayContainer.scrollLeft, st: overlayContainer.scrollTop }};
            overlayContainer.classList.add('panning');
            document.body.style.userSelect = 'none';
            e.preventDefault();
        }});
        window.addEventListener('mousemove', e => {{
            if (!isPanning) return;
            overlayContainer.scrollLeft = panStart.sl - (e.clientX - panStart.x);
            overlayContainer.scrollTop  = panStart.st - (e.clientY - panStart.y);
        }});
        window.addEventListener('mouseup', () => {{
            if (!isPanning) return;
            isPanning = false;
            overlayContainer.classList.remove('panning');
            document.body.style.userSelect = '';
        }});

        function toggleBoxes() {{
            const boxes = document.getElementById('overlay-boxes');
            const btn   = document.getElementById('toggle-boxes-btn');
            const hiding = boxes.classList.toggle('boxes-hidden');
            btn.textContent = hiding ? 'Show boxes' : 'Hide boxes';
            btn.style.opacity = hiding ? '0.5' : '';
        }}

        // Keyboard shortcuts (active only in overlay mode, not when editing text).
        document.addEventListener('keydown', e => {{
            if (document.body.className !== 'edit-mode') return;
            if (e.target.closest('[contenteditable]')) return;
            if (e.key === '+' || e.key === '=') {{ e.preventDefault(); changeZoom(0.25); }}
            else if (e.key === '-')             {{ e.preventDefault(); changeZoom(-0.25); }}
            else if (e.key === '0')             {{ e.preventDefault(); resetZoom(); }}
            else if (e.key === '1')             {{ e.preventDefault(); zoomTo1x(); }}
            else if (e.key === 'h' || e.key === 'H') {{ e.preventDefault(); toggleBoxes(); }}
        }});

        function format(command, value) {{
            document.execCommand(command, false, value || null);
        }}

        function setStatus(id, newStatus) {{
            const viewBadge = document.querySelector(`.text-line[data-id="${{id}}"] .status-badge`);
            if (viewBadge) {{ viewBadge.dataset.status = newStatus; viewBadge.textContent = STATUS_LABELS[newStatus]; }}
            const dot = document.querySelector(`.overlay-box[data-id="${{id}}"] .overlay-status`);
            if (dot) dot.dataset.status = newStatus;
        }}

        function cycleStatus(id) {{
            const viewBadge = document.querySelector(`.text-line[data-id="${{id}}"] .status-badge`);
            if (!viewBadge) return;
            const nextIdx = (STATUS_CYCLE.indexOf(viewBadge.dataset.status) + 1) % STATUS_CYCLE.length;
            setStatus(id, STATUS_CYCLE[nextIdx]);
        }}

        function setupSync() {{
            document.querySelectorAll('.line-content').forEach(el => {{
                const id = el.closest('.text-line').dataset.id;
                el.addEventListener('input', () => {{
                    const box = document.querySelector(`.overlay-box[data-id="${{id}}"] .overlay-text`);
                    if (box && box.innerHTML !== el.innerHTML) box.innerHTML = el.innerHTML;
                }});
            }});
            document.querySelectorAll('.overlay-text').forEach(el => {{
                const id = el.closest('.overlay-box').dataset.id;
                el.addEventListener('input', () => {{
                    const view = document.querySelector(`.text-line[data-id="${{id}}"] .line-content`);
                    if (view && view.innerHTML !== el.innerHTML) view.innerHTML = el.innerHTML;
                }});
            }});
        }}
        setupSync();

        // ── Right-panel text view ──────────────────────────────────────────
        function setRightMode(mode) {{
            const isList = mode === 'lines';
            document.getElementById('text-list').style.display = isList ? '' : 'none';
            const tv = document.getElementById('text-view');
            tv.style.display = isList ? 'none' : 'block';
            document.getElementById('btn-lines').className = isList ? 'active' : '';
            document.getElementById('btn-textview').className = isList ? '' : 'active';
            if (!isList) buildTextView();
        }}

        function buildTextView() {{
            const tv = document.getElementById('text-view');
            const lines = [...document.querySelectorAll('#text-list .text-line')];

            // Group by column, preserving DOM (reading) order within each column.
            const colMap = new Map();
            lines.forEach(line => {{
                const col = ([...line.classList].find(c => c.startsWith('col-')) || 'col-0').replace('col-', '');
                if (!colMap.has(col)) colMap.set(col, []);
                colMap.get(col).push(line);
            }});

            const numCols = colMap.size;
            let html = `<div class="tv-header">
                <span class="tv-label">${{numCols}} column${{numCols !== 1 ? 's' : ''}}</span>
                <button class="tv-copy-btn" id="copy-all-btn" onclick="copyAllText()">Copy all</button>
            </div><div class="tv-cols">`;

            let ci = 0;
            colMap.forEach((colLines, col) => {{
                html += `<div class="tv-col col-${{col}}">`;
                if (numCols > 1) html += `<div class="tv-col-header">Column ${{ci + 1}}</div>`;
                colLines.forEach(line => {{
                    const num  = line.querySelector('.line-num').textContent;
                    const content = line.querySelector('.line-content').innerHTML;
                    html += `<div class="tv-line-row">
                        <span class="tv-line-num">${{num}}</span>
                        <p class="tv-line-text">${{content}}</p>
                    </div>`;
                }});
                html += '</div>';
                ci++;
            }});
            html += '</div>';
            tv.innerHTML = html;
        }}

        function copyAllText() {{
            const cols = document.querySelectorAll('#text-view .tv-col');
            const parts = [];
            cols.forEach(col => {{
                const lines = [...col.querySelectorAll('.tv-line-text')].map(p => p.innerText.trim()).filter(Boolean);
                if (lines.length) parts.push(lines.join('\\n'));
            }});
            const text = parts.join('\\n\\n');

            const btn = document.getElementById('copy-all-btn');
            const done = () => {{
                btn.textContent = 'Copied!';
                btn.classList.add('copied');
                setTimeout(() => {{ btn.textContent = 'Copy all'; btn.classList.remove('copied'); }}, 1800);
            }};

            if (navigator.clipboard) {{
                navigator.clipboard.writeText(text).then(done).catch(() => {{ fallbackCopy(text); done(); }});
            }} else {{
                fallbackCopy(text); done();
            }}
        }}

        function fallbackCopy(text) {{
            const ta = document.createElement('textarea');
            ta.value = text;
            ta.style.cssText = 'position:fixed;opacity:0;top:0;left:0;';
            document.body.appendChild(ta);
            ta.select();
            document.execCommand('copy');
            document.body.removeChild(ta);
        }}
        // ──────────────────────────────────────────────────────────────────

        function reSort(numCols) {{
            let allMinX = Infinity, allMaxX = -Infinity;
            const ids = Object.keys(lineCoords);
            if (ids.length === 0) return;
            ids.forEach(id => {{ const [x, y, w] = lineCoords[id]; allMinX = Math.min(allMinX, x); allMaxX = Math.max(allMaxX, x + w); }});
            const splits = [];
            for (let i = 1; i < numCols; i++) splits.push(allMinX + ((allMaxX - allMinX) / numCols) * i);
            const buckets = Array.from({{length: numCols}}, () => []);
            const colMap = {{}};
            ids.forEach(id => {{
                let col = numCols - 1;
                for (let i = 0; i < splits.length; i++) if (lineSortData[id].cx < splits[i]) {{ col = i; break; }}
                buckets[col].push(id); colMap[id] = col;
            }});
            const newOrder = [];
            buckets.forEach(bucket => {{ bucket.sort((a, b) => lineSortData[a].sy - lineSortData[b].sy); newOrder.push(...bucket); }});
            
            const textList = document.getElementById('text-list');
            newOrder.forEach((id, idx) => {{
                const lineEl = textList.querySelector(`.text-line[data-id="${{id}}"]`);
                if (lineEl) {{
                    lineEl.querySelector('.line-num').textContent = idx + 1;
                    lineEl.className = `text-line col-${{colMap[id]}}`;
                    textList.appendChild(lineEl);
                }}
                const box = document.querySelector(`.overlay-box[data-id="${{id}}"]`);
                if (box) {{
                    box.className = `overlay-box col-${{colMap[id]}}`;
                    const badge = box.querySelector('.overlay-order');
                    if (badge) {{ badge.textContent = idx + 1; badge.className = `overlay-order order-col-${{colMap[id]}}`; }}
                }}
            }});
            document.querySelectorAll('.col-btn').forEach(btn => btn.classList.remove('active-col'));
            const allBtns = document.querySelectorAll('.col-btn');
            if (allBtns[numCols - 1]) allBtns[numCols - 1].classList.add('active-col');
            if (document.getElementById('text-view').style.display !== 'none') buildTextView();
        }}

        function escapeXml(str) {{ return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }}
        function exportXML() {{
            let xml = '<?xml version="1.0" encoding="UTF-8"?>\\n<PcGts><Metadata><Creator>VRTI</Creator></Metadata>\\n';
            xml += `<Page imageFilename="{Path(image_path).name}" imageWidth="${{mainImage.naturalWidth}}" imageHeight="${{mainImage.naturalHeight}}">\\n<TextRegion id="tr_1">\\n`;
            document.querySelectorAll('#text-list .text-line').forEach((line, index) => {{
                const id = line.dataset.id;
                const status = line.querySelector('.status-badge')?.dataset.status || 'unreviewed';
                const plainText = line.querySelector('.line-content').innerText;
                const poly = linePolygons[id];
                const points = poly || (() => {{
                    const [x, y, w, h] = lineCoords[id];
                    return `${{x}},${{y}} ${{x+w}},${{y}} ${{x+w}},${{y+h}} ${{x}},${{y+h}}`;
                }})();
                xml += `  <TextLine id="l${{index}}" custom="readingOrder {{index:${{index}};}} correctionStatus {{value:${{status}};}}">\\n`;
                xml += `    <Coords points="${{points}}"/><TextEquiv><Unicode>${{escapeXml(plainText)}}</Unicode></TextEquiv>\\n  </TextLine>\\n`;
            }});
            xml += '</TextRegion>\\n</Page>\\n</PcGts>';
            const a = document.createElement('a');
            a.href = URL.createObjectURL(new Blob([xml], {{ type: 'text/xml' }}));
            a.download = '{Path(image_path).stem}.xml';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }}
    </script>
</body>
</html>"""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    logger.info("Annotation interface generated at: %s", output_path)

def generate_js_coords(lines_data):
    return ",\n".join(f"'{i}': [{l['bbox'][0]}, {l['bbox'][1]}, {l['bbox'][2]}, {l['bbox'][3]}]" for i, l in enumerate(lines_data))

def generate_js_sort_data(lines_data):
    return ",\n".join(f"'{i}': {{cx: {l.get('center_x', l['bbox'][0] + l['bbox'][2]/2)}, sy: {l.get('sort_y', l['bbox'][1] + l['bbox'][3]/2)}}}" for i, l in enumerate(lines_data))

def generate_js_polygons(lines_data):
    parts = []
    for i, l in enumerate(lines_data):
        pts = l.get('points', [])
        s = ' '.join(f'{x},{y}' for x, y in pts)
        parts.append(f"'{i}': '{s}'")
    return ',\n'.join(parts)

def generate_text_list(lines_data):
    parts = []
    for i, line in enumerate(lines_data):
        col = line.get('column', 0)
        text = html_module.escape(line['text'])
        parts.append(f'''
        <div class="text-line col-{col}" data-id="{i}">
            <div class="line-meta">
                <span class="line-num">{i+1}</span>
                <span class="status-badge" data-status="unreviewed" onclick="cycleStatus('{i}')">Unreviewed</span>
            </div>
            <div class="line-content" contenteditable="true">{text}</div>
        </div>
        ''')
    return ''.join(parts)

def generate_overlay_boxes(lines_data):
    parts = []
    for i, line in enumerate(lines_data):
        x, y, w, h = line['bbox']
        col = line.get('column', 0)
        font_size = max(10, int(h * 0.6))
        text = html_module.escape(line['text'])
        parts.append(f'''
        <div class="overlay-box col-{col}" style="left: {x}px; top: {y}px; width: {w}px; height: {h}px; font-size: {font_size}px; line-height: {h}px;" data-id="{i}">
            <span class="overlay-order order-col-{col}">{i+1}</span>
            <span class="overlay-status" data-status="unreviewed" onclick="cycleStatus('{i}')" title="Change status"></span>
            <div class="overlay-text" contenteditable="true" style="line-height: {h}px;">{text}</div>
        </div>
        ''')
    return ''.join(parts)

_IMAGE_EXTS = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp')

def _pil_resize(img, max_width: int):
    """Resize a PIL image to max_width, preserving aspect ratio."""
    ratio = max_width / img.width
    return img.resize((max_width, max(1, int(img.height * ratio))), _LANCZOS)

def make_thumbnail(image_path: str, max_width: int = 180) -> str:
    """Return base64 JPEG thumbnail for the sidebar (~10-15 KB)."""
    img = _PILImage.open(image_path).convert('RGB')
    img = _pil_resize(img, max_width)
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=65)
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def make_compressed_image(image_path: str, max_width: int = 900, quality: int = 72) -> str:
    """Return base64 JPEG of a downscaled version of the page image (~60-100 KB).

    Using 900px wide at quality 72 gives enough resolution for annotation
    review while keeping the embedded size ~15x smaller than the original scan.
    """
    img = _PILImage.open(image_path).convert('RGB')
    if img.width > max_width:
        img = _pil_resize(img, max_width)
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=quality)
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def find_matching_image(xml_path: Path) -> Path:
    stem = xml_path.stem
    candidates = [
        xml_path.parent,
        xml_path.parent.parent,
        xml_path.parent.parent / 'images',
        xml_path.parent / 'images',
    ]
    for folder in candidates:
        if not folder.is_dir():
            continue
        for ext in _IMAGE_EXTS:
            p = folder / (stem + ext)
            if p.exists():
                return p
    return None

def collect_pages(root_dir: str, num_columns: int = None) -> list:
    root = Path(root_dir)
    xml_files = sorted(root.rglob('*.xml'))
    pages = []
    for xml_path in xml_files:
        img_path = find_matching_image(xml_path)
        if img_path is None:
            logger.warning("No image found for %s — skipped", xml_path.name)
            continue
        try:
            lines_data, _ = load_transcription(str(xml_path), str(img_path))
            lines_data, col_info = sort_lines_by_column(lines_data, num_columns=num_columns)
            pages.append({
                'title': xml_path.stem,
                'image_path': str(img_path),
                'lines_data': lines_data,
                'column_info': col_info,
            })
            logger.info("  Loaded %-40s  %d lines", xml_path.name, len(lines_data))
        except Exception as e:
            logger.error("  Failed %s: %s", xml_path.name, e)
    return pages

def _page_js_data(page: dict) -> dict:
    lines_data = page['lines_data']
    col_info   = page['column_info']
    # Use compressed image (~60-100 KB) instead of full-res (~1-2 MB) to keep
    # the HTML file manageable.  The sidebar thumbnail stays at 180 px.
    # We also record the *original* image dimensions so JavaScript can compute
    # the correct coord→display-pixel scaling ratio (XML coords are in the
    # original full-res space, not the compressed image space).
    with _PILImage.open(page['image_path']) as _orig_img:
        orig_w, orig_h = _orig_img.size
    img_src   = f"data:image/jpeg;base64,{make_compressed_image(page['image_path'])}"
    thumb_src = f"data:image/jpeg;base64,{make_thumbnail(page['image_path'])}"
    return {
        'title':          page['title'],
        'imgSrc':         img_src,
        'thumbSrc':       thumb_src,
        'origWidth':      orig_w,
        'origHeight':     orig_h,
        'colCount':       col_info['num_columns'],
        'detectionLabel': 'auto-detected' if col_info['auto_detected'] else 'set manually',
        'lineCoords':     {str(i): list(l['bbox']) for i, l in enumerate(lines_data)},
        'lineSortData':   {str(i): {'cx': l.get('center_x', l['bbox'][0] + l['bbox'][2] / 2),
                                    'sy': l.get('sort_y',   l['bbox'][1] + l['bbox'][3] / 2)}
                           for i, l in enumerate(lines_data)},
        'linePolygons':   {str(i): ' '.join(f"{x},{y}" for x, y in l.get('points', []))
                           for i, l in enumerate(lines_data)},
        'linesHtml':      generate_text_list(lines_data),
        'overlayHtml':    generate_overlay_boxes(lines_data),
        'texts':          {},
        'statuses':       {},
    }

def generate_book_html(pages: list, output_path: str) -> None:
    """Generate a single self-contained HTML file for multiple pages."""
    if not pages:
        raise ValueError("No pages to render.")

    logger.info("Building page data for %d pages…", len(pages))
    all_pages_data = [_page_js_data(p) for p in pages]
    pages_json = json.dumps(all_pages_data, ensure_ascii=False)

    num_pages = len(pages)
    title = f"{pages[0]['title']} — {num_pages} pages" if num_pages > 1 else pages[0]['title']

    # Thumbnail sidebar HTML
    thumbs_html = ''
    for i, pd in enumerate(all_pages_data):
        active = 'active-thumb' if i == 0 else ''
        label = html_module.escape(pd['title'])
        thumbs_html += f'''<div class="thumb-item {active}" onclick="loadPage({i})">
            <img class="thumb-img" src="{pd['thumbSrc']}">
            <span class="thumb-label">{label}</span>
        </div>\n'''

    # Column buttons (generic 1-5; active state set per page by JS)
    col_buttons = ''.join(
        f'<button class="col-btn" onclick="reSort({n})">{n}</button> '
        for n in range(1, 6)
    )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html_module.escape(title)}</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg: #f4f4f5; --surface: #ffffff; --border: #e4e4e7;
            --text: #18181b; --muted: #71717a;
            --primary: #3b82f6; --primary-hover: #2563eb;
            --success: #10b981; --success-bg: #d1fae5;
            --warning: #f59e0b; --warning-bg: #fef3c7;
            --info: #3b82f6; --info-bg: #dbeafe;
            --unreviewed: #d4d4d8; --unreviewed-bg: #f4f4f5;
            --col-0: #3b82f6; --col-1: #10b981; --col-2: #ef4444;
            --col-3: #f59e0b; --col-4: #8b5cf6; --col-5: #06b6d4;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Inter', sans-serif; background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden; }}
        header {{ background: var(--surface); border-bottom: 1px solid var(--border); padding: 12px 24px; z-index: 100; display: flex; flex-direction: column; gap: 12px; flex-shrink: 0; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
        .header-top {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
        h1 {{ font-size: 1.1rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 40vw; }}
        .controls-group {{ display: flex; gap: 10px; align-items: center; flex-shrink: 0; }}
        .btn-tabs {{ display: flex; background: var(--bg); border-radius: 8px; padding: 4px; border: 1px solid var(--border); }}
        .btn-tabs button {{ padding: 6px 16px; border: none; background: transparent; border-radius: 4px; font-size: 0.875rem; font-weight: 600; color: var(--muted); cursor: pointer; transition: 0.2s; }}
        .btn-tabs button.active {{ background: var(--surface); color: var(--primary); box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
        .btn-primary {{ background: var(--primary); color: white; border: none; padding: 7px 14px; border-radius: 8px; font-weight: 600; font-size: 0.875rem; cursor: pointer; transition: 0.2s; }}
        .btn-primary:hover {{ background: var(--primary-hover); }}
        .page-nav {{ display: flex; align-items: center; gap: 6px; }}
        .page-nav button {{ width: 28px; height: 28px; border: 1px solid var(--border); background: var(--bg); border-radius: 6px; cursor: pointer; font-size: 1rem; transition: 0.15s; }}
        .page-nav button:hover:not(:disabled) {{ background: var(--border); }}
        .page-nav button:disabled {{ opacity: 0.35; cursor: default; }}
        #page-counter {{ font-size: 0.8rem; color: var(--muted); min-width: 52px; text-align: center; font-variant-numeric: tabular-nums; }}
        .toolbar-row {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }}
        .toolbar {{ display: flex; gap: 4px; padding: 4px; background: var(--bg); border-radius: 8px; border: 1px solid var(--border); }}
        .toolbar button {{ background: transparent; border: none; padding: 6px 12px; font-size: 0.875rem; font-weight: 600; cursor: pointer; border-radius: 4px; color: var(--text); }}
        .toolbar button:hover {{ background: var(--border); }}
        .toolbar .sep {{ width: 1px; background: var(--border); height: 20px; margin: 0 4px; }}
        .toolbar-tip {{ font-size: 0.8rem; color: var(--muted); }}
        .col-banner {{ display: flex; align-items: center; gap: 12px; font-size: 0.875rem; background: var(--info-bg); padding: 6px 12px; border-radius: 8px; border: 1px solid #bfdbfe; }}
        .col-banner .label {{ font-weight: 500; color: #1e3a8a; }}
        .col-btn {{ width: 28px; height: 28px; border: 1px solid #93c5fd; background: white; color: #1e40af; border-radius: 4px; cursor: pointer; font-weight: 600; transition: 0.2s; }}
        .col-btn:hover {{ background: #eff6ff; }}
        .col-btn.active-col {{ background: var(--primary); color: white; border-color: var(--primary); }}
        .zoom-controls {{ display: none; align-items: center; gap: 6px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 4px 8px; }}
        .edit-mode .zoom-controls {{ display: flex; }}
        .zoom-controls button {{ background: transparent; border: none; width: 28px; height: 28px; border-radius: 4px; cursor: pointer; font-size: 1.1rem; font-weight: 700; color: var(--text); line-height: 1; }}
        .zoom-controls button:hover {{ background: var(--border); }}
        .zoom-controls .zoom-fit-btn {{ width: auto; padding: 0 8px; font-size: 0.8rem; font-weight: 600; }}
        .zoom-display {{ font-size: 0.8rem; color: var(--muted); min-width: 42px; text-align: center; font-weight: 500; font-variant-numeric: tabular-nums; }}
        .zoom-hint {{ font-size: 0.75rem; color: var(--muted); white-space: nowrap; }}
        #app {{ flex: 1; display: flex; overflow: hidden; }}
        #thumb-sidebar {{ width: 190px; flex-shrink: 0; background: var(--surface); border-right: 1px solid var(--border); overflow-y: auto; display: flex; flex-direction: column; }}
        .thumb-header {{ padding: 10px 14px; font-size: 0.72rem; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; border-bottom: 1px solid var(--border); position: sticky; top: 0; background: var(--surface); z-index: 1; }}
        .thumb-item {{ padding: 10px; cursor: pointer; border-bottom: 1px solid var(--border); transition: background 0.15s; user-select: none; border-left: 3px solid transparent; }}
        .thumb-item:hover {{ background: var(--bg); }}
        .thumb-item.active-thumb {{ background: #eff6ff; border-left-color: var(--primary); }}
        .thumb-img {{ width: 100%; height: auto; display: block; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.12); }}
        .thumb-label {{ font-size: 0.68rem; color: var(--muted); display: block; text-align: center; margin-top: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
        #main-area {{ flex: 1; display: flex; flex-direction: column; overflow: hidden; min-width: 0; }}
        #workspace {{ flex: 1; display: flex; overflow: hidden; background: var(--bg); padding: 16px; gap: 16px; }}
        .panel {{ background: var(--surface); border-radius: 12px; border: 1px solid var(--border); overflow: auto; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
        .view-mode #left-panel, .view-mode #right-panel {{ display: block; flex: 1; }}
        .view-mode #overlay-container {{ display: none; }}
        .edit-mode #left-panel, .edit-mode #right-panel {{ display: none; }}
        .edit-mode #overlay-container {{ display: block; width: 100%; height: 100%; position: relative; }}
        .image-container {{ position: relative; display: inline-block; line-height: 0; margin: 16px; overflow: hidden; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        .image-container img {{ max-width: 100%; height: auto; display: block; }}
        .highlight-box {{ position: absolute; background: rgba(59,130,246,0.2); border: 2px solid var(--primary); border-radius: 4px; pointer-events: none; display: none; z-index: 10; transition: all 0.15s ease; }}
        #right-panel {{ padding: 0; scroll-behavior: smooth; }}
        .rp-header {{ position: sticky; top: 0; z-index: 10; background: var(--surface); border-bottom: 1px solid var(--border); padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; }}
        .rp-toggle {{ display: flex; gap: 3px; padding: 3px; background: var(--bg); border-radius: 7px; border: 1px solid var(--border); }}
        .rp-toggle button {{ padding: 4px 14px; border: none; background: transparent; border-radius: 4px; font-size: 0.8rem; font-weight: 600; color: var(--muted); cursor: pointer; transition: 0.15s; }}
        .rp-toggle button.active {{ background: var(--surface); color: var(--primary); box-shadow: 0 1px 2px rgba(0,0,0,0.08); }}
        .rp-hint {{ font-size: 0.72rem; color: var(--muted); }}
        #text-list {{ padding: 8px 16px 16px; }}
        #text-view {{ display: none; padding: 16px; }}
        .tv-header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 1px solid var(--border); }}
        .tv-label {{ font-size: 0.72rem; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }}
        .tv-copy-btn {{ font-size: 0.8rem; font-weight: 600; padding: 5px 14px; background: var(--primary); color: white; border: none; border-radius: 6px; cursor: pointer; transition: background 0.2s; }}
        .tv-copy-btn:hover {{ background: var(--primary-hover); }}
        .tv-copy-btn.copied {{ background: var(--success); }}
        .tv-cols {{ display: flex; gap: 0; align-items: flex-start; }}
        .tv-col {{ flex: 1; min-width: 0; padding: 0 16px; border-left: 1px solid var(--border); }}
        .tv-col:first-child {{ padding-left: 0; border-left: none; }}
        .tv-col-header {{ font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 12px; padding-bottom: 5px; border-bottom: 2px solid; }}
        .tv-col.col-0 .tv-col-header {{ border-color: var(--col-0); color: var(--col-0); }}
        .tv-col.col-1 .tv-col-header {{ border-color: var(--col-1); color: var(--col-1); }}
        .tv-col.col-2 .tv-col-header {{ border-color: var(--col-2); color: var(--col-2); }}
        .tv-col.col-3 .tv-col-header {{ border-color: var(--col-3); color: var(--col-3); }}
        .tv-col.col-4 .tv-col-header {{ border-color: var(--col-4); color: var(--col-4); }}
        .tv-col.col-5 .tv-col-header {{ border-color: var(--col-5); color: var(--col-5); }}
        .tv-line-row {{ display: flex; gap: 8px; align-items: baseline; margin-bottom: 3px; }}
        .tv-line-num {{ user-select: none; font-size: 0.68rem; color: var(--muted); min-width: 20px; text-align: right; flex-shrink: 0; font-variant-numeric: tabular-nums; opacity: 0.6; }}
        .tv-line-text {{ font-family: 'Times New Roman', serif; font-size: 1rem; line-height: 1.55; margin: 0; cursor: text; }}
        .text-line {{ display: flex; gap: 16px; padding: 12px 16px; margin-bottom: 8px; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; border-left-width: 6px; transition: 0.2s; }}
        .text-line:hover {{ box-shadow: 0 4px 6px rgba(0,0,0,0.05); border-color: #d4d4d8; transform: translateY(-1px); }}
        .text-line.active-line {{ background: #f0fdfa; border-color: var(--success) !important; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }}
        .line-meta {{ display: flex; flex-direction: column; align-items: flex-start; gap: 8px; min-width: 90px; flex-shrink: 0; }}
        .line-num {{ font-size: 0.75rem; font-weight: 600; color: var(--muted); background: var(--bg); padding: 2px 8px; border-radius: 12px; }}
        .line-content {{ flex: 1; font-family: 'Times New Roman', serif; font-size: 1.125rem; line-height: 1.5; outline: none; }}
        .line-content[contenteditable]:focus {{ background: #fefce8; padding: 4px 8px; margin: -4px -8px; border-radius: 4px; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
        .status-badge {{ font-size: 0.7rem; font-weight: 600; padding: 4px 8px; border-radius: 12px; cursor: pointer; user-select: none; text-transform: uppercase; border: 1px solid transparent; transition: filter 0.2s; }}
        .status-badge:hover {{ filter: brightness(0.95); }}
        [data-status="unreviewed"] {{ background: var(--unreviewed-bg); color: var(--muted); border-color: var(--unreviewed); }}
        [data-status="verified"] {{ background: var(--success-bg); color: var(--success); border-color: #a7f3d0; }}
        [data-status="corrected"] {{ background: var(--info-bg); color: var(--info); border-color: #bfdbfe; }}
        [data-status="uncertain"] {{ background: var(--warning-bg); color: var(--warning); border-color: #fde68a; }}
        #overlay-wrapper {{ position: relative; display: block; width: fit-content; line-height: 0; margin: 16px auto; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1); border-radius: 8px; }}
        .overlay-box {{ position: absolute; background: rgba(255,255,255,0.82); border: 2px solid transparent; border-radius: 4px; color: #000; font-family: 'Times New Roman', serif; white-space: nowrap; overflow: hidden; cursor: text; padding: 0 6px; box-sizing: border-box; display: flex; align-items: center; transition: background 0.2s, box-shadow 0.2s, border-color 0.2s; }}
        .overlay-box:hover {{ background: rgba(255,255,255,0.18); z-index: 50; overflow: visible; }}
        .overlay-box:focus-within {{ background: #fff; z-index: 51; box-shadow: 0 10px 15px rgba(0,0,0,0.1); overflow: visible; white-space: normal; }}
        #overlay-boxes.boxes-hidden .overlay-box {{ visibility: hidden; pointer-events: none; }}
        .overlay-text {{ outline: none; width: 100%; }}
        .overlay-order {{ position: absolute; top: -10px; left: -10px; width: 22px; height: 22px; border-radius: 50%; font-size: 0.75rem; font-weight: 600; color: white; display: flex; align-items: center; justify-content: center; z-index: 2; box-shadow: 0 1px 2px rgba(0,0,0,0.2); }}
        .overlay-status {{ position: absolute; top: -8px; right: -8px; width: 16px; height: 16px; border-radius: 50%; border: 2px solid white; cursor: pointer; z-index: 3; box-shadow: 0 1px 2px rgba(0,0,0,0.2); transition: transform 0.2s; }}
        .overlay-status:hover {{ transform: scale(1.2); }}
        [data-status="unreviewed"].overlay-status {{ background: var(--muted); }}
        [data-status="verified"].overlay-status {{ background: var(--success); }}
        [data-status="corrected"].overlay-status {{ background: var(--info); }}
        [data-status="uncertain"].overlay-status {{ background: var(--warning); }}
        .col-0 {{ border-color: var(--col-0); }} .text-line.col-0 {{ border-left-color: var(--col-0); }} .order-col-0 {{ background: var(--col-0); }}
        .col-1 {{ border-color: var(--col-1); }} .text-line.col-1 {{ border-left-color: var(--col-1); }} .order-col-1 {{ background: var(--col-1); }}
        .col-2 {{ border-color: var(--col-2); }} .text-line.col-2 {{ border-left-color: var(--col-2); }} .order-col-2 {{ background: var(--col-2); }}
        .col-3 {{ border-color: var(--col-3); }} .text-line.col-3 {{ border-left-color: var(--col-3); }} .order-col-3 {{ background: var(--col-3); }}
        .col-4 {{ border-color: var(--col-4); }} .text-line.col-4 {{ border-left-color: var(--col-4); }} .order-col-4 {{ background: var(--col-4); }}
        .col-5 {{ border-color: var(--col-5); }} .text-line.col-5 {{ border-left-color: var(--col-5); }} .order-col-5 {{ background: var(--col-5); }}
        .edit-mode #overlay-container {{ cursor: grab; }}
        .edit-mode #overlay-container.panning {{ cursor: grabbing; }}
        .edit-mode #overlay-container.panning .overlay-box {{ cursor: grabbing; }}
    </style>
</head>
<body class="view-mode">
    <header>
        <div class="header-top">
            <h1 id="page-title">{html_module.escape(pages[0]['title'])}</h1>
            <div class="controls-group">
                <div class="page-nav">
                    <button id="btn-prev-page" onclick="loadPage(currentPageIdx-1)" disabled title="Previous page">&#8592;</button>
                    <span id="page-counter">1 / {num_pages}</span>
                    <button id="btn-next-page" onclick="loadPage(currentPageIdx+1)" {'disabled' if num_pages == 1 else ''} title="Next page">&#8594;</button>
                </div>
                <div class="btn-tabs">
                    <button id="btn-view" onclick="setMode('view')" class="active">Side-by-Side</button>
                    <button id="btn-edit" onclick="setMode('edit')">Overlay</button>
                </div>
                <button onclick="exportXML()" class="btn-primary">Export PAGE XML</button>
            </div>
        </div>
        <div class="toolbar-row">
            <div class="toolbar">
                <button onclick="format('bold')" title="Bold"><b>B</b></button>
                <button onclick="format('italic')" title="Italic"><i>I</i></button>
                <button onclick="format('underline')" title="Underline"><u>U</u></button>
                <span class="sep"></span>
                <button onclick="format('formatBlock','H1')">H1</button>
                <button onclick="format('formatBlock','H2')">H2</button>
                <button onclick="format('formatBlock','P')">P</button>
                <span class="sep"></span>
                <button class="toolbar-tip" disabled>Tip: Hover a line to highlight it on the image</button>
            </div>
            <div class="col-banner">
                <span class="label" id="col-label">— columns</span>
                <div>{col_buttons}</div>
            </div>
            <div class="zoom-controls">
                <button onclick="changeZoom(-0.25)" title="Zoom out (-)">&#8722;</button>
                <span class="zoom-display" id="zoom-display">&#8212;</span>
                <button onclick="changeZoom(0.25)" title="Zoom in (+)">+</button>
                <button class="zoom-fit-btn" onclick="resetZoom()" title="Fit page to screen (0)">Fit</button>
                <button class="zoom-fit-btn" onclick="zoomTo1x()" title="Actual image size (1)">1:1</button>
                <span class="zoom-hint">Scroll to zoom &middot; drag to pan</span>
                <span style="width:1px;background:var(--border);height:20px;margin:0 4px;"></span>
                <button class="zoom-fit-btn" id="toggle-boxes-btn" onclick="toggleBoxes()" title="Show/hide text boxes (H)">Hide boxes</button>
            </div>
        </div>
    </header>

    <div id="app">
        <div id="thumb-sidebar">
            <div class="thumb-header">{num_pages} page{'s' if num_pages != 1 else ''}</div>
            {thumbs_html}
        </div>
        <div id="main-area">
            <div id="workspace">
                <div id="left-panel" class="panel">
                    <div class="image-container">
                        <div id="highlight-rect" class="highlight-box"></div>
                        <img id="main-image" src="" alt="Scan">
                    </div>
                </div>
                <div id="right-panel" class="panel">
                    <div class="rp-header">
                        <div class="rp-toggle">
                            <button id="btn-lines" onclick="setRightMode('lines')" class="active">Lines</button>
                            <button id="btn-textview" onclick="setRightMode('text')">Text</button>
                        </div>
                        <span class="rp-hint">Select text to copy</span>
                    </div>
                    <div id="text-list"></div>
                    <div id="text-view"></div>
                </div>
                <div id="overlay-container" class="panel">
                    <div id="overlay-wrapper">
                        <img src="" class="overlay-img" id="overlay-image">
                        <div id="overlay-boxes"></div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        const STATUS_CYCLE  = ['unreviewed','verified','corrected','uncertain'];
        const STATUS_LABELS = {{unreviewed:'Unreviewed',verified:'Verified',corrected:'Corrected',uncertain:'Uncertain'}};
        const allPages = {pages_json};
        let currentPageIdx = null;
        let lineCoords = {{}}, lineSortData = {{}}, linePolygons = {{}};
        let origWidth = 1, origHeight = 1;   // original full-res image dimensions
        let zoomLevel = null;

        // ── Page switching ────────────────────────────────────────────────
        function savePage(idx) {{
            const p = allPages[idx];
            document.querySelectorAll('#text-list .text-line').forEach(el => {{
                const id = el.dataset.id;
                p.texts[id]    = el.querySelector('.line-content').innerHTML;
                p.statuses[id] = el.querySelector('.status-badge')?.dataset.status || 'unreviewed';
            }});
        }}

        function loadPage(idx) {{
            if (idx < 0 || idx >= allPages.length) return;
            if (currentPageIdx !== null) savePage(currentPageIdx);
            currentPageIdx = idx;
            const p = allPages[idx];

            document.getElementById('page-title').textContent = p.title;
            document.title = p.title;

            // Drop the previous page's image from the DOM to free browser memory,
            // then load only the newly active page's image.
            const mainImg    = document.getElementById('main-image');
            const overlayImg = document.getElementById('overlay-image');
            mainImg.src    = '';
            overlayImg.src = '';
            // Use requestAnimationFrame so the browser has a chance to release
            // the old decoded bitmap before we hand it a new one.
            requestAnimationFrame(() => {{
                mainImg.src    = p.imgSrc;
                overlayImg.src = p.imgSrc;
            }});

            document.getElementById('text-list').innerHTML    = p.linesHtml;
            document.getElementById('overlay-boxes').innerHTML = p.overlayHtml;

            Object.entries(p.texts).forEach(([id, html]) => {{
                const lc = document.querySelector(`#text-list .text-line[data-id="${{id}}"] .line-content`);
                if (lc) lc.innerHTML = html;
                const ot = document.querySelector(`.overlay-box[data-id="${{id}}"] .overlay-text`);
                if (ot) ot.innerHTML = html;
            }});
            Object.entries(p.statuses).forEach(([id, s]) => setStatus(id, s));

            lineCoords   = p.lineCoords;
            lineSortData = p.lineSortData;
            linePolygons = p.linePolygons;
            origWidth    = p.origWidth  || 1;
            origHeight   = p.origHeight || 1;

            document.getElementById('col-label').textContent =
                `${{p.colCount}} column${{p.colCount !== 1 ? 's' : ''}} (${{p.detectionLabel}}) — changes:`;
            document.querySelectorAll('.col-btn').forEach((btn, i) =>
                btn.classList.toggle('active-col', i + 1 === p.colCount));

            setupSync();
            zoomLevel = null;
            if (document.body.className === 'edit-mode') requestAnimationFrame(applyZoom);

            document.querySelectorAll('.thumb-item').forEach((t, i) =>
                t.classList.toggle('active-thumb', i === idx));
            document.querySelectorAll('.thumb-item')[idx]?.scrollIntoView({{behavior:'smooth', block:'nearest'}});

            document.getElementById('btn-prev-page').disabled = idx === 0;
            document.getElementById('btn-next-page').disabled = idx === allPages.length - 1;
            document.getElementById('page-counter').textContent = `${{idx + 1}} / ${{allPages.length}}`;

            if (document.getElementById('text-view').style.display !== 'none') buildTextView();

            // Re-apply box visibility state
            if (document.getElementById('toggle-boxes-btn').textContent === 'Show boxes')
                document.getElementById('overlay-boxes').classList.add('boxes-hidden');
        }}
        // ─────────────────────────────────────────────────────────────────

        function getFitZoom() {{
            const container = document.getElementById('overlay-container');
            const img = document.getElementById('overlay-image');
            if (!img.naturalWidth) return 1.0;
            return Math.min(1.0, (container.clientWidth - 32) / img.naturalWidth);
        }}

        function applyZoom() {{
            const img = document.getElementById('overlay-image');
            if (!img.naturalWidth) return;
            if (zoomLevel === null) zoomLevel = getFitZoom();
            img.style.width = (img.naturalWidth * zoomLevel) + 'px';
            img.style.height = 'auto';
            scaleOverlayBoxes();
            updateZoomDisplay();
        }}

        function updateZoomDisplay() {{
            const el = document.getElementById('zoom-display');
            if (el && zoomLevel !== null) el.textContent = Math.round(zoomLevel * 100) + '%';
        }}

        function zoomAt(delta, focusX, focusY) {{
            if (zoomLevel === null) zoomLevel = getFitZoom();
            const oldZoom = zoomLevel;
            const newZoom = Math.min(4.0, Math.max(0.1, oldZoom + delta));
            if (newZoom === oldZoom) return;
            const container = document.getElementById('overlay-container');
            const img       = document.getElementById('overlay-image');
            const wrapper   = document.getElementById('overlay-wrapper');
            const cr = container.getBoundingClientRect();
            const wr = wrapper.getBoundingClientRect();
            const wrapperLeft = wr.left - cr.left + container.scrollLeft;
            const wrapperTop  = wr.top  - cr.top  + container.scrollTop;
            const imageX = (container.scrollLeft + focusX - wrapperLeft) / oldZoom;
            const imageY = (container.scrollTop  + focusY - wrapperTop)  / oldZoom;
            zoomLevel = newZoom;
            applyZoom();
            const cw = container.clientWidth;
            const newWW = img.naturalWidth * newZoom;
            const newWL = newWW < cw ? (cw - newWW) / 2 : 0;
            container.scrollLeft = Math.max(0, imageX * newZoom + newWL - focusX);
            container.scrollTop  = Math.max(0, imageY * newZoom + wrapperTop - focusY);
        }}

        function changeZoom(delta) {{
            const c = document.getElementById('overlay-container');
            zoomAt(delta, c.clientWidth / 2, c.clientHeight / 2);
        }}

        function resetZoom() {{
            const container = document.getElementById('overlay-container');
            zoomLevel = getFitZoom();
            applyZoom();
            container.scrollLeft = 0;
            container.scrollTop  = 0;
        }}

        function zoomTo1x() {{
            const c = document.getElementById('overlay-container');
            zoomAt(1.0 - (zoomLevel || getFitZoom()), c.clientWidth / 2, c.clientHeight / 2);
        }}

        function setMode(mode) {{
            document.body.className = mode + '-mode';
            document.getElementById('btn-view').className = mode === 'view' ? 'active' : '';
            document.getElementById('btn-edit').className = mode === 'edit' ? 'active' : '';
            if (mode === 'edit') requestAnimationFrame(applyZoom);
        }}

        const overlayContainer = document.getElementById('overlay-container');
        const rightPanel       = document.getElementById('right-panel');
        const highlightRect    = document.getElementById('highlight-rect');
        const mainImage        = document.getElementById('main-image');

        rightPanel.addEventListener('mouseover', e => {{
            const line = e.target.closest('.text-line');
            if (line) {{
                showHighlight(line.dataset.id);
                document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
                line.classList.add('active-line');
            }}
        }});
        rightPanel.addEventListener('mouseleave', () => {{
            highlightRect.style.display = 'none';
            document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
        }});

        function showHighlight(id) {{
            if (!lineCoords[id] || !mainImage.naturalWidth) return;
            const [x, y, w, h] = lineCoords[id];
            // ratio: displayed pixels per original-image pixel
            const ratio = mainImage.clientWidth / origWidth;
            highlightRect.style.display = 'block';
            highlightRect.style.left   = (x * ratio) + 'px';
            highlightRect.style.top    = (y * ratio) + 'px';
            highlightRect.style.width  = (w * ratio) + 'px';
            highlightRect.style.height = (h * ratio) + 'px';
            const leftPanel = document.getElementById('left-panel');
            const targetY = (y * ratio) - (leftPanel.clientHeight / 2) + (h * ratio / 2);
            leftPanel.scrollTo({{top: Math.max(0, targetY + 16), behavior: 'smooth'}});
        }}

        function scaleOverlayBoxes() {{
            const overlayImg  = document.getElementById('overlay-image');
            const overlayBoxes = document.getElementById('overlay-boxes');
            if (!overlayImg.naturalWidth) return;
            // ratio: displayed pixels per original-image pixel
            // (origWidth is the full-res source width; overlayImg.naturalWidth is
            //  the compressed preview width — using the latter would give ~1.0)
            const ratio = overlayImg.clientWidth / origWidth;
            overlayBoxes.style.position = 'absolute';
            overlayBoxes.style.top    = '0';
            overlayBoxes.style.left   = '0';
            overlayBoxes.style.width  = overlayImg.clientWidth + 'px';
            overlayBoxes.style.height = (origHeight * ratio) + 'px';
            overlayBoxes.style.transform = '';
            document.querySelectorAll('.overlay-box').forEach(box => {{
                const id = box.dataset.id;
                if (!lineCoords[id]) return;
                const [x, y, w, h] = lineCoords[id];
                box.style.left   = (x * ratio) + 'px';
                box.style.top    = (y * ratio) + 'px';
                box.style.width  = (w * ratio) + 'px';
                const scaledH = h * ratio;
                box.style.height     = scaledH + 'px';
                box.style.fontSize   = Math.max(8, Math.round(scaledH * 0.6)) + 'px';
                box.style.lineHeight = scaledH + 'px';
                const textEl = box.querySelector('.overlay-text');
                if (textEl) textEl.style.lineHeight = scaledH + 'px';
            }});
        }}

        window.addEventListener('resize', () => {{ if (document.body.className === 'edit-mode') applyZoom(); }});

        overlayContainer.addEventListener('wheel', (e) => {{
            if (document.body.className !== 'edit-mode') return;
            e.preventDefault();
            const rect = overlayContainer.getBoundingClientRect();
            zoomAt(e.deltaY < 0 ? 0.12 : -0.12, e.clientX - rect.left, e.clientY - rect.top);
        }}, {{passive: false}});

        let isPanning = false, panStart = {{}};
        overlayContainer.addEventListener('mousedown', e => {{
            if (document.body.className !== 'edit-mode') return;
            if (e.target.closest('.overlay-box')) return;
            isPanning = true;
            panStart = {{x: e.clientX, y: e.clientY, sl: overlayContainer.scrollLeft, st: overlayContainer.scrollTop}};
            overlayContainer.classList.add('panning');
            document.body.style.userSelect = 'none';
            e.preventDefault();
        }});
        window.addEventListener('mousemove', e => {{
            if (!isPanning) return;
            overlayContainer.scrollLeft = panStart.sl - (e.clientX - panStart.x);
            overlayContainer.scrollTop  = panStart.st - (e.clientY - panStart.y);
        }});
        window.addEventListener('mouseup', () => {{
            if (!isPanning) return;
            isPanning = false;
            overlayContainer.classList.remove('panning');
            document.body.style.userSelect = '';
        }});

        document.addEventListener('keydown', e => {{
            if (document.body.className !== 'edit-mode') return;
            if (e.target.closest('[contenteditable]')) return;
            if (e.key === '+' || e.key === '=') {{ e.preventDefault(); changeZoom(0.25); }}
            else if (e.key === '-')             {{ e.preventDefault(); changeZoom(-0.25); }}
            else if (e.key === '0')             {{ e.preventDefault(); resetZoom(); }}
            else if (e.key === '1')             {{ e.preventDefault(); zoomTo1x(); }}
            else if (e.key === 'h' || e.key === 'H') {{ e.preventDefault(); toggleBoxes(); }}
        }});

        // Left/right arrow keys to navigate pages (when not editing text)
        document.addEventListener('keydown', e => {{
            if (e.target.closest('[contenteditable]')) return;
            if (e.key === 'ArrowLeft')  loadPage(currentPageIdx - 1);
            if (e.key === 'ArrowRight') loadPage(currentPageIdx + 1);
        }});

        function toggleBoxes() {{
            const boxes = document.getElementById('overlay-boxes');
            const btn   = document.getElementById('toggle-boxes-btn');
            const hiding = boxes.classList.toggle('boxes-hidden');
            btn.textContent = hiding ? 'Show boxes' : 'Hide boxes';
            btn.style.opacity = hiding ? '0.5' : '';
        }}

        function format(command, value) {{
            document.execCommand(command, false, value || null);
        }}

        function setStatus(id, newStatus) {{
            const viewBadge = document.querySelector(`.text-line[data-id="${{id}}"] .status-badge`);
            if (viewBadge) {{ viewBadge.dataset.status = newStatus; viewBadge.textContent = STATUS_LABELS[newStatus]; }}
            const dot = document.querySelector(`.overlay-box[data-id="${{id}}"] .overlay-status`);
            if (dot) dot.dataset.status = newStatus;
        }}

        function cycleStatus(id) {{
            const viewBadge = document.querySelector(`.text-line[data-id="${{id}}"] .status-badge`);
            if (!viewBadge) return;
            const nextIdx = (STATUS_CYCLE.indexOf(viewBadge.dataset.status) + 1) % STATUS_CYCLE.length;
            setStatus(id, STATUS_CYCLE[nextIdx]);
        }}

        function setupSync() {{
            document.querySelectorAll('.line-content').forEach(el => {{
                const id = el.closest('.text-line').dataset.id;
                el.addEventListener('input', () => {{
                    const box = document.querySelector(`.overlay-box[data-id="${{id}}"] .overlay-text`);
                    if (box && box.innerHTML !== el.innerHTML) box.innerHTML = el.innerHTML;
                }});
            }});
            document.querySelectorAll('.overlay-text').forEach(el => {{
                const id = el.closest('.overlay-box').dataset.id;
                el.addEventListener('input', () => {{
                    const view = document.querySelector(`.text-line[data-id="${{id}}"] .line-content`);
                    if (view && view.innerHTML !== el.innerHTML) view.innerHTML = el.innerHTML;
                }});
            }});
        }}

        // ── Right-panel text view ─────────────────────────────────────────
        function setRightMode(mode) {{
            const isList = mode === 'lines';
            document.getElementById('text-list').style.display = isList ? '' : 'none';
            document.getElementById('text-view').style.display = isList ? 'none' : 'block';
            document.getElementById('btn-lines').className    = isList ? 'active' : '';
            document.getElementById('btn-textview').className = isList ? '' : 'active';
            if (!isList) buildTextView();
        }}

        function buildTextView() {{
            const tv    = document.getElementById('text-view');
            const lines = [...document.querySelectorAll('#text-list .text-line')];
            const colMap = new Map();
            lines.forEach(line => {{
                const col = ([...line.classList].find(c => c.startsWith('col-')) || 'col-0').replace('col-', '');
                if (!colMap.has(col)) colMap.set(col, []);
                colMap.get(col).push(line);
            }});
            const numCols = colMap.size;
            let html = `<div class="tv-header">
                <span class="tv-label">${{numCols}} column${{numCols !== 1 ? 's' : ''}}</span>
                <button class="tv-copy-btn" id="copy-all-btn" onclick="copyAllText()">Copy all</button>
            </div><div class="tv-cols">`;
            let ci = 0;
            colMap.forEach((colLines, col) => {{
                html += `<div class="tv-col col-${{col}}">`;
                if (numCols > 1) html += `<div class="tv-col-header">Column ${{ci + 1}}</div>`;
                colLines.forEach(line => {{
                    const num     = line.querySelector('.line-num').textContent;
                    const content = line.querySelector('.line-content').innerHTML;
                    html += `<div class="tv-line-row"><span class="tv-line-num">${{num}}</span><p class="tv-line-text">${{content}}</p></div>`;
                }});
                html += '</div>';
                ci++;
            }});
            html += '</div>';
            tv.innerHTML = html;
        }}

        function copyAllText() {{
            const parts = [];
            document.querySelectorAll('#text-view .tv-col').forEach(col => {{
                const lines = [...col.querySelectorAll('.tv-line-text')].map(p => p.innerText.trim()).filter(Boolean);
                if (lines.length) parts.push(lines.join('\\n'));
            }});
            const text = parts.join('\\n\\n');
            const btn  = document.getElementById('copy-all-btn');
            const done = () => {{
                btn.textContent = 'Copied!'; btn.classList.add('copied');
                setTimeout(() => {{ btn.textContent = 'Copy all'; btn.classList.remove('copied'); }}, 1800);
            }};
            if (navigator.clipboard) navigator.clipboard.writeText(text).then(done).catch(() => {{ fallbackCopy(text); done(); }});
            else {{ fallbackCopy(text); done(); }}
        }}

        function fallbackCopy(text) {{
            const ta = document.createElement('textarea');
            ta.value = text; ta.style.cssText = 'position:fixed;opacity:0;top:0;left:0;';
            document.body.appendChild(ta); ta.select(); document.execCommand('copy');
            document.body.removeChild(ta);
        }}

        function reSort(numCols) {{
            let allMinX = Infinity, allMaxX = -Infinity;
            const ids = Object.keys(lineCoords);
            if (!ids.length) return;
            ids.forEach(id => {{ const [x,,w] = lineCoords[id]; allMinX = Math.min(allMinX,x); allMaxX = Math.max(allMaxX,x+w); }});
            const splits = [];
            for (let i = 1; i < numCols; i++) splits.push(allMinX + ((allMaxX-allMinX)/numCols)*i);
            const buckets = Array.from({{length:numCols}}, () => []);
            const colMap = {{}};
            ids.forEach(id => {{
                let col = numCols - 1;
                for (let i = 0; i < splits.length; i++) if (lineSortData[id].cx < splits[i]) {{ col = i; break; }}
                buckets[col].push(id); colMap[id] = col;
            }});
            const newOrder = [];
            buckets.forEach(b => {{ b.sort((a,b) => lineSortData[a].sy - lineSortData[b].sy); newOrder.push(...b); }});
            const textList = document.getElementById('text-list');
            newOrder.forEach((id, idx) => {{
                const lineEl = textList.querySelector(`.text-line[data-id="${{id}}"]`);
                if (lineEl) {{
                    lineEl.querySelector('.line-num').textContent = idx + 1;
                    lineEl.className = `text-line col-${{colMap[id]}}`;
                    textList.appendChild(lineEl);
                }}
                const box = document.querySelector(`.overlay-box[data-id="${{id}}"]`);
                if (box) {{
                    box.className = `overlay-box col-${{colMap[id]}}`;
                    const badge = box.querySelector('.overlay-order');
                    if (badge) {{ badge.textContent = idx + 1; badge.className = `overlay-order order-col-${{colMap[id]}}`; }}
                }}
            }});
            document.querySelectorAll('.col-btn').forEach((btn,i) => btn.classList.toggle('active-col', i+1===numCols));
            if (document.getElementById('text-view').style.display !== 'none') buildTextView();
        }}

        function escapeXml(str) {{ return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }}

        function exportXML() {{
            const p = allPages[currentPageIdx];
            let xml = '<?xml version="1.0" encoding="UTF-8"?>\\n<PcGts><Metadata><Creator>VRTI</Creator></Metadata>\\n';
            xml += `<Page imageFilename="${{escapeXml(p.title)}}" imageWidth="${{mainImage.naturalWidth}}" imageHeight="${{mainImage.naturalHeight}}">\\n<TextRegion id="tr_1">\\n`;
            document.querySelectorAll('#text-list .text-line').forEach((line, index) => {{
                const id = line.dataset.id;
                const status    = line.querySelector('.status-badge')?.dataset.status || 'unreviewed';
                const plainText = line.querySelector('.line-content').innerText;
                const poly = linePolygons[id];
                const points = poly || (() => {{
                    const [x,y,w,h] = lineCoords[id];
                    return `${{x}},${{y}} ${{x+w}},${{y}} ${{x+w}},${{y+h}} ${{x}},${{y+h}}`;
                }})();
                xml += `  <TextLine id="l${{index}}" custom="readingOrder {{index:${{index}};}} correctionStatus {{value:${{status}};}}">\\n`;
                xml += `    <Coords points="${{points}}"/><TextEquiv><Unicode>${{escapeXml(plainText)}}</Unicode></TextEquiv>\\n  </TextLine>\\n`;
            }});
            xml += '</TextRegion>\\n</Page>\\n</PcGts>';
            const a = document.createElement('a');
            a.href = URL.createObjectURL(new Blob([xml], {{type:'text/xml'}}));
            a.download = escapeXml(p.title) + '.xml';
            document.body.appendChild(a); a.click(); document.body.removeChild(a);
        }}

        // Boot: load first page
        loadPage(0);
    </script>
</body>
</html>"""

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(html_content)
    logger.info("Book interface saved to: %s", out)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Generate an HTML annotation interface.")
    parser.add_argument("input_file", help="Path to a transcript file (XML/JSON) or a directory for batch mode.")
    parser.add_argument("output_html", help="Path to save the HTML file.")
    parser.add_argument("--image-path", default=None, help="Path to the scan image (single-page mode).")
    parser.add_argument("--columns", type=int, default=None,
                        help="Number of columns (auto-detect if not specified).")
    args = parser.parse_args()

    if Path(args.input_file).is_dir():
        logger.info("Batch mode: scanning %s", args.input_file)
        pages = collect_pages(args.input_file, num_columns=args.columns)
        if not pages:
            logger.error("No pages found — check that images and XMLs share the same filename stem.")
            return
        logger.info("Generating book interface for %d pages", len(pages))
        generate_book_html(pages, args.output_html)
    else:
        if not args.image_path:
            parser.error("--image-path is required for single-file mode.")
        logger.info("Loading transcription from %s", args.input_file)
        lines_data, _ = load_transcription(args.input_file, args.image_path)
        lines_data, column_info = sort_lines_by_column(lines_data, num_columns=args.columns)
        logger.info("Generating interface for %d lines", len(lines_data))
        generate_html(
            lines_data, args.image_path, args.output_html,
            title=Path(args.input_file).stem, column_info=column_info,
        )

if __name__ == "__main__":
    main()
