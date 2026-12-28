from __future__ import annotations

import hashlib
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .base import BaseExtractor, ExtractorContext, ExtractorResult
from .color_palette import ColorPaletteLabExtractor
from .luminance import LuminanceHistogramExtractor
from .vlm_rubric import VlmRubricExtractor

TURNTABLE_VIEWS = ["front", "back", "left", "right", "three_quarter", "top"]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _blender_script_path() -> Path:
    return _repo_root() / "harness" / "scripts" / "blender_turntable.py"


def _sha12_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def _resolve_cache_dir(ctx: ExtractorContext, sha12: str) -> Path | None:
    if ctx.artifacts_dir is not None:
        return ctx.artifacts_dir / "turntable" / sha12
    if ctx.cache_dir is not None:
        return ctx.cache_dir / "turntable" / sha12
    return None


def _existing_cached_views(cache_dir: Path | None) -> list[Path] | None:
    if cache_dir is None or not cache_dir.exists():
        return None
    paths = [cache_dir / f"{view}.png" for view in TURNTABLE_VIEWS]
    if all(p.exists() and p.is_file() for p in paths):
        return paths
    return None


class BlenderTurntableExtractor(BaseExtractor):
    name = "blender_turntable"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        sha12 = _sha12_file(ctx.asset_path)
        cache_dir = _resolve_cache_dir(ctx, sha12)
        script_path = _blender_script_path()
        cache_hit = False
        backend = "cache"
        temp_ctx: tempfile.TemporaryDirectory[str] | None = None

        cached = _existing_cached_views(cache_dir)
        if cached is not None:
            view_paths = cached
            cache_hit = True
            backend = "cached_turntable"
        else:
            if cache_dir is not None:
                out_dir = cache_dir
                out_dir.mkdir(parents=True, exist_ok=True)
            else:
                temp_ctx = tempfile.TemporaryDirectory(prefix="artharness_turntable_")
                out_dir = Path(temp_ctx.name)

            if ctx.turntable_renderer is not None:
                rendered = ctx.turntable_renderer(ctx.asset_path, out_dir, list(TURNTABLE_VIEWS))
                view_paths = [Path(p) for p in rendered]
                backend = "injected_turntable_renderer"
            else:
                blender_bin = shutil.which("blender")
                if not blender_bin:
                    if temp_ctx is not None:
                        temp_ctx.cleanup()
                    return ExtractorResult(
                        untested_reason="blender_not_installed",
                        evidence={
                            "blender_script": str(script_path),
                            "expected_views": list(TURNTABLE_VIEWS),
                            "cache_dir": str(cache_dir) if cache_dir else None,
                        },
                    )
                if not script_path.exists():
                    if temp_ctx is not None:
                        temp_ctx.cleanup()
                    return ExtractorResult(error=f"blender_script_not_found:{script_path}")
                proc = subprocess.run(
                    [
                        blender_bin,
                        "--background",
                        "--python",
                        str(script_path),
                        "--",
                        "--input",
                        str(ctx.asset_path),
                        "--output-dir",
                        str(out_dir),
                        "--views",
                        ",".join(TURNTABLE_VIEWS),
                        "--resolution",
                        "512",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=300,
                    check=False,
                )
                if proc.returncode != 0:
                    if temp_ctx is not None:
                        temp_ctx.cleanup()
                    return ExtractorResult(
                        error=f"blender_turntable_failed(rc={proc.returncode}):{proc.stderr.strip()[:400]}"
                    )
                view_paths = [
                    out_dir / f"{view}.png"
                    for view in TURNTABLE_VIEWS
                    if (out_dir / f"{view}.png").exists()
                ]
                backend = "blender_headless"

        try:
            if not view_paths:
                return ExtractorResult(untested_reason="turntable_no_frames_rendered")

            palette_ext = ColorPaletteLabExtractor()
            lum_ext = LuminanceHistogramExtractor()
            vlm_ext = VlmRubricExtractor() if (not ctx.offline and ctx.vlm_caller is not None) else None

            de_values: list[float] = []
            clipped_blacks: list[float] = []
            vlm_violations_total = 0
            vlm_ran = False
            per_view: list[dict[str, Any]] = []

            for vp in view_paths:
                view_ctx = ExtractorContext(
                    asset_path=vp,
                    asset_dir=ctx.asset_dir,
                    asset_id=f"{ctx.asset_id}:{vp.stem}",
                    asset_type=ctx.asset_type,
                    contract=ctx.contract,
                    spec=ctx.spec,
                    spec_dir=ctx.spec_dir,
                    offline=ctx.offline,
                    artifacts_dir=ctx.artifacts_dir,
                    cache_dir=ctx.cache_dir,
                    vlm_caller=ctx.vlm_caller,
                )
                p_res = palette_ext.extract(view_ctx)
                l_res = lum_ext.extract(view_ctx)
                view_de = p_res.metrics.get("median_ciede2000_to_palette")
                view_blk = l_res.metrics.get("clipped_black_ratio")
                entry: dict[str, Any] = {
                    "view": vp.stem,
                    "path": str(vp),
                    "median_ciede2000": view_de,
                    "clipped_black_ratio": view_blk,
                }
                if isinstance(view_de, (int, float)):
                    de_values.append(float(view_de))
                if isinstance(view_blk, (int, float)):
                    clipped_blacks.append(float(view_blk))
                if vlm_ext is not None:
                    v_res = vlm_ext.extract(view_ctx)
                    if v_res.untested_reason is None and v_res.error is None:
                        viol = v_res.metrics.get("must_not_violations", 0)
                        entry["vlm_violations"] = viol
                        vlm_violations_total += int(viol or 0)
                        vlm_ran = True
                per_view.append(entry)

            metrics: dict[str, Any] = {
                "rendered_view_count": len(view_paths),
                "turntable_median_ciede2000": (
                    round(float(statistics.median(de_values)), 2) if de_values else None
                ),
                "turntable_max_ciede2000": (
                    round(float(max(de_values)), 2) if de_values else None
                ),
                "turntable_max_clipped_black_ratio": (
                    round(float(max(clipped_blacks)), 4) if clipped_blacks else None
                ),
            }
            if vlm_ran:
                metrics["turntable_vlm_violations"] = vlm_violations_total

            evidence: dict[str, Any] = {
                "backend": backend,
                "cache_hit": cache_hit,
                "cache_dir": str(cache_dir) if cache_dir else None,
                "blender_script": str(script_path),
                "views": per_view,
            }
            artifacts = [str(p) for p in view_paths] if temp_ctx is None else []
            return ExtractorResult(metrics=metrics, evidence=evidence, artifacts=artifacts)
        finally:
            if temp_ctx is not None:
                temp_ctx.cleanup()
