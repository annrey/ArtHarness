import numpy as np

from artharness.color_science import (
    ciede2000_from_lab,
    ciede2000_hex,
    ciede2000_matrix,
    hex_to_lab,
)


def test_ciede2000_sharma_2005_pairs() -> None:
    cases = [
        ("Pair 1", (50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
        ("Pair 2", (50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
        ("Pair 3", (50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
        ("Pair 4", (50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000),
        ("Pair 19", (50.0, 0.0, 0.0), (50.0, 0.0, 0.0), 0.0000),
    ]
    for name, a, b, expected in cases:
        actual = ciede2000_from_lab(a, b)
        assert abs(actual - expected) <= 1e-4, f"{name}: {actual} vs {expected}"

    mat = ciede2000_matrix(
        np.array([c[1] for c in cases]),
        np.array([c[2] for c in cases]),
    )
    for i, (_, _, _, expected) in enumerate(cases):
        assert abs(float(mat[i, i]) - expected) <= 1e-4


def test_hex_to_lab_and_ciede2000_hex() -> None:
    black = hex_to_lab("#000000")
    white = hex_to_lab("#FFFFFF")
    assert abs(black[0]) < 0.01
    assert abs(white[0] - 100.0) < 0.01
    assert abs(ciede2000_hex("#3A424A", "#3A424A")) < 1e-9
    assert ciede2000_hex("#000000", "#FFFFFF") >= 99.0
