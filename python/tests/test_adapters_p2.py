import io
import json
from pathlib import Path
from typing import Any

from click.testing import CliRunner
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from artharness.adapters import (
    ComfyUiAdapter,
    GeminiImageAdapter,
    MidjourneyManualAdapter,
    compile_prompt,
)
from artharness.cli import main
from artharness.engine import load_spec
from artharness.loop import run_generation_loop
from artharness.report import collect_project_summary, format_report
from artharness.schemas import validate_provenance, validate_verdict
from artharness.server import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _png_bytes(style: str = "ink", size: int = 256) -> bytes:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    if style == "ink":
        draw.rectangle([pad, pad, size - pad, size - pad], fill=(230, 223, 208, 255))
        inner = size // 3
        draw.rectangle([inner, inner, size - inner, size - inner], fill=(38, 40, 43, 255))
        focal = int(size * 0.43)
        draw.ellipse([focal, focal, size - focal, size - focal], fill=(184, 59, 42, 255))
    else:
        draw.rectangle([pad, pad, size - pad, size - pad], fill=(255, 0, 255, 255))
        draw.ellipse([72, 72, size - 72, size - 72], fill=(0, 255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _MockComfyClient:
    def __init__(self, outputs: list[bytes]) -> None:
        self.outputs = list(outputs)
        self.submitted_workflows: list[dict[str, Any]] = []
        self._call = 0

    def post_prompt(self, base_url: str, workflow: dict[str, Any]) -> str:
        self.submitted_workflows.append(workflow)
        self._call += 1
        return f"mock-prompt-{self._call}"

    def get_history(self, base_url: str, prompt_id: str) -> dict[str, Any]:
        return {
            prompt_id: {
                "outputs": {
                    "8": {
                        "images": [
                            {"filename": f"{prompt_id}.png", "subfolder": "", "type": "output"}
                        ]
                    }
                }
            }
        }

    def get_image(
        self, base_url: str, filename: str, subfolder: str, folder_type: str
    ) -> bytes:
        return self.outputs.pop(0)


def test_compile_prompt_filters_observation_only_and_injects_rework(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    anchor = tmp_path / "anchor.png"
    anchor.write_bytes(_png_bytes("ink"))
    obs = tmp_path / "obs.png"
    obs.write_bytes(_png_bytes("neon"))

    spec_with_refs = {
        **spec,
        "style_dna": {
            **spec["style_dna"],
            "references": [
                {
                    "id": "ref_anchor",
                    "path": str(anchor),
                    "source": "self",
                    "license": "owned",
                    "usage": "style_anchor",
                },
                {
                    "id": "ref_obs",
                    "path": str(obs),
                    "source": "third_party_screenshot",
                    "license": "observation_only",
                    "usage": "observation_only",
                },
            ],
        },
    }

    c_comfy = compile_prompt(
        spec_with_refs,
        tool="comfyui",
        asset_type="ui_icon",
        subject="jade seal",
        seed=123,
        rework_adjustments=["reduce neon saturation"],
        spec_dir=SPEC_PATH.parent,
    )
    assert c_comfy.workflow is not None
    assert c_comfy.workflow["5"]["inputs"]["width"] == 256
    assert c_comfy.workflow["5"]["inputs"]["height"] == 256
    assert c_comfy.workflow["6"]["inputs"]["seed"] == 123
    assert "reduce neon saturation" in c_comfy.workflow["3"]["inputs"]["text"]
    assert [a.ref_id for a in c_comfy.anchor_references] == ["ref_anchor"]

    c_gemini = compile_prompt(
        spec_with_refs,
        tool="gemini",
        asset_type="ui_icon",
        subject="jade seal",
        spec_dir=SPEC_PATH.parent,
    )
    assert "MUST_NOT" in c_gemini.system_instruction
    assert [a.ref_id for a in c_gemini.anchor_references] == ["ref_anchor"]

    c_mj = compile_prompt(
        spec_with_refs,
        tool="midjourney",
        asset_type="ui_icon",
        subject="jade seal",
        spec_dir=SPEC_PATH.parent,
    )
    assert "--no" in c_mj.positive_prompt
    assert "--ar 1:1" in c_mj.positive_prompt
    assert "ingest-midjourney" in c_mj.manual_instructions


def test_comfyui_and_gemini_adapters_write_valid_provenance(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    mock_comfy = _MockComfyClient([_png_bytes("ink")])
    comfy = ComfyUiAdapter(http_client=mock_comfy, poll_interval_s=0.0)
    res_c = comfy.generate(
        spec,
        asset_type="ui_icon",
        asset_id="ui_comfy_v01",
        subject="jade seal",
        root=tmp_path,
        seed=777,
        batch_id="batch-1",
        attempt_index=1,
        spec_dir=SPEC_PATH.parent,
    )
    assert res_c.output_path.exists()
    assert (res_c.asset_dir / "source" / "workflow.json").exists()
    assert validate_provenance(res_c.provenance) == []
    assert res_c.provenance["generator"]["tool"] == "comfyui"
    assert res_c.provenance["generator"]["seed"] == 777

    def fake_gemini(compiled, model):
        assert compiled.tool == "gemini"
        return _png_bytes("ink"), {"model": model}

    gemini = GeminiImageAdapter(api_caller=fake_gemini)
    res_g = gemini.generate(
        spec,
        asset_type="ui_icon",
        asset_id="ui_gemini_v01",
        subject="bronze key",
        root=tmp_path,
        batch_id="batch-2",
        attempt_index=1,
        spec_dir=SPEC_PATH.parent,
    )
    assert res_g.output_path.exists()
    assert validate_provenance(res_g.provenance) == []
    assert res_g.provenance["generator"]["tool"] == "gemini"


def test_closed_loop_rework_preserves_immutable_attempt_1_and_reports_first_pass(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    anchor_path = tmp_path / "anchor.png"
    anchor_path.write_bytes(_png_bytes("ink"))
    # Write local spec copy with style_anchor and C2PA rule kept warn -> pass when anchor matches & VLM passes
    spec_copy = {
        **spec,
        "rules": [r for r in spec["rules"] if r["id"] != "G-PROV-C2PA"],
        "style_dna": {
            **spec["style_dna"],
            "references": [
                {
                    "id": "ref_01",
                    "path": str(anchor_path),
                    "source": "self",
                    "license": "owned",
                    "usage": "style_anchor",
                }
            ],
        },
    }
    import yaml

    spec_file = tmp_path / "harness" / "styles" / "ink-local.yaml"
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(yaml.safe_dump(spec_copy, allow_unicode=True), encoding="utf-8")

    # Attempt 1: neon (fails G-2D-PALETTE), Attempt 2: ink (passes all including mocked VLM!)
    mock_comfy = _MockComfyClient([_png_bytes("neon"), _png_bytes("ink")])
    adapter = ComfyUiAdapter(http_client=mock_comfy, poll_interval_s=0.0)

    summary = run_generation_loop(
        spec_file,
        tool="comfyui",
        asset_type="ui_icon",
        asset_id_prefix="ui_loop",
        subject="ink lantern icon",
        max_attempts=3,
        seed=100,
        offline=False,
        root=tmp_path,
        batch_id="batch-loop",
        adapter=adapter,
        vlm_caller=lambda _p, _s, _m: {"must_not_violations": 0, "reasons": []},
    )
    assert summary["attempt_count"] == 2
    assert summary["first_pass_succeeded"] is False
    assert summary["final_status"] == "pass"

    # Attempt 1 verdict stays immutably FAIL
    vrd1 = json.loads(Path(summary["attempts"][0]["verdict_path"]).read_text("utf-8"))
    vrd2 = json.loads(Path(summary["attempts"][1]["verdict_path"]).read_text("utf-8"))
    assert validate_verdict(vrd1) == []
    assert validate_verdict(vrd2) == []
    assert vrd1["overall_status"] == "fail"
    assert vrd2["overall_status"] == "pass"

    # Rework adjustments from attempt 1 were injected into attempt 2's prompt
    assert len(summary["attempts"][1]["rework_adjustments_used"]) > 0
    assert summary["attempts"][1]["parent_asset_id"] == "ui_loop_a1"

    # Also ingest a Midjourney export that passes on first try
    mj_file = tmp_path / "mj_export.png"
    mj_file.write_bytes(_png_bytes("ink"))
    runner = CliRunner()
    r_mj = runner.invoke(
        main,
        [
            "ingest-midjourney",
            str(mj_file),
            "--spec",
            str(spec_file),
            "--type",
            "ui_icon",
            "--asset-id",
            "ui_mj_v01",
            "--prompt",
            "ink lantern icon",
            "--sref",
            "123456",
            "--batch-id",
            "batch-mj",
            "--root",
            str(tmp_path),
            "--offline",
        ],
    )
    assert r_mj.exit_code == 0, r_mj.output

    # Verify CLI compile-prompt
    r_cp = runner.invoke(
        main,
        [
            "compile-prompt",
            str(spec_file),
            "--tool",
            "midjourney",
            "--type",
            "ui_icon",
            "--subject",
            "jade seal",
            "--from-verdict",
            str(summary["attempts"][0]["verdict_path"]),
        ],
    )
    assert r_cp.exit_code == 0, r_cp.output
    assert "Rework Adjustments" in r_cp.output

    # Verify report first_pass_stats, by_tool, by_batch
    rep = collect_project_summary(tmp_path / "assets")
    assert rep["first_pass_stats"]["total_first_pass"] == 2  # ui_loop_a1 + ui_mj_v01
    assert "comfyui" in rep["by_tool"]
    assert "midjourney" in rep["by_tool"]
    assert rep["by_batch"]["batch-loop"]["attempts"] == 2
    assert rep["by_batch"]["batch-loop"]["final_status"] == "pass"
    md = format_report(rep, fmt="md")
    assert "一次通过率" in md

    # Verify FastAPI POST /api/compile-prompt & GET /api/report
    app = create_app(tmp_path)
    client = TestClient(app)
    r_api_rep = client.get("/api/report")
    assert r_api_rep.status_code == 200
    assert "first_pass_stats" in r_api_rep.json()

    r_api_cp = client.post(
        "/api/compile-prompt",
        json={
            "spec_path": "harness/styles/ink-local.yaml",
            "tool": "midjourney",
            "asset_type": "ui_icon",
            "subject": "jade seal",
        },
    )
    assert r_api_cp.status_code == 200
    assert r_api_cp.json()["compiled"]["tool"] == "midjourney"
