"""Tests for palette loader, mapper, resize, quantizer, dithering, statistics."""
import os
import tempfile

import numpy as np
import pytest
from PIL import Image

from config import Config, CropMode, ColorMetric
from palette_loader import load_palette
from mapper import PaletteMapper
from resize import resize_image
from quantizer import MedianCutQuantizer, KMeansQuantizer
from dithering import map_to_subset
from statistics import compute_statistics
from models import Cell, PaletteColor, Pattern


def test_load_palette_artkal():
    pal = load_palette()
    assert len(pal) > 100
    # transparent entry (H1) filtered out
    assert all(p.rgb is not None for p in pal)
    assert all(isinstance(p.lab, tuple) and len(p.lab) == 3 for p in pal)
    codes = {p.code for p in pal}
    assert "A1" in codes
    assert "H1" not in codes  # transparent filtered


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


def test_statistics_sorted_desc():
    pal = load_palette()
    a, b, c = pal[0], pal[1], pal[2]
    cells = [[Cell(0, 0, a), Cell(1, 0, b), Cell(2, 0, a)],
             [Cell(0, 1, a), Cell(1, 1, c), Cell(2, 1, a)]]
    p = Pattern(width=3, height=2, cells=cells)
    s = compute_statistics(p)
    counts = [n for _, _, n in s.counts]
    assert counts == sorted(counts, reverse=True)
    assert s.counts[0][0] == a.code
    assert s.total_beads == 6
    assert s.total_colors == 3


def test_reproducibility_same_input_same_output():
    rng = np.random.default_rng(7)
    img = rng.integers(0, 256, size=(30, 30, 3), dtype=np.uint8)
    pal = load_palette()
    cfg = Config(width=20, height=20, max_colors=12, dither=True, seed=42)
    import main as main_mod
    p1 = main_mod.build_pattern(img, cfg, pal)
    p2 = main_mod.build_pattern(img, cfg, pal)
    a = [[c.color.code for c in row] for row in p1.cells]
    b = [[c.color.code for c in row] for row in p2.cells]
    assert a == b
