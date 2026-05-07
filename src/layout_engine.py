import argparse
import json
import logging
import os
import platform
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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


def load_transcription(input_path, image_path=None):
    """Loads a PAGE XML or Transkribus JSON transcription.

    Returns:
        lines_data: list of line dicts with 'text', 'bbox', 'center_x', 'sort_y'
        canvas_size: (width, height) taken from the source image or inferred
    """
    input_path = Path(input_path)
    lines_data = []

    if input_path.suffix.lower() == '.xml':
        tree = ET.parse(input_path)
        root = tree.getroot()
        ns = {'ns': 'http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15'}

        for text_line in root.findall('.//ns:TextLine', ns):
            coords_elem = text_line.find('ns:Coords', ns)
            baseline_elem = text_line.find('ns:Baseline', ns)
            text_equiv = text_line.find('ns:TextEquiv/ns:Unicode', ns)

            if coords_elem is None or text_equiv is None or not text_equiv.text:
                continue

            points = parse_points(coords_elem.get('points'))
            if not points:
                continue

            baseline_points = (
                parse_points(baseline_elem.get('points'))
                if baseline_elem is not None else []
            )
            lines_data.append(_make_line(text_equiv.text, points, baseline_points))

    else:
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if isinstance(data, list):
            data = data[0] if data else {}

        for region in data.get('regions', []):
            for line in region.get('lines', []):
                points = parse_points(line.get('coords', {}).get('points', ''))
                if not points:
                    continue
                baseline_points = parse_points(line.get('baseline', {}).get('points', ''))
                lines_data.append(_make_line(line.get('text', ''), points, baseline_points))

    resolved_image = find_image(input_path, image_path)

    if resolved_image:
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


def sort_lines_by_column(lines_data, num_columns=None):
    """Sorts lines into column-aware reading order (left-to-right columns, top-down within each).

    Uses bounding-box centre-X for column assignment and baseline Y for vertical ordering.

    Args:
        lines_data: list of line dicts produced by load_transcription.
        num_columns: explicit column count; auto-detected via gap analysis if None.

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

    if num_columns and num_columns > 1:
        col_width = page_width / num_columns
        split_points = [all_min_x + col_width * (i + 1) for i in range(num_columns - 1)]
    else:
        split_points = _detect_split_points(lines_data, page_width)

    columns = [[] for _ in range(len(split_points) + 1)]
    for item in lines_data:
        col = len(split_points)  # default: last column
        for i, split in enumerate(split_points):
            if item['center_x'] < split:
                col = i
                break
        item['column'] = col
        columns[col].append(item)

    final_order = []
    reading_order = 1
    for col in columns:
        for item in sorted(col, key=lambda item: item['sort_y']):
            item['reading_order'] = reading_order
            reading_order += 1
            final_order.append(item)

    return final_order, {
        'num_columns': len(split_points) + 1,
        'auto_detected': num_columns is None,
        'split_points': split_points,
        'page_min_x': all_min_x,
        'page_width': page_width,
    }


def _detect_split_points(lines_data, page_width):
    """Auto-detects column split points from bounding-box centre-X gaps."""
    # Exclude full-width spans (headers/footers) and very short noise.
    max_narrow_width = page_width * 0.6
    narrow = [
        item for item in lines_data
        if item['bbox'][2] < max_narrow_width and len(item['text'].strip()) >= 3
    ]
    if not narrow:
        narrow = [item for item in lines_data if item['text'].strip()]
    if not narrow:
        narrow = lines_data

    sorted_by_x = sorted(narrow, key=lambda item: item['center_x'])
    gap_threshold = max(100, page_width * 0.05)
    splits = []

    for i in range(1, len(sorted_by_x)):
        prev, curr = sorted_by_x[i - 1], sorted_by_x[i]
        if curr['center_x'] - prev['center_x'] > gap_threshold:
            splits.append((prev['center_x'] + curr['center_x']) / 2)

    # Discard splits that more than 25% of lines straddle — those are within a column.
    straddle_zone = page_width * 0.10
    n = len(narrow)
    splits = [
        s for s in splits
        if sum(1 for item in narrow if abs(item['center_x'] - s) < straddle_zone) < n * 0.25
    ]

    # Merge splits within 15% of page width of each other.
    if len(splits) > 1:
        merge_threshold = page_width * 0.15
        merged = [splits[0]]
        for s in splits[1:]:
            if s - merged[-1] < merge_threshold:
                merged[-1] = (merged[-1] + s) / 2
            else:
                merged.append(s)
        splits = merged

    return splits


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
