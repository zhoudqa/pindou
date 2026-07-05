"""Color quantization (spec section 5).

Reduces the millions of colors in an image to at most ``max_colors``
representative colors. Two pluggable implementations:

- ``MedianCutQuantizer`` (default): fast, stable.
- ``KMeansQuantizer``: better for photographs, slower.

Both return ``(representatives, labels)`` where ``representatives`` is an
``(K, 3)`` uint8 array of average/centroid colors and ``labels`` assigns each
pixel (row-major) to a representative index.
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from config import Quantizer as QuantizerCfg


class Quantizer(Protocol):
    def quantize(self, image: np.ndarray, max_colors: int) -> tuple[np.ndarray, np.ndarray]:
        ...


def _box_bounds(box: np.ndarray):
    mins = box.min(axis=0)
    maxs = box.max(axis=0)
    ranges = maxs - mins
    return mins, maxs, ranges


class MedianCutQuantizer:
    """Classic median-cut algorithm operating on RGB pixel buckets."""

    def quantize_pixels(self, pixels: np.ndarray, max_colors: int) -> tuple[np.ndarray, np.ndarray]:
        pixels = pixels.reshape(-1, 3).astype(np.float64)
        n = pixels.shape[0]
        k = max(1, min(max_colors, n))

        boxes = [pixels]
        while len(boxes) < k:
            target_idx = -1
            target_range = -1.0
            target_ch = 0
            for i, b in enumerate(boxes):
                if b.shape[0] < 2:
                    continue
                _, _, ranges = _box_bounds(b)
                ch = int(np.argmax(ranges))
                if ranges[ch] > target_range:
                    target_range = ranges[ch]
                    target_idx = i
                    target_ch = ch
            if target_idx < 0:
                break
            box = boxes.pop(target_idx)
            order = np.argsort(box[:, target_ch])
            box = box[order]
            mid = box.shape[0] // 2
            boxes.append(box[:mid])
            boxes.append(box[mid:])

        reps = np.array([b.mean(axis=0) for b in boxes], dtype=np.float64)
        d = np.linalg.norm(pixels[:, None, :] - reps[None, :, :], axis=2)
        labels = np.argmin(d, axis=1)
        reps_uint8 = np.clip(reps, 0, 255).astype(np.uint8)
        return reps_uint8, labels

    def quantize(self, image: np.ndarray, max_colors: int) -> tuple[np.ndarray, np.ndarray]:
        h, w = image.shape[:2]
        reps, labels = self.quantize_pixels(image.reshape(-1, 3), max_colors)
        return reps, labels.reshape(h, w)


class KMeansQuantizer:
    """scikit-learn based KMeans quantizer."""

    def __init__(self, seed: int = 42, sample: int = 10000) -> None:
        self.seed = seed
        self.sample = sample

    def quantize_pixels(self, pixels: np.ndarray, max_colors: int) -> tuple[np.ndarray, np.ndarray]:
        from sklearn.cluster import KMeans

        pixels = pixels.reshape(-1, 3).astype(np.float64)
        n = pixels.shape[0]
        k = max(1, min(max_colors, n))

        if n > self.sample:
            rng = np.random.default_rng(self.seed)
            idx = rng.choice(n, size=self.sample, replace=False)
            fit_pixels = pixels[idx]
        else:
            fit_pixels = pixels

        km = KMeans(n_clusters=k, random_state=self.seed, n_init=4)
        km.fit(fit_pixels)
        reps = km.cluster_centers_
        labels = km.predict(pixels)
        reps_uint8 = np.clip(reps, 0, 255).astype(np.uint8)
        return reps_uint8, labels

    def quantize(self, image: np.ndarray, max_colors: int) -> tuple[np.ndarray, np.ndarray]:
        h, w = image.shape[:2]
        reps, labels = self.quantize_pixels(image.reshape(-1, 3), max_colors)
        return reps, labels.reshape(h, w)


def make_quantizer(cfg: QuantizerCfg, seed: int = 42) -> Quantizer:
    if cfg is QuantizerCfg.MEDIAN_CUT:
        return MedianCutQuantizer()
    if cfg is QuantizerCfg.KMEANS:
        return KMeansQuantizer(seed=seed)
    raise ValueError(f"Unknown quantizer: {cfg}")


__all__ = [
    "Quantizer",
    "MedianCutQuantizer",
    "KMeansQuantizer",
    "make_quantizer",
]
