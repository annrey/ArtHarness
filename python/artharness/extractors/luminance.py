from __future__ import annotations

import numpy as np
from PIL import Image

from .base import BaseExtractor, ExtractorContext, ExtractorResult


class LuminanceHistogramExtractor(BaseExtractor):
    name = "luminance_histogram"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        with Image.open(ctx.asset_path) as img:
            rgba = img.convert("RGBA")
            arr = np.asarray(rgba, dtype=np.float64)

        alpha_mask = arr[..., 3] >= 16
        fg_rgb = arr[..., :3][alpha_mask]
        if fg_rgb.shape[0] == 0:
            return ExtractorResult(untested_reason="no_opaque_foreground_pixels")

        s = fg_rgb / 255.0
        lin = np.where(s <= 0.04045, s / 12.92, np.power(np.clip((s + 0.055) / 1.055, 0.0, None), 2.4))
        lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]

        clipped_black = float(np.mean(lum <= 0.02))
        clipped_white = float(np.mean(lum >= 0.98))
        dark = float(np.mean(lum < 0.25))
        mid = float(np.mean((lum >= 0.25) & (lum <= 0.75)))
        bright = float(np.mean(lum > 0.75))
        p05 = float(np.percentile(lum, 5))
        p95 = float(np.percentile(lum, 95))
        mean_pct = float(np.mean(lum) * 100.0)

        metrics = {
            "clipped_black_ratio": round(clipped_black, 4),
            "clipped_white_ratio": round(clipped_white, 4),
            "dark_ratio": round(dark, 4),
            "mid_ratio": round(mid, 4),
            "bright_ratio": round(bright, 4),
            "mean_luminance_pct": round(mean_pct, 2),
            "dynamic_range_p95_p05": round(p95 - p05, 4),
        }
        evidence = {
            "pixel_count": int(fg_rgb.shape[0]),
            "p05": round(p05, 4),
            "p50": round(float(np.percentile(lum, 50)), 4),
            "p95": round(p95, 4),
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
