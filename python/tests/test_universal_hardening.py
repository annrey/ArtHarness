from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from artharness.adapters import ComfyUiAdapter, build_universal_brief, compile_prompt
from artharness.adapters.gemini import _build_gemini_request_payload
from artharness.delivery import evaluate_engine_import_gate
from artharness.engine import load_spec, sha256_file, utc_now_iso
from artharness.extractors.base import ExtractorContext
from artharness.extractors.style_embedding import StyleEmbeddingExtractor
from artharness.extractors.vlm_rubric import (
    VlmRubricExtractor,
    _build_gemini_vlm_payload,
    _build_openai_vlm_payload,
)
from artharness.loop import run_generation_loop
from artharness.report import evaluate_gold_set
from artharness.schemas import validate_generation_brief
from artharness.server import create_app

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


class _MockComfyClient:
    def __init__(self, img_bytes: bytes) -> None:
        self.img_bytes = img_bytes
        self.submitted: list[dict[str, Any]] = []

    def post_prompt(self, base_url: str, workflow: dict[str, Any]) -> str:
        self.submitted.append(workflow)
        return "mock-1"

    def get_history(self, base_url: str, prompt_id: str) -> dict[str, Any]:
        return {
            prompt_id: {
                "outputs": {
                    "8": {"images": [{"filename": "out.png", "subfolder": "", "type": "output"}]}
                }
            }
        }

    def get_image(self, base_url: str, filename: str, subfolder: str, folder_type: str) -> bytes:
        return self.img_bytes


def test_universal_brief_ir_works_for_any_tool_and_excludes_observation_only(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    anchor = tmp_path / "anchor.png"
    anchor.write_bytes(_ink_png_bytes(64))
    obs = tmp_path / "obs.png"
    obs.write_bytes(_neon_png_bytes(64))

    spec_refs = {
        **spec,
        "style_dna": {
            **spec["style_dna"],
            "references": [
                {"id": "a1", "path": str(anchor), "source": "self", "license": "owned", "usage": "style_anchor"},
                {"id": "o1", "path": str(obs), "source": "web", "license": "observation_only", "usage": "observation_only"},
            ],
        },
        "generation_profiles": {
            **spec.get("generation_profiles", {}),
            "flux-custom": {"sampler": "euler_a", "guidance": 3.5},
        },
    }

    for tool_name in ("universal", "flux-custom", "comfyui", "gemini", "midjourney"):
        compiled = compile_prompt(
            spec_refs,
            tool=tool_name,
            asset_type="ui_icon",
            subject="ink dragon seal",
            rework_adjustments=["reduce saturation"],
        )
        assert compiled.universal_brief is not None
        assert validate_generation_brief(compiled.universal_brief) == []
        assert [a["ref_id"] for a in compiled.universal_brief["style_anchors"]] == ["a1"]

    brief = build_universal_brief(spec_refs, tool="flux-custom", asset_type="ui_icon", subject="seal")
    assert brief["tool_hints"]["guidance"] == 3.5


def test_comfyui_adaptive_lora_pruning_chaining_and_override(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)

    # 1. Zero LoRAs -> node "2" removed and downstream refs rewired directly to "1"
    c_zero = compile_prompt(spec, tool="comfyui", asset_type="ui_icon", subject="sword")
    wf0 = c_zero.workflow
    assert wf0 is not None
    assert "2" not in wf0
    assert wf0["3"]["inputs"]["clip"] == ["1", 1]
    assert wf0["4"]["inputs"]["clip"] == ["1", 1]
    assert wf0["6"]["inputs"]["model"] == ["1", 0]
    assert '"none"' not in json.dumps(wf0)

    # 2. Two LoRAs -> dynamic chain "2" -> "2_1", downstream rewired to "2_1"
    spec_loras = {
        **spec,
        "generation_profiles": {
            **spec["generation_profiles"],
            "comfyui": {
                **spec["generation_profiles"]["comfyui"],
                "loras": [
                    {"name": "ink_wash.safetensors", "weight": 0.7},
                    {"name": "woodblock_lines.safetensors", "weight": 0.4},
                ],
            },
        },
    }
    c_two = compile_prompt(spec_loras, tool="comfyui", asset_type="ui_icon", subject="sword")
    wf2 = c_two.workflow
    assert wf2 is not None
    assert wf2["2"]["inputs"]["model"] == ["1", 0]
    assert wf2["2_1"]["inputs"]["model"] == ["2", 0]
    assert wf2["3"]["inputs"]["clip"] == ["2_1", 1]
    assert wf2["6"]["inputs"]["model"] == ["2_1", 0]

    # 3. workflow_override pass-through on ComfyUiAdapter.generate
    custom_graph = {"99": {"class_type": "CustomAiNode", "inputs": {"prompt": "override"}}}
    mock = _MockComfyClient(_ink_png_bytes())
    adapter = ComfyUiAdapter(http_client=mock, poll_interval_s=0.0)
    res = adapter.generate(
        spec,
        asset_type="ui_icon",
        asset_id="ui_override_v01",
        subject="seal",
        root=tmp_path,
        workflow_override=custom_graph,
    )
    assert mock.submitted[0] == custom_graph
    assert json.loads((res.asset_dir / "source" / "workflow.json").read_text("utf-8")) == custom_graph


def test_gemini_payload_injects_aspect_ratio_and_open_generation_config() -> None:
    spec = load_spec(SPEC_PATH)
    spec_gem = {
        **spec,
        "generation_profiles": {
            **spec["generation_profiles"],
            "gemini": {
                **spec["generation_profiles"]["gemini"],
                "model": "gemini-custom-img",
                "generation_config": {"candidateCount": 1},
            },
        },
    }
    compiled = compile_prompt(spec_gem, tool="gemini", asset_type="ui_icon", subject="jade seal")
    payload = _build_gemini_request_payload(compiled, "gemini-custom-img")
    assert payload["generationConfig"]["candidateCount"] == 1
    assert payload["generationConfig"]["imageConfig"]["aspectRatio"] == "1:1"
    assert "IMAGE" in payload["generationConfig"]["responseModalities"]


def test_vlm_rubric_attaches_anchors_and_supports_openai_compat_payload(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    anchor = tmp_path / "anchor.png"
    anchor.write_bytes(_ink_png_bytes(32))
    obs = tmp_path / "obs.png"
    obs.write_bytes(_neon_png_bytes(32))
    cand = tmp_path / "cand.png"
    cand.write_bytes(_ink_png_bytes(32))

    spec_refs = {
        **spec,
        "style_dna": {
            **spec["style_dna"],
            "references": [
                {"id": "a1", "path": str(anchor), "source": "self", "license": "owned", "usage": "style_anchor"},
                {"id": "o1", "path": str(obs), "source": "web", "license": "observation_only", "usage": "observation_only"},
            ],
        },
    }

    seen_meta: list[dict[str, Any]] = []

    def fake_vlm(_path: Path, _spec: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
        seen_meta.append(meta)
        return {"must_not_violations": 0, "reasons": [], "pass": True}

    ext = VlmRubricExtractor()
    res = ext.extract(ExtractorContext(cand, None, "cand", "ui_icon", {}, spec_refs, vlm_caller=fake_vlm))
    assert res.metrics["must_not_violations"] == 0
    assert seen_meta[0]["anchor_paths"] == [str(anchor)]
    assert res.evidence["anchor_count"] == 1

    gp = _build_gemini_vlm_payload(cand, spec_refs, [anchor])
    assert sum(1 for p in gp["contents"][0]["parts"] if "inline_data" in p) == 2

    op = _build_openai_vlm_payload(cand, spec_refs, [anchor], "gpt-4o-mini")
    assert sum(1 for c in op["messages"][0]["content"] if c.get("type") == "image_url") == 2


def test_style_embedding_pluggable_embedding_fn(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    a = tmp_path / "a.png"
    b = tmp_path / "b.png"
    a.write_bytes(_ink_png_bytes(32))
    b.write_bytes(_ink_png_bytes(32))
    spec_refs = {
        **spec,
        "style_dna": {
            **spec["style_dna"],
            "references": [{"id": "a1", "path": str(a), "source": "self", "license": "owned", "usage": "style_anchor"}],
        },
    }
    ext = StyleEmbeddingExtractor()
    res = ext.extract(
        ExtractorContext(
            b,
            None,
            "b",
            "ui_icon",
            {},
            spec_refs,
            embedding_fn=lambda _p: np.array([1.0, 2.0, 3.0], dtype=np.float64),
        )
    )
    assert res.evidence["backend"] == "custom_embedding_fn"
    assert res.metrics["cosine_similarity_to_anchor_centroid"] == 1.0


def test_loop_stops_early_on_offline_non_actionable_untested(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    spec_path = tmp_path / "spec.yaml"
    import yaml

    spec_path.write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
    mock = _MockComfyClient(_ink_png_bytes())
    adapter = ComfyUiAdapter(http_client=mock, poll_interval_s=0.0)

    summary = run_generation_loop(
        spec_path,
        tool="comfyui",
        asset_type="ui_icon",
        asset_id_prefix="ui_early",
        subject="jade seal",
        max_attempts=3,
        offline=True,
        root=tmp_path,
        adapter=adapter,
    )
    assert summary["attempt_count"] == 1
    assert summary["stop_reason"] == "no_actionable_failures"
    assert summary["final_status"] == "untested"


def test_delivery_strict_false_only_downgrades_untested_without_failures(tmp_path: Path) -> None:
    def _write_asset(asset_id: str, overall_status: str, rule_results: list[dict[str, Any]], *, lic: str = "owned") -> Path:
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


def test_server_asset_preview_endpoint(tmp_path: Path) -> None:
    adir = tmp_path / "assets" / "ui_icon" / "ui_prev_v01"
    exp = adir / "export"
    exp.mkdir(parents=True)
    raw = _ink_png_bytes(64)
    fpath = exp / "ui_prev_v01.png"
    fpath.write_bytes(raw)
    (adir / "provenance.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "asset_id": "ui_prev_v01",
                "asset_type": "ui_icon",
                "harness_ref": "ink-tactics@0.3.0",
                "parent_asset_id": None,
                "source_stage": "2d_generated",
                "generator": {"tool": "comfyui"},
                "generated_at": utc_now_iso(),
                "file_sha256": sha256_file(fpath),
                "license": {"status": "owned", "basis": "test", "attribution_required": False},
                "content_credentials": {"c2pa_present": False, "implicit_label_status": "pending"},
            }
        ),
        encoding="utf-8",
    )
    client = TestClient(create_app(tmp_path))
    listing = client.get("/api/assets").json()["assets"]
    assert listing[0]["preview_url"] == "/api/assets/ui_prev_v01/preview"
    r_ok = client.get("/api/assets/ui_prev_v01/preview")
    assert r_ok.status_code == 200
    assert r_ok.content == raw
    r_miss = client.get("/api/assets/nonexistent/preview")
    assert r_miss.status_code == 404
