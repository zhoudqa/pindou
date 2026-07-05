"""RGB <-> CIE-LAB color space conversion.

Reference: Bruce Lindbloom's formulas (D65 illuminant, sRGB).
"""
from __future__ import annotations

import numpy as np

# sRGB -> XYZ matrix (D65)
_M_RGB2XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
], dtype=np.float64)

# D65 reference white
_XN, _YN, _ZN = 0.95047, 1.0, 1.08883


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    """Inverse sRGB gamma companding."""
    return np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)


def _f_lab(t: np.ndarray) -> np.ndarray:
    """CIE standard nonlinearity for LAB."""
    delta = 6.0 / 29.0
    return np.where(t > delta ** 3, t ** (1.0 / 3.0), t / (3 * delta * delta) + 4.0 / 29.0)


def rgb_to_lab(rgb) -> np.ndarray:
    """Convert RGB to LAB.

    Accepts a single ``(3,)`` array or a ``(..., 3)`` array with values 0-255.
    Returns LAB with L in [0, 100].
    """
    arr = np.asarray(rgb, dtype=np.float64)
    scalar_input = arr.ndim == 1
    flat = arr.reshape(-1, 3) / 255.0
    linear = srgb_to_linear(flat)
    xyz = linear @ _M_RGB2XYZ.T
    xyz[:, 0] /= _XN
    xyz[:, 1] /= _YN
    xyz[:, 2] /= _ZN
    fx = _f_lab(xyz[:, 0])
    fy = _f_lab(xyz[:, 1])
    fz = _f_lab(xyz[:, 2])
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    lab = np.stack([L, a, b], axis=-1)
    return lab[0] if scalar_input else lab.reshape(arr.shape)


def rgb1_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """Convenience: single RGB tuple -> LAB tuple."""
    lab = rgb_to_lab(np.array(rgb, dtype=np.float64))
    return (float(lab[0]), float(lab[1]), float(lab[2]))


__all__ = ["rgb_to_lab", "rgb1_to_lab", "srgb_to_linear"]
