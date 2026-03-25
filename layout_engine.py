import json
import os
import platform
from PIL import Image, ImageDraw, ImageFont
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET


def resolve_font(preferred_names, size, bold=False):
    """
    Resolves a TrueType font across macOS, Linux, and Windows.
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

    print(f"Warning: No system font found for {preferred_names}. Using Pillow default.")
    return ImageFont.load_default()

def parse_points(points_str):
    """
    Parses a string of coordinates "x1,y1 x2,y2 ..." into a list of tuples [(x1, y1), (x2, y2), ...].
    """
    points = []
    if not points_str:
        return points
    
    pairs = points_str.strip().split(' ')
    for pair in pairs:
        try:
            x, y = map(int, pair.split(','))
            points.append((x, y))
        except ValueError:
            continue
    return points

def get_bounding_box(points):
    """
    Calculates the bounding box (min_x, min_y, max_x, max_y) from a list of points.
    """
    if not points:
        return 0, 0, 0, 0
    
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)

def load_transcription(input_path, image_path=None):
    """
    Loads transcription from JSON or XML and extracts text lines with bounding boxes.
    Returns:
        lines_data: List of dicts {'text': str, 'bbox': (x, y, w, h), 'points': list}
        canvas_size: (width, height) inferred from max coordinates
    """
    lines_data = []
    max_x, max_y = 0, 0
    
    if input_path.endswith('.xml'):
        # Parse XML (PAGE format)
        tree = ET.parse(input_path)
        root = tree.getroot()
        # Namespace handling
        ns = {'ns': 'http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15'}
        
        # Find all TextLines
        # Note: Some XMLs might not use namespace if not strictly defined, but usually they do.
        # Let's try finding with and without namespace or use wildcard.
        # A robust way is to iterate all elements and check tag name.
        
        for text_line in root.findall('.//ns:TextLine', ns):
            coords_elem = text_line.find('ns:Coords', ns)
            baseline_elem = text_line.find('ns:Baseline', ns)
            text_equiv = text_line.find('ns:TextEquiv/ns:Unicode', ns)
            
            if coords_elem is not None and text_equiv is not None and text_equiv.text:
                points_str = coords_elem.get('points')
                text = text_equiv.text
                
                points = parse_points(points_str)
                if not points:
                    continue
                
                # Extract Baseline if available
                baseline_points = []
                if baseline_elem is not None:
                    baseline_str = baseline_elem.get('points')
                    baseline_points = parse_points(baseline_str)
                    
                min_x, min_y, max_x_line, max_y_line = get_bounding_box(points)
                
                max_x = max(max_x, max_x_line)
                max_y = max(max_y, max_y_line)
                
                width = max_x_line - min_x
                height = max_y_line - min_y
                
                # Calculate Baseline Y Average for sorting (Hybrid approach)
                if baseline_points:
                    avg_baseline_y = sum(p[1] for p in baseline_points) / len(baseline_points)
                else:
                    # Fallback to center Y or bottom Y of bbox
                    avg_baseline_y = min_y + height / 2

                lines_data.append({
                    'text': text,
                    'bbox': (min_x, min_y, width, height),
                    'points': points,
                    'baseline_points': baseline_points,
                    'center_x': min_x + width / 2, # Pre-calculate for column detection
                    'sort_y': avg_baseline_y      # Pre-calculate for reading order
                })
                
    else:
        # Parse JSON
        with open(input_path, 'r') as f:
            data = json.load(f)
        
        # Handle both single object and list of objects (though sample showed single object in list?)
        # Sample: {"text": "...", "regions": [...]} 
        # But vrti_mvp_outputs.json showed a list. The sample file sp063...json was a single dict.
        # We will assume the structure of the sample file we viewed: sp063-313-000_0004_1.json
        
        if isinstance(data, list):
            # If it's a list, maybe take the first one or handle differently. 
            # For now, let's assume the detailed JSON is a single dict as seen in step 25.
            if len(data) > 0:
                data = data[0] # simplistic fallback
                
        regions = data.get('regions', [])
        for region in regions:
            lines = region.get('lines', [])
            for line in lines:
                text = line.get('text', '')
                coords_str = line.get('coords', {}).get('points', '')
                baseline_str = line.get('baseline', {}).get('points', '')
                
                points = parse_points(coords_str)
                
                if not points:
                    continue
                    
                min_x, min_y, max_x_line, max_y_line = get_bounding_box(points)
                
                # Parse Baseline
                baseline_points = parse_points(baseline_str)
                
                # Update global max dimensions
                max_x = max(max_x, max_x_line)
                max_y = max(max_y, max_y_line)
                
                width = max_x_line - min_x
                height = max_y_line - min_y
                
                # Calculate Baseline Y Average
                if baseline_points:
                    avg_baseline_y = sum(p[1] for p in baseline_points) / len(baseline_points)
                else:
                    avg_baseline_y = min_y + height / 2
                
                lines_data.append({
                    'text': text,
                    'bbox': (min_x, min_y, width, height),
                    'points': points,
                    'baseline_points': baseline_points,
                    'center_x': min_x + width / 2,
                    'sort_y': avg_baseline_y
                })
            
    # Determine canvas size
    found_image_path = None
    
    if image_path and os.path.exists(image_path):
        found_image_path = image_path
    else:
        # Try to find the corresponding image automatically if not provided
        input_path_obj = Path(input_path)
        # Assumption: structure is .../json/filename.json and .../images/filename.jpg
        # OR .../transcript/filename.xml and .../images/filename.jpg
        
        # Go up one level from 'json'/'transcript' dir to parent, then 'images'
        image_dir = input_path_obj.parent.parent / "images"
        image_stem = input_path_obj.stem
        
        # Look for common image extensions
        for ext in ['.jpg', '.jpeg', '.png', '.tif', '.tiff']:
            potential_path = image_dir / (image_stem + ext)
            if potential_path.exists():
                found_image_path = potential_path
                break
            
    if found_image_path:
        try:
            with Image.open(found_image_path) as img:
                canvas_size = img.size
                print(f"Using dimensions from image: {found_image_path} {canvas_size}")
        except Exception as e:
            print(f"Warning: Could not read image dimensions from {found_image_path}: {e}")
            # Fallback to A4 or max coords
            canvas_size = (max(2480, max_x + 100), max(3508, max_y + 100))
    else:
        print(f"Warning: No source image found. Using inferred/A4 size.")
        # Fallback
        canvas_size = (max(2480, max_x + 100), max(3508, max_y + 100))
    
    return lines_data, canvas_size

def sort_lines_by_column(lines_data, num_columns=None):
    """
    Sorts lines based on a column-aware reading order (Top-Down per Column, Left-to-Right).
    Hybrid Approach: Uses BBox for columns, Baseline (sort_y) for vertical order.

    Args:
        lines_data: List of dicts with 'text', 'bbox', 'center_x', 'sort_y' etc.
        num_columns: If provided, divide the page into this many equal-width columns.
                     If None, auto-detect columns using gap analysis.
    """
    if not lines_data:
        return [], {'num_columns': 1, 'auto_detected': True, 'split_points': [], 'page_min_x': 0, 'page_width': 0}
        
    # Calculate sort_y / center_x if not already present (legacy support)
    for item in lines_data:
        if 'center_x' not in item:
            x, y, w, h = item['bbox']
            item['center_x'] = x + w / 2
        
        if 'sort_y' not in item:
             # Default fallback if sort_y wasn't calculated in load
             x, y, w, h = item['bbox']
             item['sort_y'] = y + h / 2

    # Determine page X extent from all lines
    all_min_x = min(item['bbox'][0] for item in lines_data)
    all_max_x = max(item['bbox'][0] + item['bbox'][2] for item in lines_data)
    page_width = all_max_x - all_min_x

    if num_columns and num_columns > 1:
        # --- Explicit column count: divide into equal-width zones ---
        col_width = page_width / num_columns
        split_points = [all_min_x + col_width * (i + 1) for i in range(num_columns - 1)]
    else:
        # --- Auto-detect columns using improved gap analysis ---
        # Filter noise: require text >= 3 chars AND width < 60% of page width
        # (excludes full-width headers but keeps column-width lines)
        max_narrow_width = page_width * 0.6
        narrow_lines = [item for item in lines_data 
                        if item['bbox'][2] < max_narrow_width and len(item['text'].strip()) >= 3]
        
        if not narrow_lines:
            narrow_lines = [item for item in lines_data if item['text'].strip()]
        if not narrow_lines:
            narrow_lines = lines_data

        # Sort narrow lines by center X to find gaps
        sorted_by_x = sorted(narrow_lines, key=lambda i: i['center_x'])
        
        # Proportional gap threshold: 5% of page width (min 100px)
        gap_threshold = max(100, page_width * 0.05)
        split_points = []
        
        for i in range(1, len(sorted_by_x)):
            prev = sorted_by_x[i-1]
            curr = sorted_by_x[i]
            
            diff = curr['center_x'] - prev['center_x']
            if diff > gap_threshold:
                split_point = (prev['center_x'] + curr['center_x']) / 2
                split_points.append(split_point)
                
        # Validate split points: count how many narrow lines are truly
        # centered on the split (not just overlapping). A line "straddles"
        # a split if its center_x is within 10% of page width from the split.
        valid_split_points = []
        narrow_count = len(narrow_lines)
        straddle_zone = page_width * 0.10
        
        for split in split_points:
            straddling = 0
            for item in narrow_lines:
                if abs(item['center_x'] - split) < straddle_zone:
                    straddling += 1
            
            # If more than 25% of narrow lines are truly centered on the split,
            # it's not a column boundary (it's within a column)
            if narrow_count > 0 and straddling < (narrow_count * 0.25):
                valid_split_points.append(split)
                
        split_points = valid_split_points
        
        # Merge nearby split points: if multiple splits are within 15% of page
        # width of each other, merge them into one at their midpoint
        if len(split_points) > 1:
            merge_threshold = page_width * 0.15
            merged = [split_points[0]]
            for sp in split_points[1:]:
                if sp - merged[-1] < merge_threshold:
                    # Merge: replace last with average
                    merged[-1] = (merged[-1] + sp) / 2
                else:
                    merged.append(sp)
            split_points = merged
            
    # Bucket ALL lines into columns based on split points
    columns = [[] for _ in range(len(split_points) + 1)]
    
    for item in lines_data:
        cx = item['center_x']
        placed = False
        for i, split in enumerate(split_points):
            if cx < split:
                item['column'] = i
                columns[i].append(item)
                placed = True
                break
        if not placed:
            item['column'] = len(split_points)
            columns[-1].append(item)
            
    # Sort each column by sort_y (Baseline Y) and assign reading order
    final_order = []
    reading_order = 1
    for col in columns:
        col_sorted = sorted(col, key=lambda i: i['sort_y'])
        for item in col_sorted:
            item['reading_order'] = reading_order
            reading_order += 1
        final_order.extend(col_sorted)

    detected_columns = len(split_points) + 1
    column_info = {
        'num_columns': detected_columns,
        'auto_detected': num_columns is None,
        'split_points': split_points,
        'page_min_x': all_min_x,
        'page_width': page_width,
    }

    return final_order, column_info

# Color palette for columns (up to 6 columns supported)
COLUMN_COLORS = [
    (65, 105, 225),   # Royal Blue
    (34, 139, 34),    # Forest Green
    (220, 20, 60),    # Crimson
    (255, 140, 0),    # Dark Orange
    (148, 0, 211),    # Dark Violet
    (0, 139, 139),    # Dark Cyan
]

def draw_boxes_on_image(image, lines_data, show_numbers=True):
    """
    Draws bounding boxes on an image, color-coded by column with optional reading order numbers.
    Modifies the image in-place.
    """
    draw = ImageDraw.Draw(image)
    
    label_font = resolve_font(["Arial", "Helvetica", "DejaVuSans"], 20, bold=True)
    
    for item in lines_data:
        x, y, w, h = item['bbox']
        column = item.get('column', 0)
        reading_order = item.get('reading_order', 0)
        
        # Get color for this column
        color = COLUMN_COLORS[column % len(COLUMN_COLORS)]
        
        # Draw rectangle with semi-transparency effect (thicker border)
        draw.rectangle([x, y, x + w, y + h], outline=color, width=3)
        
        # Draw reading order number in a small badge
        if show_numbers and reading_order > 0:
            badge_size = 24
            badge_x = x - 5
            badge_y = y - 5
            # Draw badge background
            draw.ellipse([badge_x, badge_y, badge_x + badge_size, badge_y + badge_size], 
                        fill=color, outline='white', width=2)
            # Draw number
            text = str(reading_order)
            draw.text((badge_x + 6, badge_y + 2), text, fill='white', font=label_font)
    
    return image

def draw_layout(lines_data, canvas_size, output_path, show_boxes=False):
    """
    Draws the text onto a white canvas based on the bounding boxes.
    """
    image = Image.new('RGB', canvas_size, 'white')
    draw = ImageDraw.Draw(image)
    
    FIXED_FONT_SIZE = 32
    font = resolve_font(["Times New Roman", "Times", "LiberationSerif"], FIXED_FONT_SIZE)
    
    for item in lines_data:
        text = item['text']
        x, y, w, h = item['bbox']
        
        # Handle non-text / empty regions (Logos/Graphics)
        if not text.strip():
            # Draw a placeholder box
            draw.rectangle([x, y, x+w, y+h], outline="gray", width=2)
            # Optional: Label it
            # draw.text((x, y), "[Graphic]", fill="gray", font=font)
            continue
            
        draw.text((x, y), text, fill="black", font=font)
    
    # Optionally draw bounding boxes on output
    if show_boxes:
        draw_boxes_on_image(image, lines_data, show_numbers=True)
        
    image.save(output_path)
    print(f"Layout reconstructed and saved to {output_path}")

def main():
    parser = argparse.ArgumentParser(description="Reconstruct document layout from transcription JSON.")
    parser.add_argument("input_json", help="Path to the input JSON file.")
    parser.add_argument("output_image", help="Path to save the output image.")
    parser.add_argument("--export-text", help="Path to save the reordered text.", default=None)
    parser.add_argument("--image-path", help="Path to the source image for dimensions.", default=None)
    parser.add_argument("--show-boxes", action="store_true", 
                        help="Draw bounding boxes color-coded by column with reading order numbers.")
    parser.add_argument("--columns", type=int, default=None,
                        help="Number of columns in the document (auto-detect if not specified).")
    
    args = parser.parse_args()
    
    # Store found image path for overlay
    found_image_path = args.image_path
    
    lines_data, canvas_size = load_transcription(args.input_json, args.image_path)
    
    # Apply column-aware sorting
    lines_data, _column_info = sort_lines_by_column(lines_data, num_columns=args.columns)
    
    # If show_boxes is enabled and we have a source image, create input overlay
    if args.show_boxes:
        # Try to find the source image if not explicitly provided
        if not found_image_path or not os.path.exists(found_image_path):
            input_path_obj = Path(args.input_json)
            image_dir = input_path_obj.parent.parent / "images"
            image_stem = input_path_obj.stem
            for ext in ['.jpg', '.jpeg', '.png', '.tif', '.tiff']:
                potential_path = image_dir / (image_stem + ext)
                if potential_path.exists():
                    found_image_path = str(potential_path)
                    break
        
        if found_image_path and os.path.exists(found_image_path):
            # Create input image with boxes overlay
            input_overlay = Image.open(found_image_path).convert('RGB')
            draw_boxes_on_image(input_overlay, lines_data, show_numbers=True)
            
            # Save alongside output with _input_boxes suffix
            output_path = Path(args.output_image)
            input_overlay_path = output_path.parent / f"{output_path.stem}_input_boxes{output_path.suffix}"
            input_overlay.save(input_overlay_path)
            print(f"Input image with boxes saved to {input_overlay_path}")
    
    draw_layout(lines_data, canvas_size, args.output_image, show_boxes=args.show_boxes)
    
    if args.export_text:
        with open(args.export_text, 'w') as f:
            for line in lines_data:
                f.write(line['text'] + "\n")

if __name__ == "__main__":
    main()

