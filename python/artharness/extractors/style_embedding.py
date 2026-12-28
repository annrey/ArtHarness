from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

from ..color_science import rgb_array_to_lab
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _compute_descriptor(img_path: Path) -> np.ndarray:
    """Deterministic local CIE Lab + edge-orientation style descriptor (L2 normalized)."""
    with Image.open(img_path) as img:
        rgba = img.convert("RGBA").resize((128, 128), Image.Resampling.LANCZOS)
        arr = np.asarray(rgba, dtype=np.float64)

    alpha_mask = arr[..., 3] >= 16
    rgb_all = arr[..., :3]
    fg_rgb = rgb_all[alpha_mask] if np.any(alpha_mask) else rgb_all.reshape(-1, 3)

    lab_fg = rgb_array_to_lab(fg_rgb)
    # 16-bin L, 16-bin a, 16-bin b histograms
    h_l, _ = np.histogram(lab_fg[:, 0], bins=16, range=(0.0, 100.0))
    h_a, _ = np.histogram(lab_fg[:, 1], bins=16, range=(-100.0, 100.0))
    h_b, _ = np.histogram(lab_fg[:, 2], bins=16, range=(-100.0, 100.0))

    # Multi-scale edge orientation histogram on grayscale luminance
    lab_grid = rgb_array_to_lab(rgb_all)
    l_grid = lab_grid[..., 0] / 100.0
    gx = np.diff(l_grid, axis=1, prepend=l_grid[:, :1])
    gy = np.diff(l_grid, axis=0, prepend=l_grid[:1, :])
    mag = np.sqrt(gx * gx + gy * gy)
    ang = np.degrees(np.arctan2(gy, gx)) % 180.0
    h_ori, _ = np.histogram(ang, bins=8, range=(0.0, 180.0), weights=mag)

    # Local contrast & saturation summary stats
    chroma = np.sqrt(lab_fg[:, 1] ** 2 + lab_fg[:, 2] ** 2) / 128.0
    stats = np.array(
        [
            float(np.mean(lab_fg[:, 0]) / 100.0),
            float(np.std(lab_fg[:, 0]) / 50.0),
            float(np.mean(chroma)),
            float(np.std(chroma)),
            float(np.mean(mag)),
            float(np.percentile(mag, 90)),
        ],
        dtype=np.float64,
    )

    def _norm_hist(h: np.ndarray) -> np.ndarray:
        s = float(np.sum(h))
        return h.astype(np.float64) / s if s > 1e-12 else h.astype(np.float64)

    vec = np.concatenate(
        [
            _norm_hist(h_l) * 1.2,
            _norm_hist(h_a) * 1.5,
            _norm_hist(h_b) * 1.5,
            _norm_hist(h_ori) * 0.8,
            stats * 0.6,
        ]
    )
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 1e-12 else vec


def _cached_descriptor(img_path: Path, cache_dir: Path | None) -> np.ndarray:
    if cache_dir is None:
        return _compute_descriptor(img_path)
    digest = hashlib.sha256(img_path.read_bytes()).hexdigest()[:16]
    cache_file = cache_dir / f"style_desc_{digest}.npy"
    if cache_file.exists():
        try:
            return np.load(cache_file)
        except Exception:
            pass
    vec = _compute_descriptor(img_path)
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        np.save(cache_file, vec)
    except Exception:
        pass
    return vec


class StyleEmbeddingExtractor(BaseExtractor):
    name = "style_embedding"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        refs = ctx.spec.get("style_dna", {}).get("references", [])
        anchors = [r for r in refs if r.get("usage") == "style_anchor"]
        if not anchors:
            return ExtractorResult(untested_reason="no_style_anchor_references_configured")

        search_bases: list[Path] = []
        if ctx.spec_dir is not None:
            search_bases.append(ctx.spec_dir)
            search_bases.append(ctx.spec_dir.parent)
            search_bases.append(ctx.spec_dir.parents[1] if len(ctx.spec_dir.parents) >= 2 else ctx.spec_dir)
        search_bases.append(Path.cwd())

        resolved: list[tuple[str, Path]] = []
        for ref in anchors:
            raw_path = Path(ref["path"])
            if raw_path.is_absolute() and raw_path.exists():
                resolved.append((ref["id"], raw_path))
                continue
            for base in search_bases:
                candidate = base / raw_path
                if candidate.exists():
                    resolved.append((ref["id"], candidate))
                    break

        if not resolved:
            return ExtractorResult(untested_reason="style_anchor_files_missing_on_disk")

        target_backend = "local_lab_edge_descriptor_v1"
        embed_fn = ctx.embedding_fn
        if embed_fn is None and __import__("os").environ.get("ARTHARNESS_EMBEDDING_BACKEND") == "open_clip":
            try:
                import open_clip  # type: ignore[import-not-found]
                import torch  # type: ignore[import-not-found]

                model, _, preprocess = open_clip.create_model_and_transforms(
                    "ViT-B-32", pretrained="laion2b_s34b_b79k"
                )
                model.eval()

                def _clip_embed(img_path: Path) -> np.ndarray:
                    with Image.open(img_path) as im:
                        tensor = preprocess(im.convert("RGB")).unsqueeze(0)
                    with torch.no_grad():
                        feats = model.encode_image(tensor).float().numpy().reshape(-1)
                    n = float(np.linalg.norm(feats))
                    return feats / n if n > 1e-12 else feats

                embed_fn = _clip_embed
                target_backend = "open_clip_vit_b32"
            except Exception:
                target_backend = "local_lab_edge_descriptor_v1 (open_clip_unavailable_fallback)"

        if embed_fn is not None:
            def _vec_of(path: Path) -> np.ndarray:
                arr = np.asarray(embed_fn(path), dtype=np.float64).reshape(-1)
                n = float(np.linalg.norm(arr))
                return arr / n if n > 1e-12 else arr

            if ctx.embedding_fn is not None:
                target_backend = "custom_embedding_fn"
            target_vec = _vec_of(ctx.asset_path)
            anchor_vecs: list[np.ndarray] = []
            anchor_sims: dict[str, float] = {}
            for ref_id, path in resolved:
                avec = _vec_of(path)
                anchor_vecs.append(avec)
                anchor_sims[ref_id] = round(float(np.dot(target_vec, avec)), 4)
        else:
            target_vec = _cached_descriptor(ctx.asset_path, ctx.cache_dir)
            anchor_vecs = []
            anchor_sims = {}
            for ref_id, path in resolved:
                avec = _cached_descriptor(path, ctx.cache_dir)
                anchor_vecs.append(avec)
                anchor_sims[ref_id] = round(float(np.dot(target_vec, avec)), 4)

        centroid = np.mean(np.stack(anchor_vecs, axis=0), axis=0)
        cnorm = float(np.linalg.norm(centroid))
        if cnorm > 1e-12:
            centroid = centroid / cnorm
        sim_centroid = float(np.dot(target_vec, centroid))
        sim_max = max(anchor_sims.values())

        metrics = {
            "cosine_similarity_to_anchor_centroid": round(sim_centroid, 4),
            "max_nearest_anchor_similarity": round(sim_max, 4),
        }
        evidence = {
            "backend": target_backend,
            "anchor_count": len(resolved),
            "anchor_similarities": anchor_sims,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
