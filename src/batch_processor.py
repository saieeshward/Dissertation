import argparse
import glob
import logging
import os
from pathlib import Path

from layout_engine import draw_layout, find_image, load_transcription, sort_lines_by_column

logger = logging.getLogger(__name__)


def process_all(root_dir: str, output_dir: str) -> None:
    """Processes all XML and JSON transcription files found under root_dir.

    Output images and text files are written into per-document subdirectories
    of output_dir to avoid name collisions across datasets.
    """
    json_files = glob.glob(os.path.join(root_dir, "**/*.json"), recursive=True)
    xml_files = glob.glob(os.path.join(root_dir, "**/*.xml"), recursive=True)
    all_files = sorted(json_files + xml_files)

    processed = 0
    for i, file_path in enumerate(all_files, start=1):
        path = Path(file_path)
        # Use the document folder name (parent of transcript/json dir) as a
        # namespace to prevent collisions when the same filename appears in
        # multiple datasets.
        collection = path.parent.parent.name
        img_out = Path(output_dir) / "images" / collection / (path.stem + ".png")
        txt_out = Path(output_dir) / "text" / collection / (path.stem + ".txt")

        source_image = find_image(file_path)

        logger.info("[%d/%d] %s/%s", i, len(all_files), collection, path.name)
        if not source_image:
            logger.warning("  no source image found, using default sizing")

        try:
            img_out.parent.mkdir(parents=True, exist_ok=True)
            txt_out.parent.mkdir(parents=True, exist_ok=True)

            lines_data, canvas_size = load_transcription(file_path, source_image)
            lines_data, _ = sort_lines_by_column(lines_data)
            draw_layout(lines_data, canvas_size, img_out)

            with open(txt_out, "w", encoding="utf-8") as f:
                for line in lines_data:
                    f.write(line["text"] + "\n")

            processed += 1
        except Exception as e:
            logger.error("  failed: %s", e)

    logger.info("Done. %d/%d files processed. Output → %s", processed, len(all_files), output_dir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(
        description="Batch-process all transcription files under a directory."
    )
    parser.add_argument(
        "--root", default="data", help="Root directory to search for transcription files."
    )
    parser.add_argument(
        "--output", default="output", help="Directory for output images and text."
    )
    args = parser.parse_args()

    process_all(args.root, args.output)
