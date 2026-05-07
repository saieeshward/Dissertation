import argparse
import glob
import os
from pathlib import Path
from typing import Optional

from layout_engine import draw_layout, load_transcription, sort_lines_by_column


def find_source_image(transcription_path: str) -> Optional[str]:
    """Finds the corresponding image for a transcription file.

    Looks in a sibling 'images/' directory relative to the transcription file's
    parent (e.g. json/ or transcript/ → ../images/).
    """
    parent_dir = os.path.dirname(os.path.dirname(transcription_path))
    images_dir = os.path.join(parent_dir, "images")
    stem = Path(transcription_path).stem

    for ext in [".jpg", ".jpeg", ".png", ".tif", ".tiff"]:
        candidate = os.path.join(images_dir, stem + ext)
        if os.path.exists(candidate):
            return candidate

    return None


def process_all(root_dir: str, output_dir: str) -> None:
    """Processes all JSON and XML transcription files found under root_dir."""
    img_out_dir = os.path.join(output_dir, "images")
    txt_out_dir = os.path.join(output_dir, "text")

    os.makedirs(img_out_dir, exist_ok=True)
    os.makedirs(txt_out_dir, exist_ok=True)

    json_files = glob.glob(os.path.join(root_dir, "**/*.json"), recursive=True)
    xml_files = glob.glob(os.path.join(root_dir, "**/*.xml"), recursive=True)

    all_files = [
        f for f in json_files + xml_files
        if "vrti_mvp_outputs.json" not in f
    ]

    processed = 0
    for i, file_path in enumerate(all_files, start=1):
        name_stem = Path(file_path).stem
        img_path = os.path.join(img_out_dir, f"{name_stem}.png")
        txt_path = os.path.join(txt_out_dir, f"{name_stem}.txt")

        source_image = find_source_image(file_path)

        print(f"[{i}/{len(all_files)}] {os.path.basename(file_path)}")
        if source_image:
            print(f"    image: {source_image}")
        else:
            print("    no source image found, using default sizing")

        try:
            lines_data, canvas_size = load_transcription(file_path, source_image)
            lines_data, _ = sort_lines_by_column(lines_data)
            draw_layout(lines_data, canvas_size, img_path)

            with open(txt_path, "w", encoding="utf-8") as f:
                for line in lines_data:
                    f.write(line["text"] + "\n")

            processed += 1
        except Exception as e:
            print(f"    ERROR: {e}")

    print(f"\nDone. Processed {processed}/{len(all_files)} files.")
    print(f"Images → {img_out_dir}")
    print(f"Text   → {txt_out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Batch-process all transcription files under a directory."
    )
    parser.add_argument(
        "--root", default=".", help="Root directory to search for transcription files."
    )
    parser.add_argument(
        "--output", default="batch_output", help="Directory for output images and text."
    )
    args = parser.parse_args()

    process_all(args.root, args.output)
