"""Color mapping: find the nearest palette color (spec section 7).

RGB -> LAB -> CIEDE2000. No RGB euclidean distance is used.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

from ciede2000 import ciede2000
from config import ColorMetric
from lab import rgb_to_lab
from models import PaletteColor


class PaletteMapper:
    """Maps RGB colors to the nearest palette color in LAB space.

    Uses CIEDE2000 (default) or CIE76. The palette LAB values are precomputed
    so that batch mapping is fully vectorized.
    """

    def __init__(
        self,
        palette: Sequence[PaletteColor],
        metric: ColorMetric = ColorMetric.CIEDE2000,
    ) -> None:
        self.palette = list(palette)
        self.metric = metric
        self._labs = np.array([c.lab for c in self.palette], dtype=np.float64)

    # -- single color --
    def find_nearest(self, rgb: tuple[int, int, int]) -> PaletteColor:
        lab = rgb_to_lab(np.array(rgb, dtype=np.float64))
        if self.metric is ColorMetric.CIEDE2000:
            d = ciede2000(np.broadcast_to(lab, self._labs.shape), self._labs)
        else:
            d = np.sqrt(np.sum((self._labs - lab) ** 2, axis=1))
        idx = int(np.argmin(d))
        return self.palette[idx]

    # -- batch: array (N,3) RGB uint8 -> indices (N,) --
    def map_indices(self, rgbs: np.ndarray) -> np.ndarray:
        rgbs = np.asarray(rgbs, dtype=np.float64).reshape(-1, 3)
        labs = rgb_to_lab(rgbs)
        n = labs.shape[0]
        m = self._labs.shape[0]
        if self.metric is ColorMetric.CIEDE2000:
            # Loop over the (small) palette; each step is fully vectorized over
            # all pixels. This reuses the verified ciede2000 implementation.
            dists = np.empty((n, m), dtype=np.float64)
            pal_b = np.broadcast_to(self._labs, (n, m, 3))
            for j in range(m):
                dists[:, j] = ciede2000(labs, pal_b[:, j, :])
        else:
            dists = np.linalg.norm(labs[:, None, :] - self._labs[None, :, :], axis=2)
        return np.argmin(dists, axis=1)


__all__ = ["PaletteMapper"]
