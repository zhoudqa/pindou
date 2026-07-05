"""Miscellaneous helpers."""
from __future__ import annotations

import random

import numpy as np


def relative_luminance(rgb) -> float:
    """WCAG sRGB relative luminance in [0, 1]."""
    arr = np.asarray(rgb, dtype=np.float64) / 255.0
    arr = np.where(arr > 0.03928, ((arr + 0.055) / 1.055) ** 2.4, arr / 12.92)
    return float(0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2])


def text_color_for_bg(rgb) -> tuple[int, int, int]:
    """Return black or white text color for best contrast on ``rgb``."""
    return (0, 0, 0) if relative_luminance(rgb) >= 0.5 else (255, 255, 255)


def set_seed(seed: int = 42) -> None:
    """Make randomized algorithms deterministic (spec requirement: repeatable)."""
    random.seed(seed)
    np.random.seed(seed)


__all__ = ["relative_luminance", "text_color_for_bg", "set_seed"]
