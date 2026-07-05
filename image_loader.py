"""Image loading (spec section 2 - Input).

Supports jpg/png/webp/bmp and any dimensions, via Pillow.

Returns ``(rgb, empty_mask)`` where ``rgb`` is composited over white (so
partially-transparent feathered edges get correct blended colors) and
``empty_mask`` marks pixels that should become the transparent/no-bead color
(Artkal H1): either source-transparent (alpha < 128) or near-pure-white.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
WHITE_THRESHOLD = 250  # RGB channels all >= this => treated as empty/no-bead


def load_with_alpha(path: str) -> tuple[np.ndarray, np.ndarray]:
    """Load image -> (rgb uint8 (H,W,3), empty_mask bool (H,W)).

    Compositing is done in integer (uint16) arithmetic to avoid the ~8x memory
    blow-up of a float64 path; the result is bit-exact with the former
    ``rgb*a/255 + (255-a)`` rounded down, just computed without float64.
    """
    img = Image.open(path)
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    arr = np.asarray(img, dtype=np.uint8)           # (H, W, 4)
    rgb = arr[..., :3]
    alpha = arr[..., 3]                              # (H, W) uint8

    # Composite over white: out = floor(rgb*a/255) + (255 - a), all in uint16.
    a = alpha[..., None].astype(np.uint16)           # (H, W, 1)
    composited = rgb.astype(np.uint16) * a           # max 255*255 = 65025
    composited //= 255                               # max 255
    composited += 255 - a                            # max 510, fits uint16
    np.clip(composited, 0, 255, out=composited)
    composited = composited.astype(np.uint8)

    empty = (alpha < 128) | np.all(composited >= WHITE_THRESHOLD, axis=2)
    return composited, empty


def load_image(path: str) -> np.ndarray:
    """Load image as an RGB array (composited over white). Backward compatible."""
    rgb, _ = load_with_alpha(path)
    return rgb


__all__ = ["load_image", "load_with_alpha", "SUPPORTED", "WHITE_THRESHOLD"]
