import argparse
import glob
import logging
import os
from pathlib import Path

from src.layout_engine import draw_layout, find_image, load_transcription, sort_lines_by_column

logger = logging.getLogger(__name__)


def process_all(root_dir: str, output_dir: str, num_columns: int = None) -> None:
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
        # Mirror the data directory structure: strip the root prefix and the
        # transcript/json leaf directory, leaving e.g. one-column/handwritten
        # or two-column/print/DGZ_1800_7045 as the output subdirectory.
        # rel_col = e.g. one-column/handwritten or two-column/print/DGZ_1800_7045
        rel_col = path.relative_to(root_dir).parent.parent
        # Insert images/ or text/ after the column-type prefix (first two parts)
        # e.g. one-column/handwritten -> one-column/handwritten/images/
        #      two-column/print/DGZ_1800_7045 -> two-column/print/images/DGZ_1800_7045/
        parts = rel_col.parts
        if len(parts) > 2:
            # nested: column/type/collection -> column/type/images/collection
            img_dir = Path(output_dir) / parts[0] / parts[1] / "images" / Path(*parts[2:])
            txt_dir = Path(output_dir) / parts[0] / parts[1] / "text" / Path(*parts[2:])
        else:
            # flat: column/type -> column/type/images
            img_dir = Path(output_dir) / rel_col / "images"
            txt_dir = Path(output_dir) / rel_col / "text"
        img_out = img_dir / (path.stem + ".png")
        txt_out = txt_dir / (path.stem + ".txt")

        source_image = find_image(file_path)

        logger.info("[%d/%d] %s/%s", i, len(all_files), rel_col, path.name)
        if not source_image:
            logger.warning("  no source image found, using default sizing")

        try:
            img_dir.mkdir(parents=True, exist_ok=True)
            txt_dir.mkdir(parents=True, exist_ok=True)

            lines_data, canvas_size = load_transcription(file_path, source_image)
            lines_data, _ = sort_lines_by_column(lines_data, num_columns=num_columns)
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
    parser.add_argument(
        "--columns", type=int, default=None,
        help="Force a fixed column count (auto-detected if not specified)."
    )
    args = parser.parse_args()

    process_all(args.root, args.output, num_columns=args.columns)
