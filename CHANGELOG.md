# Changelog

## 1.0.0 — initial repository package

- Retained the supplied single-image script byte-for-byte.
- Adjusted the batch runner to stop passing the unsupported `erode_px` keyword and unpack the detector's three return values rather than four. Removed the unsupported `--erode` CLI option and retained the spreadsheet edge-margin column with zero for successful images. The existing conditional handling of `threshold_scale` remains; the supplied detector does not support it.
- Corrected outdated script references and CSV/XLSX descriptions in batch documentation.
- Added example images, installation instructions, citation and archive metadata, license and AI disclosure.
- Tested single and batch execution on both example images; coordinate outputs matched exactly.

The changes address software compatibility, not the underlying detection algorithm. The exact historical batch script and thesis command-line settings have not been independently verified.
