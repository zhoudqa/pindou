"""PDF renderer (spec section 12).

A4 pages at 300 DPI density. Large patterns are automatically paginated so
each page renders a tiled region of the grid. A final page lists the color
statistics.
"""
from __future__ import annotations

from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as rl_canvas

from config import Config
from models import Pattern
from statistics import Stats
from utils import text_color_for_bg

# A4 in points
_PAGE_W, _PAGE_H = A4
_MARGIN = 28
_DPI = 300  # reported density (vector drawing used internally)


def render_pdf(
    pattern: Pattern,
    stats: Stats,
    config: Config,
    output: str,
    title: str = "Bead Pattern",
) -> None:
    cols, rows = pattern.width, pattern.height
    cell = config.font_size or _auto_cell(pattern)

    avail_w = _PAGE_W - _MARGIN * 2
    avail_h = _PAGE_H - _MARGIN * 2 - 50  # header
    cols_per_page = max(1, int(avail_w // cell))
    rows_per_page = max(1, int(avail_h // cell))

    c = rl_canvas.Canvas(output, pagesize=A4)
    c.setTitle(title)

    for ry in range(0, rows, rows_per_page):
        for rx in range(0, cols, cols_per_page):
            _draw_grid_page(c, pattern, rx, ry, cols_per_page, rows_per_page,
                            cell, title)

    _draw_stats_page(c, stats, title)
    c.save()


def _auto_cell(pattern: Pattern) -> int:
    return max(18, min(40, 900 // max(pattern.width, pattern.height)))


def _draw_grid_page(c, pattern, rx, ry, cpp, rpp, cell, title):
    x0 = _MARGIN
    y_top = _PAGE_H - _MARGIN - 24
    c.setFont("Helvetica-Bold", 14)
    c.drawString(x0, _PAGE_H - _MARGIN, title)
    c.setFont("Helvetica", 9)
    c.drawString(x0, _PAGE_H - _MARGIN - 14,
                 f"Cols {rx + 1}-{min(rx + cpp, pattern.width)}   "
                 f"Rows {ry + 1}-{min(ry + rpp, pattern.height)}   "
                 f"size {pattern.width}x{pattern.height}")

    # axis offset
    ax = 18
    base_x = x0 + ax
    base_y = y_top - rpp * cell  # bottom of region; we draw upward

    # axis numbers
    c.setFont("Helvetica", max(5, int(cell * 0.3)))
    for i in range(cpp):
        gx = rx + i
        if gx >= pattern.width:
            break
        cx = base_x + i * cell + cell / 2
        c.drawCentredString(cx, y_top + 2, str(gx + 1))
    for j in range(rpp):
        gy = ry + j
        if gy >= pattern.height:
            break
        cy = y_top - j * cell - cell / 2
        c.drawRightString(base_x - 2, cy - 3, str(gy + 1))

    code_font = max(5, int(cell * 0.3))
    c.setFont("Helvetica", code_font)
    for j in range(rpp):
        gy = ry + j
        if gy >= pattern.height:
            break
        for i in range(cpp):
            gx = rx + i
            if gx >= pattern.width:
                break
            color = pattern.cells[gy][gx].color
            px = base_x + i * cell
            py = y_top - (j + 1) * cell
            if color.transparent:
                c.setFillColorRGB(0.92, 0.92, 0.92)
                c.rect(px, py, cell, cell, fill=1, stroke=0)
                continue
            c.setFillColorRGB(*[v / 255 for v in color.rgb])
            c.rect(px, py, cell, cell, fill=1, stroke=0)
            txt = text_color_for_bg(color.rgb)
            c.setFillColorRGB(*[v / 255 for v in txt])
            c.drawCentredString(px + cell / 2, py + (cell - code_font) / 2 + 1,
                                color.code)

    # grid lines
    c.setLineWidth(0.25)
    red_line = (0.86, 0.16, 0.16)
    gray_line = (0.86, 0.86, 0.86)
    for i in range(cpp + 1):
        gx = rx + i
        red = (gx % 10 == 0)
        c.setStrokeColorRGB(*(red_line if red else gray_line))
        c.setLineWidth(0.8 if red else 0.25)
        px = base_x + i * cell
        c.line(px, y_top, px, y_top - rpp * cell)
    for j in range(rpp + 1):
        gy = ry + j
        red = (gy % 10 == 0)
        c.setStrokeColorRGB(*(red_line if red else gray_line))
        c.setLineWidth(0.8 if red else 0.25)
        py = y_top - j * cell
        c.line(base_x, py, base_x + cpp * cell, py)

    c.showPage()


def _draw_stats_page(c, stats: Stats, title: str):
    c.setFont("Helvetica-Bold", 14)
    c.drawString(_MARGIN, _PAGE_H - _MARGIN, f"{title} - Color Statistics")
    c.setFont("Helvetica", 11)
    y = _PAGE_H - _MARGIN - 34
    c.drawString(_MARGIN, y, f"Total Colors: {stats.total_colors}    "
                             f"Total Beads: {stats.total_beads}")
    y -= 24
    col_w = 130
    per_row = max(1, int((_PAGE_W - _MARGIN * 2) // col_w))
    chip_h = 18
    c.setFont("Helvetica", 9)
    for i, (code, hex_, count) in enumerate(stats.counts):
        col = i % per_row
        row = i // per_row
        cx = _MARGIN + col * col_w
        cy = y - row * chip_h
        if cy < _MARGIN:
            c.showPage()
            c.setFont("Helvetica", 9)
            y = _PAGE_H - _MARGIN
            cy = y
            row = 0
        rgb = _hex_to_rgb(hex_)
        c.setFillColorRGB(*[v / 255 for v in rgb])
        c.rect(cx, cy, chip_h, chip_h, fill=1, stroke=0)
        txt = text_color_for_bg(rgb)
        c.setFillColorRGB(*[v / 255 for v in txt])
        c.drawCentredString(cx + chip_h / 2, cy + 4, "?")
        c.setFillColorRGB(0.1, 0.1, 0.1)
        c.drawString(cx + chip_h + 4, cy + 4, f"{code}  {count}")
    c.showPage()


def _hex_to_rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    return (255, 255, 255)


__all__ = ["render_pdf"]
