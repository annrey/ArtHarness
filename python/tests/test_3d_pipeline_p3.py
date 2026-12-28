from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from PIL import Image

from artharness.adapters import PreGateError, ThreeDGenerationAdapter, compile_3d_handoff
from artharness.cli import main
from artharness.engine import append_human_override, evaluate_asset, load_spec, sha256_file, utc_now_iso
from artharness.schemas import validate_provenance, validate_verdict
from artharness.server import create_app

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_factory import HUMANOID_BONE_NAMES, build_test_glb

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _write_provenance(asset_dir: Path, asset_path: Path, asset_id: str, asset_type: str, license_status: str = "owned") -> Path:
    asset_dir.mkdir(parents=True, exist_ok=True)
    prov = {
        "schema_version": "1.0",
        "asset_id": asset_id,
        "asset_type": asset_type,
        "harness_ref": "ink-tactics@0.3.0",
        "parent_asset_id": None,
        "source_stage": "3d_test",
        "generator": {"tool": "manual"},
        "generated_at": utc_now_iso(),
        "file_sha256": sha256_file(asset_path),
        "license": {
            "status": license_status,
            "basis": "unit test",
            "attribution_required": False,
            "notes": "",
        },
        "content_credentials": {
            "c2pa_present": False,
            "implicit_label_status": "pending",
            "notes": "",
        },
    }
    p = asset_dir / "provenance.json"
    p.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    return p


def _make_mock_turntable_renderer(rgb: tuple[int, int, int]):
    call_count = {"n": 0}

    def _renderer(glb_path: Path, out_dir: Path, views: list[str]) -> list[Path]:
        call_count["n"] += 1
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: list[Path] = []
        for view in views:
            img = Image.new("RGBA", (64, 64), color=(*rgb, 255))
            vp = out_dir / f"{view}.png"
            img.save(vp)
            paths.append(vp)
        return paths

    return _renderer, call_count


def _create_parent_2d_verdict(
    base_dir: Path,
    asset_id: str,
    overall_status: str,
    *,
    failed_rules: list[str] | None = None,
) -> Path:
    parent_dir = base_dir / "assets" / "character" / asset_id
    export_dir = parent_dir / "export"
    export_dir.mkdir(parents=True, exist_ok=True)
    img_path = export_dir / f"{asset_id}.png"
    Image.new("RGBA", (64, 64), color=(230, 223, 208, 255)).save(img_path)

    verdict = {
        "schema_version": "1.0",
        "verdict_id": f"vrd-2d-{asset_id}",
        "asset_id": asset_id,
        "asset_type": "character",
        "asset_file": str(img_path),
        "asset_file_sha256": sha256_file(img_path),
        "harness_ref": "ink-tactics@0.3.0",
        "evaluated_at": utc_now_iso(),
        "offline": True,
        "overall_status": overall_status,
        "rule_results": [
            {
                "rule_id": rid,
                "status": "fail",
                "severity": "fail",
                "extractor": "color_palette_lab",
                "metric": "median_ciede2000_to_palette",
                "actual_value": 42.0,
                "expected": 14.0,
                "evidence": {},
                "artifacts": [],
                "duration_ms": 1.0,
                "error": None,
            }
            for rid in (failed_rules or [])
        ],
        "rework_ticket": None,
        "human_overrides": [],
    }
    vrd_path = parent_dir / "verdict.json"
    vrd_path.write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
    return parent_dir


def test_compliant_glb_passes_all_3d_rules_and_caches_turntable(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    asset_dir = tmp_path / "assets" / "character" / "chr_ok_v01"
    glb_path = build_test_glb(
        asset_dir / "export" / "chr_ok_v01.glb",
        num_quads=4,
        texture_size=256,
        base_color_rgb=(210, 200, 185),
        metallic_factor=0.05,
        roughness_factor=0.85,
        material_count=1,
        y_offset=0.0,
        include_uv=True,
        include_skin=True,
        bone_names=HUMANOID_BONE_NAMES,
    )
    _write_provenance(asset_dir, glb_path, "chr_ok_v01", "character")
    renderer, calls = _make_mock_turntable_renderer((230, 223, 208))

    v1 = evaluate_asset(
        glb_path,
        spec,
        asset_type="character",
        asset_id="chr_ok_v01",
        asset_dir=asset_dir,
        spec_dir=SPEC_PATH.parent,
        offline=True,
        artifacts_dir=asset_dir / "renders",
        turntable_renderer=renderer,
    )
    assert validate_verdict(v1) == []
    by_id = {r["rule_id"]: r for r in v1["rule_results"]}
    for rid in (
        "G-3D-VALID",
        "G-3D-TRI",
        "G-3D-TEX",
        "G-3D-MAT",
        "G-3D-GROUND",
        "G-3D-PBR",
        "G-3D-RIG",
        "G-3D-UV",
        "G-3D-TURNTABLE",
        "G-PROV-LIC",
    ):
        assert rid in by_id, f"missing rule {rid}"
        assert by_id[rid]["status"] == "pass", f"{rid} failed: {by_id[rid]}"
    assert calls["n"] == 1
    assert by_id["G-3D-TURNTABLE"]["evidence"]["cache_hit"] is False

    # Second run reuses cached turntable PNGs without calling renderer again
    v2 = evaluate_asset(
        glb_path,
        spec,
        asset_type="character",
        asset_id="chr_ok_v01",
        asset_dir=asset_dir,
        spec_dir=SPEC_PATH.parent,
        offline=True,
        artifacts_dir=asset_dir / "renders",
        turntable_renderer=renderer,
    )
    by_id_2 = {r["rule_id"]: r for r in v2["rule_results"]}
    assert by_id_2["G-3D-TURNTABLE"]["status"] == "pass"
    assert by_id_2["G-3D-TURNTABLE"]["evidence"]["cache_hit"] is True
    assert calls["n"] == 1


def test_blender_turntable_fail_closed_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    spec = load_spec(SPEC_PATH)
    glb_path = build_test_glb(tmp_path / "chr_noblen_v01.glb")
    verdict = evaluate_asset(
        glb_path,
        spec,
        asset_type="character",
        asset_id="chr_noblen_v01",
        offline=True,
        only_rules=["G-3D-TURNTABLE"],
    )
    rr = verdict["rule_results"][0]
    assert rr["status"] == "untested"
    assert rr["evidence"]["untested_reason"] == "blender_not_installed"
    assert verdict["overall_status"] == "untested"


@pytest.mark.parametrize(
    "case_name,factory_kwargs,expected_rule,expected_status",
    [
        ("corrupt_glb", {"corrupt_bytes": True}, "G-3D-VALID", "fail"),
        ("over_triangles", {"num_quads": 3005}, "G-3D-TRI", "fail"),
        ("oversize_texture_4k", {"texture_size": 4096}, "G-3D-TEX", "fail"),
        ("too_many_materials", {"material_count": 5}, "G-3D-MAT", "fail"),
        ("floating_above_ground", {"y_offset": 0.45}, "G-3D-GROUND", "warn"),
        ("all_metallic_pbr", {"metallic_factor": 1.0, "roughness_factor": 0.1}, "G-3D-PBR", "warn"),
        ("missing_skin", {"include_skin": False}, "G-3D-RIG", "fail"),
        ("incomplete_rig", {"bone_names": ["hips", "head"]}, "G-3D-RIG", "fail"),
        ("oob_uv", {"uv_scale": 2.5}, "G-3D-UV", "warn"),
    ],
)
def test_violating_glbs_are_intercepted(
    tmp_path: Path,
    case_name: str,
    factory_kwargs: dict,
    expected_rule: str,
    expected_status: str,
) -> None:
    spec = load_spec(SPEC_PATH)
    glb_path = build_test_glb(tmp_path / f"{case_name}.glb", **factory_kwargs)
    verdict = evaluate_asset(
        glb_path,
        spec,
        asset_type="prop" if case_name == "over_triangles" else "character",
        asset_id=case_name,
        offline=True,
        only_rules=[expected_rule],
    )
    rr = verdict["rule_results"][0]
    assert rr["rule_id"] == expected_rule
    assert rr["status"] == expected_status
    assert verdict["rework_ticket"] is not None
    assert len(verdict["rework_ticket"]["suggestions"]) >= 1


def test_pbr_channel_mapping_g_roughness_b_metallic(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    # G=25 (roughness ~0.10), B=250 (metallic ~0.98) -> must trigger all-metallic plastic warning
    glb_bad = build_test_glb(
        tmp_path / "pbr_bad_map.glb",
        metallic_factor=1.0,
        roughness_factor=1.0,
        mr_texture_rgb=(0, 25, 250),
    )
    v_bad = evaluate_asset(
        glb_bad, spec, asset_type="prop", offline=True, only_rules=["G-3D-PBR"]
    )
    assert v_bad["rule_results"][0]["status"] == "warn"
    assert v_bad["rule_results"][0]["evidence"]["materials"][0]["metallic_mean"] > 0.9
    assert v_bad["rule_results"][0]["evidence"]["materials"][0]["roughness_mean"] < 0.2

    # Swapped values: G=230 (roughness ~0.90), B=10 (metallic ~0.04) -> compliant matte surface
    glb_ok = build_test_glb(
        tmp_path / "pbr_ok_map.glb",
        metallic_factor=1.0,
        roughness_factor=1.0,
        mr_texture_rgb=(0, 230, 10),
    )
    v_ok = evaluate_asset(
        glb_ok, spec, asset_type="prop", offline=True, only_rules=["G-3D-PBR"]
    )
    assert v_ok["rule_results"][0]["status"] == "pass"


def test_turntable_intercepts_neon_style_drift(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    glb_path = build_test_glb(tmp_path / "neon.glb")
    neon_renderer, _ = _make_mock_turntable_renderer((0, 255, 240))
    verdict = evaluate_asset(
        glb_path,
        spec,
        asset_type="character",
        asset_id="chr_neon_v01",
        offline=True,
        turntable_renderer=neon_renderer,
        only_rules=["G-3D-TURNTABLE"],
    )
    rr = verdict["rule_results"][0]
    assert rr["status"] == "fail"
    assert rr["actual_value"] > 14.0
    assert verdict["rework_ticket"]["prompt_adjustments"]


def test_modality_separation_preserves_ui_icon_behavior(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    # Character PNG runs 2D rules, not 3D rules
    png_path = tmp_path / "chr_concept.png"
    Image.new("RGBA", (64, 64), color=(230, 223, 208, 255)).save(png_path)
    v_png = evaluate_asset(png_path, spec, asset_type="character", offline=True)
    extractors_png = {r["extractor"] for r in v_png["rule_results"]}
    assert "color_palette_lab" in extractors_png
    assert "gltf_inspect" not in extractors_png

    # Character GLB runs 3D rules, not raw PIL 2D rules
    glb_path = build_test_glb(tmp_path / "chr_mesh.glb")
    v_glb = evaluate_asset(glb_path, spec, asset_type="character", offline=True)
    extractors_glb = {r["extractor"] for r in v_glb["rule_results"]}
    assert "gltf_inspect" in extractors_glb
    assert "color_palette_lab" not in extractors_glb

    # ui_icon defines only 2D rules so modality filter does NOT skip rules
    v_icon_glb = evaluate_asset(glb_path, spec, asset_type="ui_icon", offline=True)
    assert any(r["rule_id"] == "G-2D-RES" for r in v_icon_glb["rule_results"])


def test_3d_pre_gate_blocks_and_allows_via_adapter_and_cli(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    glb_src = build_test_glb(tmp_path / "src" / "tripo_hero.glb")
    adapter = ThreeDGenerationAdapter()
    runner = CliRunner()

    # 1. Missing parent verdict -> blocked
    with pytest.raises(PreGateError):
        adapter.ingest_3d(
            glb_src,
            spec=spec,
            tool="tripo",
            asset_type="character",
            asset_id="chr_blocked_missing",
            parent_2d=tmp_path / "nonexistent_2d",
            root=tmp_path,
        )

    # 2. Failed parent 2D verdict -> blocked (exit 3), no files created
    fail_parent = _create_parent_2d_verdict(
        tmp_path, "chr_2d_fail", "fail", failed_rules=["G-2D-PALETTE"]
    )
    res_blocked = runner.invoke(
        main,
        [
            "ingest-3d",
            str(glb_src),
            "--spec",
            str(SPEC_PATH),
            "--tool",
            "meshy",
            "--type",
            "character",
            "--asset-id",
            "chr_blocked_fail",
            "--parent-2d",
            str(fail_parent),
            "--root",
            str(tmp_path),
        ],
    )
    assert res_blocked.exit_code == 3
    assert not (tmp_path / "assets" / "character" / "chr_blocked_fail").exists()

    # 3. Untested parent 2D verdict -> blocked
    untested_parent = _create_parent_2d_verdict(tmp_path, "chr_2d_untested", "untested")
    with pytest.raises(PreGateError):
        compile_3d_handoff(
            spec,
            tool="hunyuan3d",
            asset_type="character",
            parent_2d=untested_parent,
        )

    # 4. Failed parent 2D with audited approve_exception -> allowed
    append_human_override(
        fail_parent / "verdict.json",
        reviewer="art-lead",
        decision="approve_exception",
        reason="intentional stylized hero contrast exception",
    )
    exc_res = adapter.ingest_3d(
        glb_src,
        spec=spec,
        tool="hunyuan3d",
        asset_type="character",
        asset_id="chr_exc_v01",
        parent_2d=fail_parent,
        root=tmp_path,
    )
    assert validate_provenance(exc_res.provenance) == []
    assert exc_res.provenance["parent_asset_id"] == "chr_2d_fail"
    assert "approve_exception" in exc_res.provenance["generator"]["parent_2d_gate_basis"]

    # 5. Passing parent 2D verdict -> CLI ingest-3d succeeds, checks rules, shows up in report
    pass_parent = _create_parent_2d_verdict(tmp_path, "chr_2d_pass", "pass")
    res_ok = runner.invoke(
        main,
        [
            "ingest-3d",
            str(glb_src),
            "--spec",
            str(SPEC_PATH),
            "--tool",
            "tripo",
            "--type",
            "character",
            "--asset-id",
            "chr_tripo_v01",
            "--parent-2d",
            str(pass_parent),
            "--rules",
            "G-3D-VALID,G-3D-TRI,G-3D-TEX,G-3D-MAT,G-3D-GROUND,G-3D-PBR,G-3D-RIG,G-3D-UV,G-PROV-LIC",
            "--root",
            str(tmp_path),
        ],
    )
    assert res_ok.exit_code == 0, res_ok.output
    out_dir = tmp_path / "assets" / "character" / "chr_tripo_v01"
    prov = json.loads((out_dir / "provenance.json").read_text(encoding="utf-8"))
    vrd = json.loads((out_dir / "verdict.json").read_text(encoding="utf-8"))
    assert validate_provenance(prov) == []
    assert validate_verdict(vrd) == []
    assert prov["parent_asset_id"] == "chr_2d_pass"
    assert prov["source_stage"] == "3d_generated"
    assert prov["generator"]["tool"] == "tripo"
    assert vrd["overall_status"] == "pass"

    rep = runner.invoke(main, ["report", "--assets-dir", str(tmp_path / "assets"), "--format", "json"])
    assert rep.exit_code == 0
    summary = json.loads(rep.output)
    assert "tripo" in summary["by_tool"]


def test_compile_3d_handoff_endpoint(tmp_path: Path) -> None:
    styles_dir = tmp_path / "harness" / "styles"
    styles_dir.mkdir(parents=True)
    shutil.copy2(SPEC_PATH, styles_dir / "ink-tactics.yaml")
    pass_parent = _create_parent_2d_verdict(tmp_path, "chr_2d_ok", "pass")
    fail_parent = _create_parent_2d_verdict(tmp_path, "chr_2d_bad", "fail")

    client = TestClient(create_app(tmp_path))

    resp_ok = client.post(
        "/api/compile-3d-handoff",
        json={
            "spec_path": "harness/styles/ink-tactics.yaml",
            "tool": "tripo",
            "asset_type": "character",
            "parent_2d_path": str(pass_parent.relative_to(tmp_path)),
            "subject": "ink swordsman",
        },
    )
    assert resp_ok.status_code == 200
    body = resp_ok.json()
    assert body["ok"] is True
    assert body["handoff"]["parent_2d_gate"]["parent_asset_id"] == "chr_2d_ok"

    resp_blocked = client.post(
        "/api/compile-3d-handoff",
        json={
            "spec_path": "harness/styles/ink-tactics.yaml",
            "tool": "meshy",
            "asset_type": "character",
            "parent_2d_path": str(fail_parent.relative_to(tmp_path)),
        },
    )
    assert resp_blocked.status_code == 409
