from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import click
import uvicorn
import yaml

from .adapters import (
    SUPPORTED_3D_TOOLS,
    SUPPORTED_TOOLS,
    MidjourneyManualAdapter,
    PreGateError,
    ThreeDGenerationAdapter,
    compile_3d_handoff,
    compile_prompt,
    format_3d_handoff_text,
    format_compiled_prompt_text,
)
from .credentials import embed_implicit_label, read_embedded_implicit_label
from .delivery import (
    SUPPORTED_ENGINES,
    build_delivery_bundle,
    evaluate_engine_import_gate,
    scaffold_engine_templates,
)
from .engine import append_human_override, evaluate_asset, load_spec, sha256_file, utc_now_iso
from .loop import run_generation_loop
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
@click.option("--rules", "rules_csv", default=None, help="Optional comma-separated rule IDs to rerun partially.")
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None, help="Explicit verdict.json output path.")
def cmd_check(
    target: Path,
    spec_path: Path,
    asset_type: str | None,
    asset_id: str | None,
    offline: bool,
    rules_csv: str | None,
    output_path: Path | None,
) -> None:
    """Evaluate a 2D/3D asset file or ingested asset directory and write immutable verdict.json."""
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

    only_rules = (
        [part.strip() for part in rules_csv.split(",") if part.strip()]
        if rules_csv
        else None
    )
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
        only_rules=only_rules,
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


@main.command("compile-prompt")
@click.argument("spec_path", type=click.Path(exists=True, path_type=Path))
@click.option("--tool", default="universal", help="Target tool name (e.g. universal, comfyui, gemini, midjourney, or any custom tool/agent).")
@click.option("--type", "asset_type", required=True, help="Asset type (e.g. ui_icon, character, prop).")
@click.option("--subject", required=True, help="Subject description to compile.")
@click.option("--seed", default=None, type=int, help="Optional deterministic seed.")
@click.option("--from-verdict", "verdict_path", type=click.Path(exists=True, path_type=Path), default=None, help="Inject rework adjustments from a prior verdict.json.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None, help="Optional file path to write compiled output.")
def cmd_compile_prompt(
    spec_path: Path,
    tool: str,
    asset_type: str,
    subject: str,
    seed: int | None,
    verdict_path: Path | None,
    fmt: str,
    output_path: Path | None,
) -> None:
    """Compile a YAML Harness Spec into tool-specific prompts/workflows."""
    spec = load_spec(spec_path)
    rework_adjustments: list[str] = []
    if verdict_path is not None:
        vrd = json.loads(verdict_path.read_text(encoding="utf-8"))
        ticket = vrd.get("rework_ticket") or {}
        rework_adjustments = list(
            ticket.get("prompt_adjustments") or ticket.get("suggestions") or []
        )

    compiled = compile_prompt(
        spec,
        tool=tool,
        asset_type=asset_type,
        subject=subject,
        seed=seed,
        rework_adjustments=rework_adjustments or None,
        spec_dir=spec_path.parent,
    )
    rendered = (
        json.dumps(compiled.to_dict(), ensure_ascii=False, indent=2)
        if fmt == "json"
        else format_compiled_prompt_text(compiled)
    )
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
        click.echo(f"Compiled {tool} prompt -> {output_path}")
    else:
        click.echo(rendered)


@main.command("generate")
@click.argument("spec_path", type=click.Path(exists=True, path_type=Path))
@click.option("--tool", required=True, type=click.Choice(["comfyui", "gemini"]), help="Generation adapter.")
@click.option("--type", "asset_type", required=True, help="Asset type.")
@click.option("--asset-id", required=True, help="Asset ID prefix.")
@click.option("--subject", required=True, help="Subject description.")
@click.option("--seed", default=None, type=int, help="Base seed.")
@click.option("--max-attempts", default=1, type=int, help="Max attempts for rework loop.")
@click.option("--batch-id", default=None, help="Explicit batch identifier.")
@click.option("--comfyui-url", default="http://127.0.0.1:8188", help="Local ComfyUI API base URL.")
@click.option("--offline/--online", default=True, help="Run checks offline (default) or online.")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."), help="Project root.")
def cmd_generate(
    spec_path: Path,
    tool: str,
    asset_type: str,
    asset_id: str,
    subject: str,
    seed: int | None,
    max_attempts: int,
    batch_id: str | None,
    comfyui_url: str,
    offline: bool,
    root: Path,
) -> None:
    """Run generate -> check -> rework_ticket -> regenerate loop."""
    summary = run_generation_loop(
        spec_path,
        tool=tool,
        asset_type=asset_type,
        asset_id_prefix=asset_id,
        subject=subject,
        max_attempts=max_attempts,
        seed=seed,
        offline=offline,
        root=root,
        batch_id=batch_id,
        comfyui_url=comfyui_url,
    )
    click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["final_status"] == "fail":
        sys.exit(2)


@main.command("ingest-midjourney")
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--type", "asset_type", required=True)
@click.option("--asset-id", required=True)
@click.option("--prompt", required=True, help="Prompt used in Midjourney.")
@click.option("--negative-prompt", default="", help="Negative prompt / --no terms.")
@click.option("--seed", default="", help="Midjourney seed if available.")
@click.option("--sref", default="", help="Midjourney --sref value if used.")
@click.option("--license-status", default="commercial_allowed_check_terms")
@click.option("--batch-id", default=None)
@click.option("--check/--no-check", "run_check", default=True, help="Immediately run artharness check.")
@click.option("--offline/--online", default=True)
@click.option("--root", type=click.Path(path_type=Path), default=Path("."))
def cmd_ingest_midjourney(
    file_path: Path,
    spec_path: Path,
    asset_type: str,
    asset_id: str,
    prompt: str,
    negative_prompt: str,
    seed: str,
    sref: str,
    license_status: str,
    batch_id: str | None,
    run_check: bool,
    offline: bool,
    root: Path,
) -> None:
    """Manually ingest a Midjourney export with full provenance and optional check."""
    spec = load_spec(spec_path)
    adapter = MidjourneyManualAdapter()
    res = adapter.ingest_manual(
        file_path,
        spec=spec,
        asset_type=asset_type,
        asset_id=asset_id,
        prompt=prompt,
        negative_prompt=negative_prompt,
        seed=seed or None,
        sref=sref,
        license_status=license_status,
        root=root,
        batch_id=batch_id,
        spec_dir=spec_path.parent,
    )
    click.echo(f"Ingested Midjourney asset {res.asset_id} -> {res.output_path}")
    click.echo(f"Provenance written to {res.provenance_path}")

    if run_check:
        verdict = evaluate_asset(
            res.output_path,
            spec,
            asset_type=asset_type,
            asset_id=asset_id,
            asset_dir=res.asset_dir,
            spec_dir=spec_path.parent,
            offline=offline,
            artifacts_dir=res.asset_dir / "renders",
            cache_dir=root.resolve() / ".artharness" / "cache",
        )
        vrd_path = res.asset_dir / "verdict.json"
        vrd_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        click.echo(f"{verdict['overall_status'].upper()} | {verdict['asset_id']} -> {vrd_path}")
        if verdict["overall_status"] == "fail":
            sys.exit(2)


@main.command("compile-3d-handoff")
@click.argument("spec_path", type=click.Path(exists=True, path_type=Path))
@click.option("--tool", required=True, type=click.Choice(list(SUPPORTED_3D_TOOLS)), help="Target 3D generation tool.")
@click.option("--type", "asset_type", required=True, help="Asset type (character, prop, environment).")
@click.option("--parent-2d", "parent_2d", type=click.Path(path_type=Path), default=None, help="Parent 2D asset dir or verdict.json to verify 2D pre-gate.")
@click.option("--subject", default="", help="Optional asset subject description.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None)
def cmd_compile_3d_handoff(
    spec_path: Path,
    tool: str,
    asset_type: str,
    parent_2d: Path | None,
    subject: str,
    fmt: str,
    output_path: Path | None,
) -> None:
    """Compile a 3D generation handoff packet for Tripo/Meshy/Hunyuan3D."""
    spec = load_spec(spec_path)
    try:
        handoff = compile_3d_handoff(
            spec,
            tool=tool,
            asset_type=asset_type,
            parent_2d=parent_2d,
            subject=subject,
            spec_dir=spec_path.parent,
        )
    except PreGateError as exc:
        click.echo(str(exc), err=True)
        sys.exit(3)

    rendered = (
        json.dumps(handoff, ensure_ascii=False, indent=2)
        if fmt == "json"
        else format_3d_handoff_text(handoff)
    )
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
        click.echo(f"Compiled {tool} 3D handoff -> {output_path}")
    else:
        click.echo(rendered)


@main.command("ingest-3d")
@click.argument("glb_path", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--tool", required=True, type=click.Choice(list(SUPPORTED_3D_TOOLS)), help="Upstream 3D tool.")
@click.option("--type", "asset_type", required=True, help="3D asset type (character, prop, environment).")
@click.option("--asset-id", required=True, help="3D asset ID.")
@click.option("--parent-2d", "parent_2d", type=click.Path(path_type=Path), required=True, help="Parent 2D asset dir or verdict.json (enforces 2D pre-gate).")
@click.option("--license-status", default="commercial_allowed_check_terms")
@click.option("--batch-id", default=None)
@click.option("--export-params-json", default="{}", help="JSON object of export/post-process parameters.")
@click.option("--check/--no-check", "run_check", default=True, help="Immediately run 3D artharness check.")
@click.option("--offline/--online", default=True)
@click.option("--rules", "rules_csv", default=None, help="Optional comma-separated rule IDs to evaluate.")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."))
def cmd_ingest_3d(
    glb_path: Path,
    spec_path: Path,
    tool: str,
    asset_type: str,
    asset_id: str,
    parent_2d: Path,
    license_status: str,
    batch_id: str | None,
    export_params_json: str,
    run_check: bool,
    offline: bool,
    rules_csv: str | None,
    root: Path,
) -> None:
    """Bridge a Tripo/Meshy/Hunyuan3D GLB export after enforcing the 2D pre-gate."""
    spec = load_spec(spec_path)
    try:
        export_params = json.loads(export_params_json)
        if not isinstance(export_params, dict):
            raise ValueError("--export-params-json must decode to a JSON object")
    except Exception as exc:
        click.echo(f"Invalid --export-params-json: {exc}", err=True)
        sys.exit(1)

    adapter = ThreeDGenerationAdapter()
    try:
        res = adapter.ingest_3d(
            glb_path,
            spec=spec,
            tool=tool,
            asset_type=asset_type,
            asset_id=asset_id,
            parent_2d=parent_2d,
            license_status=license_status,
            export_params=export_params,
            root=root,
            batch_id=batch_id,
            spec_dir=spec_path.parent,
        )
    except PreGateError as exc:
        click.echo(str(exc), err=True)
        sys.exit(3)

    click.echo(f"Ingested 3D asset ({tool}) {res.asset_id} -> {res.output_path}")
    click.echo(f"Provenance written to {res.provenance_path}")

    if run_check:
        only_rules = (
            [part.strip() for part in rules_csv.split(",") if part.strip()]
            if rules_csv
            else None
        )
        verdict = evaluate_asset(
            res.output_path,
            spec,
            asset_type=asset_type,
            asset_id=asset_id,
            asset_dir=res.asset_dir,
            spec_dir=spec_path.parent,
            offline=offline,
            artifacts_dir=res.asset_dir / "renders",
            cache_dir=root.resolve() / ".artharness" / "cache",
            only_rules=only_rules,
        )
        vrd_path = res.asset_dir / "verdict.json"
        vrd_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        click.echo(f"{verdict['overall_status'].upper()} | {verdict['asset_id']} -> {vrd_path}")
        if verdict["overall_status"] == "fail":
            sys.exit(2)


@main.command("verify-import")
@click.argument("target", type=click.Path(path_type=Path))
@click.option("--engine", default="godot", type=click.Choice(list(SUPPORTED_ENGINES)), help="Target game engine.")
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), default=None, help="Optional YAML Harness Spec for naming hints.")
@click.option("--strict/--no-strict", default=True)
@click.option("--require-implicit-label", is_flag=True, default=False, help="Block import if implicit AI label metadata is absent.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
def cmd_verify_import(
    target: Path,
    engine: str,
    spec_path: Path | None,
    strict: bool,
    require_implicit_label: bool,
    fmt: str,
) -> None:
    """Verify whether an asset passes the Fail-Closed engine import gate."""
    spec = load_spec(spec_path) if spec_path is not None else None
    result = evaluate_engine_import_gate(
        target,
        target_engine=engine,
        spec=spec,
        strict=strict,
        require_implicit_label=require_implicit_label,
    )
    if fmt == "json":
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"{result['action'].upper()} | {result['asset_id']} ({engine}) | "
            f"status={result['overall_status']} | license={result['license_status']} | "
            f"implicit_label={result['implicit_label_status']}"
        )
        for msg in result["errors"]:
            click.echo(f"  ERROR: {msg}", err=True)
        for msg in result["warnings"]:
            click.echo(f"  WARN: {msg}")
    if not result["allowed"]:
        sys.exit(2)


@main.command("embed-label")
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None, help="Output file path (defaults to overwriting a labeled copy or target).")
@click.option("--producer", default="ArtHarness", help="ContentProducer metadata value.")
@click.option("--update-provenance/--no-update-provenance", default=False, help="Update sibling provenance.json implicit_label_status when writing in place.")
def cmd_embed_label(
    target: Path,
    output_path: Path | None,
    producer: str,
    update_provenance: bool,
) -> None:
    """Embed implicit AI content credentials (AIGC + C2PA summary) into PNG/JPEG/GLB/glTF."""
    if target.is_dir():
        asset_dir = target
        export_dir = target / "export"
        candidates = sorted(p for p in export_dir.iterdir() if p.is_file()) if export_dir.exists() else []
        if not candidates:
            click.echo(f"No asset file found in {export_dir}", err=True)
            sys.exit(1)
        src_file = candidates[0]
    else:
        src_file = target
        if (target.parent / "provenance.json").exists():
            asset_dir = target.parent
        elif target.parent.name == "export" and (target.parent.parent / "provenance.json").exists():
            asset_dir = target.parent.parent
        else:
            asset_dir = target.parent

    prov_path = asset_dir / "provenance.json"
    if not prov_path.exists():
        click.echo(f"provenance.json not found in {asset_dir}", err=True)
        sys.exit(1)
    prov = json.loads(prov_path.read_text(encoding="utf-8"))
    vrd_path = asset_dir / "verdict.json"
    vrd = json.loads(vrd_path.read_text(encoding="utf-8")) if vrd_path.exists() else None

    dest = output_path or src_file.with_name(f"{src_file.stem}.labeled{src_file.suffix}")
    res = embed_implicit_label(
        src_file,
        dest,
        prov,
        verdict=vrd,
        producer=producer,
        write_sidecar=True,
    )
    roundtrip = read_embedded_implicit_label(dest)
    if roundtrip is None:
        click.echo(f"Round-trip verification failed for {dest}", err=True)
        sys.exit(1)

    if update_provenance:
        prov.setdefault("content_credentials", {})
        prov["content_credentials"]["implicit_label_status"] = "embedded"
        prov["content_credentials"]["c2pa_present"] = True
        prov_path.write_text(json.dumps(prov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    click.echo(f"Embedded implicit label -> {dest}")
    click.echo(f"Mode: {res['c2pa_signing_mode']}")
    if res["sidecar_path"]:
        click.echo(f"Sidecar: {res['sidecar_path']}")


@main.command("package-delivery")
@click.option("--assets-dir", type=click.Path(path_type=Path), default=Path("assets"), help="Source assets root directory.")
@click.option("--output-dir", type=click.Path(path_type=Path), default=Path("dist/delivery"), help="Output delivery bundle directory.")
@click.option("--engine", default="godot", type=click.Choice(list(SUPPORTED_ENGINES)), help="Target game engine.")
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), default=None, help="Optional YAML Harness Spec.")
@click.option("--embed-labels/--no-embed-labels", default=True, help="Embed implicit AI labels into delivered PNG/JPEG/GLB/glTF files.")
@click.option("--producer", default="ArtHarness")
@click.option("--strict/--no-strict", default=True, help="Strict mode blocks untested assets; --no-strict downgrades untested-only (0 fail) to warn.")
@click.option("--fail-on-blocked", is_flag=True, default=False, help="Exit with code 2 if any asset is blocked.")
def cmd_package_delivery(
    assets_dir: Path,
    output_dir: Path,
    engine: str,
    spec_path: Path | None,
    embed_labels: bool,
    producer: str,
    strict: bool,
    fail_on_blocked: bool,
) -> None:
    """Package eligible assets with implicit labels, delivery-manifest.json, and compliance checklist."""
    spec = load_spec(spec_path) if spec_path is not None else None
    manifest = build_delivery_bundle(
        assets_dir,
        output_dir,
        target_engine=engine,
        spec=spec,
        embed_labels=embed_labels,
        producer=producer,
        strict=strict,
        dry_run=False,
    )
    s = manifest["summary"]
    click.echo(
        f"Packaged delivery bundle ({engine}) -> {output_dir} | "
        f"deliverable={s['deliverable_count']} blocked={s['blocked_count']} "
        f"labeled={s['implicit_labeled_count']}"
    )
    click.echo(f"Manifest: {output_dir / 'delivery-manifest.json'}")
    click.echo(f"Checklist: {output_dir / 'delivery-checklist.md'}")
    if fail_on_blocked and s["blocked_count"] > 0:
        sys.exit(2)


@main.command("scaffold-engine")
@click.option("--engine", required=True, type=click.Choice(["godot", "unity", "unreal", "all"]), help="Engine template(s) to copy.")
@click.option("--dest", type=click.Path(path_type=Path), required=True, help="Destination directory.")
def cmd_scaffold_engine(engine: str, dest: Path) -> None:
    """Copy Godot / Unity / Unreal ArtHarness import gate templates to dest."""
    copied = scaffold_engine_templates(engine, dest)
    click.echo(f"Scaffolded {len(copied)} template file(s) for '{engine}' -> {dest}")
    for path in copied:
        click.echo(f"  - {path}")


if __name__ == "__main__":
    main()
