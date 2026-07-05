"""Image loading (spec section 2 - Input).

Supports jpg/png/webp/bmp and any dimensions, via Pillow.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
from PIL import Image

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def load_image(path: str) -> np.ndarray:
    """Load an image into an RGB numpy array (H, W, 3) uint8."""
    img = Image.open(path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return np.array(img, dtype=np.uint8)


def load_rgb_array(path: str) -> np.ndarray:
    return load_image(path)


__all__ = ["load_image", "load_rgb_array", "SUPPORTED"]
