"""Excel renderer (spec section 13).

Sheet1: the pattern grid (colored cells labeled with color codes)
Sheet2: color statistics (code / count)
Sheet3: color information (code / name / hex / rgb / count)
"""
from __future__ import annotations

from functools import lru_cache

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from config import Config
from models import Pattern
from statistics import Stats
from utils import text_color_for_bg

_GRID_GRAY = "B4B4B4"  # renderer_png._GRID_GRAY (180, 180, 180)
_GRID_RED = "DC2828"   # renderer_png._GRID_RED (220, 40, 40)
_SIDE_GRAY = Side(style="thin", color=_GRID_GRAY)
_SIDE_RED = Side(style="medium", color=_GRID_RED)


def _argb(hex_: str) -> str:
    """8-char ARGB with opaque alpha for openpyxl fills.

    A 6-char "000000" is silently dropped by openpyxl (it normalizes to the
    unset-default color), leaving a colorless fill that Excel renders white;
    "FF000000" survives. Excel ignores the alpha byte for solid fills.
    """
    h = hex_.lstrip("#")
    return h if len(h) == 8 else f"FF{h}"


@lru_cache(maxsize=16)
def _grid_border(left_red: bool, right_red: bool,
                 top_red: bool, bottom_red: bool) -> Border:
    """Cell border matching the PNG grid: red guides every 5 cells, gray lines."""
    return Border(
        left=_SIDE_RED if left_red else _SIDE_GRAY,
        right=_SIDE_RED if right_red else _SIDE_GRAY,
        top=_SIDE_RED if top_red else _SIDE_GRAY,
        bottom=_SIDE_RED if bottom_red else _SIDE_GRAY,
    )


def render_excel(pattern: Pattern, stats: Stats, config: Config, output: str) -> None:
    wb = Workbook()

    # Sheet 1: pattern grid
    ws = wb.active
    ws.title = "Pattern"
    center = Alignment(horizontal="center", vertical="center")
    for y in range(pattern.height):
        ws.row_dimensions[y + 2].height = 26
        for x in range(pattern.width):
            color = pattern.cells[y][x].color
            value = "" if color.transparent else color.code
            cell = ws.cell(row=y + 2, column=x + 2, value=value)
            if color.transparent:
                cell.fill = PatternFill("solid", fgColor="ECECEC")
            else:
                cell.fill = PatternFill("solid", fgColor=_argb(color.hex))
                txt = "%02X%02X%02X" % text_color_for_bg(color.rgb)
                cell.font = Font(color=txt, size=8, bold=True)
            cell.alignment = center
            if config.show_grid:
                cell.border = _grid_border(
                    x % 5 == 0, (x + 1) % 5 == 0, y % 5 == 0, (y + 1) % 5 == 0,
                )
    # axis headers
    ws.cell(row=1, column=1, value="")
    for x in range(pattern.width):
        c = ws.cell(row=1, column=x + 2, value=x + 1)
        c.font = Font(bold=True)
        c.alignment = center
    for y in range(pattern.height):
        c = ws.cell(row=y + 2, column=1, value=y + 1)
        c.font = Font(bold=True)
        c.alignment = center
    ws.column_dimensions["A"].width = 5
    for x in range(pattern.width):
        ws.column_dimensions[get_column_letter(x + 2)].width = 5

    # Sheet 2: statistics
    ws2 = wb.create_sheet("Statistics")
    ws2.append(["Code", "Color", "Count"])
    for col in (1, 2, 3):
        ws2.cell(row=1, column=col).font = Font(bold=True)
    for i, (code, hex_, count) in enumerate(stats.counts, start=2):
        ws2.cell(row=i, column=1, value=code)
        cc = ws2.cell(row=i, column=2, value=hex_)
        cc.fill = PatternFill("solid", fgColor=_argb(hex_))
        ws2.cell(row=i, column=3, value=count)
    total_row = len(stats.counts) + 2
    ws2.cell(row=total_row, column=1, value="Total Colors").font = Font(bold=True)
    ws2.cell(row=total_row, column=2, value=stats.total_colors)
    ws2.cell(row=total_row + 1, column=1, value="Total Beads").font = Font(bold=True)
    ws2.cell(row=total_row + 1, column=2, value=stats.total_beads)
    for col, w in zip("ABC", (10, 14, 10)):
        ws2.column_dimensions[col].width = w

    # Sheet 3: color information
    ws3 = wb.create_sheet("Colors")
    ws3.append(["Code", "Name", "Hex", "R", "G", "B", "Count"])
    for col in range(1, 8):
        ws3.cell(row=1, column=col).font = Font(bold=True)
    code_to_count = {c[0]: c[2] for c in stats.counts}
    seen = set()
    row = 2
    for color in pattern.iter_colors():
        if color.transparent or color.code in seen:
            continue
        seen.add(color.code)
        ws3.cell(row=row, column=1, value=color.code)
        ws3.cell(row=row, column=2, value=color.name)
        cc = ws3.cell(row=row, column=3, value=color.hex)
        cc.fill = PatternFill("solid", fgColor=_argb(color.hex))
        ws3.cell(row=row, column=4, value=color.rgb[0])
        ws3.cell(row=row, column=5, value=color.rgb[1])
        ws3.cell(row=row, column=6, value=color.rgb[2])
        ws3.cell(row=row, column=7, value=code_to_count.get(color.code, 0))
        row += 1
    for col, w in zip("ABCDEFG", (10, 22, 10, 6, 6, 6, 10)):
        ws3.column_dimensions[col].width = w

    wb.save(output)


__all__ = ["render_excel"]
