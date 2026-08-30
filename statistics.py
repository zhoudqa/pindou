"""Color statistics (spec section 10).

Counts each palette color in a pattern, sorted by code ascending.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re

from models import Pattern


def _natural_key(code: str) -> list:
    """Split code into alpha/numeric parts so A2 < A10 naturally."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", code)]


@dataclass
class Stats:
    """Aggregated color counts for a pattern."""

    counts: list[tuple[str, str, int]]  # (code, hex, count) sorted asc by code
    total_beads: int
    total_colors: int


def compute_statistics(pattern: Pattern) -> Stats:
    counter: Counter[str] = Counter()
    hex_by_code: dict[str, str] = {}
    for color in pattern.iter_colors():
        if color.transparent:
            continue  # H1 / empty cells are filtered out of all counts
        counter[color.code] += 1
        hex_by_code[color.code] = color.hex
    ordered = sorted(counter.items(), key=lambda kv: _natural_key(kv[0]))
    counts = [(code, hex_by_code[code], n) for code, n in ordered]
    return Stats(
        counts=counts,
        total_beads=sum(counter.values()),
        total_colors=len(counter),
    )


__all__ = ["Stats", "compute_statistics"]
