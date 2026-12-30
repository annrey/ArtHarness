from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .extractors import EXTRACTOR_REGISTRY, ExtractorContext, ExtractorResult
from .extractors.base import TurntableRenderer, VlmCaller
from .schemas import validate_harness_spec, validate_verdict


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_spec(spec_path: Path) -> dict[str, Any]:
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Spec {spec_path} did not parse to a mapping")
    errors = validate_harness_spec(raw)
    if errors:
        raise ValueError(f"Spec validation failed for {spec_path}:\n" + "\n".join(errors))
    return raw


def _resolve_threshold(raw_threshold: Any, contract: dict[str, Any]) -> tuple[Any, str | None]:
    if isinstance(raw_threshold, str) and raw_threshold.startswith("$contract."):
        key = raw_threshold[len("$contract.") :]
        if key not in contract:
            return None, f"missing_contract_key:{key}"
        return contract[key], None
    return raw_threshold, None


def _compare(actual: Any, op: str, expected: Any) -> bool:
    if op == "==":
        return actual == expected
    if op == "!=":
        return actual != expected
    if op == "<=":
        return actual <= expected
    if op == "<":
        return actual < expected
    if op == ">=":
        return actual >= expected
    if op == ">":
        return actual > expected
    if op == "between":
        if not isinstance(expected, (list, tuple)) or len(expected) != 2:
            raise ValueError(f"between operator requires 2-element range, got {expected!r}")
        return expected[0] <= actual <= expected[1]
    raise ValueError(f"Unsupported operator: {op!r}")


def _build_rework_ticket(
    rule_results: list[dict[str, Any]],
    spec: dict[str, Any],
) -> dict[str, Any] | None:
    failed = [r for r in rule_results if r["status"] == "fail"]
    untested = [r for r in rule_results if r["status"] == "untested"]
    warned = [r for r in rule_results if r["status"] == "warn"]
    if not failed and not untested and not warned:
        return None

    suggestions: list[str] = []
    prompt_adjustments: list[str] = []
    swatches = spec.get("style_dna", {}).get("palette", {}).get("swatches", [])
    palette_hint = ", ".join(f"{s['name']}({s['hex']})" for s in swatches[:4])

    for r in failed + warned:
        ext = r["extractor"]
        if ext == "color_palette_lab":
            suggestions.append(
                f"[{r['rule_id']}] 主色 CIEDE2000 偏离（实际 {r['actual_value']} / 期望 {r['expected']}）。"
                f"请在源文件调整配色靠拢规范色板：{palette_hint}。"
            )
            prompt_adjustments.append(
                f"emphasize palette colors: {palette_hint}; reduce off-palette saturation"
            )
        elif ext == "image_spec_check":
            suggestions.append(
                f"[{r['rule_id']}] 图像规格不符（实际 {r['actual_value']} / 期望 {r['expected']}），请按契约重新导出 PNG。"
            )
        elif ext == "luminance_histogram":
            suggestions.append(
                f"[{r['rule_id']}] 明度分布超标（实际 {r['actual_value']} / 期望 {r['expected']}），请检查暗部死黑或过曝区域。"
            )
        elif ext == "silhouette_check":
            suggestions.append(
                f"[{r['rule_id']}] 剪影占比异常（实际 {r['actual_value']} / 期望 {r['expected']}），请调整主体构图与留白。"
            )
        elif ext == "provenance_check":
            suggestions.append(
                f"[{r['rule_id']}] 溯源或授权记录不完整，请补齐 provenance.json 的 license.status 并重新校验。"
            )
        elif ext == "vlm_rubric":
            reasons = "; ".join(r.get("evidence", {}).get("reasons", []))
            actions = [str(a) for a in r.get("evidence", {}).get("rework_actions", []) if str(a).strip()]
            suggestions.append(
                f"[{r['rule_id']}] 视觉规则审查未通过：{reasons or r['actual_value']}。"
            )
            for act in actions:
                suggestions.append(f"[{r['rule_id']}] 返修指令：{act}")
            if reasons:
                prompt_adjustments.append(f"avoid violations: {reasons}")
            prompt_adjustments.extend(actions)
        elif ext == "gltf_validator":
            errs = "; ".join(r.get("evidence", {}).get("errors", [])[:3])
            suggestions.append(
                f"[{r['rule_id']}] GLB/glTF 结构校验失败（错误数 {r['actual_value']}）：{errs or '请检查导出设置并重新导出 GLB'}。"
            )
        elif ext == "gltf_inspect":
            suggestions.append(
                f"[{r['rule_id']}] 3D 预算超标（{r['metric']} 实际 {r['actual_value']} / 期望 {r['expected']}），请在 Blender 中减面、合并材质槽或缩放贴图至契约上限。"
            )
        elif ext == "pbr_channel_stats":
            suggestions.append(
                f"[{r['rule_id']}] PBR 通道数值异常（实际 {r['actual_value']} / 期望 {r['expected']}），请检查 metallic/roughness 贴图通道（G=Roughness, B=Metallic）与 albedo 暗/白裁切。"
            )
        elif ext == "rig_contract_check":
            missing = ", ".join(r.get("evidence", {}).get("missing_bones", []))
            suggestions.append(
                f"[{r['rule_id']}] 骨骼契约未满足（缺失/违规：{missing or r['actual_value']}），请按 humanoid_standard 补全并规范骨骼命名。"
            )
        elif ext == "uv_sanity_check":
            issues = ", ".join(r.get("evidence", {}).get("issues", []))
            suggestions.append(
                f"[{r['rule_id']}] UV 异常（{issues or r['actual_value']}），请重新展 UV 并确保落入 0–1 象限、避免退化与大面积重叠。"
            )
        elif ext == "transform_check":
            suggestions.append(
                f"[{r['rule_id']}] 变换/接地异常（{r['metric']} 实际 {r['actual_value']} / 期望 {r['expected']}），请在 DCC 中 Apply Scale 并对齐模型底部至地面原点。"
            )
        elif ext == "blender_turntable":
            suggestions.append(
                f"[{r['rule_id']}] 多视角转台色板偏离（实际 {r['actual_value']} / 期望 {r['expected']}），请调整贴图配色靠拢规范色板：{palette_hint}。"
            )
            prompt_adjustments.append(
                f"align 3D texture palette to: {palette_hint}"
            )
        else:
            suggestions.append(
                f"[{r['rule_id']}] 指标 {r['metric']} 未满足（实际 {r['actual_value']} / 期望 {r['expected']}）。"
            )

    for r in untested:
        reason = r.get("evidence", {}).get("untested_reason") or r.get("error") or "未运行"
        suggestions.append(
            f"[{r['rule_id']}] 当前为待测（{reason}），补齐条件后请重跑校验；切勿手工放行。"
        )

    return {
        "failed_rules": [r["rule_id"] for r in failed],
        "untested_rules": [r["rule_id"] for r in untested],
        "warned_rules": [r["rule_id"] for r in warned],
        "suggestions": suggestions,
        "prompt_adjustments": prompt_adjustments,
    }


def _infer_file_modality(asset_path: Path) -> str:
    suffix = asset_path.suffix.lower()
    if suffix in (".glb", ".gltf", ".vrm"):
        return "3d"
    if suffix == ".tres":
        return "godot_material"
    if suffix in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tga", ".tif", ".tiff"):
        return "2d"
    return "unknown"


def evaluate_asset(
    asset_path: Path,
    spec: dict[str, Any],
    *,
    asset_type: str,
    asset_id: str | None = None,
    asset_dir: Path | None = None,
    spec_dir: Path | None = None,
    offline: bool = False,
    artifacts_dir: Path | None = None,
    cache_dir: Path | None = None,
    vlm_caller: VlmCaller | None = None,
    turntable_renderer: TurntableRenderer | None = None,
    only_rules: list[str] | None = None,
    existing_overrides: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    resolved_id = asset_id or asset_path.stem
    contract = spec.get("asset_contracts", {}).get(asset_type, {})
    file_sha = sha256_file(asset_path) if asset_path.exists() else "0" * 64
    harness_ref = f"{spec['id']}@{spec['version']}"

    applicable_rules = [
        r for r in spec.get("rules", []) if asset_type in r.get("applies_to", [])
    ]

    # Modality-aware filtering ONLY when an asset type defines multiple distinct modalities
    file_modality = _infer_file_modality(asset_path)
    rule_modalities = {
        EXTRACTOR_REGISTRY[r["extractor"]].supported_modality
        for r in applicable_rules
        if r.get("extractor") in EXTRACTOR_REGISTRY
    }
    concrete_modalities = rule_modalities - {"any"}
    if len(concrete_modalities) > 1 and file_modality in concrete_modalities:
        applicable_rules = [
            r
            for r in applicable_rules
            if (
                r.get("extractor") not in EXTRACTOR_REGISTRY
                or EXTRACTOR_REGISTRY[r["extractor"]].supported_modality in ("any", file_modality)
            )
        ]

    if only_rules:
        wanted = {rid.strip() for rid in only_rules if rid.strip()}
        applicable_rules = [r for r in applicable_rules if r["id"] in wanted]

    ctx = ExtractorContext(
        asset_path=asset_path,
        asset_dir=asset_dir,
        asset_id=resolved_id,
        asset_type=asset_type,
        contract=contract,
        spec=spec,
        spec_dir=spec_dir,
        offline=offline,
        artifacts_dir=artifacts_dir,
        cache_dir=cache_dir,
        vlm_caller=vlm_caller,
        turntable_renderer=turntable_renderer,
    )

    # Funnel execution: deterministic local extractors first, vlm_rubric last
    deterministic_rules = [r for r in applicable_rules if r["extractor"] != "vlm_rubric"]
    vlm_rules = [r for r in applicable_rules if r["extractor"] == "vlm_rubric"]

    extractor_cache: dict[str, ExtractorResult] = {}
    rule_results: list[dict[str, Any]] = []
    deterministic_failed = False

    def _run_extractor(name: str) -> ExtractorResult:
        if name in extractor_cache:
            return extractor_cache[name]
        extractor = EXTRACTOR_REGISTRY.get(name)
        if extractor is None:
            res = ExtractorResult(error=f"unknown_extractor:{name}")
            extractor_cache[name] = res
            return res
        t0 = time.perf_counter()
        try:
            res = extractor.extract(ctx)
        except Exception as exc:
            res = ExtractorResult(error=f"extractor_exception:{exc}")
        res.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        extractor_cache[name] = res
        return res

    def _eval_rule(rule: dict[str, Any], force_untested_reason: str | None = None) -> dict[str, Any]:
        expected, contract_err = _resolve_threshold(rule["threshold"], contract)
        if force_untested_reason is not None:
            return {
                "rule_id": rule["id"],
                "status": "untested",
                "severity": rule["severity"],
                "extractor": rule["extractor"],
                "metric": rule["metric"],
                "actual_value": None,
                "expected": expected,
                "evidence": {"untested_reason": force_untested_reason},
                "artifacts": [],
                "duration_ms": 0.0,
                "error": None,
            }
        if contract_err is not None:
            return {
                "rule_id": rule["id"],
                "status": "untested",
                "severity": rule["severity"],
                "extractor": rule["extractor"],
                "metric": rule["metric"],
                "actual_value": None,
                "expected": rule["threshold"],
                "evidence": {"untested_reason": contract_err},
                "artifacts": [],
                "duration_ms": 0.0,
                "error": None,
            }

        res = _run_extractor(rule["extractor"])
        if res.error is not None:
            return {
                "rule_id": rule["id"],
                "status": "untested",
                "severity": rule["severity"],
                "extractor": rule["extractor"],
                "metric": rule["metric"],
                "actual_value": None,
                "expected": expected,
                "evidence": {**res.evidence, "untested_reason": res.error},
                "artifacts": res.artifacts,
                "duration_ms": res.duration_ms,
                "error": res.error,
            }
        if res.untested_reason is not None:
            return {
                "rule_id": rule["id"],
                "status": "untested",
                "severity": rule["severity"],
                "extractor": rule["extractor"],
                "metric": rule["metric"],
                "actual_value": None,
                "expected": expected,
                "evidence": {**res.evidence, "untested_reason": res.untested_reason},
                "artifacts": res.artifacts,
                "duration_ms": res.duration_ms,
                "error": None,
            }

        metric_name = rule["metric"]
        if metric_name not in res.metrics or res.metrics[metric_name] is None:
            return {
                "rule_id": rule["id"],
                "status": "untested",
                "severity": rule["severity"],
                "extractor": rule["extractor"],
                "metric": metric_name,
                "actual_value": None,
                "expected": expected,
                "evidence": {**res.evidence, "untested_reason": f"missing_metric:{metric_name}"},
                "artifacts": res.artifacts,
                "duration_ms": res.duration_ms,
                "error": None,
            }

        actual = res.metrics[metric_name]
        override_status = res.status_overrides.get(metric_name)
        if override_status is not None:
            status = override_status
        else:
            passed = _compare(actual, rule["op"], expected)
            if passed:
                status = "pass"
            else:
                status = "fail" if rule["severity"] == "fail" else "warn"

        return {
            "rule_id": rule["id"],
            "status": status,
            "severity": rule["severity"],
            "extractor": rule["extractor"],
            "metric": metric_name,
            "actual_value": actual,
            "expected": expected,
            "evidence": res.evidence,
            "artifacts": res.artifacts,
            "duration_ms": res.duration_ms,
            "error": None,
        }

    for rule in deterministic_rules:
        rr = _eval_rule(rule)
        rule_results.append(rr)
        if rr["status"] == "fail" and rule["severity"] == "fail":
            deterministic_failed = True

    for rule in vlm_rules:
        if deterministic_failed and not offline:
            rr = _eval_rule(
                rule,
                force_untested_reason="funnel_skipped_after_deterministic_fail",
            )
        else:
            rr = _eval_rule(rule)
        rule_results.append(rr)

    # Strict Fail-Closed precedence: fail > untested > warn > pass
    statuses = {r["status"] for r in rule_results}
    if not rule_results:
        overall_status = "untested"
    elif "fail" in statuses:
        overall_status = "fail"
    elif "untested" in statuses:
        overall_status = "untested"
    elif "warn" in statuses:
        overall_status = "warn"
    else:
        overall_status = "pass"

    verdict: dict[str, Any] = {
        "schema_version": "1.0",
        "verdict_id": f"vrd-{uuid.uuid4().hex[:12]}",
        "asset_id": resolved_id,
        "asset_type": asset_type,
        "asset_file": str(asset_path),
        "asset_file_sha256": file_sha,
        "harness_ref": harness_ref,
        "evaluated_at": utc_now_iso(),
        "offline": offline,
        "overall_status": overall_status,
        "rule_results": rule_results,
        "rework_ticket": _build_rework_ticket(rule_results, spec),
        "human_overrides": list(existing_overrides or []),
    }

    errors = validate_verdict(verdict)
    if errors:
        raise ValueError("Generated verdict failed schema validation:\n" + "\n".join(errors))
    return verdict


def append_human_override(
    verdict_path: Path,
    *,
    reviewer: str,
    decision: str,
    reason: str,
) -> dict[str, Any]:
    """Append-only human override. NEVER modifies overall_status or rule_results."""
    if decision not in ("approve_exception", "confirm_reject", "request_rework"):
        raise ValueError(f"Invalid decision: {decision!r}")
    if not reviewer.strip() or not reason.strip():
        raise ValueError("reviewer and reason must be non-empty")

    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
    verdict.setdefault("human_overrides", []).append(
        {
            "reviewer": reviewer.strip(),
            "decision": decision,
            "reason": reason.strip(),
            "timestamp": utc_now_iso(),
        }
    )
    errors = validate_verdict(verdict)
    if errors:
        raise ValueError("Updated verdict failed schema validation:\n" + "\n".join(errors))
    verdict_path.write_text(
        json.dumps(verdict, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return verdict


class PreGateError(ValueError):
    """Raised when a 3D ingest violates the mandatory 2D pre-gate."""


def verify_parent_2d_gate(parent_2d: Path) -> dict[str, Any]:
    """Strictly enforce '2D 过审后才做 3D' pre-gate against a parent 2D verdict.json."""
    vrd_path = parent_2d / "verdict.json" if parent_2d.is_dir() else parent_2d
    if not vrd_path.exists():
        raise PreGateError(
            f"2D pre-gate blocked: verdict.json not found at {vrd_path}. "
            "Run `artharness check` on the 2D asset first."
        )

    try:
        verdict = json.loads(vrd_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PreGateError(f"2D pre-gate blocked: failed to parse {vrd_path}: {exc}") from exc

    schema_errors = validate_verdict(verdict)
    if schema_errors:
        raise PreGateError(
            f"2D pre-gate blocked: invalid verdict schema at {vrd_path}: "
            + "; ".join(schema_errors)
        )

    overall = str(verdict.get("overall_status", "untested"))
    asset_id = str(verdict.get("asset_id", parent_2d.name))
    overrides = verdict.get("human_overrides", [])
    approved_override = next(
        (
            ov
            for ov in overrides
            if isinstance(ov, dict) and ov.get("decision") == "approve_exception"
        ),
        None,
    )

    if overall in ("pass", "warn"):
        gate_basis = f"verdict_overall_{overall}"
    elif approved_override is not None:
        gate_basis = (
            f"human_override:approve_exception(by={approved_override.get('reviewer', 'unknown')})"
        )
    else:
        failed_rules = [
            r.get("rule_id") for r in verdict.get("rule_results", []) if r.get("status") == "fail"
        ]
        untested_rules = [
            r.get("rule_id")
            for r in verdict.get("rule_results", [])
            if r.get("status") == "untested"
        ]
        detail_parts = []
        if failed_rules:
            detail_parts.append(f"failed={failed_rules}")
        if untested_rules:
            detail_parts.append(f"untested={untested_rules}")
        detail = ", ".join(detail_parts) or "no passing verdict"
        raise PreGateError(
            f"2D pre-gate blocked for '{asset_id}' (overall_status={overall}; {detail}). "
            "2D 过审后才做 3D — fix the 2D asset or record an audited `approve_exception` override."
        )

    return {
        "parent_asset_id": asset_id,
        "parent_verdict_id": str(verdict.get("verdict_id", "")),
        "parent_overall_status": overall,
        "gate_basis": gate_basis,
        "parent_asset_file_sha256": str(verdict.get("asset_file_sha256", "")),
        "verdict_path": str(vrd_path.resolve()),
    }
