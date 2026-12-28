from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import click
import uvicorn
import yaml

from .engine import append_human_override, evaluate_asset, load_spec, sha256_file, utc_now_iso
from .report import collect_project_summary, evaluate_gold_set, format_report
from .schemas import validate_catalog, validate_provenance
from .server import create_app


@click.group(help="ArtHarness CLI — local-first, tool-agnostic game art style harness.")
def main() -> None:
    pass


@main.command("init")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."), help="Target project root directory.")
def cmd_init(root: Path) -> None:
    """Initialize harness/, assets/, and .artharness/ directories."""
    root = root.resolve()
    dirs = [
        root / "harness" / "schemas",
        root / "harness" / "styles",
        root / "harness" / "refs",
        root / "harness" / "catalog",
        root / "harness" / "gold_set",
        root / "assets",
        root / ".artharness" / "cache",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
    click.echo(f"Initialized ArtHarness layout under {root}")


@main.command("validate-spec")
@click.argument("spec_path", type=click.Path(exists=True, path_type=Path))
def cmd_validate_spec(spec_path: Path) -> None:
    """Validate a YAML Harness Spec against harness-spec.schema.json."""
    try:
        spec = load_spec(spec_path)
    except ValueError as exc:
        click.echo(str(exc), err=True)
        sys.exit(1)
    click.echo(f"VALID: {spec['id']}@{spec['version']} ({len(spec.get('rules', []))} rules)")


@main.command("validate-catalog")
@click.argument("catalog_dir", type=click.Path(exists=True, path_type=Path))
def cmd_validate_catalog(catalog_dir: Path) -> None:
    """Validate tools.yaml and references.yaml in catalog_dir."""
    files = sorted(catalog_dir.glob("*.yaml"))
    if not files:
        click.echo(f"No YAML catalog files found in {catalog_dir}", err=True)
        sys.exit(1)
    had_error = False
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        errors = validate_catalog(data)
        if errors:
            had_error = True
            click.echo(f"INVALID {path}:", err=True)
            for err in errors:
                click.echo(f"  - {err}", err=True)
        else:
            count = len(data.get("items", [])) if isinstance(data, dict) else 0
            click.echo(f"VALID: {path.name} ({count} items)")
    if had_error:
        sys.exit(1)


@main.command("ingest")
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
@click.option("--type", "asset_type", required=True, help="Asset type (e.g. ui_icon, character, prop, environment).")
@click.option("--harness", "harness_ref", required=True, help="Pinned harness ref (e.g. ink-tactics@0.3.0).")
@click.option("--asset-id", default=None, help="Explicit asset_id (defaults to file stem).")
@click.option("--tool", default="manual", help="Generation/authoring tool name.")
@click.option("--license-status", default="unknown", help="License status (e.g. owned, commercial_allowed_check_terms, unknown).")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."), help="Project root.")
def cmd_ingest(
    file_path: Path,
    asset_type: str,
    harness_ref: str,
    asset_id: str | None,
    tool: str,
    license_status: str,
    root: Path,
) -> None:
    """Copy an asset into standard directory layout and create provenance.json."""
    aid = asset_id or file_path.stem
    asset_dir = root.resolve() / "assets" / asset_type / aid
    export_dir = asset_dir / "export"
    export_dir.mkdir(parents=True, exist_ok=True)
    dest = export_dir / file_path.name
    shutil.copy2(file_path, dest)

    digest = sha256_file(dest)
    provenance: dict[str, Any] = {
        "schema_version": "1.0",
        "asset_id": aid,
        "asset_type": asset_type,
        "harness_ref": harness_ref,
        "parent_asset_id": None,
        "source_stage": "2d_ingest",
        "generator": {
            "tool": tool,
        },
        "generated_at": utc_now_iso(),
        "file_sha256": digest,
        "license": {
            "status": license_status,
            "basis": "manual_ingest",
            "attribution_required": False,
            "notes": "",
        },
        "content_credentials": {
            "c2pa_present": False,
            "implicit_label_status": "pending",
            "notes": "",
        },
    }
    errors = validate_provenance(provenance)
    if errors:
        click.echo("Provenance validation failed:\n" + "\n".join(errors), err=True)
        sys.exit(1)

    prov_path = asset_dir / "provenance.json"
    prov_path.write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    click.echo(f"Ingested {aid} -> {dest}")
    click.echo(f"Provenance written to {prov_path}")


@main.command("check")
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), required=True, help="Path to YAML Harness Spec.")
@click.option("--type", "asset_type", default=None, help="Asset type (auto-read from provenance.json if omitted).")
@click.option("--asset-id", default=None, help="Override asset_id.")
@click.option("--offline", is_flag=True, default=False, help="Run local extractors only; mark VLM rules untested.")
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None, help="Explicit verdict.json output path.")
def cmd_check(
    target: Path,
    spec_path: Path,
    asset_type: str | None,
    asset_id: str | None,
    offline: bool,
    output_path: Path | None,
) -> None:
    """Evaluate a 2D asset file or ingested asset directory and write immutable verdict.json."""
    spec = load_spec(spec_path)
    asset_dir: Path | None = None
    existing_overrides: list[dict[str, Any]] = []

    if target.is_dir():
        asset_dir = target
        prov_path = target / "provenance.json"
        if prov_path.exists():
            prov = json.loads(prov_path.read_text(encoding="utf-8"))
            asset_type = asset_type or prov.get("asset_type")
            asset_id = asset_id or prov.get("asset_id")
        export_dir = target / "export"
        candidates = sorted(p for p in export_dir.iterdir() if p.is_file()) if export_dir.exists() else []
        if not candidates:
            click.echo(f"No asset file found in {export_dir}", err=True)
            sys.exit(1)
        asset_path = candidates[0]
        vrd_out = output_path or (target / "verdict.json")
    else:
        asset_path = target
        if (target.parent / "provenance.json").exists():
            asset_dir = target.parent
        elif (target.parent.parent / "provenance.json").exists() and target.parent.name == "export":
            asset_dir = target.parent.parent
        vrd_out = output_path or (
            asset_dir / "verdict.json" if asset_dir else target.with_suffix(".verdict.json")
        )

    if vrd_out.exists():
        try:
            old = json.loads(vrd_out.read_text(encoding="utf-8"))
            existing_overrides = list(old.get("human_overrides", []))
        except Exception:
            existing_overrides = []

    if not asset_type:
        click.echo("Missing --type (and no provenance.json found to infer asset_type).", err=True)
        sys.exit(1)

    artifacts_dir = (asset_dir / "renders") if asset_dir else None
    cache_dir = Path.cwd() / ".artharness" / "cache"
    verdict = evaluate_asset(
        asset_path,
        spec,
        asset_type=asset_type,
        asset_id=asset_id,
        asset_dir=asset_dir,
        spec_dir=spec_path.parent,
        offline=offline,
        artifacts_dir=artifacts_dir,
        cache_dir=cache_dir,
        existing_overrides=existing_overrides,
    )
    vrd_out.write_text(json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    click.echo(f"{verdict['overall_status'].upper()} | {verdict['asset_id']} -> {vrd_out}")
    if verdict["overall_status"] == "fail":
        sys.exit(2)


@main.command("override")
@click.argument("verdict_path", type=click.Path(exists=True, path_type=Path))
@click.option("--reviewer", required=True, help="Reviewer name.")
@click.option(
    "--decision",
    required=True,
    type=click.Choice(["approve_exception", "confirm_reject", "request_rework"]),
    help="Append-only override decision.",
)
@click.option("--reason", required=True, help="Rationale for override.")
def cmd_override(verdict_path: Path, reviewer: str, decision: str, reason: str) -> None:
    """Append a human override record without modifying overall_status."""
    updated = append_human_override(
        verdict_path, reviewer=reviewer, decision=decision, reason=reason
    )
    click.echo(
        f"Override recorded ({decision}) on {updated['asset_id']}; "
        f"machine overall_status remains {updated['overall_status']}"
    )


@main.command("report")
@click.option("--assets-dir", type=click.Path(path_type=Path), default=Path("assets"), help="Assets root directory.")
@click.option("--format", "fmt", type=click.Choice(["md", "json", "html"]), default="md")
def cmd_report(assets_dir: Path, fmt: str) -> None:
    """Summarize asset statuses, provenance coverage, and top failing rules."""
    summary = collect_project_summary(assets_dir)
    click.echo(format_report(summary, fmt=fmt))


@main.command("eval-goldset")
@click.argument("manifest_path", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--offline/--online", default=True, help="Evaluate offline (default) or with VLM enabled.")
def cmd_eval_goldset(manifest_path: Path, spec_path: Path, offline: bool) -> None:
    """Run regression evaluation against a labeled gold-set manifest."""
    result = evaluate_gold_set(manifest_path, spec_path, offline=offline)
    click.echo(json.dumps(result, ensure_ascii=False, indent=2))


@main.command("serve")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."), help="Project root containing harness/ and assets/.")
@click.option("--host", default="127.0.0.1")
@click.option("--port", default=8765, type=int)
def cmd_serve(root: Path, host: str, port: int) -> None:
    """Start the local read/override FastAPI server for the React Web UI."""
    app = create_app(root)
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
