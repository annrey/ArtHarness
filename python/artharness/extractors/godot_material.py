from __future__ import annotations

import re
from typing import Any

import numpy as np

from ..color_science import ciede2000_matrix, hex_to_lab, rgb_array_to_lab
from .base import BaseExtractor, ExtractorContext, ExtractorResult

_COLOR_RE = re.compile(
    r"albedo_color\s*=\s*Color\(\s*([0-9.eE+-]+)\s*,\s*([0-9.eE+-]+)\s*,\s*([0-9.eE+-]+)\s*,\s*([0-9.eE+-]+)\s*\)"
)
_FLOAT_FIELD_RE = {
    "roughness": re.compile(r"(?m)^\s*roughness\s*=\s*([0-9.eE+-]+)\s*$"),
    "metallic": re.compile(r"(?m)^\s*metallic\s*=\s*([0-9.eE+-]+)\s*$"),
}
_INT_FIELD_RE = {
    "diffuse_mode": re.compile(r"(?m)^\s*diffuse_mode\s*=\s*([0-9]+)\s*$"),
    "specular_mode": re.compile(r"(?m)^\s*specular_mode\s*=\s*([0-9]+)\s*$"),
}
_RES_TYPE_RE = re.compile(r'\[gd_resource\s+type="([^"]+)"')
_EMISSION_RE = re.compile(r"(?m)^\s*emission_enabled\s*=\s*(true|false)\s*$", re.IGNORECASE)


def _rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    r, g, b = (int(round(max(0.0, min(1.0, c)) * 255.0)) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


class GodotMaterialExtractor(BaseExtractor):
    name = "godot_material_check"
    supported_modality = "godot_material"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        text = ctx.asset_path.read_text(encoding="utf-8", errors="replace")
        type_match = _RES_TYPE_RE.search(text)
        resource_type = type_match.group(1) if type_match else "unknown"
        is_shader_material = resource_type == "ShaderMaterial"

        color_match = _COLOR_RE.search(text)
        if color_match is None:
            if is_shader_material:
                return ExtractorResult(
                    untested_reason="shader_material_no_albedo_color",
                    evidence={
                        "resource_type": resource_type,
                        "is_shader_material": True,
                    },
                )
            return ExtractorResult(
                untested_reason="missing_albedo_color",
                evidence={
                    "resource_type": resource_type,
                    "is_shader_material": False,
                },
            )

        r, g, b, a = (max(0.0, min(1.0, float(color_match.group(i)))) for i in range(1, 5))
        albedo_rgb = (r, g, b)
        albedo_hex = _rgb_to_hex(albedo_rgb)

        rough_m = _FLOAT_FIELD_RE["roughness"].search(text)
        metal_m = _FLOAT_FIELD_RE["metallic"].search(text)
        # Godot StandardMaterial3D defaults: roughness=1.0, metallic=0.0
        roughness = float(rough_m.group(1)) if rough_m else 1.0
        metallic = float(metal_m.group(1)) if metal_m else 0.0

        diff_m = _INT_FIELD_RE["diffuse_mode"].search(text)
        spec_m = _INT_FIELD_RE["specular_mode"].search(text)
        diffuse_mode = int(diff_m.group(1)) if diff_m else 0
        specular_mode = int(spec_m.group(1)) if spec_m else 0

        em_m = _EMISSION_RE.search(text)
        emission_enabled = bool(em_m and em_m.group(1).lower() == "true")

        # Palette CIEDE2000 check
        swatches = ctx.spec.get("style_dna", {}).get("palette", {}).get("swatches", [])
        ciede2000_val: float | None = None
        nearest_swatch: str | None = None
        if swatches:
            swatch_labs = np.array(
                [
                    tuple(sw["lab"]) if "lab" in sw and len(sw["lab"]) == 3 else hex_to_lab(sw["hex"])
                    for sw in swatches
                ],
                dtype=np.float64,
            )
            px_rgb = np.array([[r * 255.0, g * 255.0, b * 255.0]], dtype=np.float64)
            px_lab = rgb_array_to_lab(px_rgb)
            dists = ciede2000_matrix(px_lab, swatch_labs)[0]
            best_idx = int(np.argmin(dists))
            ciede2000_val = round(float(dists[best_idx]), 2)
            nearest_swatch = str(swatches[best_idx]["name"])

        # PBR sanity checks
        anomalies: list[str] = []
        if (metallic > 0.85 and roughness < 0.25) or metallic > 0.92:
            anomalies.append(
                f"all_metallic_or_plastic(metallic={metallic:.2f},roughness={roughness:.2f})"
            )
        if max(albedo_rgb) <= 0.04:
            anomalies.append(f"albedo_clipped_black({albedo_hex})")
        if min(albedo_rgb) >= 0.96:
            anomalies.append(f"albedo_clipped_white({albedo_hex})")

        metrics: dict[str, Any] = {
            "is_shader_material": is_shader_material,
            "roughness": round(roughness, 4),
            "metallic": round(metallic, 4),
            "diffuse_mode": diffuse_mode,
            "specular_mode": specular_mode,
            "emission_enabled": emission_enabled,
            "pbr_anomaly_count": len(anomalies),
        }
        if ciede2000_val is not None:
            metrics["ciede2000_to_palette"] = ciede2000_val

        evidence: dict[str, Any] = {
            "resource_type": resource_type,
            "albedo_color_srgb": [round(r, 4), round(g, 4), round(b, 4), round(a, 4)],
            "albedo_hex": albedo_hex,
            "nearest_swatch": nearest_swatch,
            "ciede2000_to_palette": ciede2000_val,
            "anomalies": anomalies,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
