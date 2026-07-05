"""PNG renderer (spec section 11).

Renders a pattern as a Taobao-style bead chart:
  Title
  ┌──────────────┐
  │  grid + axis │   (cells colored, code labels, 10-grid red lines)
  └──────────────┘
  Color statistics   (chips with code+count, totals)
"""
from __future__ import annotations

import os
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

from config import Config
from models import Pattern
from statistics import Stats
from utils import text_color_for_bg

_AXIS = 28          # axis number strip thickness (px)
_TITLE = 40         # title bar height
_PAD = 16           # outer padding
_STATS_PAD = 14     # padding around the statistics area
_GRID_GRAY = (180, 180, 180)
_GRID_RED = (220, 40, 40)


def _load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _font_size_for_cell(cell: int) -> int:
    return max(8, min(int(cell * 0.34), 18))


def render_png(
    pattern: Pattern,
    stats: Stats,
    config: Config,
    output: Optional[str] = None,
    title: str = "Bead Pattern",
) -> Image.Image:
    """Render the pattern to a PIL Image and optionally save it."""
    cell = config.font_size and max(24, config.font_size) or _auto_cell(pattern)
    fs = _font_size_for_cell(cell)
    font = _load_font(fs)
    title_font = _load_font(max(18, int(cell * 0.6)))
    small_font = _load_font(max(10, int(cell * 0.34)))

    cols, rows = pattern.width, pattern.height

    grid_w = cols * cell
    grid_h = rows * cell
    left_axis = _AXIS if config.show_axis else 0
    top_axis = _AXIS if config.show_axis else 0

    # Statistics area dimensions
    chip_w, chip_h, chips_per_row = _stats_layout(stats, grid_w, small_font)

    stats_h = 0
    if stats.counts:
        rows_n = (len(stats.counts) + chips_per_row - 1) // chips_per_row
        stats_h = _STATS_PAD * 2 + rows_n * chip_h + chip_h  # totals row

    img_w = _PAD * 2 + left_axis + grid_w
    img_h = _PAD * 2 + _TITLE + top_axis + grid_h + stats_h + _PAD

    canvas = Image.new("RGB", (img_w, img_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    # Title
    draw.text((_PAD, _PAD), title, fill=(20, 20, 20), font=title_font)
    dims = f"{cols} x {rows}    Colors: {stats.total_colors}    Beads: {stats.total_beads}"
    tb = draw.textbbox((0, 0), dims, font=small_font)
    draw.text((img_w - _PAD - (tb[2] - tb[0]), _PAD + 8), dims,
              fill=(80, 80, 80), font=small_font)

    grid_x0 = _PAD + left_axis
    grid_y0 = _PAD + _TITLE + top_axis

    # Axis numbers
    if config.show_axis:
        for x in range(cols):
            cx = grid_x0 + x * cell + cell // 2
            num = str(x + 1)
            nb = draw.textbbox((0, 0), num, font=small_font)
            draw.text((cx - (nb[2] - nb[0]) // 2,
                       grid_y0 - top_axis + (top_axis - (nb[3] - nb[1])) // 2),
                      num, fill=(60, 60, 60), font=small_font)
        for y in range(rows):
            cy = grid_y0 + y * cell + cell // 2
            num = str(y + 1)
            nb = draw.textbbox((0, 0), num, font=small_font)
            draw.text((grid_x0 - left_axis + (left_axis - (nb[2] - nb[0])) // 2,
                       cy - (nb[3] - nb[1]) // 2),
                      num, fill=(60, 60, 60), font=small_font)

    # Cells
    EMPTY_FILL = (236, 236, 236)
    for y in range(rows):
        for x in range(cols):
            color = pattern.cells[y][x].color
            x0 = grid_x0 + x * cell
            y0 = grid_y0 + y * cell
            if color.transparent:
                draw.rectangle([x0, y0, x0 + cell, y0 + cell], fill=EMPTY_FILL)
                continue
            draw.rectangle([x0, y0, x0 + cell, y0 + cell], fill=color.rgb)
            txt_color = text_color_for_bg(color.rgb)
            tb = draw.textbbox((0, 0), color.code, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            draw.text((x0 + (cell - tw) // 2 - tb[0], y0 + (cell - th) // 2 - tb[1]),
                      color.code, fill=txt_color, font=font)

    # Grid lines
    if config.show_grid:
        for x in range(cols + 1):
            color = _GRID_RED if x % 10 == 0 else _GRID_GRAY
            w = 2 if x % 10 == 0 else 1
            xx = grid_x0 + x * cell
            draw.line([xx, grid_y0, xx, grid_y0 + grid_h], fill=color, width=w)
        for y in range(rows + 1):
            color = _GRID_RED if y % 10 == 0 else _GRID_GRAY
            w = 2 if y % 10 == 0 else 1
            yy = grid_y0 + y * cell
            draw.line([grid_x0, yy, grid_x0 + grid_w, yy], fill=color, width=w)

    # Statistics
    if stats.counts:
        sy0 = grid_y0 + grid_h + _PAD
        _draw_stats(draw, stats, grid_x0, sy0, chips_per_row, chip_w, chip_h,
                    small_font, img_w - _PAD)

    if output:
        canvas.save(output)
    return canvas


def _auto_cell(pattern: Pattern) -> int:
    return max(24, min(40, 900 // max(pattern.width, pattern.height)))


def _stats_layout(stats: Stats, grid_w: int, font) -> tuple[int, int, int]:
    chip_w = 96
    chip_h = max(26, font.size + 16)
    chips_per_row = max(1, grid_w // chip_w)
    return chip_w, chip_h, chips_per_row


def _draw_stats(draw, stats, x0, y0, per_row, chip_w, chip_h, font, right_edge):
    label = f"Color Statistics"
    draw.text((x0, y0), label, fill=(20, 20, 20), font=font)
    y = y0 + chip_h
    for i, (code, hex_, count) in enumerate(stats.counts):
        col = i % per_row
        row = i // per_row
        cx = x0 + col * chip_w
        cy = y + row * chip_h
        rgb = _hex_to_rgb(hex_)
        draw.rectangle([cx, cy, cx + chip_w - 4, cy + chip_h - 4], fill=rgb,
                       outline=(120, 120, 120))
        txt = text_color_for_bg(rgb)
        text = f"{code} {count}"
        draw.text((cx + 6, cy + (chip_h - 4 - font.size) // 2 - 2), text,
                  fill=txt, font=font)
    rows_n = (len(stats.counts) + per_row - 1) // per_row
    ty = y + rows_n * chip_h + 6
    summary = (f"Total Colors: {stats.total_colors}      "
               f"Total Beads: {stats.total_beads}")
    draw.text((x0, ty), summary, fill=(20, 20, 20), font=font)


def _hex_to_rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    return (255, 255, 255)


__all__ = ["render_png"]
