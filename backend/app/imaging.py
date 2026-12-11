"""DICOM -> PNG conversion (Step 3).

mlx-vlm reads standard image files, so a .dcm must be rendered to PNG before the
model can see it. Handles rescale slope/intercept, MONOCHROME1 inversion, RGB,
and multi-frame (uses the middle frame).
"""
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image, ImageOps


def dicom_to_png(dcm_path: str, out_path: str) -> str:
    ds = pydicom.dcmread(dcm_path)
    arr = ds.pixel_array

    # RGB DICOM (H, W, 3) -> save as-is
    if arr.ndim == 3 and arr.shape[-1] == 3:
        Image.fromarray(arr.astype(np.uint8)).save(out_path)
        return out_path

    # Multi-frame grayscale (frames, H, W) -> middle frame
    if arr.ndim == 3:
        arr = arr[arr.shape[0] // 2]

    arr = arr.astype(np.float64)
    slope = float(getattr(ds, "RescaleSlope", 1) or 1)
    intercept = float(getattr(ds, "RescaleIntercept", 0) or 0)
    arr = arr * slope + intercept

    lo, hi = float(arr.min()), float(arr.max())
    arr = (arr - lo) / (hi - lo) * 255.0 if hi > lo else np.zeros_like(arr)
    img = Image.fromarray(arr.astype(np.uint8), mode="L")

    if str(getattr(ds, "PhotometricInterpretation", "")) == "MONOCHROME1":
        img = ImageOps.invert(img)  # MONOCHROME1: high value = dark

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
