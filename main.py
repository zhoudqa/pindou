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
from config import ColorMetric, Config, CropMode, Quantizer
from dithering import map_to_subset
from image_loader import load_image
from mapper import PaletteMapper
from models import Cell, Pattern
from palette_loader import DEFAULT_PALETTE_PATH, load_palette
from quantizer import make_quantizer
from resize import resize_image
from statistics import compute_statistics


def build_pattern(
    image: np.ndarray,
    config: Config,
    palette,
) -> Pattern:
    """Run the core pipeline and return the :class:`Pattern`."""
    utils.set_seed(config.seed)

    resized = resize_image(image, config.width, config.height, config.crop_mode)
    quantizer = make_quantizer(config.quantizer, seed=config.seed)
    reps, _ = quantizer.quantize(resized, config.max_colors)

    mapper = PaletteMapper(palette, metric=config.color_metric)
    subset = []
    seen = set()
    for r in reps:
        pc = mapper.find_nearest((int(r[0]), int(r[1]), int(r[2])))
        if pc.code not in seen:
            seen.add(pc.code)
            subset.append(pc)

    labels = map_to_subset(resized, subset, enabled=config.dither)

    cells = [
        [Cell(x=x, y=y, color=subset[labels[y, x]]) for x in range(config.width)]
        for y in range(config.height)
    ]
    return Pattern(width=config.width, height=config.height, cells=cells)


def parse_args(argv: Optional[Sequence[str]] = None) -> Config:
    p = argparse.ArgumentParser(
        prog="bead-pattern",
        description="Convert an image into an Artkal 221 bead pattern chart.",
    )
    p.add_argument("input", help="input image path (jpg/png/webp/bmp)")
    p.add_argument("--output", default="output.png", help="output path")
    p.add_argument("--width", type=int, required=True, help="grid columns")
    p.add_argument("--height", type=int, required=True, help="grid rows")
    p.add_argument("--palette", default="", help="palette json path")
    p.add_argument("--max-colors", type=int, default=20)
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
    p.add_argument("--title", default="Bead Pattern")

    a = p.parse_args(argv)

    cfg = Config(
        input=a.input,
        output=a.output,
        width=a.width,
        height=a.height,
        palette=a.palette,
        max_colors=a.max_colors,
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
    )
    cfg._title = a.title  # type: ignore[attr-defined]
    return cfg


def run(cfg: Config) -> Pattern:
    palette = load_palette(cfg.palette or None)
    image = load_image(cfg.input)
    t0 = time.time()
    pattern = build_pattern(image, cfg, palette)
    stats = compute_statistics(pattern)
    dt = time.time() - t0
    print(f"[pipeline] {cfg.width}x{cfg.height} -> "
          f"{stats.total_colors} colors, {stats.total_beads} beads ({dt:.2f}s)")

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
        render_excel(pattern, stats, xlsx_path)
        print(f"[render] Excel -> {xlsx_path}")

    return pattern


def main(argv: Optional[Sequence[str]] = None) -> int:
    cfg = parse_args(argv)
    run(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
