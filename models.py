"""Data structures for the bead pattern generator.

Defines the core data exchange objects described in spec.md section 14.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class PaletteColor:
    """A single palette entry (e.g. an Artkal bead color).

    ``transparent`` marks the special "no bead" color (Artkal H1): pixels that
    are transparent/empty in the source map to it and are excluded from bead
    counts and rendered as blank cells.
    """

    code: str
    rgb: tuple[int, int, int]
    lab: tuple[float, float, float]
    hex: str = ""
    name: str = ""
    transparent: bool = False

    def __post_init__(self) -> None:
        if not self.hex:
            object.__setattr__(self, "hex", rgb_to_hex(self.rgb))


@dataclass
class Cell:
    """A single bead cell in the pattern grid."""

    x: int
    y: int
    color: PaletteColor


@dataclass
class Pattern:
    """The full pattern grid.

    ``cells[y][x]`` holds the Cell at column ``x``, row ``y``.
    Dimensions: height rows x width columns.
    """

    width: int
    height: int
    cells: list[list[Cell]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.cells and (len(self.cells) != self.height or
                           any(len(r) != self.width for r in self.cells)):
            raise ValueError(
                f"cells shape {len(self.cells)}x"
                f"{len(self.cells[0]) if self.cells else 0} "
                f"!= {self.height}x{self.width}"
            )

    def iter_colors(self):
        """Yield every PaletteColor in row-major order."""
        for row in self.cells:
            for cell in row:
                yield cell.color


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"#{r:02X}{g:02X}{b:02X}"


__all__ = ["PaletteColor", "Cell", "Pattern", "rgb_to_hex"]
