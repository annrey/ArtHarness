import json
from pathlib import Path

from click.testing import CliRunner
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from artharness.cli import main
from artharness.schemas import validate_provenance, validate_verdict
from artharness.server import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"


def _make_png(path: Path, color: tuple[int, int, int, int], size: int = 256) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=color)
    img.save(path)


def test_cli_end_to_end_and_server_api(tmp_path: Path) -> None:
    runner = CliRunner()

    # 1. init
    r_init = runner.invoke(main, ["init", "--root", str(tmp_path)])
    assert r_init.exit_code == 0, r_init.output

    # 2. validate-spec
    r_spec = runner.invoke(main, ["validate-spec", str(SPEC_PATH)])
    assert r_spec.exit_code == 0, r_spec.output

    # 3. ingest compliant-palette & neon-violating icons
    src_ok = tmp_path / "ui_ok_v01.png"
    _make_png(src_ok, (230, 223, 208, 255))
    src_bad = tmp_path / "ui_bad_v01.png"
    _make_png(src_bad, (255, 0, 255, 255))

    r_ing_ok = runner.invoke(
        main,
        [
            "ingest",
            str(src_ok),
            "--type",
            "ui_icon",
            "--harness",
            "ink-tactics@0.3.0",
            "--asset-id",
            "ui_ok_v01",
            "--tool",
            "comfyui",
            "--license-status",
            "owned",
            "--root",
            str(tmp_path),
        ],
    )
    assert r_ing_ok.exit_code == 0, r_ing_ok.output

    r_ing_bad = runner.invoke(
        main,
        [
            "ingest",
            str(src_bad),
            "--type",
            "ui_icon",
            "--harness",
            "ink-tactics@0.3.0",
            "--asset-id",
            "ui_bad_v01",
            "--tool",
            "comfyui",
            "--license-status",
            "owned",
            "--root",
            str(tmp_path),
        ],
    )
    assert r_ing_bad.exit_code == 0, r_ing_bad.output

    prov_ok = json.loads((tmp_path / "assets" / "ui_icon" / "ui_ok_v01" / "provenance.json").read_text("utf-8"))
    assert validate_provenance(prov_ok) == []

    # 4. check --offline
    ok_dir = tmp_path / "assets" / "ui_icon" / "ui_ok_v01"
    r_chk_ok = runner.invoke(main, ["check", str(ok_dir), "--spec", str(SPEC_PATH), "--offline"])
    assert r_chk_ok.exit_code == 0, r_chk_ok.output
    vrd_ok = json.loads((ok_dir / "verdict.json").read_text("utf-8"))
    assert validate_verdict(vrd_ok) == []
    assert vrd_ok["overall_status"] == "untested"  # offline VLM + no anchors

    bad_dir = tmp_path / "assets" / "ui_icon" / "ui_bad_v01"
    r_chk_bad = runner.invoke(main, ["check", str(bad_dir), "--spec", str(SPEC_PATH), "--offline"])
    assert r_chk_bad.exit_code == 2, r_chk_bad.output
    vrd_bad = json.loads((bad_dir / "verdict.json").read_text("utf-8"))
    assert validate_verdict(vrd_bad) == []
    assert vrd_bad["overall_status"] == "fail"
    assert "G-2D-PALETTE" in vrd_bad["rework_ticket"]["failed_rules"]

    # 5. override appends WITHOUT altering machine overall_status
    r_ovr = runner.invoke(
        main,
        [
            "override",
            str(bad_dir / "verdict.json"),
            "--reviewer",
            "林美术",
            "--decision",
            "approve_exception",
            "--reason",
            "临时占位图，下版本重绘",
        ],
    )
    assert r_ovr.exit_code == 0, r_ovr.output
    vrd_after = json.loads((bad_dir / "verdict.json").read_text("utf-8"))
    assert vrd_after["overall_status"] == "fail"
    assert len(vrd_after["human_overrides"]) == 1

    # 6. report md / json / html
    for fmt in ("md", "json", "html"):
        r_rep = runner.invoke(
            main, ["report", "--assets-dir", str(tmp_path / "assets"), "--format", fmt]
        )
        assert r_rep.exit_code == 0, r_rep.output
        assert "ui_ok_v01" in r_rep.output

    # 7. eval-goldset
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "items": [
                    {"file": "ui_ok_v01.png", "asset_type": "ui_icon", "human_label": "pass", "failed_reasons": []},
                    {"file": "ui_bad_v01.png", "asset_type": "ui_icon", "human_label": "reject", "failed_reasons": ["G-2D-PALETTE"]},
                ]
            }
        ),
        encoding="utf-8",
    )
    r_gs = runner.invoke(main, ["eval-goldset", str(manifest), "--spec", str(SPEC_PATH), "--offline"])
    assert r_gs.exit_code == 0, r_gs.output
    gs_data = json.loads(r_gs.output)
    assert gs_data["total_items"] == 2

    # 8. FastAPI server endpoints
    app = create_app(tmp_path)
    client = TestClient(app)
    assert client.get("/api/health").json()["ok"] is True
    assert client.get("/api/specs").status_code == 200
    assert client.get("/api/catalog").status_code == 200
    assets_resp = client.get("/api/assets").json()
    assert len(assets_resp["assets"]) == 2

    post_resp = client.post(
        "/api/assets/ui_bad_v01/override",
        json={"reviewer": "测试审校", "decision": "confirm_reject", "reason": "色差严重偏离"},
    )
    assert post_resp.status_code == 200
    assert post_resp.json()["verdict"]["overall_status"] == "fail"
    assert len(post_resp.json()["verdict"]["human_overrides"]) == 2
