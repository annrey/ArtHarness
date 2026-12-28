from __future__ import annotations

import json
import sys
from pathlib import Path

from artharness.credentials import embed_implicit_label, read_embedded_implicit_label
from artharness.engine import evaluate_asset, load_spec, utc_now_iso
from artharness.extractors.base import ExtractorContext
from artharness.extractors.c2pa_inspect import C2paInspectExtractor
from artharness.extractors.gltf_validator import GltfValidatorExtractor
from artharness.extractors.godot_material import GodotMaterialExtractor
from artharness.extractors.rig_contract_check import RigContractCheckExtractor, _matches_group, HUMANOID_CORE_ALIASES

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_factory import build_test_glb, pack_glb

REPO_ROOT = Path(__file__).resolve().parents[2]
STYLES_DIR = REPO_ROOT / "harness" / "styles"


def test_all_harness_specs_validate_against_schema() -> None:
    specs = sorted(STYLES_DIR.glob("*.yaml"))
    assert len(specs) >= 4
    for path in specs:
        loaded = load_spec(path)
        assert loaded["id"]
        assert loaded["rules"]


def test_rig_contract_does_not_false_match_left_upper_arm_as_right() -> None:
    assert _matches_group("leftupperarm", HUMANOID_CORE_ALIASES["left_arm"]) is True
    assert _matches_group("leftupperarm", HUMANOID_CORE_ALIASES["right_arm"]) is False
    assert _matches_group("leftupperleg", HUMANOID_CORE_ALIASES["left_leg"]) is True
    assert _matches_group("leftupperleg", HUMANOID_CORE_ALIASES["right_leg"]) is False
    assert _matches_group("rightupperarm", HUMANOID_CORE_ALIASES["right_arm"]) is True
    assert _matches_group("bip01_r_arm", HUMANOID_CORE_ALIASES["right_arm"]) is True


def test_vrm_1_0_extension_and_implicit_label_roundtrip(tmp_path: Path) -> None:
    # Build a minimal valid VRM 1.0 binary where node names are opaque but VRMC_vrm maps humanoid bones
    base_glb = build_test_glb(
        tmp_path / "opaque.glb",
        include_skin=True,
        bone_names=["j0", "j1", "j2", "j3", "j4", "j5", "j6"],
    )
    from artharness.gltf_utils import parse_gltf

    loaded = parse_gltf(base_glb)
    gltf = json.loads(json.dumps(loaded.gltf))
    gltf["extensions"] = {
        "VRMC_vrm": {
            "specVersion": "1.0",
            "humanoid": {
                "humanBones": {
                    "hips": {"node": 1},
                    "spine": {"node": 2},
                    "head": {"node": 3},
                    "leftUpperArm": {"node": 4},
                    "rightUpperArm": {"node": 5},
                    "leftUpperLeg": {"node": 6},
                    "rightUpperLeg": {"node": 7},
                }
            },
        }
    }
    vrm_path = tmp_path / "hero.vrm"
    vrm_path.write_bytes(pack_glb(gltf, loaded.buffers[0]))

    rig_res = RigContractCheckExtractor().extract(
        ExtractorContext(
            vrm_path,
            None,
            "hero",
            "character",
            {"rig_standard": "humanoid_standard"},
            {},
        )
    )
    assert rig_res.metrics["vrm_detected"] is True
    assert rig_res.metrics["rig_contract_violations"] == 0
    assert rig_res.evidence["matched_bones"]["left_arm"] == "leftUpperArm"
    assert rig_res.evidence["matched_bones"]["right_arm"] == "rightUpperArm"
    assert rig_res.evidence["matched_bones"]["left_leg"] == "leftUpperLeg"
    assert rig_res.evidence["matched_bones"]["right_leg"] == "rightUpperLeg"

    # Embed implicit label losslessly into .vrm and verify validator + c2pa_inspect
    labeled_vrm = tmp_path / "hero.labeled.vrm"
    prov = {
        "schema_version": "1.0",
        "asset_id": "hero",
        "asset_type": "character",
        "harness_ref": "pengame-chiikawa-arena@0.1.0",
        "parent_asset_id": None,
        "source_stage": "3d_generated",
        "generator": {"tool": "threejs-procedural"},
        "generated_at": utc_now_iso(),
        "file_sha256": "b" * 64,
        "license": {"status": "owned", "basis": "unit test", "attribution_required": False},
        "content_credentials": {"c2pa_present": False, "implicit_label_status": "pending"},
    }
    embed_implicit_label(vrm_path, labeled_vrm, prov)
    parsed = read_embedded_implicit_label(labeled_vrm)
    assert parsed is not None
    assert parsed["c2pa_artharness"]["asset_id"] == "hero"

    val_res = GltfValidatorExtractor().extract(
        ExtractorContext(labeled_vrm, None, "hero", "character", {}, {})
    )
    assert val_res.metrics["error_count"] == 0
    c2pa_res = C2paInspectExtractor().extract(
        ExtractorContext(labeled_vrm, None, "hero", "character", {}, {})
    )
    assert c2pa_res.metrics["c2pa_present"] is True
    assert c2pa_res.metrics["implicit_label_present"] is True


def test_godot_material_check_standard_drifted_pbr_and_shader(tmp_path: Path) -> None:
    spec = load_spec(STYLES_DIR / "h5game-london-godot.yaml")
    ext = GodotMaterialExtractor()

    # 1. Compliant London gold/stone material
    ok_tres = tmp_path / "sidewalk.tres"
    ok_tres.write_text(
        '[gd_resource type="StandardMaterial3D" format=3]\n\n[resource]\n'
        'albedo_color = Color(0.72, 0.70, 0.64, 1)\nroughness = 0.9\nmetallic = 0.0\n',
        encoding="utf-8",
    )
    v_ok = evaluate_asset(ok_tres, spec, asset_type="material", offline=True)
    by_id_ok = {r["rule_id"]: r for r in v_ok["rule_results"]}
    assert by_id_ok["G-GODOT-PALETTE"]["status"] == "pass"
    assert by_id_ok["G-GODOT-PBR"]["status"] == "pass"

    # 2. Palette-drifted neon pink material
    pink_tres = tmp_path / "sign_rose.tres"
    pink_tres.write_text(
        '[gd_resource type="StandardMaterial3D" format=3]\n\n[resource]\n'
        'albedo_color = Color(1.0, 0.35, 0.55, 1)\nroughness = 0.9\nmetallic = 0.0\n',
        encoding="utf-8",
    )
    v_pink = evaluate_asset(pink_tres, spec, asset_type="material", offline=True)
    by_id_pink = {r["rule_id"]: r for r in v_pink["rule_results"]}
    assert by_id_pink["G-GODOT-PALETTE"]["status"] == "warn"
    assert by_id_pink["G-GODOT-PALETTE"]["actual_value"] > 16.0

    # 3. All-metallic glossy plastic + clipped white albedo
    bad_pbr = tmp_path / "bad_metal.tres"
    bad_pbr.write_text(
        '[gd_resource type="StandardMaterial3D" format=3]\n\n[resource]\n'
        'albedo_color = Color(0.99, 0.99, 0.99, 1)\nroughness = 0.1\nmetallic = 1.0\n',
        encoding="utf-8",
    )
    res_pbr = ext.extract(ExtractorContext(bad_pbr, None, "bad_metal", "material", {}, spec))
    assert res_pbr.metrics["pbr_anomaly_count"] == 2

    # 4. ShaderMaterial without albedo_color -> Fail-Closed untested
    shader_tres = tmp_path / "river.tres"
    shader_tres.write_text(
        '[gd_resource type="ShaderMaterial" format=3]\n\n[resource]\nrender_priority = 0\n',
        encoding="utf-8",
    )
    res_sh = ext.extract(ExtractorContext(shader_tres, None, "river", "material", {}, spec))
    assert res_sh.untested_reason == "shader_material_no_albedo_color"
