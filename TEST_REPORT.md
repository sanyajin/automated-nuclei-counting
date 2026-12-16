# Technical smoke test

Tested in the packaging environment with Python 3.13.5, NumPy 2.3.5, Pillow 12.3.0, scikit-image 0.26.0 and openpyxl 3.1.5. Both inputs were grayscale (L), 4800 × 4005 pixels, and were copied without byte changes.

Default-parameter single-image and batch runs succeeded for both inputs. C4: 1891 detections; C5: 2352 detections. The coordinate CSV files from the two execution modes were byte-identical for each image. Batch console reported two successes and zero failures. This is not a ground-truth accuracy assessment. Python 3.10.11 and the original thesis dependency versions were not tested.
