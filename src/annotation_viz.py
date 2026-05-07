import argparse
import base64
import html as html_module
import logging
from pathlib import Path

from layout_engine import load_transcription, sort_lines_by_column

logger = logging.getLogger(__name__)

def image_to_base64(image_path):
    """Converts image to base64 string for embedding"""
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode('utf-8')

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
        .edit-mode #overlay-container {{ display: block; width: 100%; height: 100%; position: relative; text-align: center; }}
        
        .image-container {{ position: relative; display: inline-block; line-height: 0; margin: 16px; overflow: hidden; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        .image-container img {{ max-width: 100%; height: auto; display: block; }}
        
        .highlight-box {{ position: absolute; background: rgba(59,130,246,0.2); border: 2px solid var(--primary); border-radius: 4px; pointer-events: none; display: none; z-index: 10; transition: all 0.15s ease; }}

        #right-panel {{ padding: 16px; scroll-behavior: smooth; }}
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

        #overlay-wrapper {{ position: relative; display: inline-block; line-height: 0; margin: 16px auto; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1); border-radius: 8px; }}
        .overlay-box {{ position: absolute; background: rgba(255,255,255,0.85); backdrop-filter: blur(4px); border: 2px solid transparent; border-radius: 4px; color: #000; font-family: 'Times New Roman', serif; white-space: nowrap; overflow: hidden; cursor: text; padding: 0 6px; box-sizing: border-box; display: flex; align-items: center; transition: 0.2s; }}
        .overlay-box:hover {{ background: rgba(255,255,255,0.98); z-index: 50; box-shadow: 0 4px 6px rgba(0,0,0,0.1); overflow: visible; }}
        .overlay-box:focus-within {{ background: #fff; z-index: 51; box-shadow: 0 10px 15px rgba(0,0,0,0.1); overflow: visible; white-space: normal; }}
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
            <div id="text-list">
                {generate_text_list(lines_data)}
            </div>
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

        function setMode(mode) {{
            document.body.className = mode + '-mode';
            document.getElementById('btn-view').className = mode === 'view' ? 'active' : '';
            document.getElementById('btn-edit').className = mode === 'edit' ? 'active' : '';
            if (mode === 'edit') scaleOverlayBoxes();
        }}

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
            overlayBoxes.style.transform = `scale(${{ratio}})`;
            overlayBoxes.style.transformOrigin = 'top left';
            overlayBoxes.style.position = 'absolute';
            overlayBoxes.style.top = '0';
            overlayBoxes.style.left = '0';
            overlayBoxes.style.width = `${{overlayImg.naturalWidth}}px`;
            overlayBoxes.style.height = `${{overlayImg.naturalHeight}}px`;
        }}
        window.addEventListener('resize', () => {{ if(document.body.className === 'edit-mode') scaleOverlayBoxes(); }});
        window.addEventListener('load', scaleOverlayBoxes);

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
        }}

        function escapeXml(str) {{ return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }}
        function exportXML() {{
            let xml = '<?xml version="1.0" encoding="UTF-8"?>\\n<PcGts><Metadata><Creator>VRTI</Creator></Metadata>\\n';
            xml += `<Page imageFilename="{Path(image_path).name}" imageWidth="${{mainImage.naturalWidth}}" imageHeight="${{mainImage.naturalHeight}}">\\n<TextRegion id="tr_1">\\n`;
            document.querySelectorAll('#text-list .text-line').forEach((line, index) => {{
                const id = line.dataset.id;
                const status = line.querySelector('.status-badge')?.dataset.status || 'unreviewed';
                const plainText = line.querySelector('.line-content').innerText;
                const [x, y, w, h] = lineCoords[id];
                const points = `${{x}},${{y}} ${{x+w}},${{y}} ${{x+w}},${{y+h}} ${{x}},${{y+h}}`;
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

def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Generate an HTML annotation interface.")
    parser.add_argument("input_file", help="Path to JSON or XML transcript.")
    parser.add_argument("output_html", help="Path to save the HTML file.")
    parser.add_argument("--image-path", required=True, help="Path to the original scan image.")
    parser.add_argument("--columns", type=int, default=None,
                        help="Number of columns (auto-detect if not specified).")
    args = parser.parse_args()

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
