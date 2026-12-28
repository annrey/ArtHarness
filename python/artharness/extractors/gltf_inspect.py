from __future__ import annotations

import shutil
from typing import Any

from ..gltf_utils import decode_image, parse_gltf, primitive_triangle_indices, read_accessor
from .base import BaseExtractor, ExtractorContext, ExtractorResult


class GltfInspectExtractor(BaseExtractor):
    name = "gltf_inspect"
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
        meshes = gltf.get("meshes", [])
        materials = gltf.get("materials", [])
        nodes = gltf.get("nodes", [])
        skins = gltf.get("skins", [])
        animations = gltf.get("animations", [])
        textures = gltf.get("textures", [])
        images = gltf.get("images", [])

        triangle_count = 0
        vertex_count = 0
        parse_issues: list[str] = []

        for m_idx, mesh in enumerate(meshes):
            if not isinstance(mesh, dict):
                continue
            for p_idx, prim in enumerate(mesh.get("primitives", [])):
                if not isinstance(prim, dict):
                    continue
                attrs = prim.get("attributes", {})
                pos_idx = attrs.get("POSITION") if isinstance(attrs, dict) else None
                if not isinstance(pos_idx, int):
                    parse_issues.append(f"meshes[{m_idx}].primitives[{p_idx}] missing POSITION")
                    continue
                try:
                    pos = read_accessor(loaded, pos_idx)
                    v_count = int(pos.shape[0])
                    vertex_count += v_count
                    tris = primitive_triangle_indices(loaded, prim, v_count)
                    triangle_count += int(tris.shape[0])
                except Exception as exc:
                    parse_issues.append(f"meshes[{m_idx}].primitives[{p_idx}] read error: {exc}")

        max_texture_size_px = 0
        total_vram_bytes = 0.0
        texture_details: list[dict[str, Any]] = []
        for img_idx in range(len(images)):
            try:
                im = decode_image(loaded, img_idx)
            except Exception as exc:
                parse_issues.append(f"images[{img_idx}] decode error: {exc}")
                continue
            if im is None:
                continue
            w, h = im.size
            max_texture_size_px = max(max_texture_size_px, w, h)
            # RGBA8 + ~33% mipmap chain overhead
            total_vram_bytes += w * h * 4.0 * 1.333
            texture_details.append({"image_index": img_idx, "width": w, "height": h})

        estimated_vram_mb = round(total_vram_bytes / (1024.0 * 1024.0), 3)
        backend = "builtin_gltf2_inspector"
        if shutil.which("gltf-transform"):
            backend = "builtin_gltf2_inspector (gltf-transform available)"

        metrics: dict[str, Any] = {
            "triangle_count": triangle_count,
            "vertex_count": vertex_count,
            "material_slot_count": len(materials),
            "max_texture_size_px": max_texture_size_px,
            "estimated_vram_mb": estimated_vram_mb,
            "node_count": len(nodes),
            "mesh_count": len(meshes),
            "skin_count": len(skins),
            "animation_count": len(animations),
            "texture_count": len(textures),
        }
        evidence: dict[str, Any] = {
            "backend": backend,
            "file_size_bytes": ctx.asset_path.stat().st_size,
            "textures": texture_details,
            "parse_issues": parse_issues,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
