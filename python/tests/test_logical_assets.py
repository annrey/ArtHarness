import json
from pathlib import Path

import yaml
from click.testing import CliRunner
from PIL import Image, ImageDraw

from artharness.cli import main
from artharness.schemas import validate_asset_card

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _make_png(path: Path, color: tuple[int, int, int, int], size: int = 256) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=color)
    img.save(path)


def test_logical_asset_revisions_active_rev_and_delivery(tmp_path: Path) -> None:
    runner = CliRunner()
    bad_png = tmp_path / "seal_r01.png"
    ok_png = tmp_path / "seal_r02.png"
    _make_png(bad_png, (255, 0, 255, 255))
    _make_png(ok_png, (230, 223, 208, 255))

    # 1. Ingest r01 (fails palette)
    r1 = runner.invoke(
        main,
        [
            "ingest", str(bad_png), "--type", "ui_icon", "--spec", str(SPEC_PATH),
            "--asset-id", "ui_jade_seal", "--rev", "auto", "--tool", "comfyui",
            "--batch-id", "b01", "--attempt", "1", "--stage", "concept",
            "--tag", "ch01", "--tag", "royal", "--license-status", "owned",
            "--check", "--offline", "--root", str(tmp_path),
        ],
    )
    assert r1.exit_code == 2, r1.output  # palette fail

    logical_dir = tmp_path / "assets" / "ui_icon" / "ui_jade_seal"
    assert (logical_dir / "asset.yaml").exists()
    assert (logical_dir / "revisions" / "r01" / "verdict.json").exists()

    # 2. Attempting to overwrite immutable r01 is blocked
    r1_dup = runner.invoke(
        main,
        [
            "ingest", str(ok_png), "--type", "ui_icon", "--spec", str(SPEC_PATH),
            "--asset-id", "ui_jade_seal", "--rev", "r01", "--root", str(tmp_path),
        ],
    )
    assert r1_dup.exit_code == 2
    assert "immutable" in r1_dup.output

    # 3. Ingest r02 (auto-increments even without --rev once asset.yaml exists)
    r2 = runner.invoke(
        main,
        [
            "ingest", str(ok_png), "--type", "ui_icon", "--spec", str(SPEC_PATH),
            "--asset-id", "ui_jade_seal", "--tool", "comfyui",
            "--batch-id", "b01", "--attempt", "2", "--stage", "engine_ready",
            "--tag", "approved_candidate", "--license-status", "owned",
            "--root", str(tmp_path),
        ],
    )
    assert r2.exit_code == 0, r2.output
    card = yaml.safe_load((logical_dir / "asset.yaml").read_text(encoding="utf-8"))
    assert validate_asset_card(card) == []
    assert card["active_rev"] == "r02"
    assert [rev["rev"] for rev in card["revisions"]] == ["r01", "r02"]
    assert set(card["tags"]) == {"ch01", "royal", "approved_candidate"}

    # 4. Check logical_dir resolves automatically to active_rev (r02)
    chk = runner.invoke(main, ["check", str(logical_dir), "--spec", str(SPEC_PATH), "--offline"])
    assert chk.exit_code == 0, chk.output
    r2_vrd = json.loads((logical_dir / "revisions" / "r02" / "verdict.json").read_text(encoding="utf-8"))
    assert r2_vrd["overall_status"] == "untested"

    # 5. Report defaults to active_rev only; --include-history includes r01 + r02
    rep_active = runner.invoke(main, ["report", "--assets-dir", str(tmp_path / "assets"), "--format", "json"])
    assert rep_active.exit_code == 0
    summary_active = json.loads(rep_active.output)
    assert summary_active["total_assets"] == 1
    assert summary_active["assets"][0]["rev"] == "r02"
    assert summary_active["status_counts"].get("fail", 0) == 0

    rep_hist = runner.invoke(main, ["report", "--assets-dir", str(tmp_path / "assets"), "--format", "json", "--include-history"])
    assert rep_hist.exit_code == 0
    summary_hist = json.loads(rep_hist.output)
    assert summary_hist["total_assets"] == 2
    assert {a["rev"] for a in summary_hist["assets"]} == {"r01", "r02"}

    # 6. History CLI prints revision timeline
    hist_txt = runner.invoke(main, ["history", str(logical_dir)])
    assert hist_txt.exit_code == 0, hist_txt.output
    assert "r01 [fail]" in hist_txt.output
    assert "* r02 [untested]" in hist_txt.output

    # 7. Approve r02 via override and verify package-delivery only packages r02 (not r01)
    ovr = runner.invoke(
        main,
        [
            "override", str(logical_dir / "revisions" / "r02" / "verdict.json"),
            "--reviewer", "director", "--decision", "approve_exception", "--reason", "offline check",
        ],
    )
    assert ovr.exit_code == 0, ovr.output

    out_dir = tmp_path / "delivery"
    pkg = runner.invoke(
        main,
        ["package-delivery", "--assets-dir", str(tmp_path / "assets"), "--output-dir", str(out_dir), "--engine", "godot"],
    )
    assert pkg.exit_code == 0, pkg.output
    manifest = json.loads((out_dir / "delivery-manifest.json").read_text(encoding="utf-8"))
    assert manifest["summary"]["total_scanned"] == 1
    assert manifest["summary"]["deliverable_count"] == 1
    assert manifest["summary"]["blocked_count"] == 0

    # 8. Archived lifecycle blocks verify-import
    card["lifecycle"] = "archived"
    (logical_dir / "asset.yaml").write_text(yaml.safe_dump(card, sort_keys=False), encoding="utf-8")
    v_arch = runner.invoke(main, ["verify-import", str(logical_dir), "--engine", "godot"])
    assert v_arch.exit_code == 2
    assert "asset_lifecycle_archived" in v_arch.output


    # 9. Interactive static HTML board embeds revision history & filter controls
    rep_html = runner.invoke(main, ["report", "--assets-dir", str(tmp_path / "assets"), "--format", "html"])
    assert rep_html.exit_code == 0, rep_html.output
    assert "id=\"fType\"" in rep_html.output and "id=\"tagsBar\"" in rep_html.output
    assert "\"ui_jade_seal\"" in rep_html.output
    assert "\"r01\"" in rep_html.output and "\"r02\"" in rep_html.output
    assert "/*__ARTHARNESS_DATA__*/{}" not in rep_html.output


def test_gitattributes_art_template_separates_control_and_data_plane() -> None:
    tpl = REPO_ROOT / "harness" / "templates" / "gitattributes-art.template"
    text = tpl.read_text(encoding="utf-8")
    assert "*.yaml text" in text
    assert "*.json text" in text
    assert "*.png filter=lfs" in text
    assert "*.glb filter=lfs" in text
    assert "*.vrm filter=lfs" in text


def test_flat_overwrite_guard_and_path_traversal_block(tmp_path: Path) -> None:
    runner = CliRunner()
    png = tmp_path / "icon.png"
    _make_png(png, (230, 223, 208, 255))

    # Path traversal rejected
    bad = runner.invoke(
        main,
        ["ingest", str(png), "--type", "ui_icon", "--harness", "ink-tactics@0.3.0", "--asset-id", "../escape", "--root", str(tmp_path)],
    )
    assert bad.exit_code == 2

    # Flat ingest succeeds once, second ingest without --force is blocked, with --force succeeds
    ok1 = runner.invoke(
        main,
        ["ingest", str(png), "--type", "ui_icon", "--harness", "ink-tactics@0.3.0", "--asset-id", "ui_flat_v01", "--root", str(tmp_path)],
    )
    assert ok1.exit_code == 0, ok1.output

    blocked = runner.invoke(
        main,
        ["ingest", str(png), "--type", "ui_icon", "--harness", "ink-tactics@0.3.0", "--asset-id", "ui_flat_v01", "--root", str(tmp_path)],
    )
    assert blocked.exit_code == 2
    assert "already exists" in blocked.output

    forced = runner.invoke(
        main,
        ["ingest", str(png), "--type", "ui_icon", "--harness", "ink-tactics@0.3.0", "--asset-id", "ui_flat_v01", "--force", "--root", str(tmp_path)],
    )
    assert forced.exit_code == 0, forced.output
