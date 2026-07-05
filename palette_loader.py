"""Palette loading.

Loads a palette JSON file and computes LAB values at load time (spec section 6).
The palette data is fully independent of code and lives in ``palette/*.json``.
"""
from __future__ import annotations

import json
import os
from typing import Iterable, Optional

import numpy as np

from lab import rgb_to_lab
from models import PaletteColor

DEFAULT_PALETTE_PATH = os.path.join(os.path.dirname(__file__), "palette", "artkal221.json")
PRESETS_DIR = os.path.join(os.path.dirname(__file__), "presets")

_master_cache: Optional[list["PaletteColor"]] = None
_preset_cache: dict[str, list["PaletteColor"]] = {}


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


def _load_master_cached() -> list[PaletteColor]:
    """Return the full master palette, loading it once and caching the result."""
    global _master_cache
    if _master_cache is None:
        _master_cache = load_palette()
    return _master_cache


def list_presets() -> list[dict]:
    """Scan ``presets/*.json`` and return a catalog sorted by color count.

    Each entry: ``{"id": "48", "name": "Artkal Mini 48", "count": 48,
    "series": "Mini 2.6mm"}``.
    """
    catalog: list[dict] = []
    if not os.path.isdir(PRESETS_DIR):
        return catalog
    for fname in os.listdir(PRESETS_DIR):
        if not (fname.startswith("preset") and fname.endswith(".json")):
            continue
        path = os.path.join(PRESETS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        num = fname[len("preset"):-len(".json")]
        if not num.isdigit():
            continue
        catalog.append({
            "id": num,
            "name": data.get("name", f"Artkal Mini {num}"),
            "count": data.get("totalColors", len(data.get("colors", []))),
            "series": data.get("series", "Mini 2.6mm"),
        })
    catalog.sort(key=lambda p: int(p["id"]))
    return catalog


def load_preset_palette(preset_id: str) -> list[PaletteColor]:
    """Return the master palette filtered to the codes listed in a preset file.

    ``preset_id`` is the numeric suffix, e.g. ``"48"`` -> ``presets/preset48.json``.
    The returned list keeps full color data (rgb/lab) from the master palette,
    restricted to the preset's codes. This guarantees that downstream mapping
    can only ever select colors that exist in the preset.
    """
    if preset_id in _preset_cache:
        return _preset_cache[preset_id]
    path = os.path.join(PRESETS_DIR, f"preset{preset_id}.json")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Preset not found: preset{preset_id}.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    codes = {str(c).strip() for c in data.get("colors", [])}
    master = _load_master_cached()
    filtered = [c for c in master if c.code in codes]
    if not filtered:
        raise ValueError(f"Preset preset{preset_id}.json has no colors matching the master palette")
    _preset_cache[preset_id] = filtered
    return filtered


__all__ = [
    "load_palette",
    "load_preset_palette",
    "list_presets",
    "DEFAULT_PALETTE_PATH",
    "PRESETS_DIR",
]
