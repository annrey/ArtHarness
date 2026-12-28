from __future__ import annotations

from collections import deque

import numpy as np
from PIL import Image

from ..color_science import ciede2000_matrix, rgb_array_to_lab
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _count_components(mask: np.ndarray) -> int:
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    count = 0
    for r in range(h):
        for c in range(w):
            if mask[r, c] and not visited[r, c]:
                count += 1
                q: deque[tuple[int, int]] = deque([(r, c)])
                visited[r, c] = True
                while q:
                    cr, cc = q.popleft()
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and mask[nr, nc] and not visited[nr, nc]:
                            visited[nr, nc] = True
                            q.append((nr, nc))
    return count


class SilhouetteExtractor(BaseExtractor):
    name = "silhouette_check"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        with Image.open(ctx.asset_path) as img:
            rgba_64 = img.convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            arr = np.asarray(rgba_64, dtype=np.uint8)

        alpha = arr[..., 3]
        transparent_ratio = float(np.mean(alpha < 128))
        if transparent_ratio > 0.05:
            fg_mask = alpha >= 128
            segmentation_method = "alpha_channel"
        else:
            # Corner-color Lab background segmentation fallback
            corners = np.array(
                [arr[0, 0, :3], arr[0, 63, :3], arr[63, 0, :3], arr[63, 63, :3]],
                dtype=np.float64,
            )
            bg_rgb = np.median(corners, axis=0)[None, :]
            bg_lab = rgb_array_to_lab(bg_rgb)
            px_lab = rgb_array_to_lab(arr[..., :3].reshape(-1, 3))
            dists = ciede2000_matrix(px_lab, bg_lab).reshape(64, 64)
            fg_mask = dists > 10.0
            segmentation_method = "corner_lab_threshold"

        fg_count = int(np.sum(fg_mask))
        fg_fill_ratio = float(fg_count / (64 * 64))

        if fg_count > 0:
            ys, xs = np.where(fg_mask)
            bbox_h = int(ys.max() - ys.min() + 1)
            bbox_w = int(xs.max() - xs.min() + 1)
            bbox_fill_ratio = float(fg_count / max(1, bbox_h * bbox_w))
            components = _count_components(fg_mask)

            # Simple 4-neighbor perimeter estimate
            padded = np.pad(fg_mask, 1, mode="constant", constant_values=False)
            up = padded[:-2, 1:-1]
            down = padded[2:, 1:-1]
            left = padded[1:-1, :-2]
            right = padded[1:-1, 2:]
            is_edge = fg_mask & (~(up & down & left & right))
            edge_to_area = float(np.sum(is_edge) / fg_count)
        else:
            bbox_fill_ratio = 0.0
            components = 0
            edge_to_area = 0.0

        metrics = {
            "foreground_fill_ratio": round(fg_fill_ratio, 4),
            "bbox_fill_ratio": round(bbox_fill_ratio, 4),
            "connected_components": components,
            "edge_to_area_ratio": round(edge_to_area, 4),
        }
        evidence = {
            "method": segmentation_method,
            "scaled_size_px": [64, 64],
            "foreground_pixels": fg_count,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
