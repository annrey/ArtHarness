from __future__ import annotations

from typing import Any

import numpy as np

from ..gltf_utils import parse_gltf, primitive_triangle_indices, read_accessor
from .base import BaseExtractor, ExtractorContext, ExtractorResult

_GRID_RES = 64


def _rasterize_uv_triangle(
    grid: np.ndarray, p0: np.ndarray, p1: np.ndarray, p2: np.ndarray
) -> None:
    res = grid.shape[0]
    u = np.array([p0[0], p1[0], p2[0]], dtype=np.float64)
    v = np.array([p0[1], p1[1], p2[1]], dtype=np.float64)
    min_x = max(0, int(np.floor(np.min(u) * res)))
    max_x = min(res - 1, int(np.floor(np.max(u) * res)))
    min_y = max(0, int(np.floor(np.min(v) * res)))
    max_y = min(res - 1, int(np.floor(np.max(v) * res)))
    if max_x < min_x or max_y < min_y:
        return

    denom = (v[1] - v[2]) * (u[0] - u[2]) + (u[2] - u[1]) * (v[0] - v[2])
    if abs(denom) < 1e-12:
        return

    xs = (np.arange(min_x, max_x + 1, dtype=np.float64) + 0.5) / res
    ys = (np.arange(min_y, max_y + 1, dtype=np.float64) + 0.5) / res
    gx, gy = np.meshgrid(xs, ys)
    w0 = ((v[1] - v[2]) * (gx - u[2]) + (u[2] - u[1]) * (gy - v[2])) / denom
    w1 = ((v[2] - v[0]) * (gx - u[2]) + (u[0] - u[2]) * (gy - v[2])) / denom
    w2 = 1.0 - w0 - w1
    inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
    grid[min_y : max_y + 1, min_x : max_x + 1] |= inside


class UvSanityCheckExtractor(BaseExtractor):
    name = "uv_sanity_check"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        loaded = parse_gltf(ctx.asset_path)
        if not loaded.gltf:
            return ExtractorResult(
                error="gltf_parse_failed:" + "; ".join(loaded.structural_errors or ["empty gltf"])
            )

        meshes = loaded.gltf.get("meshes", [])
        if not meshes:
            return ExtractorResult(
                metrics={
                    "has_uv": False,
                    "out_of_bounds_uv_ratio": 0.0,
                    "degenerate_uv_triangle_ratio": 0.0,
                    "uv_overlap_ratio": 0.0,
                    "uv_issue_count": 1,
                },
                evidence={"issues": ["no_meshes"]},
            )

        total_prims = 0
        prims_with_uv = 0
        total_uvs = 0
        oob_uvs = 0
        total_tris = 0
        degenerate_tris = 0
        sum_tri_area = 0.0
        grid = np.zeros((_GRID_RES, _GRID_RES), dtype=bool)
        # Cap rasterized triangles for deterministic fast runtime on dense meshes
        rasterized = 0
        max_raster_tris = 4000

        for mesh in meshes:
            if not isinstance(mesh, dict):
                continue
            for prim in mesh.get("primitives", []):
                if not isinstance(prim, dict):
                    continue
                total_prims += 1
                attrs = prim.get("attributes", {})
                uv_idx = attrs.get("TEXCOORD_0") if isinstance(attrs, dict) else None
                if not isinstance(uv_idx, int):
                    continue
                prims_with_uv += 1
                uvs = read_accessor(loaded, uv_idx).astype(np.float64)
                if uvs.ndim != 2 or uvs.shape[1] < 2:
                    continue
                total_uvs += int(uvs.shape[0])
                oob_mask = (
                    (uvs[:, 0] < -0.01)
                    | (uvs[:, 0] > 1.01)
                    | (uvs[:, 1] < -0.01)
                    | (uvs[:, 1] > 1.01)
                )
                oob_uvs += int(np.sum(oob_mask))

                tris = primitive_triangle_indices(loaded, prim, int(uvs.shape[0]))
                if tris.size == 0:
                    continue
                valid_mask = np.all((tris >= 0) & (tris < uvs.shape[0]), axis=1)
                tris = tris[valid_mask]
                if tris.size == 0:
                    continue

                p0 = uvs[tris[:, 0], :2]
                p1 = uvs[tris[:, 1], :2]
                p2 = uvs[tris[:, 2], :2]
                areas = 0.5 * np.abs(
                    (p1[:, 0] - p0[:, 0]) * (p2[:, 1] - p0[:, 1])
                    - (p2[:, 0] - p0[:, 0]) * (p1[:, 1] - p0[:, 1])
                )
                total_tris += int(tris.shape[0])
                degenerate_tris += int(np.sum(areas < 1e-8))

                # Clamp to [0, 1] when estimating unit-square coverage overlap
                in_unit = np.all(
                    (uvs[tris, 0] >= 0.0)
                    & (uvs[tris, 0] <= 1.0)
                    & (uvs[tris, 1] >= 0.0)
                    & (uvs[tris, 1] <= 1.0),
                    axis=1,
                )
                sum_tri_area += float(np.sum(areas[in_unit]))
                for ti in np.where(in_unit)[0]:
                    if rasterized >= max_raster_tris:
                        break
                    _rasterize_uv_triangle(grid, p0[ti], p1[ti], p2[ti])
                    rasterized += 1

        has_uv = total_prims > 0 and prims_with_uv == total_prims
        oob_ratio = (oob_uvs / total_uvs) if total_uvs > 0 else 0.0
        degen_ratio = (degenerate_tris / total_tris) if total_tris > 0 else 0.0
        union_area = float(np.mean(grid))
        if sum_tri_area > 1e-8:
            overlap_ratio = max(0.0, min(1.0, (sum_tri_area - union_area) / sum_tri_area))
        else:
            overlap_ratio = 0.0

        issues: list[str] = []
        if not has_uv:
            issues.append("missing_texcoord_0")
        if oob_ratio > 0.05:
            issues.append(f"out_of_bounds_uv({oob_ratio:.2%})")
        if degen_ratio > 0.10:
            issues.append(f"degenerate_uv_triangles({degen_ratio:.2%})")
        if overlap_ratio > 0.25:
            issues.append(f"uv_overlap_high({overlap_ratio:.2%})")

        metrics: dict[str, Any] = {
            "has_uv": has_uv,
            "out_of_bounds_uv_ratio": round(oob_ratio, 4),
            "degenerate_uv_triangle_ratio": round(degen_ratio, 4),
            "uv_overlap_ratio": round(overlap_ratio, 4),
            "uv_issue_count": len(issues),
        }
        evidence: dict[str, Any] = {
            "primitive_count": total_prims,
            "primitives_with_uv": prims_with_uv,
            "total_uvs": total_uvs,
            "out_of_bounds_uvs": oob_uvs,
            "total_triangles": total_tris,
            "degenerate_triangles": degenerate_tris,
            "sum_unit_uv_area": round(sum_tri_area, 4),
            "union_grid_coverage": round(union_area, 4),
            "issues": issues,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
