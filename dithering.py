"""Dithering (spec section 8).

Floyd-Steinberg error diffusion. Maps each *content* pixel to the nearest
color within a subset palette, diffusing the RGB error to neighboring content
pixels. Empty (transparent / white) pixels are assigned a sentinel label and
do not receive or propagate error.

When ``enabled`` is False, content pixels are mapped directly (no diffusion).
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

from ciede2000 import ciede2000
from lab import rgb_to_lab
from models import PaletteColor

EMPTY = -1  # sentinel label for transparent / no-bead cells


def map_to_subset(
    image: np.ndarray,
    subset: Sequence[PaletteColor],
    enabled: bool = True,
    empty_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Return an ``(H, W)`` int label array indexing into ``subset``.

    Empty cells are labelled :data:`EMPTY` (-1).
    """
    h, w = image.shape[:2]
    if empty_mask is None:
        empty_mask = np.zeros((h, w), dtype=bool)
    empty_flat = empty_mask.reshape(-1)

    if not enabled:
        labels = np.full(h * w, EMPTY, dtype=np.int32)
        content_idx = np.flatnonzero(~empty_flat)
        if content_idx.size:
            labs = rgb_to_lab(image.reshape(-1, 3)[content_idx].astype(np.float64))
            m = len(subset)
            dists = np.empty((labs.shape[0], m), dtype=np.float64)
            for j in range(m):
                dists[:, j] = ciede2000(labs, np.asarray(subset[j].lab))
            labels[content_idx] = np.argmin(dists, axis=1)
        return labels.reshape(h, w)

    # Floyd-Steinberg over content pixels only
    work = image.astype(np.float64).copy()
    labs_sub = np.array([c.lab for c in subset], dtype=np.float64)
    labels = np.full((h, w), EMPTY, dtype=np.int32)

    for y in range(h):
        for x in range(w):
            if empty_mask[y, x]:
                continue
            old_rgb = work[y, x]
            lab = rgb_to_lab(np.clip(old_rgb, 0, 255))
            d = ciede2000(np.broadcast_to(lab, labs_sub.shape), labs_sub)
            idx = int(np.argmin(d))
            labels[y, x] = idx
            new_rgb = np.array(subset[idx].rgb, dtype=np.float64)
            err = old_rgb - new_rgb
            for dy, dx, f in ((0, 1, 7 / 16), (1, -1, 3 / 16), (1, 0, 5 / 16), (1, 1, 1 / 16)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and not empty_mask[ny, nx]:
                    work[ny, nx] += err * f
    return labels


__all__ = ["map_to_subset", "EMPTY"]
