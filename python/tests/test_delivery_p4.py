from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from click.testing import CliRunner
from fastapi.testclient import TestClient
from PIL import Image

from artharness.cli import main
from artharness.credentials import embed_implicit_label, read_embedded_implicit_label
from artharness.delivery import build_delivery_bundle, evaluate_engine_import_gate
from artharness.engine import append_human_override, load_spec, sha256_file, utc_now_iso
from artharness.extractors.base import ExtractorContext
from artharness.extractors.c2pa_inspect import C2paInspectExtractor
from artharness.extractors.gltf_validator import GltfValidatorExtractor
from artharness.schemas import validate_delivery_manifest
from artharness.server import create_app

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_factory import build_test_glb

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _make_asset(
    root: Path,
    asset_type: str,
    asset_id: str,
    *,
    kind: str = "png",
    overall_status: str = "pass",
    license_status: str = "owned",
    write_provenance: bool = True,
    write_verdict: bool = True,
) -> tuple[Path, Path]:
    asset_dir = root / "assets" / asset_type / asset_id
    export_dir = asset_dir / "export"
    export_dir.mkdir(parents=True, exist_ok=True)
    if kind == "glb":
        asset_file = build_test_glb(export_dir / f"{asset_id}.glb")
    else:
        asset_file = export_dir / f"{asset_id}.png"
        Image.new("RGBA", (64, 64), color=(230, 223, 208, 255)).save(asset_file)

    file_sha = sha256_file(asset_file)
    if write_provenance:
        prov = {
            "schema_version": "1.0",
            "asset_id": asset_id,
            "asset_type": asset_type,
            "harness_ref": "ink-tactics@0.3.0",
            "parent_asset_id": None,
            "source_stage": "2d_generated" if kind == "png" else "3d_generated",
            "generator": {"tool": "comfyui" if kind == "png" else "tripo", "model": "test-model"},
            "generated_at": utc_now_iso(),
            "file_sha256": file_sha,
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
        (asset_dir / "provenance.json").write_text(
            json.dumps(prov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    if write_verdict:
        vrd = {
            "schema_version": "1.0",
            "verdict_id": f"vrd-{asset_id}",
            "asset_id": asset_id,
            "asset_type": asset_type,
            "asset_file": str(asset_file),
            "asset_file_sha256": file_sha,
            "harness_ref": "ink-tactics@0.3.0",
            "evaluated_at": utc_now_iso(),
            "offline": True,
            "overall_status": overall_status,
            "rule_results": [],
            "rework_ticket": None,
            "human_overrides": [],
        }
        (asset_dir / "verdict.json").write_text(
            json.dumps(vrd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return asset_dir, asset_file


def _load_ue_validator_module():
    path = REPO_ROOT / "harness" / "engines" / "unreal" / "ue_data_validation.py"
    spec = importlib.util.spec_from_file_location("ue_data_validation", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_embed_implicit_label_png_glb_jpeg_roundtrip(tmp_path: Path) -> None:
    prov = {
        "schema_version": "1.0",
        "asset_id": "ui_label_v01",
        "asset_type": "ui_icon",
        "harness_ref": "ink-tactics@0.3.0",
        "parent_asset_id": None,
        "source_stage": "2d_generated",
        "generator": {"tool": "comfyui", "model": "sdxl"},
        "generated_at": utc_now_iso(),
        "file_sha256": "a" * 64,
        "license": {"status": "owned", "basis": "local", "attribution_required": False},
        "content_credentials": {"c2pa_present": False, "implicit_label_status": "pending"},
    }
    inspector = C2paInspectExtractor()
    validator = GltfValidatorExtractor()

    # 1. PNG lossless pixel identity + round-trip + c2pa_inspect
    src_png = tmp_path / "src.png"
    arr_orig = np.full((32, 32, 4), [230, 223, 208, 255], dtype=np.uint8)
    Image.fromarray(arr_orig, mode="RGBA").save(src_png)
    out_png = tmp_path / "out.png"
    res_png = embed_implicit_label(src_png, out_png, prov)
    assert res_png["c2pa_signing_mode"].startswith("unsigned_metadata_embed")
    assert Path(res_png["sidecar_path"]).exists()
    with Image.open(out_png) as im:
        assert np.array_equal(np.asarray(im.convert("RGBA")), arr_orig)
    parsed_png = read_embedded_implicit_label(out_png)
    assert parsed_png is not None
    assert parsed_png["AIGC"]["ContentProducer"] == "ArtHarness"
    assert parsed_png["c2pa_artharness"]["asset_id"] == "ui_label_v01"
    c2pa_png = inspector.extract(ExtractorContext(out_png, None, "ui_label_v01", "ui_icon", {}, {}))
    assert c2pa_png.metrics["c2pa_present"] is True
    assert c2pa_png.metrics["implicit_label_present"] is True

    # 2. GLB valid after asset.extras injection + round-trip + c2pa_inspect
    src_glb = build_test_glb(tmp_path / "src.glb")
    out_glb = tmp_path / "out.glb"
    embed_implicit_label(src_glb, out_glb, prov)
    parsed_glb = read_embedded_implicit_label(out_glb)
    assert parsed_glb is not None
    assert parsed_glb["c2pa_artharness"]["harness_ref"] == "ink-tactics@0.3.0"
    val_res = validator.extract(ExtractorContext(out_glb, None, "chr_glb", "character", {}, {}))
    assert val_res.metrics["error_count"] == 0
    c2pa_glb = inspector.extract(ExtractorContext(out_glb, None, "chr_glb", "character", {}, {}))
    assert c2pa_glb.metrics["c2pa_present"] is True
    assert c2pa_glb.metrics["implicit_label_present"] is True

    # 3. JPEG APP11 lossless injection + round-trip + c2pa_inspect
    src_jpg = tmp_path / "src.jpg"
    Image.new("RGB", (32, 32), color=(184, 59, 42)).save(src_jpg, format="JPEG")
    out_jpg = tmp_path / "out.jpg"
    embed_implicit_label(src_jpg, out_jpg, prov)
    parsed_jpg = read_embedded_implicit_label(out_jpg)
    assert parsed_jpg is not None
    assert parsed_jpg["AIGC"]["Label"] == "1"
    c2pa_jpg = inspector.extract(ExtractorContext(out_jpg, None, "ui_jpg", "ui_icon", {}, {}))
    assert c2pa_jpg.metrics["c2pa_present"] is True
    assert c2pa_jpg.metrics["implicit_label_present"] is True


def test_engine_import_gate_and_ue_validator(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    ue_mod = _load_ue_validator_module()

    ok_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_ok_v01", overall_status="pass")
    warn_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_warn_v01", overall_status="warn")
    fail_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_fail_v01", overall_status="fail")
    untested_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_untested_v01", overall_status="untested")
    noprov_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_noprov_v01", write_provenance=False)
    novrd_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_novrd_v01", write_verdict=False)
    obs_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_obs_v01", license_status="observation_only")
    tampered_dir, tampered_file = _make_asset(tmp_path, "ui_icon", "ui_tamper_v01", overall_status="pass")
    Image.new("RGBA", (64, 64), color=(0, 255, 255, 255)).save(tampered_file)

    assert evaluate_engine_import_gate(ok_dir, target_engine="godot", spec=spec)["allowed"] is True
    assert evaluate_engine_import_gate(ok_dir, target_engine="godot", require_implicit_label=True)["allowed"] is False

    g_warn = evaluate_engine_import_gate(warn_dir, target_engine="unity", spec=spec)
    assert g_warn["allowed"] is True and g_warn["action"] == "warn"

    for bad in (fail_dir, untested_dir, noprov_dir, novrd_dir, obs_dir, tampered_dir):
        g = evaluate_engine_import_gate(bad, target_engine="unreal", spec=spec)
        assert g["allowed"] is False and g["action"] == "block", f"expected block for {bad.name}"
        assert ue_mod.validate_asset_metadata(bad, strict=True)["allowed"] is False

    # Exception override allows fail verdict with explicit warn
    append_human_override(
        fail_dir / "verdict.json",
        reviewer="lead-artist",
        decision="approve_exception",
        reason="temporary placeholder approved for milestone build",
    )
    g_exc = evaluate_engine_import_gate(fail_dir, target_engine="unreal", spec=spec)
    assert g_exc["allowed"] is True and g_exc["action"] == "warn"
    assert ue_mod.validate_asset_metadata(ok_dir, strict=True)["allowed"] is True
    assert ue_mod.validate_asset_metadata(fail_dir, strict=True)["allowed"] is True


def test_package_delivery_bundle_preserves_immutability_and_validates_manifest(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    ok_png_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_ok_v01", kind="png", overall_status="pass")
    ok_glb_dir, _ = _make_asset(tmp_path, "character", "chr_ok_v01", kind="glb", overall_status="pass")
    exc_dir, _ = _make_asset(tmp_path, "prop", "prp_exc_v01", kind="glb", overall_status="fail")
    append_human_override(
        exc_dir / "verdict.json",
        reviewer="producer",
        decision="approve_exception",
        reason="milestone demo exception",
    )
    _make_asset(tmp_path, "ui_icon", "ui_fail_v01", kind="png", overall_status="fail")
    _make_asset(tmp_path, "ui_icon", "ui_unknown_v01", kind="png", license_status="unknown")

    orig_png_verdict = (ok_png_dir / "verdict.json").read_bytes()
    orig_glb_verdict = (ok_glb_dir / "verdict.json").read_bytes()

    out_dir = tmp_path / "dist" / "delivery"
    runner = CliRunner()
    res = runner.invoke(
        main,
        [
            "package-delivery",
            "--assets-dir",
            str(tmp_path / "assets"),
            "--output-dir",
            str(out_dir),
            "--engine",
            "godot",
            "--spec",
            str(SPEC_PATH),
            "--fail-on-blocked",
        ],
    )
    assert res.exit_code == 2  # blocked assets present

    manifest = json.loads((out_dir / "delivery-manifest.json").read_text(encoding="utf-8"))
    assert validate_delivery_manifest(manifest) == []
    assert manifest["summary"]["total_scanned"] == 5
    assert manifest["summary"]["deliverable_count"] == 3
    assert manifest["summary"]["blocked_count"] == 2
    assert manifest["summary"]["exception_approved_count"] == 1
    assert manifest["summary"]["implicit_labeled_count"] == 3
    assert (out_dir / "delivery-checklist.md").exists()

    # Original verdict.json files are byte-for-byte immutable
    assert (ok_png_dir / "verdict.json").read_bytes() == orig_png_verdict
    assert (ok_glb_dir / "verdict.json").read_bytes() == orig_glb_verdict

    # Delivered labeled assets pass strict import gate WITH --require-implicit-label
    deliv_png_dir = out_dir / "files" / "ui_icon" / "ui_ok_v01"
    deliv_glb_dir = out_dir / "files" / "character" / "chr_ok_v01"
    assert evaluate_engine_import_gate(deliv_png_dir, target_engine="godot", spec=spec, require_implicit_label=True)["allowed"] is True
    assert evaluate_engine_import_gate(deliv_glb_dir, target_engine="godot", spec=spec, require_implicit_label=True)["allowed"] is True

    # Blocked assets were NOT packaged into files/
    assert not (out_dir / "files" / "ui_icon" / "ui_fail_v01").exists()
    assert not (out_dir / "files" / "ui_icon" / "ui_unknown_v01").exists()


def test_scaffold_engine_and_p4_cli_and_server(tmp_path: Path) -> None:
    runner = CliRunner()
    dest = tmp_path / "engine_gates"
    res = runner.invoke(main, ["scaffold-engine", "--engine", "all", "--dest", str(dest)])
    assert res.exit_code == 0, res.output
    assert (dest / "godot" / "artharness_import_check.gd").exists()
    assert (dest / "unity" / "ArtHarnessAssetPostprocessor.cs").exists()
    assert (dest / "unreal" / "ue_data_validation.py").exists()

    ok_dir, _ = _make_asset(tmp_path, "ui_icon", "ui_api_v01", overall_status="pass")
    _make_asset(tmp_path, "ui_icon", "ui_bad_v01", overall_status="fail")

    # Test embed-label CLI
    labeled_out = tmp_path / "labeled_api.png"
    emb_res = runner.invoke(
        main,
        ["embed-label", str(ok_dir), "--output", str(labeled_out), "--producer", "SoloDev"],
    )
    assert emb_res.exit_code == 0, emb_res.output
    assert read_embedded_implicit_label(labeled_out)["AIGC"]["ContentProducer"] == "SoloDev"

    # Test verify-import CLI
    v_res = runner.invoke(main, ["verify-import", str(ok_dir), "--engine", "unity", "--format", "json"])
    assert v_res.exit_code == 0
    assert json.loads(v_res.output)["allowed"] is True

    # Test FastAPI endpoints
    client = TestClient(create_app(tmp_path))
    r_gate = client.post(
        "/api/verify-import",
        json={
            "target_path": str(ok_dir.relative_to(tmp_path)),
            "engine": "unreal",
        },
    )
    assert r_gate.status_code == 200
    assert r_gate.json()["gate"]["allowed"] is True

    r_prev = client.get("/api/delivery-preview?engine=godot")
    assert r_prev.status_code == 200
    preview = r_prev.json()["manifest"]
    assert validate_delivery_manifest(preview) == []
    assert preview["summary"]["deliverable_count"] == 1
    assert preview["summary"]["blocked_count"] == 1
