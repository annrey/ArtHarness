from __future__ import annotations

from typing import Any

import numpy as np

from ..gltf_utils import (
    compute_node_world_transforms,
    parse_gltf,
    primitive_triangle_indices,
    read_accessor,
)
from .base import BaseExtractor, ExtractorContext, ExtractorResult


class TransformCheckExtractor(BaseExtractor):
    name = "transform_check"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        loaded = parse_gltf(ctx.asset_path)
        if not loaded.gltf:
            return ExtractorResult(
                error="gltf_parse_failed:" + "; ".join(loaded.structural_errors or ["empty gltf"])
            )

        gltf = loaded.gltf
        nodes = gltf.get("nodes", [])
        meshes = gltf.get("meshes", [])
        world_mats = compute_node_world_transforms(gltf)
        axis_up = str(ctx.contract.get("axis_up", "Y")).upper()
        up_idx = 2 if axis_up == "Z" else 1

        all_world_pts: list[np.ndarray] = []
        has_non_uniform_scale = False
        has_negative_scale = False
        total_checked_tris = 0
        inverted_tris = 0

        for node_idx, node in enumerate(nodes):
            if not isinstance(node, dict):
                continue
            mat = world_mats.get(node_idx, np.eye(4, dtype=np.float64))
            linear = mat[:3, :3]
            det = float(np.linalg.det(linear))
            if det < -1e-6:
                has_negative_scale = True
            col_norms = np.linalg.norm(linear, axis=0)
            if float(np.min(col_norms)) > 1e-6:
                if float(np.max(col_norms)) / float(np.min(col_norms)) > 1.02:
                    has_non_uniform_scale = True

            mesh_idx = node.get("mesh")
            if not isinstance(mesh_idx, int) or not (0 <= mesh_idx < len(meshes)):
                continue
            mesh = meshes[mesh_idx]
            if not isinstance(mesh, dict):
                continue
            for prim in mesh.get("primitives", []):
                if not isinstance(prim, dict):
                    continue
                attrs = prim.get("attributes", {})
                pos_idx = attrs.get("POSITION") if isinstance(attrs, dict) else None
                if not isinstance(pos_idx, int):
                    continue
                pos = read_accessor(loaded, pos_idx).astype(np.float64)
                if pos.ndim != 2 or pos.shape[1] < 3 or pos.shape[0] == 0:
                    continue
                ones = np.ones((pos.shape[0], 1), dtype=np.float64)
                hom = np.hstack([pos[:, :3], ones])
                world_pts = (mat @ hom.T).T[:, :3]
                all_world_pts.append(world_pts)

                norm_idx = attrs.get("NORMAL") if isinstance(attrs, dict) else None
                if isinstance(norm_idx, int):
                    norms = read_accessor(loaded, norm_idx).astype(np.float64)
                    tris = primitive_triangle_indices(loaded, prim, int(pos.shape[0]))
                    if (
                        tris.size > 0
                        and norms.ndim == 2
                        and norms.shape[0] == pos.shape[0]
                    ):
                        v0, v1, v2 = (
                            world_pts[tris[:, 0]],
                            world_pts[tris[:, 1]],
                            world_pts[tris[:, 2]],
                        )
                        face_n = np.cross(v1 - v0, v2 - v0)
                        face_mag = np.linalg.norm(face_n, axis=1)
                        valid_faces = face_mag > 1e-10
                        if np.any(valid_faces):
                            # Transform vertex normals with inverse transpose
                            try:
                                n_mat = np.linalg.inv(linear).T
                            except np.linalg.LinAlgError:
                                n_mat = linear
                            wn = (n_mat @ norms[:, :3].T).T
                            avg_n = (
                                wn[tris[:, 0]] + wn[tris[:, 1]] + wn[tris[:, 2]]
                            ) / 3.0
                            dots = np.sum(face_n[valid_faces] * avg_n[valid_faces], axis=1)
                            total_checked_tris += int(np.sum(valid_faces))
                            inverted_tris += int(np.sum(dots < 0.0))

        # Fallback if meshes exist without nodes referencing them
        if not all_world_pts and meshes:
            for mesh in meshes:
                if not isinstance(mesh, dict):
                    continue
                for prim in mesh.get("primitives", []):
                    attrs = prim.get("attributes", {}) if isinstance(prim, dict) else {}
                    pos_idx = attrs.get("POSITION") if isinstance(attrs, dict) else None
                    if isinstance(pos_idx, int):
                        pos = read_accessor(loaded, pos_idx).astype(np.float64)
                        if pos.ndim == 2 and pos.shape[1] >= 3 and pos.shape[0] > 0:
                            all_world_pts.append(pos[:, :3])

        if not all_world_pts:
            return ExtractorResult(untested_reason="no_mesh_vertices_found")

        pts = np.vstack(all_world_pts)
        bbox_min = np.min(pts, axis=0)
        bbox_max = np.max(pts, axis=0)
        bbox_size = bbox_max - bbox_min
        min_up_coord = float(bbox_min[up_idx])
        min_up_offset = abs(min_up_coord)
        inverted_ratio = (inverted_tris / total_checked_tris) if total_checked_tris > 0 else 0.0

        metrics: dict[str, Any] = {
            "min_y_abs_offset_m": round(min_up_offset, 4),
            "min_up_coord_m": round(min_up_coord, 4),
            "bbox_size_m": [round(float(v), 4) for v in bbox_size],
            "max_dimension_m": round(float(np.max(bbox_size)), 4),
            "has_non_uniform_scale": has_non_uniform_scale,
            "has_negative_scale": has_negative_scale,
            "inverted_normal_ratio": round(inverted_ratio, 4),
        }
        evidence: dict[str, Any] = {
            "axis_up": axis_up,
            "bbox_min": [round(float(v), 4) for v in bbox_min],
            "bbox_max": [round(float(v), 4) for v in bbox_max],
            "total_vertices_evaluated": int(pts.shape[0]),
            "checked_normal_triangles": total_checked_tris,
            "inverted_normal_triangles": inverted_tris,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
