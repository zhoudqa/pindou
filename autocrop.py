"""Auto-crop empty (transparent / white) borders (spec section 4 + H1 handling).

Before resizing to the bead grid, the source image is cropped down to the
content bounding box (the non-empty region), keeping a small margin so the
final pattern retains about ``trim_margin`` empty layers around the subject.
This avoids wasting the entire grid on a huge transparent canvas.
"""
from __future__ import annotations

import numpy as np


def content_bbox(empty_mask: np.ndarray):
    """Return (y0, y1, x0, x1) inclusive bounds of non-empty pixels, or None."""
    content = ~empty_mask
    if not content.any():
        return None
    ys, xs = np.where(content)
    return int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())


def crop_to_content(
    rgb: np.ndarray,
    empty_mask: np.ndarray,
    margin_y: int = 0,
    margin_x: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Crop rgb + empty_mask to content bbox plus a margin on each side."""
    bbox = content_bbox(empty_mask)
    if bbox is None:
        return rgb, empty_mask
    y0, y1, x0, x1 = bbox
    h, w = empty_mask.shape
    y0 = max(0, y0 - margin_y)
    y1 = min(h - 1, y1 + margin_y)
    x0 = max(0, x0 - margin_x)
    x1 = min(w - 1, x1 + margin_x)
    return rgb[y0:y1 + 1, x0:x1 + 1], empty_mask[y0:y1 + 1, x0:x1 + 1]


__all__ = ["content_bbox", "crop_to_content"]
