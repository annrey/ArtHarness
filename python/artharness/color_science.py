from __future__ import annotations

import math
import re

import numpy as np

# CIE D65 2-degree standard illuminant reference white
D65_XN = 0.95047
D65_YN = 1.0
D65_ZN = 1.08883

LAB_EPSILON = 216.0 / 24389.0
LAB_KAPPA = 24389.0 / 27.0
POW_25_7 = 6103515625.0

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip()
    if not _HEX_RE.match(cleaned):
        raise ValueError(f"Invalid HEX color: {hex_color!r}")
    if len(cleaned) == 4:
        r = int(cleaned[1] * 2, 16)
        g = int(cleaned[2] * 2, 16)
        b = int(cleaned[3] * 2, 16)
        return r, g, b
    return int(cleaned[1:3], 16), int(cleaned[3:5], 16), int(cleaned[5:7], 16)


def rgb_array_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert an array of sRGB values (..., 3) in [0, 255] to CIE Lab (D65)."""
    arr = np.asarray(rgb, dtype=np.float64) / 255.0
    linear = np.where(
        arr <= 0.04045,
        arr / 12.92,
        np.power(np.clip((arr + 0.055) / 1.055, 0.0, None), 2.4),
    )

    r = linear[..., 0]
    g = linear[..., 1]
    b = linear[..., 2]

    x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / D65_XN
    y = (r * 0.2126729 + g * 0.7151522 + b * 0.0721750) / D65_YN
    z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / D65_ZN

    def _f(t: np.ndarray) -> np.ndarray:
        return np.where(t > LAB_EPSILON, np.cbrt(t), (LAB_KAPPA * t + 16.0) / 116.0)

    fx = _f(x)
    fy = _f(y)
    fz = _f(z)

    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b_out = 200.0 * (fy - fz)
    return np.stack([L, a, b_out], axis=-1)


def rgb_to_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
    out = rgb_array_to_lab(np.array([r, g, b], dtype=np.float64))
    return float(out[0]), float(out[1]), float(out[2])


def hex_to_lab(hex_color: str) -> tuple[float, float, float]:
    r, g, b = hex_to_rgb(hex_color)
    return rgb_to_lab(r, g, b)


def ciede2000_from_lab(
    lab1: tuple[float, float, float],
    lab2: tuple[float, float, float],
    k_l: float = 1.0,
    k_c: float = 1.0,
    k_h: float = 1.0,
) -> float:
    """Exact CIEDE2000 color difference (Sharma, Wu, and Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    C1 = math.sqrt(a1 * a1 + b1 * b1)
    C2 = math.sqrt(a2 * a2 + b2 * b2)
    Cbar = 0.5 * (C1 + C2)
    Cbar7 = Cbar**7
    G = 0.5 * (1.0 - math.sqrt(Cbar7 / (Cbar7 + POW_25_7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.sqrt(a1p * a1p + b1 * b1)
    C2p = math.sqrt(a2p * a2p + b2 * b2)

    def _hp(bp: float, ap: float) -> float:
        if ap == 0.0 and bp == 0.0:
            return 0.0
        deg = math.degrees(math.atan2(bp, ap))
        return deg if deg >= 0.0 else deg + 360.0

    h1p = _hp(b1, a1p)
    h2p = _hp(b2, a2p)

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p == 0.0:
        dhp = 0.0
        Hbarp = h1p + h2p
    else:
        diff = h2p - h1p
        if abs(diff) <= 180.0:
            dhp = diff
        elif diff > 180.0:
            dhp = diff - 360.0
        else:
            dhp = diff + 360.0

        abs_diff = abs(h1p - h2p)
        if abs_diff <= 180.0:
            Hbarp = 0.5 * (h1p + h2p)
        elif h1p + h2p < 360.0:
            Hbarp = 0.5 * (h1p + h2p + 360.0)
        else:
            Hbarp = 0.5 * (h1p + h2p - 360.0)

    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) * 0.5)
    Lbarp = 0.5 * (L1 + L2)
    Cbarp = 0.5 * (C1p + C2p)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(Hbarp - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * Hbarp))
        + 0.32 * math.cos(math.radians(3.0 * Hbarp + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * Hbarp - 63.0))
    )

    d_theta = 30.0 * math.exp(-(((Hbarp - 275.0) / 25.0) ** 2))
    Cbarp7 = Cbarp**7
    RC = 2.0 * math.sqrt(Cbarp7 / (Cbarp7 + POW_25_7))
    L50_sq = (Lbarp - 50.0) ** 2
    SL = 1.0 + (0.015 * L50_sq) / math.sqrt(20.0 + L50_sq)
    SC = 1.0 + 0.045 * Cbarp
    SH = 1.0 + 0.015 * Cbarp * T
    RT = -math.sin(math.radians(2.0 * d_theta)) * RC

    lt = dLp / (k_l * SL)
    ct = dCp / (k_c * SC)
    ht = dHp / (k_h * SH)
    return math.sqrt(max(0.0, lt * lt + ct * ct + ht * ht + RT * ct * ht))


def ciede2000_matrix(labs_a: np.ndarray, labs_b: np.ndarray) -> np.ndarray:
    """Vectorized CIEDE2000 distance matrix of shape (N, M)."""
    A = np.asarray(labs_a, dtype=np.float64)[:, None, :]  # (N, 1, 3)
    B = np.asarray(labs_b, dtype=np.float64)[None, :, :]  # (1, M, 3)

    L1, a1, b1 = A[..., 0], A[..., 1], A[..., 2]
    L2, a2, b2 = B[..., 0], B[..., 1], B[..., 2]

    C1 = np.sqrt(a1 * a1 + b1 * b1)
    C2 = np.sqrt(a2 * a2 + b2 * b2)
    Cbar = 0.5 * (C1 + C2)
    Cbar7 = Cbar**7
    G = 0.5 * (1.0 - np.sqrt(Cbar7 / (Cbar7 + POW_25_7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.sqrt(a1p * a1p + b1 * b1)
    C2p = np.sqrt(a2p * a2p + b2 * b2)

    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h1p = np.where((a1p == 0.0) & (b1 == 0.0), 0.0, h1p)
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0
    h2p = np.where((a2p == 0.0) & (b2 == 0.0), 0.0, h2p)

    dLp = L2 - L1
    dCp = C2p - C1p

    prod_zero = (C1p * C2p) == 0.0
    diff = h2p - h1p
    dhp = np.where(
        np.abs(diff) <= 180.0,
        diff,
        np.where(diff > 180.0, diff - 360.0, diff + 360.0),
    )
    dhp = np.where(prod_zero, 0.0, dhp)

    abs_diff = np.abs(h1p - h2p)
    Hbarp = np.where(
        abs_diff <= 180.0,
        0.5 * (h1p + h2p),
        np.where((h1p + h2p) < 360.0, 0.5 * (h1p + h2p + 360.0), 0.5 * (h1p + h2p - 360.0)),
    )
    Hbarp = np.where(prod_zero, h1p + h2p, Hbarp)

    dHp = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp) * 0.5)
    Lbarp = 0.5 * (L1 + L2)
    Cbarp = 0.5 * (C1p + C2p)

    T = (
        1.0
        - 0.17 * np.cos(np.radians(Hbarp - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * Hbarp))
        + 0.32 * np.cos(np.radians(3.0 * Hbarp + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * Hbarp - 63.0))
    )

    d_theta = 30.0 * np.exp(-(((Hbarp - 275.0) / 25.0) ** 2))
    Cbarp7 = Cbarp**7
    RC = 2.0 * np.sqrt(Cbarp7 / (Cbarp7 + POW_25_7))
    L50_sq = (Lbarp - 50.0) ** 2
    SL = 1.0 + (0.015 * L50_sq) / np.sqrt(20.0 + L50_sq)
    SC = 1.0 + 0.045 * Cbarp
    SH = 1.0 + 0.015 * Cbarp * T
    RT = -np.sin(np.radians(2.0 * d_theta)) * RC

    lt = dLp / SL
    ct = dCp / SC
    ht = dHp / SH
    return np.sqrt(np.clip(lt * lt + ct * ct + ht * ht + RT * ct * ht, 0.0, None))


def ciede2000_hex(hex_a: str, hex_b: str) -> float:
    return ciede2000_from_lab(hex_to_lab(hex_a), hex_to_lab(hex_b))
