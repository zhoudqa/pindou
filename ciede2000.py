"""CIEDE2000 color difference (vectorized numpy).

Sharma, Wu, Dalal (2005) reference implementation, with the test data
published in the HDF/Swift-Hohenberg reference set.
"""
from __future__ import annotations

import numpy as np


def ciede2000(lab1, lab2) -> np.ndarray:
    """CIEDE2000 delta E.

    Both inputs may be ``(3,)`` or matching ``(..., 3)`` arrays of LAB values.
    Returns a scalar (float) for single inputs, else an array of deltas.
    """
    a1 = np.atleast_2d(np.asarray(lab1, dtype=np.float64))
    a2 = np.atleast_2d(np.asarray(lab2, dtype=np.float64))

    L1, a1c, b1c = a1[:, 0], a1[:, 1], a1[:, 2]
    L2, a2c, b2c = a2[:, 0], a2[:, 1], a2[:, 2]

    C1 = np.sqrt(a1c ** 2 + b1c ** 2)
    C2 = np.sqrt(a2c ** 2 + b2c ** 2)
    C_bar = (C1 + C2) / 2.0

    G = 0.5 * (1.0 - np.sqrt(C_bar ** 7 / (C_bar ** 7 + 25.0 ** 7)))
    a1p = (1.0 + G) * a1c
    a2p = (1.0 + G) * a2c
    C1p = np.sqrt(a1p ** 2 + b1c ** 2)
    C2p = np.sqrt(a2p ** 2 + b2c ** 2)
    h1p = np.degrees(np.arctan2(b1c, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2c, a2p)) % 360.0

    dLp = L2 - L1
    dCp = C2p - C1p

    dhp = h2p - h1p
    dhp = np.where(np.abs(dhp) <= 180.0, dhp,
                   dhp - 360.0 * np.sign(dhp))
    dhp = np.where(C1p * C2p == 0, 0.0, dhp)
    dHp = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp / 2.0))

    Lp_bar = (L1 + L2) / 2.0
    Cp_bar = (C1p + C2p) / 2.0

    h_sum = h1p + h2p
    diff = np.abs(h1p - h2p)
    hp_bar = np.where(
        diff <= 180.0,
        h_sum / 2.0,
        np.where(h_sum < 360.0, (h_sum + 360.0) / 2.0, (h_sum - 360.0) / 2.0),
    )
    hp_bar = np.where(C1p * C2p == 0, h_sum, hp_bar)

    T = (1.0
         - 0.17 * np.cos(np.radians(hp_bar - 30.0))
         + 0.24 * np.cos(np.radians(2.0 * hp_bar))
         + 0.32 * np.cos(np.radians(3.0 * hp_bar + 6.0))
         - 0.20 * np.cos(np.radians(4.0 * hp_bar - 63.0)))

    d_theta = 30.0 * np.exp(-(((hp_bar - 275.0) / 25.0) ** 2))
    R_C = 2.0 * np.sqrt(Cp_bar ** 7 / (Cp_bar ** 7 + 25.0 ** 7))
    S_L = 1.0 + (0.015 * (Lp_bar - 50.0) ** 2) / np.sqrt(20.0 + (Lp_bar - 50.0) ** 2)
    S_C = 1.0 + 0.045 * Cp_bar
    S_H = 1.0 + 0.015 * Cp_bar * T
    R_T = -np.sin(np.radians(2.0 * d_theta)) * R_C

    kL = kC = kH = 1.0
    term_L = dLp / (kL * S_L)
    term_C = dCp / (kC * S_C)
    term_H = dHp / (kH * S_H)
    dE = np.sqrt(term_L ** 2 + term_C ** 2 + term_H ** 2
                 + R_T * term_C * term_H)

    if dE.size == 1 and np.ndim(lab1) == 1 and np.ndim(lab2) == 1:
        return float(dE[0])
    return dE.reshape(np.asarray(lab1).shape[:-1]) if np.ndim(lab1) > 1 else dE.reshape(-1)


def ciede2000_1(lab1: tuple, lab2: tuple) -> float:
    """Single LAB tuple pair -> scalar delta E."""
    return float(ciede2000(np.array(lab1), np.array(lab2)))


__all__ = ["ciede2000", "ciede2000_1"]
