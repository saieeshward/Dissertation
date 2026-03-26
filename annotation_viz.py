import sys
import os
import argparse
import base64
import html as html_module
from pathlib import Path
from layout_engine import load_transcription, sort_lines_by_column

def image_to_base64(image_path):
    """Converts image to base64 string for embedding"""
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode('utf-8')

def generate_html(lines_data, image_path, output_path, title="Annotation Interface", column_info=None):
    """
    Generates an interactive HTML file with two modes:
    1. VIEW MODE: Side-by-Side (Image Left, Text Right)
    2. EDIT MODE: Overlay (Translucent Text over Image)
    """
    
    # Encode image to embed directly (single file portability)
    img_b64 = image_to_base64(image_path)
    img_ext = Path(image_path).suffix.replace('.', '')
    img_src = f"data:image/{img_ext};base64,{img_b64}"
    
    # Column detection info for the banner
    if column_info is None:
        column_info = {'num_columns': 1, 'auto_detected': True, 'split_points': [], 'page_min_x': 0, 'page_width': 1}

    col_count = column_info['num_columns']
    auto_detected = column_info['auto_detected']
    detection_label = "auto-detected" if auto_detected else "set manually"

    # Build column button HTML (1-4)
    col_buttons = ""
    for n in range(1, 5):
        active = "active-col" if n == col_count else ""
        col_buttons += f'<button class="col-btn {active}" onclick="reSort({n})">{n}</button> '

    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f0f0f0; }}
        header {{ display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px; }}
        .header-top {{ display: flex; justify-content: space-between; align-items: center; width: 100%; }}
        h1 {{ margin: 0; font-size: 1.5rem; }}
        
        .controls {{ display: flex; gap: 10px; }}
        button {{ padding: 8px 16px; cursor: pointer; border: none; border-radius: 4px; font-weight: bold; background: #007bff; color: white; transition: background 0.2s; }}
        button:hover {{ background: #0056b3; }}
        button.active {{ background: #004494; box-shadow: inset 0 2px 4px rgba(0,0,0,0.2); }}
        button.action-btn {{ background: #28a745; }}
        button.action-btn:hover {{ background: #218838; }}

        /* Formatting Toolbar */
        .toolbar {{ display: flex; gap: 5px; padding: 5px; background: #e9ecef; border-radius: 4px; border: 1px solid #ced4da; }}
        .toolbar button {{ background: white; color: black; border: 1px solid #ccc; padding: 4px 10px; font-weight: normal; }}
        .toolbar button:hover {{ background: #f8f9fa; }}
        .toolbar button.active-tool {{ background: #dee2e6; }}

        /* Main Container */
        #workspace {{ 
            display: flex; 
            height: 80vh; 
            background: white; 
            border: 1px solid #ccc; 
            box-shadow: 0 4px 6px rgba(0,0,0,0.1); 
            overflow: hidden; 
        }}

        /* --- VIEW MODE (Side-by-Side) --- */
        .view-mode #left-panel {{ flex: 1; overflow: auto; border-right: 1px solid #ddd; padding: 10px; background: #333; text-align: center; position: relative; }}
        .view-mode #left-panel img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
        
        /* Highlight Box on Image (View Mode) */
        .highlight-box {{
            position: absolute;
            border: 2px solid red;
            background-color: rgba(255, 0, 0, 0.2);
            pointer-events: none; /* Let clicks pass through */
            z-index: 10;
            display: none;
        }}

        .view-mode #right-panel {{ flex: 1; overflow: auto; padding: 20px; }}

        /* Column detection banner */
        .col-banner {{ background: #fff3cd; border: 1px solid #ffc107; border-radius: 4px; padding: 8px 12px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px; font-size: 0.9em; }}
        .col-banner .label {{ color: #856404; }}
        .col-btn {{ padding: 4px 10px !important; min-width: 32px; font-size: 0.85em !important; background: white !important; color: #333 !important; border: 1px solid #ccc !important; }}
        .col-btn:hover {{ background: #e9ecef !important; }}
        .col-btn.active-col {{ background: #007bff !important; color: white !important; border-color: #007bff !important; }}
        .text-line {{ margin-bottom: 8px; padding: 8px; border-bottom: 1px solid #eee; display: flex; gap: 10px; border-radius: 4px; transition: background 0.1s; }}
        /* .text-line:hover {{ background: #f0f8ff; }}  Moved to JS handling */
        .text-line.active-line {{ background: #e3f2fd; border-left: 4px solid #2196f3; }}
        
        .line-num {{ color: #888; font-size: 0.8em; min-width: 30px; user-select: none; padding-top: 4px; }}

        .status-badge {{ font-size: 0.7em; padding: 2px 8px; border-radius: 10px; cursor: pointer; user-select: none; white-space: nowrap; align-self: center; border: 1px solid transparent; }}
        .status-badge[data-status="unreviewed"] {{ background: #e0e0e0; color: #666; }}
        .status-badge[data-status="verified"] {{ background: #c8e6c9; color: #2e7d32; border-color: #a5d6a7; }}
        .status-badge[data-status="corrected"] {{ background: #bbdefb; color: #1565c0; border-color: #90caf9; }}
        .status-badge[data-status="uncertain"] {{ background: #ffe0b2; color: #e65100; border-color: #ffcc80; }}

        .line-content {{ flex: 1; font-family: 'Times New Roman', serif; font-size: 1.1em; outline: none; }}
        .line-content[contenteditable]:focus {{ background: #fffbe6; }}

        /* Typography Styles for Content */
        h1 {{ font-size: 1.8em; font-weight: bold; margin: 0; }}
        h2 {{ font-size: 1.4em; font-weight: bold; margin: 0; }}
        p {{ margin: 0; }}
        b {{ font-weight: bold; }}
        i {{ font-style: italic; }}
        u {{ text-decoration: underline; }}

        /* --- EDIT MODE (Overlay) --- */
        .edit-mode #workspace {{ display: block; position: relative; overflow: auto; }}
        .edit-mode #left-panel {{ display: none; }}
        .edit-mode #right-panel {{ display: none; }}
        
        #overlay-container {{ 
            display: none; 
            position: relative; 
            margin: 0 auto;
        }}
        .edit-mode #overlay-container {{ display: block; }}
        .overlay-img {{ display: block; max-width: none; }} 
        
        .overlay-box {{
            position: absolute;
            background: rgba(255, 255, 255, 0.6);
            border: 2px solid rgba(0, 0, 255, 0.3);
            color: black;
            font-family: 'Times New Roman', serif;
            font-size: 14px;
            white-space: nowrap;
            overflow: hidden;
            cursor: text;
            padding: 0 4px;
        }}
        .overlay-box:hover {{
            background: rgba(255, 255, 255, 0.95);
            z-index: 1000;
            overflow: visible;
            width: auto !important;
            box-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }}
        .overlay-box:focus {{
            background: white;
            border-width: 3px;
            z-index: 1001;
            outline: none;
            overflow: visible;
            width: auto !important;
            white-space: normal;
        }}

        /* Column colour coding */
        .col-0 {{ border-color: rgba(65, 105, 225, 0.7); }}
        .col-1 {{ border-color: rgba(34, 139, 34, 0.7); }}
        .col-2 {{ border-color: rgba(220, 20, 60, 0.7); }}
        .col-3 {{ border-color: rgba(255, 140, 0, 0.7); }}
        .col-4 {{ border-color: rgba(148, 0, 211, 0.7); }}
        .col-5 {{ border-color: rgba(0, 139, 139, 0.7); }}
        /* View mode: left accent border on text lines */
        .text-line.col-0 {{ border-left: 4px solid rgba(65, 105, 225, 0.5); }}
        .text-line.col-1 {{ border-left: 4px solid rgba(34, 139, 34, 0.5); }}
        .text-line.col-2 {{ border-left: 4px solid rgba(220, 20, 60, 0.5); }}
        .text-line.col-3 {{ border-left: 4px solid rgba(255, 140, 0, 0.5); }}
        .text-line.col-4 {{ border-left: 4px solid rgba(148, 0, 211, 0.5); }}
        .text-line.col-5 {{ border-left: 4px solid rgba(0, 139, 139, 0.5); }}

    </style>
</head>
<body class="view-mode">

    <header>
        <div class="header-top">
            <h1>Annotation Interface: {title}</h1>
            <div class="controls">
                <button id="btn-view" onclick="setMode('view')" class="active">View & Edit (Side-by-Side)</button>
                <button id="btn-edit" onclick="setMode('edit')">Overlay Mode</button>
                <button onclick="exportXML()" class="action-btn">Download XML</button>
            </div>
        </div>
        <div class="toolbar">
            <button onclick="format('bold')" title="Bold"><b>B</b></button>
            <button onclick="format('italic')" title="Italic"><i>I</i></button>
            <button onclick="format('underline')" title="Underline"><u>U</u></button>
            <span style="border-left: 1px solid #ccc; margin: 0 5px;"></span>
            <button onclick="format('formatBlock', 'H1')">H1</button>
            <button onclick="format('formatBlock', 'H2')">H2</button>
            <button onclick="format('formatBlock', 'P')">Normal</button>
            <span style="border-left: 1px solid #ccc; margin: 0 5px;"></span>
            <span style="font-size: 0.9em; color: #666; padding-top: 5px;">Tip: Select text to highlight on image</span>
        </div>
    </header>

    <div id="workspace">
        <!-- View Mode: Left Image -->
        <div id="left-panel">
            <div id="highlight-rect" class="highlight-box"></div>
            <img id="main-image" src="{img_src}" alt="Document Scan">
        </div>

        <!-- View Mode: Right Text -->
        <div id="right-panel">
            <div class="col-banner">
                <span class="label">{col_count} column{"s" if col_count != 1 else ""} ({detection_label}) &mdash; change:</span>
                {col_buttons}
            </div>
            <div id="text-list">
            {generate_text_list(lines_data)}
            </div>
        </div>

        <!-- Edit Mode: Overlay Container -->
        <div id="overlay-container">
            <img src="{img_src}" class="overlay-img">
            {generate_overlay_boxes(lines_data)}
        </div>
    </div>

    <script>
        // --- MODE SWITCHING ---
        function setMode(mode) {{
            document.body.className = mode + '-mode';
            document.getElementById('btn-view').className = mode === 'view' ? 'active' : '';
            document.getElementById('btn-edit').className = mode === 'edit' ? 'active' : '';
        }}

        // --- INTERACTION: Highlight Sync (Side-by-Side) ---
        const rightPanel = document.getElementById('right-panel');
        const highlightRect = document.getElementById('highlight-rect');
        const mainImage = document.getElementById('main-image');
        
        // Map line IDs to BBox coordinates (injected from Python)
        const lineCoords = {{
            {generate_js_coords(lines_data)}
        }};

        // Sort data for client-side column re-sorting
        const lineSortData = {{
            {generate_js_sort_data(lines_data)}
        }};

        // --- CLIENT-SIDE COLUMN RE-SORT ---
        function reSort(numCols) {{
            // Compute page extent from all lines
            let allMinX = Infinity, allMaxX = -Infinity;
            const ids = Object.keys(lineCoords);
            ids.forEach(id => {{
                const [x, y, w, h] = lineCoords[id];
                allMinX = Math.min(allMinX, x);
                allMaxX = Math.max(allMaxX, x + w);
            }});
            const pageWidth = allMaxX - allMinX;

            // Compute equal-width split points
            const colWidth = pageWidth / numCols;
            const splits = [];
            for (let i = 1; i < numCols; i++) splits.push(allMinX + colWidth * i);

            // Bucket each line into a column, track assignment
            const buckets = Array.from({{length: numCols}}, () => []);
            const colMap = {{}};
            ids.forEach(id => {{
                const cx = lineSortData[id].cx;
                let col = numCols - 1;
                for (let i = 0; i < splits.length; i++) {{
                    if (cx < splits[i]) {{ col = i; break; }}
                }}
                buckets[col].push(id);
                colMap[id] = col;
            }});

            // Sort each bucket by sort_y, build final order
            const newOrder = [];
            buckets.forEach(bucket => {{
                bucket.sort((a, b) => lineSortData[a].sy - lineSortData[b].sy);
                newOrder.push(...bucket);
            }});

            // Reorder the DOM and update column classes
            const textList = document.getElementById('text-list');
            newOrder.forEach((id, idx) => {{
                const lineEl = textList.querySelector('[data-id="' + id + '"]');
                if (lineEl) {{
                    lineEl.querySelector('.line-num').textContent = idx + 1;
                    // Update column class
                    lineEl.className = lineEl.className.replace(/col-\\d+/g, '') + ' col-' + colMap[id];
                    lineEl.dataset.column = colMap[id];
                    textList.appendChild(lineEl);
                }}
                // Update overlay box column class too
                const overlayEl = document.querySelector('#overlay-container .overlay-box[data-id="' + id + '"]');
                if (overlayEl) {{
                    overlayEl.className = overlayEl.className.replace(/col-\\d+/g, '') + ' col-' + colMap[id];
                    overlayEl.dataset.column = colMap[id];
                }}
            }});

            // Update banner button active state
            document.querySelectorAll('.col-btn').forEach(btn => btn.classList.remove('active-col'));
            const clicked = document.querySelector('.col-btn:nth-child(' + (numCols + 1) + ')');
            if (clicked) clicked.classList.add('active-col');
            // Also update the label text
            const label = document.querySelector('.col-banner .label');
            if (label) label.innerHTML = numCols + ' column' + (numCols !== 1 ? 's' : '') + ' (set in browser) &mdash; change:';
        }}

        rightPanel.addEventListener('mouseover', (e) => {{
            const line = e.target.closest('.text-line');
            if (line) {{
                const id = line.dataset.id;
                showHighlight(id);
                // Also highlight active line in list
                document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
                line.classList.add('active-line');
            }}
        }});
        
        rightPanel.addEventListener('click', (e) => {{
             // Keep highlight on click (useful for editing)
             const line = e.target.closest('.text-line');
             if(line) {{
                 const id = line.dataset.id;
                 showHighlight(id);
             }}
        }});

        function showHighlight(id) {{
            if (!lineCoords[id]) return;
            const [x, y, w, h] = lineCoords[id];
            
            // We need to account for image scaling if displayed smaller than natural size
            // But here we set img max-width: 100%. We need natural vs display ratio.
            const naturalW = mainImage.naturalWidth;
            const displayW = mainImage.clientWidth;
            const ratio = displayW / naturalW;
            
            // If image hasn't loaded yet, ratio might be 0/Nan
            if (!ratio) return; 

            highlightRect.style.display = 'block';
            highlightRect.style.left = (x * ratio) + 'px';
            highlightRect.style.top = (y * ratio) + 'px';
            highlightRect.style.width = (w * ratio) + 'px';
            highlightRect.style.height = (h * ratio) + 'px';
        }}
        
        // Hide highlight when leaving panel
        rightPanel.addEventListener('mouseleave', () => {{
            highlightRect.style.display = 'none';
            document.querySelectorAll('.text-line').forEach(l => l.classList.remove('active-line'));
        }});

        // --- RICH TEXT FORMATTING ---
        function format(command, value=null) {{
            document.execCommand(command, false, value);
            // Re-focus the editor to keep typing
            const sel = window.getSelection();
            if (sel.rangeCount > 0) {{
                sel.getRangeAt(0).commonAncestorContainer.parentNode.focus();
            }}
        }}
        
        // --- CORRECTION STATUS ---
        const STATUS_CYCLE = ['unreviewed', 'verified', 'corrected', 'uncertain'];
        const STATUS_LABELS = {{'unreviewed': 'Unreviewed', 'verified': 'Verified', 'corrected': 'Corrected', 'uncertain': 'Uncertain'}};

        function cycleStatus(badge) {{
            const current = badge.dataset.status;
            const nextIndex = (STATUS_CYCLE.indexOf(current) + 1) % STATUS_CYCLE.length;
            const next = STATUS_CYCLE[nextIndex];
            badge.dataset.status = next;
            badge.textContent = STATUS_LABELS[next];
        }}

        // --- SYNC CONTENT ---
        function setupRealTimeSync() {{
            const textLines = document.querySelectorAll('.line-content');
            const overlayBoxes = document.querySelectorAll('.overlay-box');
            
            // Map for fast lookup
            const textMap = {{}};
            const boxMap = {{}};
            
            textLines.forEach(el => {{
                const id = el.closest('.text-line').dataset.id;
                textMap[id] = el;
                
                el.addEventListener('input', () => {{
                    if (boxMap[id]) boxMap[id].innerHTML = el.innerHTML;
                }});
            }});
            
            overlayBoxes.forEach(el => {{
                const id = el.dataset.id;
                boxMap[id] = el;
                
                el.addEventListener('input', () => {{
                    if (textMap[id]) textMap[id].innerHTML = el.innerHTML;
                }});
            }});
        }}
        
        // Initialize Sync
        setupRealTimeSync();

        // --- EXPORT XML ---
        function escapeXml(str) {{
            return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        }}

        function exportXML() {{
            const lines = document.querySelectorAll('.text-line');
            let xml = '<?xml version="1.0" encoding="UTF-8"?>\\n';
            xml += '<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"';
            xml += ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"';
            xml += ' xsi:schemaLocation="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15 http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15/pagecontent.xsd">\\n';
            xml += '  <Metadata>\\n';
            xml += '    <Creator>VRTI Annotation Interface</Creator>\\n';
            xml += '    <Created>' + new Date().toISOString() + '</Created>\\n';
            xml += '    <LastChange>' + new Date().toISOString() + '</LastChange>\\n';
            xml += '  </Metadata>\\n';
            xml += '  <Page imageFilename="{Path(image_path).name}" imageWidth="' + mainImage.naturalWidth + '" imageHeight="' + mainImage.naturalHeight + '">\\n';
            xml += '    <TextRegion id="tr_1">\\n';

            lines.forEach((line, index) => {{
                const id = line.dataset.id;
                const contentDiv = line.querySelector('.line-content');
                const statusBadge = line.querySelector('.status-badge');
                const status = statusBadge ? statusBadge.dataset.status : 'unreviewed';

                const plainText = contentDiv.innerText;

                const [x, y, w, h] = lineCoords[id];
                const points = x + ',' + y + ' ' + (x+w) + ',' + y + ' ' + (x+w) + ',' + (y+h) + ' ' + x + ',' + (y+h);

                const customAttr = 'readingOrder {{index:' + index + ';}} correctionStatus {{value:' + status + ';}}';

                xml += '      <TextLine id="l' + index + '" custom="' + escapeXml(customAttr) + '">\\n';
                xml += '        <Coords points="' + points + '"/>\\n';
                xml += '        <TextEquiv>\\n';
                xml += '          <Unicode>' + escapeXml(plainText) + '</Unicode>\\n';
                xml += '        </TextEquiv>\\n';
                xml += '      </TextLine>\\n';
            }});

            xml += '    </TextRegion>\\n';
            xml += '  </Page>\\n';
            xml += '</PcGts>';

            // Trigger Download
            const blob = new Blob([xml], {{ type: 'text/xml' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = '{Path(image_path).stem}.xml';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        }}
    </script>
</body>
</html>
    """
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"Annotation interface generated at: {output_path}")

def generate_js_coords(lines_data):
    js_parts = []
    for i, line in enumerate(lines_data):
        x, y, w, h = line['bbox']
        js_parts.append(f"'{i}': [{x}, {y}, {w}, {h}]")
    return ",\n            ".join(js_parts)

def generate_js_sort_data(lines_data):
    """Generates JS object with center_x and sort_y per line for client-side re-sorting."""
    js_parts = []
    for i, line in enumerate(lines_data):
        cx = line.get('center_x', line['bbox'][0] + line['bbox'][2] / 2)
        sy = line.get('sort_y', line['bbox'][1] + line['bbox'][3] / 2)
        js_parts.append(f"'{i}': {{cx: {cx}, sy: {sy}}}")
    return ",\n            ".join(js_parts)

def generate_text_list(lines_data):
    result = ""
    for i, line in enumerate(lines_data):
        col = line.get('column', 0)
        result += f'''
        <div class="text-line col-{col}" data-id="{i}" data-column="{col}">
            <span class="line-num">{i+1}</span>
            <span class="status-badge" data-status="unreviewed" onclick="cycleStatus(this)">Unreviewed</span>
            <div class="line-content" contenteditable="true"><p>{html_module.escape(line['text'])}</p></div>
        </div>
        '''
    return result

def generate_overlay_boxes(lines_data):
    result = ""
    for i, line in enumerate(lines_data):
        x, y, w, h = line['bbox']
        col = line.get('column', 0)
        font_size = max(10, int(h * 0.6))

        result += f'''
        <div class="overlay-box col-{col}"
             style="left: {x}px; top: {y}px; width: {w}px; height: {h}px; font-size: {font_size}px; line-height: {h}px;"
             contenteditable="true" data-id="{i}" data-column="{col}">{html_module.escape(line['text'])}</div>
        '''
    return result

def main():
    parser = argparse.ArgumentParser(description="Generate HTML Annotation Interface")
    parser.add_argument("input_file", help="Path to JSON or XML transcript")
    parser.add_argument("output_html", help="Path to save HTML file")
    parser.add_argument("--image-path", help="Path to original image", required=True)
    parser.add_argument("--columns", type=int, default=None,
                        help="Number of columns in the document (auto-detect if not specified).")
    
    args = parser.parse_args()
    
    print(f"Loading transcription from {args.input_file}...")
    lines_data, _ = load_transcription(args.input_file, args.image_path)
    
    # Sort first!
    lines_data, column_info = sort_lines_by_column(lines_data, num_columns=args.columns)

    print(f"Generating interface for {len(lines_data)} lines...")
    generate_html(lines_data, args.image_path, args.output_html, title=Path(args.input_file).name, column_info=column_info)

if __name__ == "__main__":
    main()
