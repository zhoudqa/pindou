"""Bead Pattern Generator (Artkal 221) - CLI entrypoint.

Pipeline (spec section 3):
  load -> resize -> quantize -> palette mapping -> (optional dithering)
        -> pattern matrix -> statistics -> PNG / PDF / Excel
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Optional, Sequence

import numpy as np

import utils
from autocrop import content_bbox, crop_to_content
from config import ColorMetric, Config, CropMode, Quantizer
from dithering import EMPTY, map_to_subset
from image_loader import load_with_alpha
from mapper import PaletteMapper
from models import Cell, PaletteColor, Pattern
from palette_loader import list_presets, load_preset_palette
from quantizer import make_quantizer
from resize import resize_pair
from statistics import compute_statistics


def build_pattern(
    rgb: np.ndarray,
    empty_mask: np.ndarray,
    config: Config,
    palette,
) -> Pattern:
    """Run the core pipeline and return the :class:`Pattern`.

    ``rgb`` and ``empty_mask`` describe the source image (empty = transparent /
    white pixels destined to become the H1/no-bead color). The source is first
    auto-cropped to its content (keeping ~``trim_margin`` empty layers), then
    resized to the bead grid.
    """
    utils.set_seed(config.seed)

    transparent_colors = [c for c in palette if c.transparent]
    solid = [c for c in palette if not c.transparent]
    if transparent_colors:
        empty_color = transparent_colors[0]
    else:
        empty_color = PaletteColor(
            code="H1", rgb=(235, 235, 235),
            lab=tuple(float(v) for v in __import__("lab").rgb1_to_lab((235, 235, 235))),
            hex="#EBEBEB", name="Empty", transparent=True,
        )

    src_h, src_w = rgb.shape[:2]
    if config.auto_trim:
        bbox = content_bbox(empty_mask)
        if bbox is not None:
            y0, y1, x0, x1 = bbox
            ch = max(1, y1 - y0 + 1)
            cw = max(1, x1 - x0 + 1)
            # source-px margin that maps to ~trim_margin grid cells around content
            my = int(config.trim_margin * ch / max(1, config.height - 2 * config.trim_margin))
            mx = int(config.trim_margin * cw / max(1, config.width - 2 * config.trim_margin))
            rgb, empty_mask = crop_to_content(rgb, empty_mask, my, mx)

    rgb_grid, empty_grid = resize_pair(
        rgb, empty_mask, config.width, config.height, config.crop_mode
    )
    h, w = rgb_grid.shape[:2]

    quantizer = make_quantizer(config.quantizer, seed=config.seed)
    content_pixels = rgb_grid[~empty_grid]
    if content_pixels.size == 0:
        content_pixels = rgb_grid.reshape(-1, 3)
    reps, _ = quantizer.quantize_pixels(content_pixels.astype(np.uint8), len(solid))

    mapper = PaletteMapper(solid, metric=config.color_metric)
    subset: list[PaletteColor] = []
    seen = set()
    for r in reps:
        pc = mapper.find_nearest((int(r[0]), int(r[1]), int(r[2])))
        if pc.code not in seen:
            seen.add(pc.code)
            subset.append(pc)

    labels = map_to_subset(rgb_grid, subset, enabled=config.dither, empty_mask=empty_grid)

    cells = [
        [
            Cell(x=x, y=y, color=(empty_color if labels[y, x] == EMPTY else subset[labels[y, x]]))
            for x in range(w)
        ]
        for y in range(h)
    ]
    return Pattern(width=w, height=h, cells=cells)


def parse_args(argv: Optional[Sequence[str]] = None) -> Config:
    p = argparse.ArgumentParser(
        prog="bead-pattern",
        description="Convert an image into an Artkal 221 bead pattern chart.",
    )
    p.add_argument("input", help="input image path (jpg/png/webp/bmp)")
    p.add_argument("--output", default="output.png", help="output path")
    p.add_argument("--width", type=int, required=True, help="grid columns")
    p.add_argument("--height", type=int, required=True, help="grid rows")
    preset_choices = [p["id"] for p in list_presets()]
    p.add_argument("--preset", default="48", choices=preset_choices,
                   help="color preset id (matches presets/preset<N>.json)")
    p.add_argument("--dither", dest="dither", action="store_true", default=True)
    p.add_argument("--no-dither", dest="dither", action="store_false")
    p.add_argument("--quantizer", choices=[q.value for q in Quantizer],
                   default=Quantizer.MEDIAN_CUT.value)
    p.add_argument("--color-metric", choices=[m.value for m in ColorMetric],
                   default=ColorMetric.CIEDE2000.value)
    p.add_argument("--crop-mode", choices=[c.value for c in CropMode],
                   default=CropMode.CONTAIN.value)
    p.add_argument("--board-size", type=int, default=29)
    p.add_argument("--font-size", type=int, default=None)
    p.add_argument("--show-grid", dest="show_grid", action="store_true", default=True)
    p.add_argument("--no-grid", dest="show_grid", action="store_false")
    p.add_argument("--show-axis", dest="show_axis", action="store_true", default=True)
    p.add_argument("--no-axis", dest="show_axis", action="store_false")
    p.add_argument("--export-pdf", action="store_true", default=False)
    p.add_argument("--export-excel", action="store_true", default=False)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--trim", dest="auto_trim", action="store_true", default=True,
                   help="auto-crop empty (transparent/white) borders (default)")
    p.add_argument("--no-trim", dest="auto_trim", action="store_false")
    p.add_argument("--trim-margin", type=int, default=2,
                   help="empty layers to keep around content")
    p.add_argument("--title", default="Bead Pattern")

    a = p.parse_args(argv)

    cfg = Config(
        input=a.input,
        output=a.output,
        width=a.width,
        height=a.height,
        preset=a.preset,
        dither=a.dither,
        quantizer=Quantizer(a.quantizer),
        color_metric=ColorMetric(a.color_metric),
        crop_mode=CropMode(a.crop_mode),
        board_size=a.board_size,
        font_size=a.font_size,
        show_grid=a.show_grid,
        show_axis=a.show_axis,
        export_pdf=a.export_pdf,
        export_excel=a.export_excel,
        seed=a.seed,
        auto_trim=a.auto_trim,
        trim_margin=a.trim_margin,
    )
    cfg._title = a.title  # type: ignore[attr-defined]
    return cfg


def run(cfg: Config) -> Pattern:
    palette = load_preset_palette(cfg.preset)
    rgb, empty_mask = load_with_alpha(cfg.input)
    t0 = time.time()
    pattern = build_pattern(rgb, empty_mask, cfg, palette)
    stats = compute_statistics(pattern)
    dt = time.time() - t0
    empty_count = sum(1 for c in pattern.iter_colors() if c.transparent)
    print(f"[pipeline] {pattern.width}x{pattern.height} -> "
          f"{stats.total_colors} colors, {stats.total_beads} beads "
          f"(+{empty_count} empty/H1) ({dt:.2f}s)")

    title = getattr(cfg, "_title", "Bead Pattern")
    base, _ = os.path.splitext(cfg.output)

    # PNG (always)
    from renderer_png import render_png
    png_path = cfg.output if cfg.output.lower().endswith(".png") else base + ".png"
    render_png(pattern, stats, cfg, png_path, title=title)
    print(f"[render] PNG -> {png_path}")

    if cfg.export_pdf:
        from renderer_pdf import render_pdf
        pdf_path = base + ".pdf"
        render_pdf(pattern, stats, cfg, pdf_path, title=title)
        print(f"[render] PDF -> {pdf_path}")

    if cfg.export_excel:
        from renderer_excel import render_excel
        xlsx_path = base + ".xlsx"
        render_excel(pattern, stats, cfg, xlsx_path)
        print(f"[render] Excel -> {xlsx_path}")

    return pattern


def main(argv: Optional[Sequence[str]] = None) -> int:
    cfg = parse_args(argv)
    run(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
