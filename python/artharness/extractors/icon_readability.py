from __future__ import annotations

import numpy as np
from PIL import Image

from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _rel_lum(rgb: np.ndarray) -> np.ndarray:
    s = rgb / 255.0
    lin = np.where(s <= 0.04045, s / 12.92, np.power(np.clip((s + 0.055) / 1.055, 0.0, None), 2.4))
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


class IconReadabilityExtractor(BaseExtractor):
    name = "icon_readability"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        with Image.open(ctx.asset_path) as img:
            rgba = img.convert("RGBA")
            s64 = rgba.resize((64, 64), Image.Resampling.LANCZOS)
            s32 = rgba.resize((32, 32), Image.Resampling.LANCZOS)
            s16 = rgba.resize((16, 16), Image.Resampling.LANCZOS)

        arr64 = np.asarray(s64, dtype=np.float64)
        alpha = arr64[..., 3]
        fg_mask = alpha >= 128
        bg_mask = ~fg_mask

        lum64 = _rel_lum(arr64[..., :3])
        # Gradient magnitude on 64x64 luminance as edge sharpness proxy
        gx = np.abs(np.diff(lum64, axis=1, prepend=lum64[:, :1]))
        gy = np.abs(np.diff(lum64, axis=0, prepend=lum64[:1, :]))
        grad = np.sqrt(gx * gx + gy * gy)
        edge_sharpness = float(np.percentile(grad, 95))

        if np.any(fg_mask) and np.any(bg_mask):
            fg_lum = float(np.mean(lum64[fg_mask]))
            # Composite transparent icons over neutral dark game UI surface (#1A1B1E)
            bg_lum = float(0.011)
        elif np.any(fg_mask):
            # Opaque image: measure contrast between inner subject and border
            fg_lum = float(np.percentile(lum64, 90))
            bg_lum = float(np.percentile(lum64, 10))
        else:
            return ExtractorResult(untested_reason="no_opaque_foreground_pixels")

        lighter = max(fg_lum, bg_lum)
        darker = min(fg_lum, bg_lum)
        contrast_ratio = float((lighter + 0.05) / (darker + 0.05))

        artifacts: list[str] = []
        if ctx.artifacts_dir is not None:
            ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
            sheet = Image.new("RGBA", (148, 80), (26, 27, 30, 255))
            sheet.alpha_composite(s64, (8, 8))
            sheet.alpha_composite(s32, (82, 24))
            sheet.alpha_composite(s16, (124, 32))
            out_path = ctx.artifacts_dir / f"{ctx.asset_id}_icon_sheet.png"
            sheet.save(out_path)
            artifacts.append(str(out_path))

        metrics = {
            "edge_sharpness_64px": round(edge_sharpness, 4),
            "fg_bg_contrast_ratio": round(contrast_ratio, 2),
        }
        evidence = {
            "sizes_rendered_px": [64, 32, 16],
            "fg_lum": round(fg_lum, 4),
            "bg_lum": round(bg_lum, 4),
            "contact_sheet": artifacts[0] if artifacts else None,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence, artifacts=artifacts)
