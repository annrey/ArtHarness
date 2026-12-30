from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from .credentials import embed_implicit_label, read_embedded_implicit_label
from .engine import sha256_file, utc_now_iso
from .report import _discover_asset_dirs
from .schemas import validate_delivery_manifest, validate_provenance, validate_verdict
from .utils import find_asset_card, repo_root, resolve_active_dir

SUPPORTED_ENGINES = ("godot", "unity", "unreal", "threejs", "blender", "film_dcc")
_INVALID_LICENSE_STATUSES = {"", "unknown", "observation_only"}
_EMBEDDABLE_SUFFIXES = {".png", ".jpg", ".jpeg", ".glb", ".vrm", ".gltf"}


def _resolve_asset_paths(target: Path) -> tuple[Path | None, Path | None]:
    """Return (asset_dir, asset_file) from an asset directory or asset file path."""
    if target.is_dir():
        asset_dir = resolve_active_dir(target)
        export_dir = asset_dir / "export"
        if export_dir.exists():
            candidates = sorted(p for p in export_dir.iterdir() if p.is_file())
        else:
            meta_names = {
                "provenance.json",
                "verdict.json",
                "delivery_receipt.json",
            }
            candidates = sorted(
                p
                for p in asset_dir.iterdir()
                if p.is_file()
                and p.name not in meta_names
                and not p.name.endswith(".c2pa.json")
            )
        asset_file = candidates[0] if candidates else None
        return asset_dir, asset_file

    asset_file = target if target.exists() else None
    if (target.parent / "verdict.json").exists() or (target.parent / "provenance.json").exists():
        return target.parent, asset_file
    if target.parent.name == "export" and (
        (target.parent.parent / "verdict.json").exists()
        or (target.parent.parent / "provenance.json").exists()
    ):
        return target.parent.parent, asset_file
    return target.parent, asset_file


def evaluate_engine_import_gate(
    target: Path,
    *,
    target_engine: str = "godot",
    spec: dict[str, Any] | None = None,
    strict: bool = True,
    require_implicit_label: bool = False,
) -> dict[str, Any]:
    """Evaluate whether a 2D/3D asset is eligible for import into Godot / Unity / Unreal."""
    engine_key = target_engine.strip().lower()
    if engine_key not in SUPPORTED_ENGINES:
        raise ValueError(
            f"Unsupported target_engine {target_engine!r}. Expected one of: {', '.join(SUPPORTED_ENGINES)}"
        )

    errors: list[str] = []
    warnings: list[str] = []
    asset_dir, asset_file = _resolve_asset_paths(target)
    asset_id = asset_dir.name if asset_dir else target.stem
    asset_type = asset_dir.parent.name if (asset_dir and asset_dir.parent) else "unknown"
    verdict_id = ""
    overall_status = "untested"
    license_status = "unknown"
    implicit_label_status = "pending"
    c2pa_present = False
    override_count = 0
    hash_match = False

    if asset_file is None or not asset_file.exists():
        errors.append(f"asset_file_not_found:{target}")
        return {
            "allowed": False,
            "action": "block",
            "target_engine": engine_key,
            "asset_id": asset_id,
            "asset_type": asset_type,
            "asset_file": str(asset_file) if asset_file else str(target),
            "verdict_id": verdict_id,
            "overall_status": overall_status,
            "license_status": license_status,
            "hash_match": hash_match,
            "implicit_label_status": implicit_label_status,
            "c2pa_present": c2pa_present,
            "override_count": override_count,
            "errors": errors,
            "warnings": warnings,
        }

    prov_path = (asset_dir / "provenance.json") if asset_dir else None
    vrd_path = (asset_dir / "verdict.json") if asset_dir else None
    receipt_path = (asset_dir / "delivery_receipt.json") if asset_dir else None
    if asset_dir is not None:
        _, card = find_asset_card(asset_dir)
        if card and card.get("lifecycle") in ("deprecated", "archived"):
            errors.append(f"asset_lifecycle_{card['lifecycle']}")

    prov: dict[str, Any] | None = None
    if prov_path is None or not prov_path.exists():
        errors.append("missing_provenance_json")
    else:
        try:
            prov = json.loads(prov_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"provenance_parse_error:{exc}")
        else:
            p_errs = validate_provenance(prov)
            if p_errs:
                errors.append("invalid_provenance_schema:" + "; ".join(p_errs[:3]))
            asset_id = str(prov.get("asset_id", asset_id))
            asset_type = str(prov.get("asset_type", asset_type))
            license_status = str(prov.get("license", {}).get("status", "")).strip()
            if license_status in _INVALID_LICENSE_STATUSES:
                errors.append(f"invalid_license_status:{license_status or 'empty'}")
            cc = prov.get("content_credentials", {})
            implicit_label_status = str(cc.get("implicit_label_status", "pending"))
            c2pa_present = bool(cc.get("c2pa_present", False))

    vrd: dict[str, Any] | None = None
    if vrd_path is None or not vrd_path.exists():
        errors.append("missing_verdict_json")
    else:
        try:
            vrd = json.loads(vrd_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"verdict_parse_error:{exc}")
        else:
            v_errs = validate_verdict(vrd)
            if v_errs:
                errors.append("invalid_verdict_schema:" + "; ".join(v_errs[:3]))
            verdict_id = str(vrd.get("verdict_id", ""))
            overall_status = str(vrd.get("overall_status", "untested"))
            asset_id = str(vrd.get("asset_id", asset_id))
            asset_type = str(vrd.get("asset_type", asset_type))
            overrides = vrd.get("human_overrides", [])
            override_count = len(overrides) if isinstance(overrides, list) else 0
            approved_exc = next(
                (
                    ov
                    for ov in overrides
                    if isinstance(ov, dict) and ov.get("decision") == "approve_exception"
                ),
                None,
            )
            if overall_status == "pass":
                pass
            elif overall_status == "warn":
                warnings.append("verdict_status_warn")
            elif approved_exc is not None:
                warnings.append(
                    f"approved_exception_override(by={approved_exc.get('reviewer', 'unknown')})"
                )
            else:
                errors.append(f"verdict_not_approved:{overall_status}")

    # SHA-256 hash-chain integrity check (raw source OR delivered labeled asset via receipt)
    actual_sha = sha256_file(asset_file)
    receipt: dict[str, Any] | None = None
    if receipt_path is not None and receipt_path.exists():
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"delivery_receipt_parse_error:{exc}")

    if prov is not None and vrd is not None:
        vrd_sha = str(vrd.get("asset_file_sha256", ""))
        prov_sha = str(prov.get("file_sha256", ""))
        if actual_sha == vrd_sha and actual_sha == prov_sha:
            hash_match = True
        elif (
            receipt is not None
            and receipt.get("delivered_sha256") == actual_sha
            and receipt.get("source_sha256") == vrd_sha
            and receipt.get("source_sha256") == prov_sha
        ):
            hash_match = True
        else:
            errors.append("sha256_mismatch_with_verdict_or_provenance")

    # Optional contract naming warning
    if spec is not None:
        contract = spec.get("asset_contracts", {}).get(asset_type, {})
        pattern = contract.get("naming_pattern")
        if isinstance(pattern, str) and pattern and not re.match(pattern, asset_id):
            warnings.append(f"naming_pattern_mismatch({asset_id}!~{pattern})")

    # Implicit AI label inspection
    embedded = read_embedded_implicit_label(asset_file)
    if embedded is not None:
        implicit_label_status = "embedded"
        c2pa_present = True
    elif implicit_label_status not in ("embedded", "preserved"):
        msg = "implicit_ai_label_missing"
        if require_implicit_label:
            errors.append(msg)
        else:
            warnings.append(msg)

    if (
        not strict
        and overall_status == "untested"
        and "verdict_not_approved:untested" in errors
        and vrd is not None
        and not any(
            isinstance(rr, dict) and rr.get("status") == "fail"
            for rr in vrd.get("rule_results", [])
        )
    ):
        errors = [e for e in errors if e != "verdict_not_approved:untested"]
        warnings.append("non_strict_untested_allowed")

    if errors:
        action = "block"
        allowed = False
    elif warnings:
        action = "warn"
        allowed = True
    else:
        action = "allow"
        allowed = True

    return {
        "allowed": allowed,
        "action": action,
        "target_engine": engine_key,
        "asset_id": asset_id,
        "asset_type": asset_type,
        "asset_file": str(asset_file),
        "verdict_id": verdict_id,
        "overall_status": overall_status,
        "license_status": license_status,
        "hash_match": hash_match,
        "implicit_label_status": implicit_label_status,
        "c2pa_present": c2pa_present,
        "override_count": override_count,
        "errors": errors,
        "warnings": warnings,
    }


def _build_compliance_checklist(
    deliverable: list[dict[str, Any]],
    blocked: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    total_deliv = len(deliverable)
    labeled_count = sum(1 for a in deliverable if a["implicit_label_status"] in ("embedded", "preserved"))
    label_status = (
        "pass"
        if total_deliv > 0 and labeled_count == total_deliv
        else ("warn" if total_deliv > 0 else "manual_review")
    )
    signed_count = sum(
        1 for a in deliverable if "unsigned" not in str(a["c2pa_signing_mode"]).lower()
    )
    c2pa_status = "pass" if (total_deliv > 0 and signed_count == total_deliv) else "manual_review"
    blocked_status = "pass" if len(blocked) == 0 else "warn"

    return [
        {
            "id": "COMP-CN-2025-IMPLICIT",
            "category": "CN_AIGC_Labeling_2025",
            "requirement": "交付文件须保留或写入隐式 AI 生成合成来源标识元数据（《人工智能生成合成内容标识办法》2025-09-01）",
            "status": label_status,
            "notes": f"已写入/保留隐式标识：{labeled_count}/{total_deliv}。请另行核验游戏内/发行页面的显式标识要求。",
        },
        {
            "id": "COMP-EU-AI-ACT-50",
            "category": "EU_AI_Act_Art50",
            "requirement": "面向欧盟发行时保留机器可读来源链与内容凭证（C2PA 互操作）",
            "status": c2pa_status,
            "notes": (
                f"当前包内 {labeled_count}/{total_deliv} 含机器可读隐式元数据与 `.c2pa.json` 侧车文件；"
                "本地无签名证书时标记为 `unsigned_metadata_embed`，正式发行前请接入受信任签名证书。"
            ),
        },
        {
            "id": "COMP-LICENSE-GATE",
            "category": "License_And_Provenance",
            "requirement": "严禁 unknown / observation_only 资产进入交付包体",
            "status": blocked_status,
            "notes": f"已自动阻断未过审/缺溯源/授权不明资产 {len(blocked)} 件（仅允许已通过或经审计特批的资产打包）。",
        },
        {
            "id": "COMP-HUMAN-REVIEW",
            "category": "Legal_Disclaimer",
            "requirement": "人工核对各生成工具/模型权重商业授权与署名条款",
            "status": "manual_review",
            "notes": "本清单仅作工程自查辅助，不构成法律意见；商业发行前请核对最新官方条款。",
        },
    ]


def build_delivery_bundle(
    assets_dir: Path,
    output_dir: Path | None,
    *,
    target_engine: str = "godot",
    spec: dict[str, Any] | None = None,
    embed_labels: bool = True,
    producer: str = "ArtHarness",
    strict: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Scan assets_dir, block non-compliant assets, embed implicit labels, and write delivery-manifest.json."""
    engine_key = target_engine.strip().lower()
    if engine_key not in SUPPORTED_ENGINES:
        raise ValueError(
            f"Unsupported target_engine {target_engine!r}. Expected one of: {', '.join(SUPPORTED_ENGINES)}"
        )

    asset_dirs = _discover_asset_dirs(assets_dir)
    deliverable: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    warn_count = 0
    exception_count = 0
    labeled_count = 0
    harness_refs: set[str] = set()

    if not dry_run and output_dir is not None:
        (output_dir / "files").mkdir(parents=True, exist_ok=True)

    for adir in asset_dirs:
        gate = evaluate_engine_import_gate(
            adir,
            target_engine=engine_key,
            spec=spec,
            strict=strict,
            require_implicit_label=False,
        )
        if not gate["allowed"]:
            blocked.append(
                {
                    "asset_id": gate["asset_id"],
                    "asset_type": gate["asset_type"],
                    "dir": str(adir),
                    "reasons": list(gate["errors"]),
                }
            )
            continue

        prov = json.loads((adir / "provenance.json").read_text(encoding="utf-8"))
        vrd = json.loads((adir / "verdict.json").read_text(encoding="utf-8"))
        src_file = Path(gate["asset_file"])
        source_sha = sha256_file(src_file)
        href = str(vrd.get("harness_ref") or prov.get("harness_ref") or "")
        if href:
            harness_refs.add(href)

        if gate["action"] == "warn":
            warn_count += 1
        if gate["overall_status"] in ("fail", "untested") and gate["override_count"] > 0:
            exception_count += 1

        rel_delivered = f"files/{gate['asset_type']}/{gate['asset_id']}/{src_file.name}"
        delivered_sha = source_sha
        imp_status = gate["implicit_label_status"]
        c2pa_present = gate["c2pa_present"]
        signing_mode = "not_embedded"

        if not dry_run and output_dir is not None:
            target_dir = output_dir / "files" / gate["asset_type"] / gate["asset_id"]
            target_dir.mkdir(parents=True, exist_ok=True)
            dest_file = target_dir / src_file.name

            if embed_labels and src_file.suffix.lower() in _EMBEDDABLE_SUFFIXES:
                label_res = embed_implicit_label(
                    src_file,
                    dest_file,
                    prov,
                    verdict=vrd,
                    producer=producer,
                    write_sidecar=True,
                )
                delivered_sha = str(label_res["delivered_sha256"])
                imp_status = str(label_res["implicit_label_status"])
                c2pa_present = bool(label_res["c2pa_present"])
                signing_mode = str(label_res["c2pa_signing_mode"])
                labeled_count += 1
            else:
                shutil.copy2(src_file, dest_file)
                delivered_sha = sha256_file(dest_file)
                if imp_status in ("embedded", "preserved"):
                    labeled_count += 1

            # Copy ORIGINAL immutable verdict.json unchanged
            shutil.copy2(adir / "verdict.json", target_dir / "verdict.json")

            # Write delivery copy of provenance.json (without touching original source file)
            deliv_prov = json.loads(json.dumps(prov))
            deliv_prov.setdefault("content_credentials", {})
            deliv_prov["content_credentials"]["implicit_label_status"] = imp_status
            deliv_prov["content_credentials"]["c2pa_present"] = c2pa_present
            deliv_prov["content_credentials"]["notes"] = (
                f"Delivered with signing_mode={signing_mode} for engine={engine_key}"
            )
            (target_dir / "provenance.json").write_text(
                json.dumps(deliv_prov, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            receipt = {
                "schema_version": "1.0",
                "asset_id": gate["asset_id"],
                "asset_type": gate["asset_type"],
                "target_engine": engine_key,
                "verdict_id": gate["verdict_id"],
                "source_file": str(src_file),
                "source_sha256": source_sha,
                "delivered_file": src_file.name,
                "delivered_sha256": delivered_sha,
                "implicit_label_status": imp_status,
                "c2pa_present": c2pa_present,
                "c2pa_signing_mode": signing_mode,
                "labeled_at": utc_now_iso(),
            }
            (target_dir / "delivery_receipt.json").write_text(
                json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        else:
            if embed_labels and src_file.suffix.lower() in _EMBEDDABLE_SUFFIXES:
                imp_status = "planned_embed"
                signing_mode = "unsigned_metadata_embed"
                labeled_count += 1
            elif imp_status in ("embedded", "preserved"):
                labeled_count += 1

        deliverable.append(
            {
                "asset_id": gate["asset_id"],
                "asset_type": gate["asset_type"],
                "harness_ref": href,
                "source_file": str(src_file),
                "delivered_file": rel_delivered,
                "source_sha256": source_sha,
                "delivered_sha256": delivered_sha,
                "verdict_id": gate["verdict_id"],
                "overall_status": gate["overall_status"],
                "gate_action": gate["action"],
                "license_status": gate["license_status"],
                "implicit_label_status": imp_status,
                "c2pa_present": c2pa_present,
                "c2pa_signing_mode": signing_mode,
                "parent_asset_id": prov.get("parent_asset_id"),
                "override_count": gate["override_count"],
                "warnings": list(gate["warnings"]),
            }
        )

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "manifest_id": f"dlv-{uuid.uuid4().hex[:12]}",
        "generated_at": utc_now_iso(),
        "target_engine": engine_key,
        "strict_mode": strict,
        "harness_ref": next(iter(sorted(harness_refs))) if len(harness_refs) == 1 else None,
        "summary": {
            "total_scanned": len(asset_dirs),
            "deliverable_count": len(deliverable),
            "blocked_count": len(blocked),
            "warn_count": warn_count,
            "exception_approved_count": exception_count,
            "implicit_labeled_count": labeled_count,
        },
        "deliverable_assets": deliverable,
        "blocked_assets": blocked,
        "compliance_checklist": _build_compliance_checklist(deliverable, blocked),
    }

    errors = validate_delivery_manifest(manifest)
    if errors:
        raise ValueError("Generated delivery manifest failed schema validation:\n" + "\n".join(errors))

    if not dry_run and output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "delivery-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (output_dir / "delivery-checklist.md").write_text(
            format_delivery_checklist_md(manifest) + "\n",
            encoding="utf-8",
        )

    return manifest


def format_delivery_checklist_md(manifest: dict[str, Any]) -> str:
    s = manifest["summary"]
    lines = [
        f"# ArtHarness 交付自查清单（{manifest['target_engine']}）",
        "",
        f"- **Manifest ID**：`{manifest['manifest_id']}`",
        f"- **生成时间**：{manifest['generated_at']}",
        f"- **扫描总数**：{s['total_scanned']} · **可交付**：{s['deliverable_count']} · **已阻断**：{s['blocked_count']} · **警告**：{s['warn_count']} · **特批**：{s['exception_approved_count']} · **已写隐式标识**：{s['implicit_labeled_count']}",
        "",
        "## 合规自查项",
        "",
    ]
    for item in manifest["compliance_checklist"]:
        lines.append(
            f"- **[{item['status'].upper()}]** `{item['id']}` — {item['requirement']}  \n  {item['notes']}"
        )

    lines.extend(["", "## 可交付资产", "", "| Asset ID | Type | Status | Gate | License | Implicit Label | C2PA Mode |", "|---|---|---|---|---|---|---|"])
    for a in manifest["deliverable_assets"]:
        lines.append(
            f"| `{a['asset_id']}` | {a['asset_type']} | {a['overall_status']} | {a['gate_action']} | "
            f"{a['license_status']} | {a['implicit_label_status']} | {a['c2pa_signing_mode']} |"
        )

    if manifest["blocked_assets"]:
        lines.extend(["", "## 已阻断资产（未打入交付包）", ""])
        for b in manifest["blocked_assets"]:
            reasons = ", ".join(b["reasons"])
            lines.append(f"- `{b['asset_id']}` ({b['asset_type']}): {reasons}")

    return "\n".join(lines)


def scaffold_engine_templates(engine: str, dest_dir: Path) -> list[Path]:
    """Copy Godot / Unity / Unreal validation templates into dest_dir."""
    template_engines = ("godot", "unity", "unreal")
    key = engine.strip().lower()
    if key == "all":
        targets = list(template_engines)
    elif key in template_engines:
        targets = [key]
    else:
        raise ValueError(
            f"Unsupported engine {engine!r}. Expected one of: godot, unity, unreal, all"
        )

    src_root = repo_root() / "harness" / "engines"
    copied: list[Path] = []
    for eng in targets:
        eng_src = src_root / eng
        if not eng_src.exists():
            raise FileNotFoundError(f"Engine template directory not found: {eng_src}")
        eng_dest = dest_dir / eng if key == "all" else dest_dir
        eng_dest.mkdir(parents=True, exist_ok=True)
        for item in sorted(eng_src.iterdir()):
            if item.is_file():
                out = eng_dest / item.name
                shutil.copy2(item, out)
                copied.append(out)
    return copied
