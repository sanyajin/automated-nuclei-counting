# Automated Nuclei Counting in Microscopy Images Using Difference-of-Gaussians Filtering

[![DOI](https://zenodo.org/badge/github/1499620080.svg)](https://doi.org/10.5281/zenodo.25302807)

**Author:** Sanya Esser — University of Tübingen, Germany  
**Version:** 1.0.0  
**Development:** June 2026

## Overview

Python scripts for counting small, bright nuclei in preprocessed grayscale microscopy images of wells. The detector masks dominant bright or dark fill values, subtracts a large-sigma Gaussian-smoothed image from a small-sigma Gaussian-smoothed image (Difference of Gaussians), applies Otsu thresholding to positive DoG values within the mask, and counts local intensity maxima. No machine-learning model is used for detection.

## Installation

Python 3.10.11 was reported for the original development. The packaged scripts were smoke-tested using Python 3.13.5; the original environment was not available for verification.

```bash
python -m venv .venv
```

Activate the environment (`.venv\Scripts\activate` on Windows Command Prompt or `source .venv/bin/activate` on macOS/Linux), then run:

```bash
python -m pip install -r requirements.txt
```

Keep both Python scripts in the same directory. Run the following commands from the repository root.

## Single image

```bash
python count_nuclei.py examples/Proliferation01_D01_Ex380_C4_preprocessed.tif --outdir results
```

Outputs: annotated PNG with red circles, CSV of nucleus coordinates (x, y in pixels), and TXT summary with count, threshold and parameters.

## Batch analysis

```bash
python batch_count_nuclei.py examples --outdir batch_results
```

Outputs: `batch_counts.xlsx` (per-image counts, DoG thresholds, edge margin and summary statistics), annotated PNGs and coordinate CSVs. The edge margin is zero because the supplied detector does not implement explicit edge erosion. Use `--no-images` to skip per-image outputs or `--pattern "*.tif"` to restrict input files. Check the console for failures; the batch runner records errors in the workbook and continues.

## Parameters

| Option | Default | Description |
|---|---:|---|
| `--sigma-small` | 1.0 | Small Gaussian sigma (pixels) |
| `--sigma-bg` | 8.0 | Background Gaussian sigma (pixels) |
| `--min-distance` | 3 | Minimum separation of local maxima (pixels) |

Otsu thresholding is performed automatically per image. These are source-code defaults, not independently verified thesis settings. The legacy batch option `--threshold-scale` is not supported by the supplied detector and has no effect; the runner reports when a non-default value is ignored. No explicit edge erosion is applied.

## Example images and reproducibility

Two original preprocessed grayscale TIFFs are provided in `examples/` with permission for public inclusion. The upstream preprocessing workflow is not included. With default parameters, the packaging smoke test produced:

| Image suffix | Count | DoG threshold (rounded) |
|---|---:|---:|
| C4_preprocessed.tif | 1891 | 39.25 |
| C5_preprocessed.tif | 2352 | 36.45 |

Single-image and batch coordinate CSVs were byte-identical for both examples. This is a technical consistency check, not a measure of biological counting accuracy. See `TEST_REPORT.md` for the tested environment.

## Preliminary validation and limitations

The author reports comparing automated counts against manual counts of five microscopy images. The manual counts were not retained, so quantitative accuracy metrics cannot be provided. Detection depends on image preprocessing, nucleus size, contrast, density and the mask heuristic. Local maxima may split individual nuclei or miss overlapping nuclei. Inspect annotated outputs before scientific use. Images without positive in-mask DoG values may fail thresholding. The example images are not a ground-truth validation dataset.

## AI-assisted development

The scientific concept, analytical objectives and functional requirements were developed by Sanya Esser. The Python implementation was developed with assistance from Claude Sonnet 4.6 (Anthropic, accessed June 2026). See [AI_DISCLOSURE.md](AI_DISCLOSURE.md) and [CHANGELOG.md](CHANGELOG.md) for details, including the later compatibility adjustment.

## Citation

If you use this software in your research, please cite:

Esser, S. (2026). Automated Nuclei Counting in Microscopy
Images Using Difference-of-Gaussians Filtering (v1.0.0).
Zenodo. https://doi.org/10.5281/zenodo.25302807

## License

The software is provided under the MIT License (see `LICENSE`), subject to the author's authority to license it. Example images are provided for demonstration; no separate image reuse license has been specified.
