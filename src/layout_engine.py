import argparse
import json
import logging
import os
import platform
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Ensure project root is on sys.path so src.* sibling imports work when this
# file is run directly (python src/layout_engine.py) or via PyInstaller.
_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from src.geometry import (
    spanning_threshold as _spanning_threshold,
    merge_nearby_splits as _merge_nearby_splits,
    detect_splits_histogram as _detect_splits_histogram,
    detect_splits_center_x as _detect_splits_center_x,
)

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.tif', '.tiff']

# Colours cycle if more than 6 columns are detected.
COLUMN_COLORS = [
    (65, 105, 225),  # Royal Blue
    (34, 139, 34),   # Forest Green
    (220, 20, 60),   # Crimson
    (255, 140, 0),   # Dark Orange
    (148, 0, 211),   # Dark Violet
    (0, 139, 139),   # Dark Cyan
]


def resolve_font(preferred_names, size, bold=False):
    """Resolves a TrueType font across macOS, Linux, and Windows.

    Falls back to Pillow's built-in default with a warning.
    """
    candidates = []
    system = platform.system()

    for name in preferred_names:
        bold_suffix = " Bold" if bold else ""
        name_bold = name + bold_suffix

        if system == "Darwin":
            candidates.extend([
                f"/System/Library/Fonts/Supplemental/{name_bold}.ttf",
                f"/System/Library/Fonts/{name}.ttc",
                f"/Library/Fonts/{name_bold}.ttf",
            ])
        elif system == "Linux":
            candidates.extend([
                f"/usr/share/fonts/truetype/msttcorefonts/{name_bold}.ttf",
                f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
                f"/usr/share/fonts/TTF/{name_bold}.ttf",
                f"/usr/share/fonts/truetype/liberation/LiberationSerif-{'Bold' if bold else 'Regular'}.ttf",
            ])
        elif system == "Windows":
            windir = os.environ.get("WINDIR", r"C:\Windows")
            candidates.extend([
                os.path.join(windir, "Fonts", f"{name_bold}.ttf"),
                os.path.join(windir, "Fonts", f"{name}.ttf"),
            ])

    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except (IOError, OSError):
                continue

    logger.warning("No system font found for %s. Using Pillow default.", preferred_names)
    return ImageFont.load_default()


def parse_points(points_str):
    """Parses "x1,y1 x2,y2 ..." into a list of (x, y) int tuples."""
    if not points_str:
        return []
    points = []
    for pair in points_str.strip().split():
        try:
            x, y = map(int, pair.split(','))
            points.append((x, y))
        except ValueError:
            continue
    return points


def get_bounding_box(points):
    """Returns (min_x, min_y, max_x, max_y) from a list of points."""
    if not points:
        raise ValueError("get_bounding_box requires at least one point")
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def find_image(input_path, image_path=None):
    """Locates the source scan for a transcription file.

    Returns image_path if it exists, otherwise searches the sibling
    'images/' directory for a file matching the transcription's stem.
    Returns None if no image is found.
    """
    input_path = Path(input_path)

    if image_path and Path(image_path).exists():
        return Path(image_path)

    image_dir = input_path.parent.parent / "images"
    for ext in IMAGE_EXTENSIONS:
        candidate = image_dir / (input_path.stem + ext)
        if candidate.exists():
            return candidate

    return None


def _make_line(text, points, baseline_points):
    """Builds a normalised line dict from parsed geometry."""
    min_x, min_y, max_x, max_y = get_bounding_box(points)
    width = max_x - min_x
    height = max_y - min_y
    if baseline_points:
        sort_y = sum(p[1] for p in baseline_points) / len(baseline_points)
    else:
        sort_y = min_y + height / 2
    return {
        'text': text,
        'bbox': (min_x, min_y, width, height),
        'points': points,
        'baseline_points': baseline_points,
        'center_x': min_x + width / 2,
        'sort_y': sort_y,
    }


def _parse_reading_order(root, ns):
    """Returns ordered list of TextRegion IDs from the PAGE XML <ReadingOrder> element."""
    ro_elem = root.find('.//ns:ReadingOrder', ns)
    if ro_elem is None:
        return []
    refs = ro_elem.findall('.//ns:RegionRefIndexed', ns)
    if refs:
        return [r.get('regionRef') for r in sorted(refs, key=lambda r: int(r.get('index', 0)))]
    refs = ro_elem.findall('.//ns:RegionRef', ns)
    return [r.get('regionRef') for r in refs]


def _line_reading_index(text_line_elem):
    """Parses readingOrder index from Transkribus custom attribute.

    Handles the format: custom="readingOrder {index:3;} ..."
    Returns the integer index or None if absent.
    """
    m = re.search(r'readingOrder\s*\{\s*index\s*:\s*(\d+)', text_line_elem.get('custom', ''))
    return int(m.group(1)) if m else None


def _parse_page_xml_root(root) -> tuple[list, tuple[int, int]]:
    """Extract lines and canvas size from a parsed PAGE XML root element.

    Shared by load_transcription (file path) and parse_xml_string (raw text).
    Returns (lines_data, (width, height)).
    """
    # Namespaced PAGE XML (original NLI exports) → use the declared namespace.
    # Non-namespaced PAGE XML (seanc-has's own saved output) → empty namespace,
    # so the ns:* queries below still match. Defaulting to the PRIMA namespace
    # here silently broke re-parsing our saved files (0 regions/lines found).
    detected_ns = root.tag.split('}')[0].lstrip('{') if '}' in root.tag else ''
    ns = {'ns': detected_ns}

    page_el = root.find('.//ns:Page', ns) or root.find('Page')
    orig_w = int(page_el.get('imageWidth',  1680)) if page_el is not None else 1680
    orig_h = int(page_el.get('imageHeight', 2400)) if page_el is not None else 2400

    region_order = _parse_reading_order(root, ns)
    all_regions = root.findall('.//ns:TextRegion', ns)
    if region_order:
        region_map = {tr.get('id'): tr for tr in all_regions}
        ordered_regions = [region_map[rid] for rid in region_order if rid in region_map]
        seen = set(region_order)
        ordered_regions += [tr for tr in all_regions if tr.get('id') not in seen]
    else:
        ordered_regions = all_regions

    lines_data = []
    for text_region in ordered_regions:
        region_id = text_region.get('id') or f'tr_{len(lines_data)}'
        region_lines = []
        for text_line in text_region.findall('.//ns:TextLine', ns):
            coords_elem = text_line.find('ns:Coords', ns)
            baseline_elem = text_line.find('ns:Baseline', ns)
            text_equiv = text_line.find('ns:TextEquiv/ns:Unicode', ns)
            if coords_elem is None or text_equiv is None or not text_equiv.text:
                continue
            points = parse_points(coords_elem.get('points'))
            if len(points) < 2:
                logger.warning(
                    "Skipping line in region %s: needs >=2 points, got %d",
                    region_id, len(points),
                )
                continue
            baseline_points = (
                parse_points(baseline_elem.get('points'))
                if baseline_elem is not None else []
            )
            line_dict = _make_line(text_equiv.text, points, baseline_points)
            line_dict['_ro_index'] = _line_reading_index(text_line)
            line_dict['_region_id'] = region_id
            region_lines.append(line_dict)

        if any(l['_ro_index'] is not None for l in region_lines):
            region_lines.sort(
                key=lambda l: l['_ro_index'] if l['_ro_index'] is not None else 9999
            )
        lines_data.extend(region_lines)

    return lines_data, (orig_w, orig_h)


def parse_xml_string(xml_text: str) -> tuple[list, tuple[int, int]]:
    """Parse a PAGE XML string directly — used by the PyWebView API.

    Returns (lines_data, (width, height)) without needing a temp file or image.
    Raises ValueError with a readable message on malformed XML.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed PAGE XML: {exc}") from exc
    return _parse_page_xml_root(root)


def load_transcription(input_path, image_path=None):
    """Loads a PAGE XML or Transkribus JSON transcription.

    Returns:
        lines_data: list of line dicts with 'text', 'bbox', 'center_x', 'sort_y'
        canvas_size: (width, height) taken from the source image or inferred
    """
    input_path = Path(input_path)
    lines_data = []
    xml_canvas = None

    if input_path.suffix.lower() == '.xml':
        tree = ET.parse(input_path)
        root = tree.getroot()
        lines_data, xml_canvas = _parse_page_xml_root(root)

    else:
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if isinstance(data, list):
            data = data[0] if data else {}

        for region in data.get('regions', []):
            for line in region.get('lines', []):
                points = parse_points(line.get('coords', {}).get('points', ''))
                if len(points) < 2:
                    logger.warning(
                        "Skipping JSON line: needs >=2 points, got %d", len(points),
                    )
                    continue
                baseline_points = parse_points(line.get('baseline', {}).get('points', ''))
                lines_data.append(_make_line(line.get('text', ''), points, baseline_points))

    resolved_image = find_image(input_path, image_path)

    # The coordinate space is the XML's <Page imageWidth/imageHeight>, NOT the
    # scan's pixel size — transcription may have been done on a downscaled copy
    # (e.g. NLI Keane: coords live in a ~1104-wide space while the scan is
    # ~6063px). Adopting the scan's dimensions rescales every width-relative
    # threshold against the wrong reference and collapses the boxes into the
    # top-left corner. Mirrors the browser build (seanc-has.html).
    if xml_canvas and all(xml_canvas):
        canvas_size = xml_canvas
        logger.info("Canvas size from XML coordinate space: %s", canvas_size)
    elif resolved_image:
        try:
            with Image.open(resolved_image) as img:
                canvas_size = img.size
                logger.info("Canvas size from image: %s %s", resolved_image, canvas_size)
        except Exception as e:
            logger.warning("Could not read image dimensions from %s: %s", resolved_image, e)
            canvas_size = _infer_canvas_size(lines_data)
    else:
        logger.warning("No source image found. Using inferred/A4 canvas size.")
        canvas_size = _infer_canvas_size(lines_data)

    return lines_data, canvas_size


def _infer_canvas_size(lines_data):
    """Falls back to A4 resolution or bounding-box extents, whichever is larger."""
    if not lines_data:
        return (2480, 3508)
    max_x = max(l['bbox'][0] + l['bbox'][2] for l in lines_data)
    max_y = max(l['bbox'][1] + l['bbox'][3] for l in lines_data)
    return (max(2480, max_x + 100), max(3508, max_y + 100))


def _infer_splits_from_columns(ordered_lines: list) -> list:
    """Infer column split x-coordinates from already-assigned 'column' labels."""
    cols: dict = {}
    for item in ordered_lines:
        cols.setdefault(item.get('column', 0), []).append(item)
    if len(cols) <= 1:
        return []
    sorted_ids = sorted(cols.keys())
    splits = []
    for i in range(len(sorted_ids) - 1):
        left_col  = sorted_ids[i]
        right_col = sorted_ids[i + 1]
        right_edge = max(item['bbox'][0] + item['bbox'][2] for item in cols[left_col])
        left_edge  = min(item['bbox'][0] for item in cols[right_col])
        splits.append((right_edge + left_edge) / 2)
    return splits


def sort_lines_by_column(lines_data, num_columns=None, strategy='histogram', image_path=None):
    """Sorts lines into column-aware reading order (left-to-right columns, top-down within each).

    Uses bounding-box centre-X for column assignment and baseline Y for vertical ordering.

    Args:
        lines_data:  list of line dicts produced by load_transcription.
        num_columns: explicit column count; auto-detected if None.
        strategy:    column detection algorithm —
                       'histogram'    (default) bounding-box coverage histogram
                       'center_x'     legacy center-X gap sort
                       'projection'   pixel projection profile (requires image_path + scipy)
                       'overlap_ratio' pairwise overlap comparator; no split points
        image_path:  path to source scan; required only for 'projection' strategy.

    Returns:
        (sorted_lines, column_info) — sorted_lines is a new list; input dicts are
        annotated in-place with 'column' and 'reading_order' keys.
    """
    if not lines_data:
        return [], {
            'num_columns': 1, 'auto_detected': True,
            'split_points': [], 'page_min_x': 0, 'page_width': 0,
        }

    # Backfill derived fields for items that may have been constructed externally.
    for item in lines_data:
        if 'center_x' not in item:
            x, y, w, h = item['bbox']
            item['center_x'] = x + w / 2
        if 'sort_y' not in item:
            x, y, w, h = item['bbox']
            item['sort_y'] = y + h / 2

    all_min_x = min(item['bbox'][0] for item in lines_data)
    all_max_x = max(item['bbox'][0] + item['bbox'][2] for item in lines_data)
    page_width = all_max_x - all_min_x

    # overlap_ratio strategy: sort by geometric relation, column labels from histogram.
    if num_columns is None and strategy == 'overlap_ratio':
        from src.column_strategies import overlap_ratio_sort
        final_order = overlap_ratio_sort(lines_data)
        split_points = _infer_splits_from_columns(final_order)
        num_cols = max((item.get('column', 0) for item in final_order), default=0) + 1
        for i, item in enumerate(final_order, 1):
            item['reading_order'] = i
        return final_order, {
            'num_columns': num_cols,
            'auto_detected': True,
            'split_points': split_points,
            'page_min_x': all_min_x,
            'page_width': page_width,
        }

    # Determine split points via the chosen strategy.
    if num_columns == 1:
        # Explicit single-column: no splits regardless of strategy.
        split_points = []
    elif num_columns and num_columns > 1:
        col_width = page_width / num_columns
        split_points = [all_min_x + col_width * (i + 1) for i in range(num_columns - 1)]
    elif strategy == 'projection':
        try:
            from src.column_strategies import detect_splits_projection
            split_points = (
                detect_splits_projection(image_path, page_width)
                if image_path else _detect_split_points(lines_data, page_width)
            )
        except (ImportError, Exception) as exc:
            logger.warning("projection strategy failed (%s); falling back to histogram", exc)
            split_points = _detect_split_points(lines_data, page_width)
    elif strategy == 'center_x':
        split_points = _detect_split_points_center_x(lines_data, page_width)
    else:  # 'histogram' (default)
        split_points = _detect_split_points(lines_data, page_width)

    # Separate full-width spanning lines (titles/headings) from column content.
    if split_points:
        span_threshold = _spanning_threshold(lines_data, page_width)
        spanning = [item for item in lines_data if item['bbox'][2] >= span_threshold]
        narrow   = [item for item in lines_data if item['bbox'][2] <  span_threshold]
    else:
        spanning = []
        narrow   = lines_data

    columns = [[] for _ in range(len(split_points) + 1)]
    for item in narrow:
        col = len(split_points)  # default: last column
        for i, split in enumerate(split_points):
            if item['center_x'] < split:
                col = i
                break
        item['column'] = col
        columns[col].append(item)

    # Sort within each column by y, then flatten into reading order.
    narrow_ordered = []
    for col in columns:
        for item in sorted(col, key=lambda item: item['sort_y']):
            narrow_ordered.append(item)

    # Merge spanning lines back in at their correct vertical position.
    for item in spanning:
        item['column'] = -1
    spanning_sorted = sorted(spanning, key=lambda item: item['sort_y'])

    final_order = []
    si = 0
    for item in narrow_ordered:
        while si < len(spanning_sorted) and spanning_sorted[si]['sort_y'] < item['sort_y']:
            final_order.append(spanning_sorted[si])
            si += 1
        final_order.append(item)
    final_order.extend(spanning_sorted[si:])

    reading_order = 1
    for item in final_order:
        item['reading_order'] = reading_order
        reading_order += 1

    return final_order, {
        'num_columns': len(split_points) + 1,
        'auto_detected': num_columns is None,
        'split_points': split_points,
        'page_min_x': all_min_x,
        'page_width': page_width,
    }


def _detect_split_points(lines_data, page_width):
    """Histogram column split detection — delegates to src.geometry."""
    return _detect_splits_histogram(lines_data, page_width)


def _detect_split_points_center_x(lines_data, page_width):
    """Center-X gap split detection — delegates to src.geometry."""
    return _detect_splits_center_x(lines_data, page_width)


def draw_boxes_on_image(image, lines_data, show_numbers=True):
    """Draws column-colour-coded bounding boxes onto image. Modifies in-place."""
    draw = ImageDraw.Draw(image)
    label_font = resolve_font(["Arial", "Helvetica", "DejaVuSans"], 20, bold=True)

    for item in lines_data:
        x, y, w, h = item['bbox']
        color = COLUMN_COLORS[item.get('column', 0) % len(COLUMN_COLORS)]
        reading_order = item.get('reading_order', 0)

        draw.rectangle([x, y, x + w, y + h], outline=color, width=3)

        if show_numbers and reading_order > 0:
            badge_size = 24
            badge_x, badge_y = x - 5, y - 5
            draw.ellipse(
                [badge_x, badge_y, badge_x + badge_size, badge_y + badge_size],
                fill=color, outline='white', width=2,
            )
            draw.text(
                (badge_x + 6, badge_y + 2), str(reading_order),
                fill='white', font=label_font,
            )


def draw_layout(lines_data, canvas_size, output_path, show_boxes=False):
    """Renders transcription text onto a white canvas at original coordinates."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    image = Image.new('RGB', canvas_size, 'white')
    draw = ImageDraw.Draw(image)
    font = resolve_font(["Times New Roman", "Times", "LiberationSerif"], 32)

    for item in lines_data:
        x, y, w, h = item['bbox']
        if not item['text'].strip():
            draw.rectangle([x, y, x + w, y + h], outline="gray", width=2)
            continue
        draw.text((x, y), item['text'], fill="black", font=font)

    if show_boxes:
        draw_boxes_on_image(image, lines_data, show_numbers=True)

    image.save(output_path)
    logger.info("Layout saved to %s", output_path)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(
        description="Reconstruct document layout from a PAGE XML or JSON transcription."
    )
    parser.add_argument("input_file", help="Path to the input XML or JSON file.")
    parser.add_argument("output_image", help="Path to save the output image.")
    parser.add_argument("--export-text", default=None, help="Path to save reordered plain text.")
    parser.add_argument("--image-path", default=None, help="Path to the source scan image.")
    parser.add_argument(
        "--show-boxes", action="store_true",
        help="Overlay colour-coded bounding boxes on the source scan.",
    )
    parser.add_argument(
        "--columns", type=int, default=None,
        help="Number of columns (auto-detected if not specified).",
    )
    args = parser.parse_args()

    lines_data, canvas_size = load_transcription(args.input_file, args.image_path)
    lines_data, _ = sort_lines_by_column(lines_data, num_columns=args.columns)

    if args.show_boxes:
        source_image = find_image(args.input_file, args.image_path)
        if source_image:
            overlay = Image.open(source_image).convert('RGB')
            draw_boxes_on_image(overlay, lines_data, show_numbers=True)
            overlay_path = Path(args.output_image)
            overlay_path = overlay_path.parent / f"{overlay_path.stem}_input_boxes{overlay_path.suffix}"
            overlay_path.parent.mkdir(parents=True, exist_ok=True)
            overlay.save(overlay_path)
            logger.info("Box overlay saved to %s", overlay_path)

    draw_layout(lines_data, canvas_size, args.output_image, show_boxes=args.show_boxes)

    if args.export_text:
        Path(args.export_text).parent.mkdir(parents=True, exist_ok=True)
        with open(args.export_text, 'w', encoding='utf-8') as f:
            for line in lines_data:
                f.write(line['text'] + "\n")


if __name__ == "__main__":
    main()
