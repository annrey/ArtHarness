from __future__ import annotations

from typing import Any

import numpy as np

from ..gltf_utils import decode_image, parse_gltf
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _resolve_texture_image(loaded: Any, tex_info: Any) -> Any | None:
    if not isinstance(tex_info, dict):
        return None
    tex_idx = tex_info.get("index")
    if not isinstance(tex_idx, int):
        return None
    textures = loaded.gltf.get("textures", [])
    if not (0 <= tex_idx < len(textures)):
        return None
    src_idx = textures[tex_idx].get("source")
    if not isinstance(src_idx, int):
        return None
    return decode_image(loaded, src_idx)


class PbrChannelStatsExtractor(BaseExtractor):
    name = "pbr_channel_stats"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        loaded = parse_gltf(ctx.asset_path)
        if not loaded.gltf:
            return ExtractorResult(
                error="gltf_parse_failed:" + "; ".join(loaded.structural_errors or ["empty gltf"])
            )

        materials = loaded.gltf.get("materials", [])
        if not materials:
            return ExtractorResult(
                metrics={
                    "material_count": 0,
                    "max_metallic_mean": 0.0,
                    "min_roughness_mean": 1.0,
                    "albedo_clipped_black_ratio": 0.0,
                    "albedo_clipped_white_ratio": 0.0,
                    "pbr_anomaly_count": 0,
                },
                evidence={"materials": [], "note": "no materials defined"},
            )

        mat_reports: list[dict[str, Any]] = []
        max_metallic_mean = 0.0
        min_roughness_mean = 1.0
        max_black_ratio = 0.0
        max_white_ratio = 0.0
        anomaly_count = 0

        for idx, mat in enumerate(materials):
            if not isinstance(mat, dict):
                continue
            name = str(mat.get("name", f"material_{idx}"))
            if "pbrMetallicRoughness" in mat and isinstance(mat["pbrMetallicRoughness"], dict):
                pbr = mat["pbrMetallicRoughness"]
                # glTF 2.0 defaults when pbrMetallicRoughness object is present
                metallic_factor = float(pbr.get("metallicFactor", 1.0))
                roughness_factor = float(pbr.get("roughnessFactor", 1.0))
                base_factor = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
            else:
                # Omitted pbrMetallicRoughness defaults to non-metallic matte
                pbr = {}
                metallic_factor = 0.0
                roughness_factor = 1.0
                base_factor = [0.8, 0.8, 0.8, 1.0]

            # Metallic / Roughness channels: glTF 2.0 spec -> G (1) = roughness, B (2) = metallic
            mr_img = _resolve_texture_image(loaded, pbr.get("metallicRoughnessTexture"))
            if mr_img is not None:
                arr = np.asarray(mr_img.convert("RGB"), dtype=np.float64) / 255.0
                roughness_mean = float(np.mean(arr[..., 1]) * roughness_factor)
                metallic_mean = float(np.mean(arr[..., 2]) * metallic_factor)
                mr_source = "texture+factor"
            else:
                roughness_mean = roughness_factor
                metallic_mean = metallic_factor
                mr_source = "factor_only"

            # Albedo clipping check
            bc_img = _resolve_texture_image(loaded, pbr.get("baseColorTexture"))
            if bc_img is not None:
                bc_arr = np.asarray(bc_img.convert("RGB"), dtype=np.float64)
                rgb_max = np.max(bc_arr, axis=-1)
                rgb_min = np.min(bc_arr, axis=-1)
                black_ratio = float(np.mean(rgb_max <= 10.0))
                white_ratio = float(np.mean(rgb_min >= 245.0))
                bc_source = "texture"
            else:
                rgb_255 = np.array(base_factor[:3], dtype=np.float64) * 255.0
                black_ratio = 1.0 if float(np.max(rgb_255)) <= 10.0 else 0.0
                white_ratio = 1.0 if float(np.min(rgb_255)) >= 245.0 else 0.0
                bc_source = "factor_only"

            issues: list[str] = []
            if (metallic_mean > 0.85 and roughness_mean < 0.25) or metallic_mean > 0.92:
                issues.append(
                    f"all_metallic_or_plastic_surface(metallic={metallic_mean:.2f},roughness={roughness_mean:.2f})"
                )
            if black_ratio > 0.20:
                issues.append(f"albedo_clipped_black({black_ratio:.2%})")
            if white_ratio > 0.20:
                issues.append(f"albedo_clipped_white({white_ratio:.2%})")

            anomaly_count += len(issues)
            max_metallic_mean = max(max_metallic_mean, metallic_mean)
            min_roughness_mean = min(min_roughness_mean, roughness_mean)
            max_black_ratio = max(max_black_ratio, black_ratio)
            max_white_ratio = max(max_white_ratio, white_ratio)

            mat_reports.append(
                {
                    "name": name,
                    "metallic_mean": round(metallic_mean, 4),
                    "roughness_mean": round(roughness_mean, 4),
                    "mr_source": mr_source,
                    "albedo_clipped_black_ratio": round(black_ratio, 4),
                    "albedo_clipped_white_ratio": round(white_ratio, 4),
                    "base_color_source": bc_source,
                    "issues": issues,
                }
            )

        metrics: dict[str, Any] = {
            "material_count": len(mat_reports),
            "max_metallic_mean": round(max_metallic_mean, 4),
            "min_roughness_mean": round(min_roughness_mean, 4),
            "albedo_clipped_black_ratio": round(max_black_ratio, 4),
            "albedo_clipped_white_ratio": round(max_white_ratio, 4),
            "pbr_anomaly_count": anomaly_count,
        }
        evidence: dict[str, Any] = {"materials": mat_reports}
        return ExtractorResult(metrics=metrics, evidence=evidence)
