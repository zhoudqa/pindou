"""Palette loading.

Loads a palette JSON file and computes LAB values at load time (spec section 6).
The palette data is fully independent of code and lives in ``palette/*.json``.
"""
from __future__ import annotations

import json
import os
from typing import Iterable

import numpy as np

from lab import rgb_to_lab
from models import PaletteColor

DEFAULT_PALETTE_PATH = os.path.join(os.path.dirname(__file__), "palette", "artkal221.json")


def _entry_colors(data) -> Iterable[dict]:
    """Return the list of color entries from either supported JSON shapes."""
    if isinstance(data, dict):
        if "colors" in data and isinstance(data["colors"], list):
            return data["colors"]
        # dict-of-codes shape: {"A1": {"rgb":[...]}, ...}
        out = []
        for code, vals in data.items():
            if isinstance(vals, dict):
                e = {"code": str(code)}
                e.update(vals)
                out.append(e)
        return out
    if isinstance(data, list):
        return data
    raise ValueError("Unsupported palette JSON structure")


def load_palette(path: str | None = None) -> list[PaletteColor]:
    """Load a palette file into a list of :class:`PaletteColor`.

    Skips entries without valid RGB data (e.g. transparent beads).
    LAB is computed automatically if missing.
    """
    path = path or DEFAULT_PALETTE_PATH
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    entries = list(_entry_colors(data))
    # Separate transparent entries (rgb is None / hex 'transparent') which act
    # as the special "no bead" color (e.g. Artkal H1) from solid colors.
    transparent_entries = [e for e in entries if not e.get("rgb")]
    valid = [e for e in entries if e.get("rgb")]
    if not valid:
        raise ValueError(f"No valid RGB entries found in palette {path}")

    rgbs = np.array([e["rgb"] for e in valid], dtype=np.float64)
    labs = rgb_to_lab(rgbs)

    colors: list[PaletteColor] = []
    # Transparent colors first (e.g. H1). rgb/lab are placeholders; matching
    # never selects them because the mapper is built from non-transparent only.
    for e in transparent_entries:
        colors.append(PaletteColor(
            code=str(e.get("code", "")).strip(),
            rgb=(0, 0, 0),
            lab=(0.0, 0.0, 0.0),
            hex=str(e.get("hex", "")),
            name=str(e.get("name", "Transparent")),
            transparent=True,
        ))
    for e, lab in zip(valid, labs):
        rgb = tuple(int(c) for c in e["rgb"])
        lab_t = (float(lab[0]), float(lab[1]), float(lab[2]))
        colors.append(PaletteColor(
            code=str(e.get("code", "")).strip(),
            rgb=rgb,
            lab=lab_t,
            hex=str(e.get("hex", "")) or f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}",
            name=str(e.get("name", "")),
        ))
    return colors


__all__ = ["load_palette", "DEFAULT_PALETTE_PATH"]
