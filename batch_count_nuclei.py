"""
batch_count_nuclei.py
---------------------
Run the nuclei counter on every image in a folder and write one summary
list of counts (XLSX), plus the usual per-image outputs.

It reuses the exact detection logic from count_nuclei.py by importing it,
so results match what you'd get running that script on each image one by
one -- and every tunable parameter (sigma-small, sigma-bg, min-distance)
behaves identically.

Usage
-----
    python batch_count_nuclei.py INPUT_FOLDER --outdir results

    # with tuning (same flags as the single-image script):
    python batch_count_nuclei.py INPUT_FOLDER --outdir results --sigma-bg 8.0

What it produces in --outdir:
    batch_counts.xlsx                <- the summary list: filename, count
    <image>_annotated.png            <- per image (nuclei circled)
    <image>_nuclei_coordinates.csv   <- per image (x,y of each nucleus)

Put all the preprocessed images you want counted into INPUT_FOLDER. By
default it looks for .tif/.tiff/.png files; change --pattern to narrow it.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Import the single-image script so we reuse its detection + saving code.
# It must sit next to this file (same folder).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import count_nuclei as cn  # noqa: E402

# Some versions of the counter support a --threshold-scale knob and some
# don't. Detect it once so we only forward the argument when it exists,
# and the batch runner works with either version unchanged.
import inspect  # noqa: E402
_CN_SUPPORTS_SCALE = "threshold_scale" in inspect.signature(cn.count_nuclei).parameters

Image.MAX_IMAGE_PIXELS = None  # allow large microscopy images

# File extensions we treat as images to process.
DEFAULT_EXTS = {".tif", ".tiff", ".png"}


def find_images(folder: Path, pattern: str | None):
    if pattern:
        files = sorted(folder.glob(pattern))
    else:
        files = sorted(
            p for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in DEFAULT_EXTS
        )
    return files


def main():
    parser = argparse.ArgumentParser(
        description="Batch-count nuclei for every image in a folder."
    )
    parser.add_argument("input_folder", type=str,
                        help="Folder containing the preprocessed images.")
    parser.add_argument("--outdir", type=str, default="batch_results",
                        help="Output directory (created if needed).")
    parser.add_argument("--pattern", type=str, default=None,
                        help="Optional glob to pick files, e.g. '*.tif' or "
                             "'ProliDaz_*_processed*.tif'. Default: all "
                             ".tif/.tiff/.png in the folder.")
    # Same tunables as the single-image script, forwarded unchanged.
    parser.add_argument("--sigma-small", type=float, default=1.0)
    parser.add_argument("--sigma-bg", type=float, default=8.0)
    parser.add_argument("--min-distance", type=int, default=3)
    parser.add_argument("--threshold-scale", type=float, default=1.0)
    parser.add_argument("--no-images", action="store_true",
                        help="Skip writing annotated PNGs / per-image CSVs; "
                             "only produce the summary batch_counts.xlsx "
                             "(faster for large batches).")
    args = parser.parse_args()

    in_folder = Path(args.input_folder)
    if not in_folder.is_dir():
        sys.exit(f"ERROR: '{in_folder}' is not a folder.")

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    images = find_images(in_folder, args.pattern)
    if not images:
        sys.exit(f"ERROR: no images found in '{in_folder}' "
                 f"(pattern={args.pattern or 'default .tif/.tiff/.png'}).")

    print(f"Found {len(images)} image(s) in {in_folder}\n")

    if not _CN_SUPPORTS_SCALE and abs(args.threshold_scale - 1.0) > 1e-9:
        print(f"NOTE: the imported counter ({cn.__name__}) has no "
              f"threshold_scale option, so --threshold-scale "
              f"{args.threshold_scale} is being ignored. Use a counter "
              f"version that supports it if you need this.\n")

    summary_rows = []  # (filename, count, threshold, erode_used)

    for i, img_path in enumerate(images, start=1):
        try:
            arr = np.array(Image.open(img_path))

            # Guard: the detector expects a single-channel (grayscale) image.
            # If an RGB/RGBA slipped in, collapse to luminance so it still runs.
            if arr.ndim == 3:
                arr = arr[..., :3].mean(axis=2)

            kwargs = dict(
                sigma_small=args.sigma_small,
                sigma_bg=args.sigma_bg,
                min_distance=args.min_distance,
            )
            if _CN_SUPPORTS_SCALE:
                kwargs["threshold_scale"] = args.threshold_scale

            coords, well_mask, threshold = cn.count_nuclei(arr, **kwargs)
            erode_px = 0  # No explicit edge erosion in the supplied detector.

            count = len(coords)
            summary_rows.append((img_path.name, count, round(float(threshold), 2), erode_px))
            print(f"[{i}/{len(images)}] {img_path.name:45s} -> {count} nuclei")

            if not args.no_images:
                cn.save_annotated(
                    arr, well_mask, coords,
                    outdir / f"{img_path.stem}_annotated.png",
                )
                cn.save_coordinates(
                    coords, outdir / f"{img_path.stem}_nuclei_coordinates.csv",
                )

        except Exception as e:  # keep going on a bad file; report at the end
            summary_rows.append((img_path.name, "ERROR", str(e), ""))
            print(f"[{i}/{len(images)}] {img_path.name:45s} -> ERROR: {e}")

    # Write the one summary list of counts as a formatted .xlsx workbook.
    summary_path = outdir / "batch_counts.xlsx"

    wb = Workbook()
    ws = wb.active
    ws.title = "Nuclei counts"

    headers = ["filename", "nuclei_count", "dog_threshold", "edge_margin_px"]

    # Styling
    header_font = Font(name="Arial", bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", start_color="2563EB")
    body_font = Font(name="Arial")
    total_font = Font(name="Arial", bold=True)
    total_fill = PatternFill("solid", start_color="E8EEFB")
    center = Alignment(horizontal="center")
    left = Alignment(horizontal="left")
    thin = Side(style="thin", color="D0D5DD")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Header row
    ws.append(headers)
    for col in range(1, len(headers) + 1):
        c = ws.cell(row=1, column=col)
        c.font = header_font
        c.fill = header_fill
        c.alignment = center
        c.border = border

    # Data rows
    for row in summary_rows:
        ws.append(list(row))

    first_data_row = 2
    last_data_row = 1 + len(summary_rows)
    for r in range(first_data_row, last_data_row + 1):
        for col in range(1, len(headers) + 1):
            c = ws.cell(row=r, column=col)
            c.font = body_font
            c.border = border
            c.alignment = left if col == 1 else center

    # Totals / summary row using Excel formulas (so it recalcs if edited).
    # Only counts numeric cells, so any "ERROR" rows are safely ignored.
    total_row = last_data_row + 2
    count_col = get_column_letter(2)  # column B = nuclei_count
    rng = f"{count_col}{first_data_row}:{count_col}{last_data_row}"

    ws.cell(row=total_row, column=1, value="TOTAL").font = total_font
    ws.cell(row=total_row, column=2, value=f"=SUM({rng})").font = total_font
    ws.cell(row=total_row + 1, column=1, value="MEAN").font = total_font
    ws.cell(row=total_row + 1, column=2, value=f"=AVERAGE({rng})").font = total_font
    ws.cell(row=total_row + 2, column=1, value="MIN").font = total_font
    ws.cell(row=total_row + 2, column=2, value=f"=MIN({rng})").font = total_font
    ws.cell(row=total_row + 3, column=1, value="MAX").font = total_font
    ws.cell(row=total_row + 3, column=2, value=f"=MAX({rng})").font = total_font
    for rr in range(total_row, total_row + 4):
        for col in (1, 2):
            cc = ws.cell(row=rr, column=col)
            cc.fill = total_fill
            cc.alignment = left if col == 1 else center
        # ensure mean/formula cells carry bold too
        ws.cell(row=rr, column=2).font = total_font

    # Column widths
    ws.column_dimensions["A"].width = max(
        24, *(len(str(r[0])) for r in summary_rows), 8
    ) + 2
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 16

    # Freeze the header so the list stays labeled when scrolling
    ws.freeze_panes = "A2"

    wb.save(summary_path)

    # Console summary
    counts = [c for _, c, _, _ in summary_rows if isinstance(c, int)]
    print("\n" + "=" * 60)
    print(f"Processed {len(summary_rows)} image(s); "
          f"{len(counts)} succeeded, {len(summary_rows) - len(counts)} failed.")
    if counts:
        print(f"Total nuclei across batch: {sum(counts)}")
        print(f"Mean per image: {np.mean(counts):.1f}   "
              f"(min {min(counts)}, max {max(counts)})")
    print(f"Summary list written to: {summary_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
