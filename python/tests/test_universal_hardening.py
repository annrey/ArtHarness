from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from artharness.delivery import evaluate_engine_import_gate
from artharness.engine import sha256_file, utc_now_iso
from artharness.report import evaluate_gold_set

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _ink_png_bytes(size: int = 256) -> bytes:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=(230, 223, 208, 255))
    inner = size // 3
    draw.rectangle([inner, inner, size - inner, size - inner], fill=(38, 40, 43, 255))
    focal = int(size * 0.43)
    draw.ellipse([focal, focal, size - focal, size - focal], fill=(184, 59, 42, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _neon_png_bytes(size: int = 256) -> bytes:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=(255, 0, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_delivery_strict_false_only_downgrades_untested_without_failures(tmp_path: Path) -> None:
    def _write_asset(
        asset_id: str, overall_status: str, rule_results: list[dict[str, Any]], *, lic: str = "owned"
    ) -> Path:
        adir = tmp_path / "assets" / "ui_icon" / asset_id
        exp = adir / "export"
        exp.mkdir(parents=True, exist_ok=True)
        fpath = exp / f"{asset_id}.png"
        fpath.write_bytes(_ink_png_bytes(64))
        sha = sha256_file(fpath)
        (adir / "provenance.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "asset_id": asset_id,
                    "asset_type": "ui_icon",
                    "harness_ref": "ink-tactics@0.3.0",
                    "parent_asset_id": None,
                    "source_stage": "2d_generated",
                    "generator": {"tool": "comfyui"},
                    "generated_at": utc_now_iso(),
                    "file_sha256": sha,
                    "license": {"status": lic, "basis": "test", "attribution_required": False},
                    "content_credentials": {"c2pa_present": False, "implicit_label_status": "pending"},
                }
            ),
            encoding="utf-8",
        )
        (adir / "verdict.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "verdict_id": f"vrd-{asset_id}",
                    "asset_id": asset_id,
                    "asset_type": "ui_icon",
                    "asset_file": str(fpath),
                    "asset_file_sha256": sha,
                    "harness_ref": "ink-tactics@0.3.0",
                    "evaluated_at": utc_now_iso(),
                    "offline": True,
                    "overall_status": overall_status,
                    "rule_results": rule_results,
                    "rework_ticket": None,
                    "human_overrides": [],
                }
            ),
            encoding="utf-8",
        )
        return adir

    untested_dir = _write_asset("ui_untested_v01", "untested", [])
    fail_dir = _write_asset(
        "ui_fail_v01",
        "fail",
        [
            {
                "rule_id": "G-2D-PALETTE",
                "status": "fail",
                "severity": "fail",
                "extractor": "color_palette_lab",
                "metric": "median_ciede2000_to_palette",
                "actual_value": 45.0,
                "expected": 14.0,
                "evidence": {},
                "artifacts": [],
                "duration_ms": 1.0,
                "error": None,
            }
        ],
    )
    obs_dir = _write_asset("ui_obs_v01", "untested", [], lic="observation_only")

    assert evaluate_engine_import_gate(untested_dir, strict=True)["allowed"] is False
    g_ns = evaluate_engine_import_gate(untested_dir, strict=False)
    assert g_ns["allowed"] is True and g_ns["action"] == "warn"
    assert "non_strict_untested_allowed" in g_ns["warnings"]
    assert evaluate_engine_import_gate(fail_dir, strict=False)["allowed"] is False
    assert evaluate_engine_import_gate(obs_dir, strict=False)["allowed"] is False


def test_gold_set_rule_attribution_accuracy(tmp_path: Path) -> None:
    (tmp_path / "ok.png").write_bytes(_ink_png_bytes(256))
    (tmp_path / "bad.png").write_bytes(_neon_png_bytes(256))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "items": [
                    {"file": "ok.png", "asset_type": "ui_icon", "human_label": "pass", "failed_reasons": []},
                    {"file": "bad.png", "asset_type": "ui_icon", "human_label": "reject", "failed_reasons": ["G-2D-PALETTE"]},
                ],
            }
        ),
        encoding="utf-8",
    )
    res = evaluate_gold_set(manifest, SPEC_PATH, offline=True)
    assert res["rule_attribution_checked"] == 1
    assert res["rule_attribution_accuracy"] == 1.0
