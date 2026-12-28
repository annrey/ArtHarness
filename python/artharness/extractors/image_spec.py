from __future__ import annotations

import re

import numpy as np
from PIL import Image

from .base import BaseExtractor, ExtractorContext, ExtractorResult


class ImageSpecExtractor(BaseExtractor):
    name = "image_spec_check"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        with Image.open(ctx.asset_path) as img:
            width, height = img.size
            color_mode = img.mode
            has_alpha = color_mode in ("RGBA", "LA") or (
                color_mode == "P" and "transparency" in img.info
            )

            white_halo_ratio = 0.0
            if has_alpha:
                rgba = np.asarray(img.convert("RGBA"), dtype=np.float32)
                alpha = rgba[..., 3]
                semi = (alpha > 8) & (alpha < 235)
                semi_count = int(np.sum(semi))
                if semi_count > 0:
                    rgb = rgba[..., :3]
                    bright = (rgb[..., 0] > 235) & (rgb[..., 1] > 235) & (rgb[..., 2] > 235)
                    white_halo_ratio = float(np.sum(semi & bright) / semi_count)

        naming_pattern = ctx.contract.get("naming_pattern")
        naming_ok = True
        if naming_pattern:
            naming_ok = bool(re.match(naming_pattern, ctx.asset_id))

        metrics = {
            "width_px": width,
            "height_px": height,
            "exact_size_px": [width, height],
            "color_mode": color_mode,
            "has_alpha_channel": has_alpha,
            "white_halo_ratio": round(white_halo_ratio, 4),
            "naming_matches_contract": naming_ok,
        }
        evidence = {
            "file": ctx.asset_path.name,
            "mode": color_mode,
            "size_px": [width, height],
            "alpha": has_alpha,
            "white_halo_ratio": round(white_halo_ratio, 4),
            "naming_pattern": naming_pattern,
            "asset_id": ctx.asset_id,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
