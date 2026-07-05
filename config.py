"""Configuration for the bead pattern generator (spec section 2)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Quantizer(str, Enum):
    MEDIAN_CUT = "median_cut"
    KMEANS = "kmeans"


class ColorMetric(str, Enum):
    CIEDE2000 = "ciede2000"
    CIE76 = "cie76"


class CropMode(str, Enum):
    CONTAIN = "contain"
    COVER = "cover"


@dataclass
class Config:
    input: str = ""
    output: str = "output.png"
    width: int = 49
    height: int = 52
    palette: str = ""
    max_colors: int = 20
    dither: bool = True
    quantizer: Quantizer = Quantizer.MEDIAN_CUT
    color_metric: ColorMetric = ColorMetric.CIEDE2000
    crop_mode: CropMode = CropMode.CONTAIN
    board_size: int = 29
    font_size: Optional[int] = None
    show_grid: bool = True
    show_axis: bool = True
    export_pdf: bool = False
    export_excel: bool = False
    seed: int = 42
    auto_trim: bool = True
    trim_margin: int = 2  # empty layers to keep around content

    def cell_size(self, width: Optional[int] = None, height: Optional[int] = None) -> int:
        """Pick a cell size in px (24-40) that fits the board_size constraint."""
        cols = width or self.width
        rows = height or self.height
        # Largest cell size that keeps one board block readable, clamped 24-40.
        target = min(40, max(24, 800 // max(cols, rows)))
        return target


__all__ = ["Config", "Quantizer", "ColorMetric", "CropMode"]
