from __future__ import annotations

import json
import shutil
from pathlib import Path

from click.testing import CliRunner
from PIL import Image, ImageDraw

from artharness.cli import main
from artharness.engine import evaluate_asset, load_spec, sha256_file
from artharness.governance import run_self_check

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _make_ink_png(path: Path, size: int = 256) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=(230, 223, 208, 255))
    img.save(path)


def test_self_check_passes_on_repository() -> None:
    report = run_self_check(REPO_ROOT)
    assert report.ok, f"self-check failed: {report.errors}"
    assert report.kernel_loc <= report.max_kernel_loc
    assert report.specs_checked >= 4
    assert report.agents_checked >= 4
    assert report.skills_checked >= 6

    runner = CliRunner()
    res = runner.invoke(main, ["self-check", "--root", str(REPO_ROOT), "--format", "json"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["ok"] is True


def test_self_check_blocks_bloat_and_invalid_skill(tmp_path: Path) -> None:
    # Copy minimal valid repo layout into tmp_path
    shutil.copy2(REPO_ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    shutil.copy2(REPO_ROOT / "AGENTS.md", tmp_path / "AGENTS.md")
    shutil.copytree(REPO_ROOT / "harness", tmp_path / "harness")
    shutil.copytree(REPO_ROOT / ".agents", tmp_path / ".agents")
    (tmp_path / "python" / "artharness").mkdir(parents=True)

    assert run_self_check(tmp_path).ok is True

    # Introduce forbidden frontend bloat + invalid skill frontmatter
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")
    bad_skill = tmp_path / ".agents" / "skills" / "broken-skill"
    bad_skill.mkdir(parents=True)
    (bad_skill / "SKILL.md").write_text("# Missing frontmatter\n", encoding="utf-8")

    report = run_self_check(tmp_path)
    assert report.ok is False
    assert any("forbidden_bloat_path" in e for e in report.errors)
    assert any("broken-skill" in e for e in report.errors)


def test_hash_bound_agent_vlm_review_fail_closed(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    asset_dir = tmp_path / "assets" / "ui_icon" / "ui_seal_v01"
    export_dir = asset_dir / "export"
    export_dir.mkdir(parents=True)
    png_path = export_dir / "ui_seal_v01.png"
    _make_ink_png(png_path)

    # 1. Missing vlm_review.json -> Fail-Closed as untested
    v_missing = evaluate_asset(
        png_path, spec, asset_type="ui_icon", asset_dir=asset_dir, offline=False, only_rules=["G-2D-VLM"]
    )
    assert v_missing["rule_results"][0]["status"] == "untested"

    # 2. Valid hash-bound vlm_review.json -> passes
    (asset_dir / "vlm_review.json").write_text(
        json.dumps(
            {
                "asset_sha256": sha256_file(png_path),
                "harness_ref": f"{spec['id']}@{spec['version']}",
                "reviewer_agent": "gate-auditor",
                "must_not_violations": 0,
                "reasons": [],
                "pass": True,
            }
        ),
        encoding="utf-8",
    )
    v_ok = evaluate_asset(
        png_path, spec, asset_type="ui_icon", asset_dir=asset_dir, offline=False, only_rules=["G-2D-VLM"]
    )
    assert v_ok["rule_results"][0]["status"] == "pass"

    # 3. Asset modified after review -> stale sha256 Fails-Closed as untested
    _make_ink_png(png_path, size=128)
    v_stale = evaluate_asset(
        png_path, spec, asset_type="ui_icon", asset_dir=asset_dir, offline=False, only_rules=["G-2D-VLM"]
    )
    assert v_stale["rule_results"][0]["status"] == "untested"


def test_validate_brief_cli(tmp_path: Path) -> None:
    runner = CliRunner()
    bad_brief = tmp_path / "bad.json"
    bad_brief.write_text(json.dumps({"schema_version": "1.0"}), encoding="utf-8")
    res_bad = runner.invoke(main, ["validate-brief", str(bad_brief)])
    assert res_bad.exit_code == 1


def test_palette_role_ratio_and_unknown_type_hint_and_mitnc(tmp_path: Path) -> None:
    # 1. MITNC-1.1 LICENSE present
    lic = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "SPDX-License-Identifier: LicenseRef-MITNC-1.1" in lic
    assert "MIT + No Capture License (MITNC-1.1)" in lic

    # 2. All-accent image has ~0 CIEDE2000 but high 60/30/10 role proportion drift
    spec = load_spec(SPEC_PATH)
    accent_png = tmp_path / "all_accent.png"
    img = Image.new("RGBA", (128, 128), (184, 59, 42, 255))  # cinnabar accent (#B83B2A)
    img.save(accent_png)
    vrd = evaluate_asset(
        accent_png, spec, asset_type="ui_icon", offline=True, only_rules=["G-2D-PALETTE", "G-2D-PALETTE-RATIO"]
    )
    by_id = {r["rule_id"]: r for r in vrd["rule_results"]}
    assert by_id["G-2D-PALETTE"]["status"] == "pass"
    assert by_id["G-2D-PALETTE-RATIO"]["status"] == "warn"
    assert by_id["G-2D-PALETTE-RATIO"]["actual_value"] > 0.35

    # 3. Unknown --type emits helpful valid types hint
    runner = CliRunner()
    res = runner.invoke(main, ["check", str(accent_png), "--spec", str(SPEC_PATH), "--type", "nonexistent_type", "--no-write-verdict"])
    assert "Valid types in spec:" in res.output
    assert "ui_icon" in res.output

    # 4. 4D vlm_review.json schema validates cleanly
    from artharness.schemas import validate_against_schema

    review_4d = {
        "asset_sha256": sha256_file(accent_png),
        "harness_ref": f"{spec['id']}@{spec['version']}",
        "reviewer_agent": "gate-auditor",
        "style_anchors_used": ["anchor_01"],
        "must_not_violations": 0,
        "overall_style_score": 4.5,
        "dimensions": {
            "linework_brush": {"score": 5, "notes": "clean ink strokes"},
            "shape_proportion": {"score": 4, "notes": "readable silhouette"},
            "lighting_mood": {"score": 4, "notes": "warm flat paper lighting"},
            "forbidden_motifs": {"score": 5, "notes": "no neon or photorealism"},
        },
        "reasons": [],
        "rework_actions": [],
        "pass": True,
    }
    assert validate_against_schema("harness/schemas/vlm-review.schema.json", review_4d) == []


def test_film_spec_and_dcc_delivery_end_to_end(tmp_path: Path) -> None:
    film_spec_path = REPO_ROOT / "harness" / "styles" / "noir-rain-film.yaml"
    spec = load_spec(film_spec_path)
    assert spec["domain"] == "film"
    assert spec["color_pipeline"]["working_space"] == "ACEScg"

    # Create a 2.39:1 film concept keyframe matching the noir-rain palette (slate + asphalt + amber)
    kf_src = tmp_path / "sq01_sh010_kf_v01.png"
    img = Image.new("RGB", (256, 108), (27, 38, 48))  # Wet Slate Shadow #1B2630
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 64, 256, 108], fill=(88, 98, 107))  # Asphalt Midtone #58626B
    draw.ellipse([180, 14, 212, 46], fill=(217, 138, 54))  # Sodium Streetlamp Amber #D98A36
    img.save(kf_src)

    runner = CliRunner()
    r_ing = runner.invoke(
        main,
        [
            "ingest", str(kf_src),
            "--spec", str(film_spec_path),
            "--type", "concept_keyframe",
            "--asset-id", "sq01_sh010_kf_v01",
            "--tool", "comfyui",
            "--license-status", "owned",
            "--root", str(tmp_path),
        ],
    )
    assert r_ing.exit_code == 0, r_ing.output

    asset_dir = tmp_path / "assets" / "concept_keyframe" / "sq01_sh010_kf_v01"
    exported = asset_dir / "export" / "sq01_sh010_kf_v01.png"
    (asset_dir / "vlm_review.json").write_text(
        json.dumps({
            "asset_sha256": sha256_file(exported),
            "harness_ref": "noir-rain-film@0.1.0",
            "reviewer_agent": "lookdev-supervisor",
            "must_not_violations": 0,
            "overall_style_score": 4.75,
            "dimensions": {
                "linework_brush": {"score": 5, "notes": "painterly cinematic texture"},
                "shape_proportion": {"score": 5, "notes": "clean 2.39:1 framing"},
                "lighting_mood": {"score": 4, "notes": "motivated sodium practical"},
                "forbidden_motifs": {"score": 5, "notes": "no neon or watermark"},
            },
            "reasons": [],
            "rework_actions": [],
            "pass": True,
        }),
        encoding="utf-8",
    )

    r_chk = runner.invoke(main, ["check", str(asset_dir), "--spec", str(film_spec_path)])
    assert r_chk.exit_code == 0, r_chk.output

    r_imp = runner.invoke(main, ["verify-import", str(asset_dir), "--engine", "film_dcc", "--spec", str(film_spec_path), "--format", "json"])
    assert r_imp.exit_code == 0, r_imp.output
    assert json.loads(r_imp.output)["allowed"] is True

    out_dir = tmp_path / "dist" / "film_delivery"
    r_pkg = runner.invoke(
        main,
        ["package-delivery", "--assets-dir", str(tmp_path / "assets"), "--output-dir", str(out_dir), "--engine", "film_dcc", "--spec", str(film_spec_path)],
    )
    assert r_pkg.exit_code == 0, r_pkg.output
    manifest = json.loads((out_dir / "delivery-manifest.json").read_text(encoding="utf-8"))
    assert manifest["target_engine"] == "film_dcc"
    assert manifest["summary"]["deliverable_count"] == 1
    assert manifest["summary"]["blocked_count"] == 0


def test_starter_templates_and_ci_workflow_valid() -> None:
    from artharness.schemas import validate_against_schema

    starter = load_spec(REPO_ROOT / "harness" / "templates" / "style-spec-starter.yaml")
    assert starter["domain"] == "cross_media"

    vlm_example = json.loads(
        (REPO_ROOT / "harness" / "templates" / "vlm-review-example.json").read_text(encoding="utf-8")
    )
    assert validate_against_schema("harness/schemas/vlm-review.schema.json", vlm_example) == []
    assert (REPO_ROOT / "harness" / "templates" / "film-shot-manifest.yaml").exists()
    assert (REPO_ROOT / "harness" / "templates" / "game-asset-manifest.yaml").exists()
    assert (REPO_ROOT / ".github" / "workflows" / "harness-gate.yml").exists()


def test_vlm_review_schema_enforcement_and_rework_actions(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    asset_dir = tmp_path / "assets" / "ui_icon" / "ui_rework_v01"
    export_dir = asset_dir / "export"
    export_dir.mkdir(parents=True)
    png_path = export_dir / "ui_rework_v01.png"
    _make_ink_png(png_path)
    sha = sha256_file(png_path)

    # 1. Schema-invalid vlm_review.json (missing required 'pass' & 'reasons') -> Fail-Closed untested
    (asset_dir / "vlm_review.json").write_text(
        json.dumps({"asset_sha256": sha, "harness_ref": f"{spec['id']}@{spec['version']}", "reviewer_agent": "gate-auditor", "must_not_violations": 0}),
        encoding="utf-8",
    )
    v_invalid = evaluate_asset(png_path, spec, asset_type="ui_icon", asset_dir=asset_dir, offline=False, only_rules=["G-2D-VLM"])
    assert v_invalid["rule_results"][0]["status"] == "untested"

    # 2. Valid failing 4D vlm_review.json -> rework_actions propagate into rework_ticket
    (asset_dir / "vlm_review.json").write_text(
        json.dumps({
            "asset_sha256": sha,
            "harness_ref": f"{spec['id']}@{spec['version']}",
            "reviewer_agent": "gate-auditor",
            "must_not_violations": 1,
            "overall_style_score": 2.5,
            "reasons": ["harsh neon rim"],
            "rework_actions": ["replace neon rim with warm rice paper edge #E6DFD0"],
            "pass": False,
        }),
        encoding="utf-8",
    )
    v_fail = evaluate_asset(png_path, spec, asset_type="ui_icon", asset_dir=asset_dir, offline=False, only_rules=["G-2D-VLM"])
    assert v_fail["overall_status"] == "fail"
    ticket = v_fail["rework_ticket"]
    assert any("replace neon rim" in s for s in ticket["suggestions"])
    assert "replace neon rim with warm rice paper edge #E6DFD0" in ticket["prompt_adjustments"]
