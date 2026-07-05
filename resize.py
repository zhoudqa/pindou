"""Resize / crop to the bead grid dimensions (spec section 4).

Two modes mirroring CSS object-fit:
- ``contain``: fit fully inside the target box, padding the remainder.
- ``cover``: fill the box completely, cropping overflow while keeping ratio.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from config import CropMode

_PAD_COLOR = (255, 255, 255)


def resize_image(
    image: np.ndarray,
    width: int,
    height: int,
    mode: CropMode = CropMode.CONTAIN,
    pad_color=_PAD_COLOR,
) -> np.ndarray:
    """Return a (height, width, 3) uint8 image.

    ``image`` is an (H, W, 3) RGB array. The output always has exactly
    ``height`` rows and ``width`` columns.
    """
    src_h, src_w = image.shape[:2]
    if src_w == 0 or src_h == 0:
        raise ValueError("Cannot resize an empty image")

    src_ratio = src_w / src_h
    dst_ratio = width / height

    img = Image.fromarray(image, mode="RGB")

    if mode is CropMode.CONTAIN:
        if src_ratio > dst_ratio:
            new_w = width
            new_h = max(1, round(width / src_ratio))
        else:
            new_h = height
            new_w = max(1, round(height * src_ratio))
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        canvas = Image.new("RGB", (width, height), pad_color)
        off_x = (width - new_w) // 2
        off_y = (height - new_h) // 2
        canvas.paste(resized, (off_x, off_y))
        out = np.array(canvas, dtype=np.uint8)
    else:  # COVER
        if src_ratio > dst_ratio:
            # source is wider: scale by height, crop width
            new_h = height
            new_w = max(1, round(height * src_ratio))
        else:
            new_w = width
            new_h = max(1, round(width / src_ratio))
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - width) // 2
        top = (new_h - height) // 2
        cropped = resized.crop((left, top, left + width, top + height))
        out = np.array(cropped, dtype=np.uint8)

    if out.shape[0] != height or out.shape[1] != width:
        # safety: force exact shape
        out = np.array(
            Image.fromarray(out).resize((width, height), Image.NEAREST), dtype=np.uint8
        )
    return out


__all__ = ["resize_image"]
