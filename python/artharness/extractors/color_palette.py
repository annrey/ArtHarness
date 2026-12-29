from __future__ import annotations

import numpy as np
from PIL import Image

from ..color_science import ciede2000_matrix, hex_to_lab, rgb_array_to_lab
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _deterministic_kmeans(
    data: np.ndarray, k: int, max_iter: int = 20, seed: int = 42
) -> tuple[np.ndarray, np.ndarray]:
    n = data.shape[0]
    if n == 0:
        return np.empty((0, data.shape[1]), dtype=np.float64), np.empty((0,), dtype=np.int64)
    k = min(k, n)
    rng = np.random.default_rng(seed)

    # K-means++ deterministic initialization
    centers = np.empty((k, data.shape[1]), dtype=np.float64)
    first_idx = int(rng.integers(0, n))
    centers[0] = data[first_idx]
    for i in range(1, k):
        dists = np.min(
            np.sum((data[:, None, :] - centers[None, :i, :]) ** 2, axis=-1),
            axis=1,
        )
        total = float(np.sum(dists))
        if total <= 1e-12:
            centers[i] = data[int(rng.integers(0, n))]
        else:
            probs = dists / total
            centers[i] = data[int(rng.choice(n, p=probs))]

    labels = np.zeros(n, dtype=np.int64)
    for _ in range(max_iter):
        dists = np.sum((data[:, None, :] - centers[None, :, :]) ** 2, axis=-1)
        new_labels = np.argmin(dists, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            mask = labels == j
            if np.any(mask):
                centers[j] = np.mean(data[mask], axis=0)
    return centers, labels


class ColorPaletteLabExtractor(BaseExtractor):
    name = "color_palette_lab"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        swatches = (
            ctx.spec.get("style_dna", {}).get("palette", {}).get("swatches", [])
        )
        if not swatches:
            return ExtractorResult(untested_reason="palette_swatches_empty")

        swatch_labs = np.array(
            [
                tuple(sw["lab"]) if "lab" in sw and len(sw["lab"]) == 3 else hex_to_lab(sw["hex"])
                for sw in swatches
            ],
            dtype=np.float64,
        )
        swatch_names = [sw["name"] for sw in swatches]

        with Image.open(ctx.asset_path) as img:
            rgba = img.convert("RGBA")
            rgba.thumbnail((160, 160), Image.Resampling.LANCZOS)
            arr = np.asarray(rgba, dtype=np.uint8)

        alpha_mask = arr[..., 3] >= 16
        fg_rgb = arr[..., :3][alpha_mask]
        if fg_rgb.shape[0] == 0:
            return ExtractorResult(untested_reason="no_opaque_foreground_pixels")

        # Subsample deterministically if huge
        if fg_rgb.shape[0] > 4096:
            step = max(1, fg_rgb.shape[0] // 4096)
            fg_rgb = fg_rgb[::step][:4096]

        fg_lab = rgb_array_to_lab(fg_rgb)
        # Check pixel-to-palette CIEDE2000 distances for robust median/mean/p90
        # Use cluster centers for clean k-means evidence + weighted distance metrics
        k = min(6, max(1, len(np.unique(fg_rgb, axis=0))))
        centers, labels = _deterministic_kmeans(fg_lab, k=k, max_iter=20, seed=42)
        counts = np.bincount(labels, minlength=centers.shape[0]).astype(np.float64)
        weights = counts / max(1.0, float(np.sum(counts)))

        dist_matrix = ciede2000_matrix(centers, swatch_labs)  # (k, S)
        min_dists = np.min(dist_matrix, axis=1)
        nearest_idx = np.argmin(dist_matrix, axis=1)

        # Compute weighted median/mean/p90 over cluster proportions
        order = np.argsort(min_dists)
        sorted_d = min_dists[order]
        sorted_w = weights[order]
        cdf = np.cumsum(sorted_w)
        median_de = float(sorted_d[np.searchsorted(cdf, 0.5)])
        p90_de = float(sorted_d[min(len(sorted_d) - 1, np.searchsorted(cdf, 0.9))])
        mean_de = float(np.sum(min_dists * weights))

        # Swatch coverage & max proportion drift
        swatch_coverage = np.zeros(len(swatches), dtype=np.float64)
        for cluster_i, sw_i in enumerate(nearest_idx):
            swatch_coverage[sw_i] += weights[cluster_i]

        drifts: list[float] = []
        role_measured: dict[str, float] = {}
        role_target: dict[str, float] = {}
        swatch_breakdown: list[dict] = []
        for idx, sw in enumerate(swatches):
            measured = float(swatch_coverage[idx])
            role = str(sw.get("role", "unspecified"))
            role_measured[role] = role_measured.get(role, 0.0) + measured
            target = sw.get("target_proportion")
            if isinstance(target, (int, float)):
                drifts.append(abs(measured - float(target)))
                role_target[role] = role_target.get(role, 0.0) + float(target)
            swatch_breakdown.append({"name": sw["name"], "hex": sw["hex"], "role": role, "measured_proportion": round(measured, 3), "target_proportion": target})

        role_drifts = [abs(role_measured.get(r, 0.0) - t) for r, t in role_target.items()]
        role_coverage = {r: {"measured": round(role_measured.get(r, 0.0), 3), "target": round(t, 3)} for r, t in role_target.items()}
        clusters_evidence = [
            {"lab": [round(float(v), 2) for v in centers[i]], "proportion": round(float(weights[i]), 3), "nearest_swatch": swatch_names[int(nearest_idx[i])], "ciede2000": round(float(min_dists[i]), 2)}
            for i in np.argsort(-weights)
        ]

        metrics = {
            "median_ciede2000_to_palette": round(median_de, 2),
            "mean_ciede2000_to_palette": round(mean_de, 2),
            "p90_ciede2000_to_palette": round(p90_de, 2),
            "max_swatch_proportion_drift": round(max(drifts), 3) if drifts else None,
            "max_role_proportion_drift": round(max(role_drifts), 3) if role_drifts else None,
        }
        evidence = {"cluster_count": int(centers.shape[0]), "clusters": clusters_evidence, "swatch_coverage": swatch_breakdown, "role_coverage": role_coverage}
        return ExtractorResult(metrics=metrics, evidence=evidence)
