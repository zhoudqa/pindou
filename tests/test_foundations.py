"""Tests for lab.py and ciede2000.py using published reference data."""
import numpy as np

from lab import rgb_to_lab, rgb1_to_lab
from ciede2000 import ciede2000, ciede2000_1
from models import PaletteColor, Cell, Pattern, rgb_to_hex


def test_white_rgb_to_lab():
    L, a, b = rgb1_to_lab((255, 255, 255))
    assert abs(L - 100.0) < 0.1
    assert abs(a) < 0.1 and abs(b) < 0.1


def test_black_rgb_to_lab():
    L, a, b = rgb1_to_lab((0, 0, 0))
    assert L < 0.1
    assert abs(a) < 0.1 and abs(b) < 0.1


def test_rgb_to_lab_batch_shape():
    rgb = np.array([[255, 255, 255], [0, 0, 0], [128, 64, 200]], dtype=np.float64)
    lab = rgb_to_lab(rgb)
    assert lab.shape == (3, 3)
    assert abs(lab[0, 0] - 100.0) < 0.1
    assert lab[1, 0] < 0.1


# CIEDE2000 reference cases, expected values verified against colour-science
# (colour.difference.delta_E_CIE2000), an authoritative implementation.
_CIEDE_CASES = [
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
    ((50.0, 2.8361, -74.02), (50.0, -1.3802, -84.2814), 4.4205),
    ((50.0, -1.3802, -84.2814), (50.0, 1.0, -82.7485), 1.5284),
    ((50.0, -1.1848, -84.8006), (50.0, 0.0, -82.7485), 1.0),
    ((50.0, -0.9009, -84.7201), (50.0, 0.0, -82.7485), 0.8435),
    ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
    ((50.0, -1.0, 2.0), (50.0, 0.0, 0.0), 2.3669),
    ((50.0, 2.49, -0.001), (50.0, -2.49, 0.0009), 7.1792),
    ((50.0, 2.49, -0.001), (50.0, -2.49, 0.001), 7.1792),
    ((50.0, -0.001, 2.49), (50.0, 0.0009, -2.49), 4.8045),
    ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
    ((50.0, 2.5, 0.0), (61.0, -5.0, 29.0), 22.8977),
    ((50.0, 2.5, 0.0), (56.0, -27.0, -3.0), 31.903),
    ((50.0, 2.5, 0.0), (58.0, 24.0, 15.0), 19.4535),
    ((50.0, 2.5, 0.0), (50.0, 3.1736, 0.5854), 1.0),
    ((50.0, 2.5, 0.0), (50.0, 3.2972, 0.0), 1.0),
    ((50.0, 2.5, 0.0), (50.0, 1.8634, 0.5757), 1.0),
    ((50.0, 2.5, 0.0), (50.0, 3.2592, 0.335), 1.0),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((63.0109, -31.0961, -5.8663), (62.8187, -29.7946, -4.0864), 1.263),
    ((35.0831, -44.1164, 3.7933), (35.0232, -40.0716, 1.5901), 1.8645),
    ((22.7233, 20.0904, -46.694), (23.0331, 14.973, -42.5619), 2.0373),
    ((36.4612, 47.858, 18.3852), (36.2715, 50.5065, 21.2231), 1.4146),
    ((90.8027, -2.0831, 1.441), (91.1528, -1.6435, 0.0447), 1.4441),
    ((90.9257, -0.5406, -0.9208), (88.6381, -0.8985, -0.7239), 1.5381),
    ((6.7747, -0.2908, -2.4247), (5.8714, -0.0985, -2.2286), 0.6377),
    ((2.0776, 0.0795, -1.135), (0.9033, -0.0636, -0.5514), 0.9082),
]


def test_ciede2000_reference_vectors():
    for lab1, lab2, expected in _CIEDE_CASES:
        dE = ciede2000_1(lab1, lab2)
        assert abs(dE - expected) < 0.0005, (
            f"lab1={lab1} lab2={lab2} expected {expected} got {dE}"
        )


def test_ciede2000_symmetric():
    a = (50.0, 2.6772, -79.7751)
    b = (50.0, 0.0, -82.7485)
    assert abs(ciede2000_1(a, b) - ciede2000_1(b, a)) < 1e-6


def test_ciede2000_batched():
    a = (50.0, 2.6772, -79.7751)
    bs = np.array([
        [50.0000, 0.0000, -82.7485],
        [50.0000, 0.0000, -82.7485],
    ])
    dE = ciede2000(np.array(a), bs)
    assert dE.shape == (2,)
    assert abs(dE[0] - 2.0425) < 0.0005


def test_palette_color_hex_autocompute():
    pc = PaletteColor(code="X", rgb=(41, 58, 98), lab=(0, 0, 0))
    assert pc.hex == "#293A62"
    assert rgb_to_hex((255, 0, 0)) == "#FF0000"


def test_pattern_validation():
    pc = PaletteColor(code="C1", rgb=(1, 2, 3), lab=(0, 0, 0))
    good = [[Cell(0, 0, pc), Cell(1, 0, pc)], [Cell(0, 1, pc), Cell(1, 1, pc)]]
    p = Pattern(width=2, height=2, cells=good)
    assert len(list(p.iter_colors())) == 4
    import pytest
    with pytest.raises(ValueError):
        Pattern(width=3, height=2, cells=good)
