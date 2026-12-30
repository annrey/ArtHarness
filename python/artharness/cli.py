from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import click
import yaml

from .credentials import embed_implicit_label, read_embedded_implicit_label
from .delivery import (
    SUPPORTED_ENGINES,
    build_delivery_bundle,
    evaluate_engine_import_gate,
    scaffold_engine_templates,
)
from .engine import (
    PreGateError,
    append_human_override,
    evaluate_asset,
    load_spec,
    sha256_file,
    utc_now_iso,
    verify_parent_2d_gate,
)
from .governance import run_self_check
from .report import collect_project_summary, evaluate_gold_set, format_report
from .schemas import (
    validate_asset_card,
    validate_catalog,
    validate_generation_brief,
    validate_provenance,
)
from .utils import (
    load_asset_card,
    next_revision_id,
    resolve_active_dir,
    validate_safe_segment,
)

_3D_EXTS = {".glb", ".gltf", ".vrm", ".fbx", ".obj"}
_INSPECT_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".vrm", ".tres")
_LABEL_EXTS = (".png", ".jpg", ".jpeg", ".glb", ".vrm")


def _resolve_asset_file(target: Path, exts: tuple[str, ...]) -> tuple[Path, Path]:
    resolved = resolve_active_dir(target.resolve())
    if resolved.is_dir():
        search = resolved / "export" if (resolved / "export").exists() else resolved
        files = sorted(p for p in search.iterdir() if p.is_file() and p.suffix.lower() in exts)
        if not files:
            click.echo(f"No supported asset file found in {resolved}", err=True)
            sys.exit(2)
        return files[0], resolved
    asset_dir = resolved.parent.parent if resolved.parent.name == "export" else resolved.parent
    return resolved, asset_dir


@click.group(help="ArtHarness CLI — low-code deterministic kernel for game art style governance.")
def main() -> None:
    pass


@main.command("init")
@click.option("--root", type=click.Path(path_type=Path), default=Path("."))
def cmd_init(root: Path) -> None:
    """Initialize harness/, .agents/skills/, assets/, and .artharness/ directories."""
    root = root.resolve()
    for rel in (
        "harness/schemas", "harness/styles", "harness/agents", "harness/refs",
        "harness/catalog", "harness/gold_set", ".agents/skills", "assets", ".artharness/cache",
    ):
        (root / rel).mkdir(parents=True, exist_ok=True)
    click.echo(f"Initialized ArtHarness layout under {root}")


@main.command("self-check")
@click.option("--root", type=click.Path(exists=True, path_type=Path), default=Path("."))
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
def cmd_self_check(root: Path, fmt: str) -> None:
    """Verify low-code kernel budget, YAML specs, JSON schemas, agent contracts, and skills."""
    report = run_self_check(root)
    if fmt == "json":
        click.echo(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report.ok else "FAIL"
        click.echo(
            f"[{status}] ArtHarness Self-Check — kernel={report.kernel_loc}/{report.max_kernel_loc} LOC, "
            f"specs={report.specs_checked}, catalogs={report.catalogs_checked}, "
            f"agents={report.agents_checked}, skills={report.skills_checked}"
        )
        for err in report.errors:
            click.echo(f"  - {err}", err=True)
    if not report.ok:
        sys.exit(1)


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
            click.echo(f"INVALID {path}:\n" + "\n".join(f"  - {e}" for e in errors), err=True)
        else:
            count = len(data.get("items", [])) if isinstance(data, dict) else 0
            click.echo(f"VALID: {path.name} ({count} items)")
    if had_error:
        sys.exit(1)


@main.command("validate-brief")
@click.argument("brief_path", type=click.Path(exists=True, path_type=Path))
def cmd_validate_brief(brief_path: Path) -> None:
    """Validate an agent-compiled generation-brief.json against generation-brief.schema.json."""
    try:
        payload = json.loads(brief_path.read_text(encoding="utf-8"))
    except Exception as exc:
        click.echo(f"INVALID JSON {brief_path}: {exc}", err=True)
        sys.exit(1)
    errors = validate_generation_brief(payload)
    if errors:
        click.echo(f"INVALID {brief_path}:\n" + "\n".join(f"  - {e}" for e in errors), err=True)
        sys.exit(1)
    click.echo(
        f"VALID BRIEF: {payload.get('harness_ref', '?')} "
        f"({payload.get('asset_type', '?')} / {payload.get('target_tool', 'universal')})"
    )


@main.command("ingest")
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
@click.option("--type", "asset_type", required=True)
@click.option("--harness", "harness_ref", default=None)
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--asset-id", default=None)
@click.option("--rev", default=None, help="Logical asset revision mode: 'auto' or 'rNN' (immutable revisions/rNN/).")
@click.option("--tool", default="manual")
@click.option("--model", default=None)
@click.option("--prompt", default=None)
@click.option("--batch-id", default=None)
@click.option("--attempt", "attempt_index", type=int, default=None)
@click.option("--stage", default=None)
@click.option("--tag", "tags", multiple=True)
@click.option("--license-status", default="unknown")
@click.option("--parent-2d", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--allow-skip-2d-gate", is_flag=True, default=False)
@click.option("--force", is_flag=True, default=False, help="Allow overwriting an existing flat (non-revisioned) asset.")
@click.option("--check", "run_check", is_flag=True, default=False)
@click.option("--rules", "rules_csv", default=None)
@click.option("--offline", is_flag=True, default=False)
@click.option("--root", type=click.Path(path_type=Path), default=Path("."))
def cmd_ingest(
    file_path: Path, asset_type: str, harness_ref: str | None, spec_path: Path | None,
    asset_id: str | None, rev: str | None, tool: str, model: str | None, prompt: str | None,
    batch_id: str | None, attempt_index: int | None, stage: str | None, tags: tuple[str, ...],
    license_status: str, parent_2d: Path | None, allow_skip_2d_gate: bool, force: bool,
    run_check: bool, rules_csv: str | None, offline: bool, root: Path,
) -> None:
    """Ingest a 2D/3D/material asset, enforce 2D->3D gate & overwrite guard, and write provenance.json."""
    spec = load_spec(spec_path) if spec_path is not None else None
    if spec is not None:
        harness_ref = harness_ref or f"{spec['id']}@{spec['version']}"
    if not harness_ref:
        click.echo("Either --harness or --spec must be provided.", err=True)
        sys.exit(2)

    try:
        asset_type = validate_safe_segment(asset_type, "asset_type")
        aid = validate_safe_segment(asset_id or file_path.stem, "asset_id")
    except ValueError as exc:
        click.echo(str(exc), err=True)
        sys.exit(2)

    is_3d = file_path.suffix.lower() in _3D_EXTS
    gate_info: dict[str, Any] | None = None
    if is_3d:
        if parent_2d is not None:
            try:
                gate_info = verify_parent_2d_gate(parent_2d)
            except PreGateError as exc:
                click.echo(f"BLOCKED: {exc}", err=True)
                sys.exit(3)
        elif not allow_skip_2d_gate:
            click.echo("BLOCKED: 3D ingest requires --parent-2d (2D 过审后才做 3D).", err=True)
            sys.exit(3)

    logical_dir = root.resolve() / "assets" / asset_type / aid
    existing_card = load_asset_card(logical_dir)
    use_revisions = rev is not None or existing_card is not None
    rev_id: str | None = None
    if use_revisions:
        rev_root = logical_dir / "revisions"
        rev_id = next_revision_id(rev_root) if rev in (None, "auto") else validate_safe_segment(rev, "rev")
        asset_dir = rev_root / rev_id
        if asset_dir.exists():
            click.echo(f"BLOCKED: revision {aid}@{rev_id} already exists and is immutable; use --rev auto.", err=True)
            sys.exit(2)
    else:
        asset_dir = logical_dir
        if not force and ((asset_dir / "provenance.json").exists() or (asset_dir / "verdict.json").exists()):
            click.echo(f"BLOCKED: {asset_dir} already exists. Use --rev auto for immutable revisions or --force.", err=True)
            sys.exit(2)

    export_dir = asset_dir / "export"
    export_dir.mkdir(parents=True, exist_ok=True)
    dest = export_dir / file_path.name
    shutil.copy2(file_path, dest)
    now_iso = utc_now_iso()
    dest_sha = sha256_file(dest)

    notes = [f"Ingested from {file_path}"]
    if gate_info is not None:
        notes.append(f"2D pre-gate passed: parent={gate_info['parent_asset_id']} verdict={gate_info['parent_verdict_id']} basis={gate_info['gate_basis']}")
    elif is_3d and allow_skip_2d_gate:
        notes.append("2D pre-gate explicitly skipped via --allow-skip-2d-gate")

    generator: dict[str, Any] = {
        "tool": tool, "model": model or ("manual_import" if tool == "manual" else tool), "prompt": prompt or "",
    }
    if batch_id:
        generator["batch_id"] = batch_id
    if attempt_index is not None:
        generator["attempt_index"] = attempt_index
    if gate_info is not None:
        generator["parent_2d_verdict_id"] = gate_info["parent_verdict_id"]
        generator["parent_2d_gate_basis"] = gate_info["gate_basis"]

    provenance: dict[str, Any] = {
        "schema_version": "1.0", "asset_id": aid, "asset_type": asset_type, "harness_ref": harness_ref,
        "parent_asset_id": gate_info["parent_asset_id"] if gate_info else None,
        "source_stage": "3d_generated" if is_3d else "2d_ingested",
        "generator": generator, "generated_at": now_iso, "file_sha256": dest_sha,
        "license": {"status": license_status, "basis": "cli_ingest", "attribution_required": False, "notes": "; ".join(notes)},
        "content_credentials": {"c2pa_present": False, "implicit_label_status": "not_checked"},
    }
    errors = validate_provenance(provenance)
    if errors:
        click.echo("Provenance validation failed:\n" + "\n".join(errors), err=True)
        sys.exit(1)
    (asset_dir / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if use_revisions and rev_id is not None:
        card = dict(existing_card) if existing_card else {
            "schema_version": "1.0", "asset_id": aid, "asset_type": asset_type,
            "harness_ref": harness_ref, "active_rev": rev_id, "lifecycle": "wip", "revisions": [],
        }
        card["harness_ref"] = harness_ref
        card["active_rev"] = rev_id
        if stage:
            card["stage"] = stage
        if tags:
            card["tags"] = sorted(set(card.get("tags", [])) | set(tags))
        if gate_info is not None:
            card["parent_asset"] = gate_info["parent_asset_id"]
        card.setdefault("revisions", []).append(
            {"rev": rev_id, "created_at": now_iso, "file": file_path.name, "file_sha256": dest_sha, "tool": tool}
        )
        card_errs = validate_asset_card(card)
        if card_errs:
            click.echo("Asset card validation failed:\n" + "\n".join(card_errs), err=True)
            sys.exit(1)
        (logical_dir / "asset.yaml").write_text(yaml.safe_dump(card, sort_keys=False, allow_unicode=True), encoding="utf-8")

    click.echo(f"Ingested {aid}{f'@{rev_id}' if rev_id else ''} -> {asset_dir}")

    if run_check or rules_csv:
        if spec is None or spec_path is None:
            click.echo("--check/--rules requires --spec", err=True)
            sys.exit(2)
        rule_filter = [item.strip() for item in rules_csv.split(",") if item.strip()] if rules_csv else None
        verdict = evaluate_asset(
            dest, spec, asset_type=asset_type, asset_id=aid,
            asset_dir=asset_dir, spec_dir=spec_path.resolve().parent,
            offline=offline, only_rules=rule_filter,
        )
        verdict_path = asset_dir / "verdict.json"
        verdict_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        click.echo(f"[{verdict['overall_status'].upper()}] {verdict['asset_id']} -> {verdict_path}")
        if verdict["overall_status"] == "fail":
            sys.exit(2)


@main.command("check")
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", required=True, type=click.Path(exists=True, path_type=Path))
@click.option("--type", "asset_type", default=None)
@click.option("--rules", "rules_csv", default=None)
@click.option("--offline", is_flag=True, default=False)
@click.option("--write-verdict/--no-write-verdict", default=True)
def cmd_check(
    target: Path, spec_path: Path, asset_type: str | None,
    rules_csv: str | None, offline: bool, write_verdict: bool,
) -> None:
    """Run deterministic extractors and write an immutable verdict.json."""
    spec = load_spec(spec_path)
    asset_file, asset_dir = _resolve_asset_file(target, _INSPECT_EXTS)
    prov_path = asset_dir / "provenance.json"
    prov = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {}
    default_type = asset_dir.parent.name if target.resolve().is_dir() else "ui_icon"
    resolved_type = asset_type or prov.get("asset_type") or default_type
    asset_id = prov.get("asset_id") or (asset_dir.name if target.resolve().is_dir() else asset_file.stem)

    existing_overrides: list[dict[str, Any]] = []
    verdict_path = asset_dir / "verdict.json"
    if verdict_path.exists():
        try:
            old = json.loads(verdict_path.read_text(encoding="utf-8"))
            if old.get("asset_file_sha256") == sha256_file(asset_file):
                existing_overrides = old.get("human_overrides", [])
        except Exception:
            pass

    rule_filter = [item.strip() for item in rules_csv.split(",") if item.strip()] if rules_csv else None
    verdict = evaluate_asset(
        asset_file, spec, asset_type=resolved_type, asset_id=asset_id,
        asset_dir=asset_dir, spec_dir=spec_path.resolve().parent,
        offline=offline, existing_overrides=existing_overrides, only_rules=rule_filter,
    )
    if write_verdict:
        verdict_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    click.echo(f"[{verdict['overall_status'].upper()}] {verdict['asset_id']} ({verdict['asset_type']}) against {verdict['harness_ref']}")
    if not verdict["rule_results"]:
        valid_types = sorted(spec.get("asset_contracts", {}).keys())
        click.echo(f"  [HINT] No rules matched asset_type='{verdict['asset_type']}'. Valid types in spec: {', '.join(valid_types)}")
    for r in verdict["rule_results"]:
        click.echo(f"  - {r['rule_id']} ({r['severity']}): {r['status']} [actual={r['actual_value']} expected={r['expected']}]")
    if verdict["overall_status"] == "fail":
        sys.exit(2)


@main.command("override")
@click.argument("verdict_path", type=click.Path(exists=True, path_type=Path))
@click.option("--reviewer", required=True)
@click.option("--decision", required=True, type=click.Choice(["approve_exception", "confirm_reject", "request_rework"]))
@click.option("--reason", required=True)
def cmd_override(verdict_path: Path, reviewer: str, decision: str, reason: str) -> None:
    """Append an auditable human override without altering overall_status."""
    verdict = append_human_override(verdict_path, reviewer=reviewer, decision=decision, reason=reason)
    click.echo(f"Recorded override ({decision}) by {reviewer} on {verdict['asset_id']} (overall_status remains {verdict['overall_status']})")


@main.command("report")
@click.option("--assets-dir", type=click.Path(path_type=Path), default=Path("assets"))
@click.option("--format", "fmt", type=click.Choice(["md", "json", "html"]), default="md")
@click.option("--include-history", is_flag=True, default=False, help="Include non-active historical revisions.")
def cmd_report(assets_dir: Path, fmt: str, include_history: bool) -> None:
    """Summarize verdicts and provenance coverage across assets (active revisions by default)."""
    click.echo(format_report(collect_project_summary(assets_dir, include_history=include_history), fmt=fmt))


@main.command("history")
@click.argument("asset_dir", type=click.Path(exists=True, path_type=Path))
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
def cmd_history(asset_dir: Path, fmt: str) -> None:
    """Inspect immutable revision history (r01 -> r02 -> ...) for a logical asset."""
    card = load_asset_card(asset_dir.resolve())
    if card is None:
        click.echo(f"No asset.yaml found in {asset_dir}", err=True)
        sys.exit(2)
    active = card.get("active_rev")
    entries: list[dict[str, Any]] = []
    for item in card.get("revisions", []):
        rdir = asset_dir.resolve() / "revisions" / item["rev"]
        vrd_path = rdir / "verdict.json"
        vrd = json.loads(vrd_path.read_text(encoding="utf-8")) if vrd_path.exists() else None
        entries.append({**item, "active": item["rev"] == active, "overall_status": vrd["overall_status"] if vrd else "untested"})
    if fmt == "json":
        click.echo(json.dumps({"asset_id": card["asset_id"], "active_rev": active, "lifecycle": card["lifecycle"], "revisions": entries}, ensure_ascii=False, indent=2))
        return
    click.echo(f"{card['asset_id']} ({card['asset_type']}, lifecycle={card['lifecycle']}, active={active})")
    for e in entries:
        mark = "*" if e["active"] else " "
        click.echo(f"  {mark} {e['rev']} [{e['overall_status']}] {e['file']} ({e['tool']}) sha={e['file_sha256'][:10]} @ {e['created_at']}")


@main.command("eval-goldset")
@click.argument("manifest_path", type=click.Path(exists=True, path_type=Path))
@click.option("--spec", "spec_path", required=True, type=click.Path(exists=True, path_type=Path))
@click.option("--offline", is_flag=True, default=True)
def cmd_eval_goldset(manifest_path: Path, spec_path: Path, offline: bool) -> None:
    """Evaluate gold-set regression agreement against a YAML Harness Spec."""
    click.echo(json.dumps(evaluate_gold_set(manifest_path, spec_path, offline=offline), ensure_ascii=False, indent=2))


@main.command("verify-import")
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--engine", required=True, type=click.Choice(list(SUPPORTED_ENGINES)))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
def cmd_verify_import(target: Path, engine: str, spec_path: Path | None, fmt: str) -> None:
    """Simulate engine import-gate checks (naming, verdict, provenance, texture POT, GLB/VRM)."""
    spec = load_spec(spec_path) if spec_path is not None else None
    result = evaluate_engine_import_gate(target, target_engine=engine, spec=spec)
    if fmt == "json":
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"[{result['action'].upper()}] {result['asset_id']} -> {result['target_engine']} "
            f"(blocking={len(result['errors'])}, warnings={len(result['warnings'])})"
        )
        for issue in result["errors"]:
            click.echo(f"  [BLOCK] {issue}")
        for warn in result["warnings"]:
            click.echo(f"  [WARN]  {warn}")
    if not result["allowed"]:
        sys.exit(2)


@main.command("embed-label")
@click.argument("target", type=click.Path(exists=True, path_type=Path))
@click.option("--output", "output_path", type=click.Path(path_type=Path), default=None)
@click.option("--producer", default="ArtHarness")
@click.option("--no-sidecar", is_flag=True, default=False)
@click.option("--inspect-only", is_flag=True, default=False)
def cmd_embed_label(
    target: Path, output_path: Path | None, producer: str, no_sidecar: bool, inspect_only: bool,
) -> None:
    """Losslessly embed or inspect implicit AI disclosure metadata."""
    asset_file, asset_dir = _resolve_asset_file(target, _LABEL_EXTS)
    if inspect_only:
        click.echo(json.dumps(read_embedded_implicit_label(asset_file) or {"present": False}, ensure_ascii=False, indent=2))
        return
    dest = output_path or asset_file.with_name(f"{asset_file.stem}.labeled{asset_file.suffix}")
    prov_path, verdict_path = asset_dir / "provenance.json", asset_dir / "verdict.json"
    provenance = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {}
    verdict = json.loads(verdict_path.read_text(encoding="utf-8")) if verdict_path.exists() else None
    result = embed_implicit_label(
        asset_file, dest, provenance,
        verdict=verdict, producer=producer, write_sidecar=not no_sidecar,
    )
    click.echo(json.dumps(result, ensure_ascii=False, indent=2))


@main.command("package-delivery")
@click.option("--assets-dir", type=click.Path(exists=True, path_type=Path), default=Path("assets"))
@click.option("--output-dir", type=click.Path(path_type=Path), required=True)
@click.option("--engine", required=True, type=click.Choice(list(SUPPORTED_ENGINES)))
@click.option("--spec", "spec_path", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--producer", default="ArtHarness")
@click.option("--strict/--no-strict", default=True)
@click.option("--fail-on-blocked", is_flag=True, default=False)
def cmd_package_delivery(
    assets_dir: Path, output_dir: Path, engine: str,
    spec_path: Path | None, producer: str, strict: bool, fail_on_blocked: bool,
) -> None:
    """Package compliant assets with lossless AI labels, sidecars, and delivery-manifest.json."""
    spec = load_spec(spec_path) if spec_path is not None else None
    manifest = build_delivery_bundle(
        assets_dir=assets_dir, output_dir=output_dir, target_engine=engine,
        spec=spec, producer=producer, strict=strict,
    )
    s = manifest["summary"]
    click.echo(f"Delivery packaged -> {output_dir} (delivered={s['deliverable_count']}, blocked={s['blocked_count']}, engine={engine})")
    if fail_on_blocked and s["blocked_count"] > 0:
        sys.exit(2)


@main.command("scaffold-engine")
@click.option("--engine", required=True, type=click.Choice(["godot", "unity", "unreal", "all"]))
@click.option("--dest", type=click.Path(path_type=Path), required=True)
def cmd_scaffold_engine(engine: str, dest: Path) -> None:
    """Copy Godot / Unity / Unreal import-gate templates into a target game project."""
    copied = scaffold_engine_templates(engine=engine, dest_dir=dest)
    click.echo(f"Scaffolded {len(copied)} engine gate file(s) -> {dest}")
    for path in copied:
        click.echo(f"  - {path}")


if __name__ == "__main__":
    main()
