"""Tests for palette loader, mapper, resize, quantizer, dithering, statistics."""
import os
import tempfile

import numpy as np
import pytest
from PIL import Image

from config import Config, CropMode, ColorMetric
from palette_loader import load_palette, list_presets, load_preset_palette
from mapper import PaletteMapper
from resize import resize_image
from quantizer import MedianCutQuantizer, KMeansQuantizer
from dithering import map_to_subset
from statistics import compute_statistics
from models import Cell, PaletteColor, Pattern


def test_load_palette_artkal():
    pal = load_palette()
    assert len(pal) > 100
    # H1 is now included as the transparent/no-bead color
    assert any(p.transparent and p.code == "H1" for p in pal)
    solid = [p for p in pal if not p.transparent]
    assert all(p.rgb is not None and p.lab is not None for p in solid)
    codes = {p.code for p in pal}
    assert "A1" in codes


def test_list_presets_contains_known_sets():
    catalog = list_presets()
    ids = {p["id"] for p in catalog}
    for known in ("24", "48", "72", "96", "120", "144", "221"):
        assert known in ids, f"Missing preset {known} in catalog"
    prev = 0
    for p in catalog:
        assert int(p["id"]) > prev
        prev = int(p["id"])


def test_load_preset_palette_filters_correctly():
    preset_colors = load_preset_palette("24")
    codes = {c.code for c in preset_colors}
    assert "A4" in codes
    assert "A1" not in codes  # A1 is not in the 24-set
    assert len(codes) <= 24
    # All colors must have valid rgb/lab (except transparent H1)
    for c in preset_colors:
        if not c.transparent:
            assert c.rgb is not None
            assert c.lab is not None


def test_load_preset_palette_221_is_full_master():
    master = load_palette()
    full = load_preset_palette("221")
    assert len(full) == len(master)
    assert [c.code for c in full] == [c.code for c in master]


def test_load_preset_palette_all_codes_in_master():
    master_codes = {c.code for c in load_palette()}
    for pid in ("24", "48", "72", "221"):
        p = load_preset_palette(pid)
        for c in p:
            assert c.code in master_codes, f"Code {c.code} from preset{pid} not in master"


def test_mapper_nearest_is_itself():
    pal = load_palette()
    m = PaletteMapper(pal)
    for pc in pal[:5]:
        got = m.find_nearest(pc.rgb)
        assert got.code == pc.code


def test_mapper_nearest_black():
    pal = load_palette()
    m = PaletteMapper(pal)
    got = m.find_nearest((0, 0, 0))
    # nearest to black should be a very dark color
    lum = sum(got.rgb) / 3
    assert lum < 40


def test_mapper_batch_matches_single():
    pal = load_palette()
    m = PaletteMapper(pal)
    rgbs = np.array([[0, 0, 0], [255, 255, 255], [200, 30, 30]], dtype=np.uint8)
    idxs = m.map_indices(rgbs)
    for rgb, idx in zip(rgbs, idxs):
        assert m.find_nearest(tuple(rgb)).code == pal[int(idx)].code


def _solid(w, h, color):
    return np.tile(np.array(color, dtype=np.uint8), (h, w, 1))


def test_resize_contain_shape_and_padding():
    img = _solid(200, 100, (255, 0, 0))  # wide
    out = resize_image(img, 50, 50, CropMode.CONTAIN)
    assert out.shape == (50, 50, 3)
    # wide image contained into a square -> padding on top/bottom (white rows)
    assert (out[0, :, :] == 255).all()


def test_resize_cover_shape_no_padding():
    img = _solid(200, 100, (255, 0, 0))
    out = resize_image(img, 50, 50, CropMode.COVER)
    assert out.shape == (50, 50, 3)
    # cover fills everything -> all red
    assert (out[:, :, 0] > 200).all()


def test_resize_portrait():
    img = _solid(100, 200, (0, 255, 0))  # tall
    out = resize_image(img, 40, 60, CropMode.CONTAIN)
    assert out.shape == (60, 40, 3)


def test_median_cut_returns_k_colors():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 256, size=(20, 20, 3), dtype=np.uint8)
    reps, labels = MedianCutQuantizer().quantize(img, 8)
    assert reps.shape == (8, 3)
    assert labels.shape == (20, 20)
    assert labels.max() < 8


def test_kmeans_returns_k_colors():
    rng = np.random.default_rng(1)
    img = rng.integers(0, 256, size=(20, 20, 3), dtype=np.uint8)
    reps, labels = KMeansQuantizer(seed=0).quantize(img, 5)
    assert reps.shape[0] <= 5
    assert labels.shape == (20, 20)


def test_dithering_labels_in_range():
    pal = load_palette()
    subset = pal[:12]
    rng = np.random.default_rng(2)
    img = rng.integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    labels = map_to_subset(img, subset, enabled=True)
    assert labels.shape == (16, 16)
    assert labels.min() >= 0 and labels.max() < 12


def test_dithering_off_is_deterministic():
    pal = load_palette()
    subset = pal[:10]
    img = np.random.default_rng(3).integers(0, 256, size=(12, 12, 3), dtype=np.uint8)
    a = map_to_subset(img, subset, enabled=False)
    b = map_to_subset(img, subset, enabled=False)
    assert np.array_equal(a, b)


def test_statistics_sorted_asc_by_code():
    pal = [c for c in load_palette() if not c.transparent]
    a, b, c = pal[0], pal[1], pal[2]
    cells = [[Cell(0, 0, a), Cell(1, 0, b), Cell(2, 0, a)],
             [Cell(0, 1, a), Cell(1, 1, c), Cell(2, 1, a)]]
    p = Pattern(width=3, height=2, cells=cells)
    s = compute_statistics(p)
    codes = [code for code, _, _ in s.counts]
    from statistics import _natural_key
    assert codes == sorted(codes, key=_natural_key)
    assert s.total_beads == 6
    assert s.total_colors == 3


def test_statistics_natural_sort_order():
    """A2 should come before A10 (natural, not lexical, ordering)."""
    from statistics import _natural_key
    codes = ["A1", "A10", "A2", "A20", "A3", "B1", "B10", "B2"]
    ordered = sorted(codes, key=_natural_key)
    assert ordered == ["A1", "A2", "A3", "A10", "A20", "B1", "B2", "B10"]


def test_reproducibility_same_input_same_output():
    rng = np.random.default_rng(7)
    img = rng.integers(0, 256, size=(30, 30, 3), dtype=np.uint8)
    empty = np.zeros((30, 30), dtype=bool)
    pal = load_palette()
    cfg = Config(width=20, height=20, dither=True, seed=42, auto_trim=False)
    import main as main_mod
    p1 = main_mod.build_pattern(img, empty, cfg, pal)
    p2 = main_mod.build_pattern(img, empty, cfg, pal)
    a = [[c.color.code for c in row] for row in p1.cells]
    b = [[c.color.code for c in row] for row in p2.cells]
    assert a == b


def test_palette_includes_transparent_h1():
    pal = load_palette()
    transp = [c for c in pal if c.transparent]
    assert len(transp) == 1
    assert transp[0].code == "H1"


def test_transparent_pixels_become_h1_and_excluded_from_stats():
    pal = load_palette()
    h1 = [c for c in pal if c.transparent][0]
    # 8x8 image: left half opaque red, right half fully transparent
    rgb = np.zeros((8, 8, 3), dtype=np.uint8)
    rgb[:, :4] = (220, 20, 20)
    empty = np.zeros((8, 8), dtype=bool)
    empty[:, 4:] = True
    cfg = Config(width=8, height=8, dither=False, auto_trim=False)
    import main as main_mod
    p = main_mod.build_pattern(rgb, empty, cfg, pal)
    right_codes = {p.cells[y][x].color.code for y in range(8) for x in range(4, 8)}
    assert right_codes == {h1.code}
    left_codes = {p.cells[y][x].color.code for y in range(8) for x in range(4)}
    assert h1.code not in left_codes
    s = compute_statistics(p)
    assert h1.code not in {c[0] for c in s.counts}
    assert s.total_beads == 32  # only the 4x8 opaque half


def test_autocrop_removes_large_empty_border():
    pal = load_palette()
    rgb = np.zeros((100, 100, 3), dtype=np.uint8)
    rgb[40:60, 40:60] = (200, 50, 50)  # small content in center
    empty = np.zeros((100, 100), dtype=bool)
    empty[:40, :] = True
    empty[60:, :] = True
    empty[:, :40] = True
    empty[:, 60:] = True
    cfg = Config(width=20, height=20, dither=False, auto_trim=True, trim_margin=2)
    import main as main_mod
    p = main_mod.build_pattern(rgb, empty, cfg, pal)
    h1 = [c for c in pal if c.transparent][0]
    empty_cells = sum(1 for c in p.iter_colors() if c.transparent)
    content_cells = sum(1 for c in p.iter_colors() if not c.transparent)
    assert content_cells > 0
    assert empty_cells < content_cells  # border trimmed, not dominating


def test_excel_pure_black_fill_is_opaque_ff000000(tmp_path):
    """H7 (#000000) fills must survive the xlsx round-trip.

    openpyxl silently drops PatternFill fgColor given as 6-char '000000'
    (it collides with the unset default color), producing a fill with no
    color that Excel renders as white. Fills must use 8-char ARGB.
    """
    from openpyxl import load_workbook

    from renderer_excel import render_excel

    black = PaletteColor(code="H7", rgb=(0, 0, 0), lab=(0.0, 0.0, 0.0))
    cells = [[Cell(0, 0, black), Cell(1, 0, black)],
             [Cell(0, 1, black), Cell(1, 1, black)]]
    p = Pattern(width=2, height=2, cells=cells)
    s = compute_statistics(p)
    out = tmp_path / "black.xlsx"
    render_excel(p, s, Config(), str(out))

    wb = load_workbook(out)
    grid = wb["Pattern"]["B2"]
    assert grid.fill.patternType == "solid"
    assert grid.fill.fgColor.rgb == "FF000000"

    chip = wb["Statistics"]["B2"]  # color chip next to the H7 count
    assert chip.fill.patternType == "solid"
    assert chip.fill.fgColor.rgb == "FF000000"
