"""
count_nuclei.py
----------------
Counts small, bright nuclei on a dark background in a (8/16-bit) microscopy
image of a well.

Why this is more robust than plain global/Otsu thresholding
-----------------------------------------------------------
The failure mode you were hitting (edge reflections counted as nuclei,
some background noise counted, parameters that don't transfer between
wells) happens because a single global threshold only looks at pixel
*brightness*. It can't tell the difference between:
  - a real nucleus (a small, sharp, locally bright dot), and
  - a diffuse glow/reflection/uneven-background patch that happens to
    sit at a similar absolute brightness somewhere in the image.

Fix: Difference-of-Gaussians (DoG) background subtraction.
  1. Lightly smooth the image (sigma ~1 px) to denoise -> `small`
  2. Heavily smooth the image (sigma ~8 px) to estimate the *local*
     background/glow at every pixel -> `local_bg`
  3. Subtract: dog = small - local_bg

Any slowly-varying brightness (edge reflections, uneven background,
day-to-day illumination drift) lives in `local_bg` and gets cancelled
out. Only features smaller than the large sigma -- i.e. nucleus-sized
bright dots -- survive with strong positive contrast in `dog`. This is
why this generalizes across wells/days without per-image retuning: it's
not the absolute brightness that matters anymore, only contrast against
each pixel's own neighborhood.

Otsu's method is then applied to `dog` (not to the raw image), so the
threshold itself is still chosen automatically per image, but on a
quantity where "noise" and "nuclei" are far better separated.

The only regions excluded from detection are the area outside the well
and any manually painted-out dirt patches -- both of which are carried
by the well mask. There is no rim/margin exclusion: the DoG step is
relied on to suppress the boundary glow instead.

For densely confluent wells where nuclei touch/overlap, `min_distance`
(minimum pixel separation between detected peaks) is kept small by
default so that nearby/touching nuclei still produce separate peaks
instead of being merged into a single detection.

Method
------
1. Auto-detect the "outside-the-well" fill value (the most common, very
   bright or very dark value in the image) and mask it out. Painted-out
   dirt patches share that fill value and are excluded here too.
2. Compute the DoG image as described above.
3. Otsu-threshold the (positive part of the) DoG image, restricted to
   the in-well region.
4. Find local intensity maxima inside the thresholded regions, with a
   small min_distance, so touching/overlapping nuclei in dense clumps
   are still counted separately.
5. Count the local maxima = number of nuclei.

Usage
-----
python count_nuclei.py input.tif --outdir results

Tunable parameters (all optional, see --help):
    --sigma-small       Small Gaussian sigma, denoising (default 1.0 px)
    --sigma-bg          Large Gaussian sigma, local background estimate
                         (default 8.0 px). Should be a few x the typical
                         nucleus radius -- big enough to estimate "glow",
                         small enough to not smear out real density
                         changes across the well.
    --min-distance      Minimum px between two nuclei centers (default 3).
                         Lower separates clumped nuclei better; raise if
                         single large nuclei start getting split into two.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from skimage.feature import peak_local_max
from skimage.filters import gaussian, threshold_otsu


def detect_outside_well_mask(arr: np.ndarray) -> np.ndarray:
    """
    Detect pixels that belong to the area OUTSIDE the well (the bright,
    uniformly-filled region surrounding the circular crop), so they can be
    excluded from nuclei detection. Manually painted-out dirt patches
    inside the well carry the same fill value and are excluded as well.

    Heuristic: that fill value is usually the single most common value in
    the image AND it sits near the top (or bottom) of the intensity range.
    If no such dominant value exists (e.g. the image isn't cropped to a
    well), no mask is applied.
    """
    vals, counts = np.unique(arr, return_counts=True)
    top_idx = np.argmax(counts)
    top_val, top_count = vals[top_idx], counts[top_idx]

    is_dominant = top_count > 0.05 * arr.size           # covers >5% of image
    is_bright = top_val >= np.percentile(arr, 90)        # bright surround (raw crops)
    is_dark = top_val <= np.percentile(arr, 10)          # true-black surround (preprocessed)

    if is_dominant and (is_bright or is_dark):
        return arr != top_val
    return np.ones_like(arr, dtype=bool)


def count_nuclei(
    arr: np.ndarray,
    sigma_small: float = 1.0,
    sigma_bg: float = 8.0,
    min_distance: int = 3,
):
    arr = arr.astype(np.float32)

    well_mask = detect_outside_well_mask(arr)

    # Replace anything outside the well with 0 so it can't bleed bright
    # values into the well during smoothing.
    cleaned = arr.copy()
    cleaned[~well_mask] = 0

    # Difference-of-Gaussians: cancels slowly-varying glow/reflections/
    # uneven background, keeps small bright dots (nuclei). This is the
    # step that makes detection robust to edge reflections and uneven
    # backgrounds without per-well/per-day retuning.
    small = gaussian(cleaned, sigma=sigma_small, preserve_range=True)
    local_bg = gaussian(cleaned, sigma=sigma_bg, preserve_range=True)
    dog = small - local_bg
    del cleaned, small, local_bg  # these are full-image float arrays; free promptly

    # Threshold on the DoG image's own positive-value distribution inside
    # the well: Otsu finds where "background contrast noise" ends and
    # "real nucleus contrast" begins, for THIS image specifically.
    in_well_dog = dog[well_mask]
    positive_vals = in_well_dog[in_well_dog > 0]
    threshold = threshold_otsu(positive_vals)

    binary = (dog > threshold) & well_mask

    # min_distance is kept small (default 3px) so that nuclei in dense,
    # touching clumps -- common in confluent wells -- still get separated
    # into distinct peaks instead of being merged into one detection.
    coords = peak_local_max(
        dog, min_distance=min_distance, labels=binary, exclude_border=False
    )
    return coords, well_mask, threshold


def save_annotated(arr: np.ndarray, well_mask: np.ndarray, coords: np.ndarray, out_path: Path):
    display = np.clip(arr, 0, np.percentile(arr[well_mask], 99.5))
    display = (display / max(display.max(), 1) * 255).astype(np.uint8)
    im = Image.fromarray(display).convert("RGB")
    draw = ImageDraw.Draw(im)
    r = 6
    for y, x in coords:
        draw.ellipse([x - r, y - r, x + r, y + r], outline=(255, 0, 0), width=2)
    im.save(out_path)


def save_coordinates(coords: np.ndarray, out_path: Path):
    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["nucleus_id", "x", "y"])
        for i, (y, x) in enumerate(coords, start=1):
            writer.writerow([i, int(x), int(y)])


def main():
    parser = argparse.ArgumentParser(description="Count small bright nuclei in a well image.")
    parser.add_argument("input", type=str, help="Path to the input image (tif/png/...)")
    parser.add_argument("--outdir", type=str, default="results", help="Output directory")
    parser.add_argument(
        "--sigma-small", type=float, default=1.0, help="Denoising Gaussian sigma (px)"
    )
    parser.add_argument(
        "--sigma-bg",
        type=float,
        default=8.0,
        help="Local-background Gaussian sigma (px). Increase if reflections/glow "
        "are larger than nuclei and still leak through; decrease if real density "
        "gradients across the well are being suppressed.",
    )
    parser.add_argument(
        "--min-distance", type=int, default=3,
        help="Min px between nuclei centers. Lower values separate touching/clumped "
        "nuclei better but risk splitting one large nucleus into two; raise this if "
        "you see that happening.",
    )
    args = parser.parse_args()

    in_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    arr = np.array(Image.open(in_path))

    coords, well_mask, threshold = count_nuclei(
        arr,
        sigma_small=args.sigma_small,
        sigma_bg=args.sigma_bg,
        min_distance=args.min_distance,
    )

    print(
        f"Detected {len(coords)} nuclei in {in_path.name} "
        f"(DoG threshold={threshold:.2f})"
    )

    save_annotated(arr, well_mask, coords, outdir / f"{in_path.stem}_annotated.png")
    save_coordinates(coords, outdir / f"{in_path.stem}_nuclei_coordinates.csv")

    with open(outdir / f"{in_path.stem}_summary.txt", "w") as f:
        f.write(f"Input file: {in_path.name}\n")
        f.write(f"Nuclei count: {len(coords)}\n")
        f.write(f"DoG threshold used (Otsu, per-image): {threshold:.2f}\n")
        f.write(
            f"Parameters: sigma_small={args.sigma_small}, sigma_bg={args.sigma_bg}, "
            f"min_distance={args.min_distance}\n"
        )

    print(f"Saved annotated image and coordinates to: {outdir}")


if __name__ == "__main__":
    main()