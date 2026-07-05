"""Dithering (spec section 8).

Floyd-Steinberg error diffusion. Maps each pixel to the nearest color within
a *subset* palette, diffusing the RGB error to neighboring pixels. May be
turned off (``enabled=False``) for flat mapping.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

from ciede2000 import ciede2000
from lab import rgb_to_lab
from models import PaletteColor


def map_to_subset(
    image: np.ndarray,
    subset: Sequence[PaletteColor],
    enabled: bool = True,
) -> np.ndarray:
    """Return an ``(H, W)`` int label array indexing into ``subset``.

    When ``enabled`` is False, each pixel is mapped directly to its nearest
    subset color (no error diffusion). When True, Floyd-Steinberg dithering is
    applied. RGB error is diffused while color matching uses CIEDE2000 in LAB.
    """
    work = image.astype(np.float64).copy()
    h, w = work.shape[:2]
    labs_sub = np.array([c.lab for c in subset], dtype=np.float64)
    labels = np.zeros((h, w), dtype=np.int32)

    if not enabled:
        flat_labs = rgb_to_lab(work.reshape(-1, 3))
        m = labs_sub.shape[0]
        dists = np.empty((flat_labs.shape[0], m), dtype=np.float64)
        for j in range(m):
            dists[:, j] = ciede2000(flat_labs, labs_sub[j])
        labels = np.argmin(dists, axis=1).reshape(h, w)
        return labels

    # Floyd-Steinberg
    for y in range(h):
        for x in range(w):
            old_rgb = work[y, x]
            lab = rgb_to_lab(np.clip(old_rgb, 0, 255))
            d = ciede2000(np.broadcast_to(lab, labs_sub.shape), labs_sub)
            idx = int(np.argmin(d))
            labels[y, x] = idx
            new_rgb = np.array(subset[idx].rgb, dtype=np.float64)
            err = old_rgb - new_rgb
            if x + 1 < w:
                work[y, x + 1] += err * (7 / 16)
            if y + 1 < h:
                if x - 1 >= 0:
                    work[y + 1, x - 1] += err * (3 / 16)
                work[y + 1, x] += err * (5 / 16)
                if x + 1 < w:
                    work[y + 1, x + 1] += err * (1 / 16)
    return labels


__all__ = ["map_to_subset"]
