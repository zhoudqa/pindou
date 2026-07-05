"""Resize / crop to the bead grid dimensions (spec section 4).

Two modes mirroring CSS object-fit:
- ``contain``: fit fully inside the target box, padding the remainder (empty).
- ``cover``: fill the box completely, cropping overflow while keeping ratio.

``resize_pair`` applies an identical geometric transform to both the RGB image
and the empty mask so they stay aligned.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from config import CropMode

_PAD_COLOR = (255, 255, 255)


def _geometry(src_w: int, src_h: int, width: int, height: int, mode: CropMode):
    src_ratio = src_w / src_h
    dst_ratio = width / height
    if mode is CropMode.CONTAIN:
        if src_ratio > dst_ratio:
            new_w = width
            new_h = max(1, round(width / src_ratio))
        else:
            new_h = height
            new_w = max(1, round(height * src_ratio))
    else:  # COVER
        if src_ratio > dst_ratio:
            new_h = height
            new_w = max(1, round(height * src_ratio))
        else:
            new_w = width
            new_h = max(1, round(width / src_ratio))
    return new_w, new_h


def resize_pair(
    rgb: np.ndarray,
    mask: np.ndarray,
    width: int,
    height: int,
    mode: CropMode = CropMode.CONTAIN,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(rgb_grid (H,W,3), empty_mask (H,W))`` exactly width x height."""
    src_h, src_w = rgb.shape[:2]
    if src_w == 0 or src_h == 0:
        raise ValueError("Cannot resize an empty image")
    new_w, new_h = _geometry(src_w, src_h, width, height, mode)

    rim = Image.fromarray(rgb, mode="RGB").resize((new_w, new_h), Image.LANCZOS)
    mim = Image.fromarray((mask.astype(np.uint8) * 255), mode="L").resize(
        (new_w, new_h), Image.BILINEAR
    )

    if mode is CropMode.CONTAIN:
        rcanvas = Image.new("RGB", (width, height), _PAD_COLOR)
        mcanvas = Image.new("L", (width, height), 255)  # padding is empty
        ox = (width - new_w) // 2
        oy = (height - new_h) // 2
        rcanvas.paste(rim, (ox, oy))
        mcanvas.paste(mim, (ox, oy))
        r_out = np.array(rcanvas, dtype=np.uint8)
        m_out = np.array(mcanvas, dtype=np.uint8) >= 128
    else:  # COVER
        left = (new_w - width) // 2
        top = (new_h - height) // 2
        r_out = np.array(
            rim.crop((left, top, left + width, top + height)), dtype=np.uint8
        )
        m_arr = np.array(
            mim.crop((left, top, left + width, top + height)), dtype=np.uint8
        )
        m_out = m_arr >= 128

    if r_out.shape[0] != height or r_out.shape[1] != width:
        r_out = np.array(
            Image.fromarray(r_out).resize((width, height), Image.NEAREST),
            dtype=np.uint8,
        )
        m_out = (
            np.array(
                Image.fromarray(m_out.astype(np.uint8) * 255, "L").resize(
                    (width, height), Image.NEAREST
                )
            )
            >= 128
        )
    return r_out, m_out


def resize_image(
    rgb: np.ndarray,
    width: int,
    height: int,
    mode: CropMode = CropMode.CONTAIN,
) -> np.ndarray:
    """Resize an RGB image only (mask assumed all-non-empty). Backward compat."""
    dummy = np.zeros((rgb.shape[0], rgb.shape[1]), dtype=bool)
    r, _ = resize_pair(rgb, dummy, width, height, mode)
    return r


__all__ = ["resize_pair", "resize_image"]
