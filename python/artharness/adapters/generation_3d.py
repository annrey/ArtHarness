from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ..engine import sha256_file, utc_now_iso
from ..schemas import validate_provenance, validate_verdict
from .base import AdapterResult, CompiledPrompt, resolve_style_anchors

SUPPORTED_3D_TOOLS = ("tripo", "meshy", "hunyuan3d")

_TOOL_GUIDANCE: dict[str, dict[str, Any]] = {
    "tripo": {
        "display_name": "Tripo",
        "mode": "image_to_3d_manual_or_api",
        "export_format": "glb",
        "notes": "上传已通过 2D 门禁的正交主视图/多视图；优先启用 clean topology / quad remesh 与分件拆解。",
    },
    "meshy": {
        "display_name": "Meshy",
        "mode": "image_to_3d_manual_or_api",
        "export_format": "glb",
        "notes": "使用已过审 2D 概念图作为输入，按契约限制面数与贴图分辨率，导出 GLB 后执行 PBR 与骨骼校验。",
    },
    "hunyuan3d": {
        "display_name": "Hunyuan3D",
        "mode": "local_or_api_coarse_to_refinement",
        "export_format": "glb",
        "notes": "适合作为本地可控粗模探索工具；切勿把粗模直接当作交付成品，导出后须经 Blender 重拓扑与契约校验。",
    },
}


class PreGateError(ValueError):
    """Raised when a 3D handoff/ingest violates the mandatory 2D pre-gate."""


def _resolve_verdict_path(parent_2d: Path) -> Path:
    if parent_2d.is_dir():
        return parent_2d / "verdict.json"
    return parent_2d


def verify_parent_2d_gate(parent_2d: Path) -> dict[str, Any]:
    """Strictly enforce '2D 过审后才做 3D' pre-gate against a parent 2D verdict.json."""
    vrd_path = _resolve_verdict_path(parent_2d)
    if not vrd_path.exists():
        raise PreGateError(
            f"2D pre-gate blocked: verdict.json not found at {vrd_path}. "
            "Run `artharness check` on the 2D asset first."
        )

    try:
        verdict = json.loads(vrd_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PreGateError(
            f"2D pre-gate blocked: failed to parse {vrd_path}: {exc}"
        ) from exc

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
            f"human_override:approve_exception"
            f"(by={approved_override.get('reviewer', 'unknown')})"
        )
    else:
        failed_rules = [
            r.get("rule_id")
            for r in verdict.get("rule_results", [])
            if r.get("status") == "fail"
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


def compile_3d_handoff(
    spec: dict[str, Any],
    *,
    tool: str,
    asset_type: str,
    parent_2d: Path | None = None,
    subject: str = "",
    spec_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile a 3D generation handoff packet enforcing the 2D pre-gate when parent_2d is given."""
    tool_key = tool.strip().lower()
    if tool_key not in SUPPORTED_3D_TOOLS:
        raise ValueError(
            f"Unsupported 3D tool {tool!r}. Expected one of: {', '.join(SUPPORTED_3D_TOOLS)}"
        )

    gate_info: dict[str, Any] | None = None
    if parent_2d is not None:
        gate_info = verify_parent_2d_gate(parent_2d)

    harness_ref = f"{spec['id']}@{spec['version']}"
    contract = spec.get("asset_contracts", {}).get(asset_type, {})
    anchors = resolve_style_anchors(spec, spec_dir=spec_dir)
    guidance = _TOOL_GUIDANCE[tool_key]

    tri_max = contract.get("triangles_max", "see contract")
    tex_max = contract.get("texture_max_px", "see contract")
    mat_max = contract.get("material_slots_max", "see contract")
    rig_std = contract.get("rig_standard")
    axis_up = contract.get("axis_up", "Y")
    unit_scale = contract.get("unit_scale", "meters")

    post_process_checklist = [
        f"Blender 重拓扑并控制三角面 <= {tri_max}，合并材质槽 <= {mat_max}",
        "按功能分件（武器/披风/甲片独立整理命名）并清理悬空孤立顶点",
        f"检查 UV 全部落入 0–1 象限、避免退化三角形与大面积重叠，贴图分辨率 <= {tex_max}px",
        f"Apply Scale / Rotation，确认轴向朝上为 {axis_up}、单位 {unit_scale}、底部对齐地面原点 (offset <= 0.03m)",
        "校验 PBR 贴图通道（glTF 2.0 规范：G=Roughness, B=Metallic），避免全金属塑料与纯黑/纯白 albedo",
    ]
    if rig_std:
        post_process_checklist.append(
            f"按骨骼契约 `{rig_std}` 检查并规范骨骼命名（hips/spine/head/left_arm/right_arm/left_leg/right_leg）"
        )

    parent_arg = str(parent_2d) if parent_2d is not None else "<parent_2d_asset_dir>"
    ingest_command = (
        f"artharness ingest-3d <exported.glb> "
        f"--spec harness/styles/{spec['id']}.yaml "
        f"--tool {tool_key} --type {asset_type} "
        f"--asset-id <asset_id> --parent-2d {parent_arg} --check --offline"
    )

    return {
        "tool": tool_key,
        "harness_ref": harness_ref,
        "asset_type": asset_type,
        "subject": subject.strip(),
        "contract": contract,
        "parent_2d_gate": gate_info,
        "input_2d_requirements": [
            "前置 2D 概念/正交视图必须先通过 `artharness check`（pass 或 warn，或具备审计记录的 approve_exception）",
            "建议准备正面/背面/侧面干净剪影图，纯色或透明背景，无多余发光粒子与水印",
        ],
        "tool_guidance": guidance,
        "anchor_references": [
            {"ref_id": a.ref_id, "path": a.path, "sha256": a.sha256} for a in anchors
        ],
        "post_process_checklist": post_process_checklist,
        "ingest_command": ingest_command,
    }


def format_3d_handoff_text(handoff: dict[str, Any]) -> str:
    lines = [
        f"# 3D Handoff Packet ({handoff['tool']}) — {handoff['harness_ref']} / {handoff['asset_type']}",
    ]
    if handoff.get("subject"):
        lines.append(f"- Subject: {handoff['subject']}")
    gate = handoff.get("parent_2d_gate")
    if gate:
        lines.append(
            f"- 2D Pre-Gate: VERIFIED ({gate['parent_asset_id']}, "
            f"status={gate['parent_overall_status']}, basis={gate['gate_basis']})"
        )
    else:
        lines.append("- 2D Pre-Gate: NOT YET VERIFIED (pass --parent-2d to verify before ingest)")

    lines.extend(["", "## Tool Guidance", handoff["tool_guidance"]["notes"]])
    lines.extend(["", "## Input 2D Requirements"])
    lines.extend(f"- {item}" for item in handoff["input_2d_requirements"])
    lines.extend(["", "## Post-Process Checklist (Blender -> GLB)"])
    lines.extend(f"- {item}" for item in handoff["post_process_checklist"])
    lines.extend(["", "## Ingest Command", handoff["ingest_command"]])
    return "\n".join(lines)


class ThreeDGenerationAdapter:
    """Bridge for Tripo / Meshy / Hunyuan3D exports with mandatory 2D pre-gate enforcement."""

    def ingest_3d(
        self,
        glb_path: Path,
        *,
        spec: dict[str, Any],
        tool: str,
        asset_type: str,
        asset_id: str,
        parent_2d: Path,
        license_status: str = "commercial_allowed_check_terms",
        export_params: dict[str, Any] | None = None,
        root: Path = Path("."),
        batch_id: str | None = None,
        spec_dir: Path | None = None,
    ) -> AdapterResult:
        tool_key = tool.strip().lower()
        if tool_key not in SUPPORTED_3D_TOOLS:
            raise ValueError(
                f"Unsupported 3D tool {tool!r}. Expected one of: {', '.join(SUPPORTED_3D_TOOLS)}"
            )
        if not glb_path.exists():
            raise FileNotFoundError(f"3D asset file not found: {glb_path}")

        # Mandatory gate BEFORE creating any directories or copying any files
        gate = verify_parent_2d_gate(parent_2d)

        harness_ref = f"{spec['id']}@{spec['version']}"
        anchors = resolve_style_anchors(spec, spec_dir=spec_dir)

        asset_dir = root.resolve() / "assets" / asset_type / asset_id
        export_dir = asset_dir / "export"
        export_dir.mkdir(parents=True, exist_ok=True)
        dest = export_dir / glb_path.name
        shutil.copy2(glb_path, dest)
        digest = sha256_file(dest)

        provenance: dict[str, Any] = {
            "schema_version": "1.0",
            "asset_id": asset_id,
            "asset_type": asset_type,
            "harness_ref": harness_ref,
            "parent_asset_id": gate["parent_asset_id"],
            "source_stage": "3d_generated",
            "generator": {
                "tool": tool_key,
                "model": f"{tool_key}-3d-export",
                "parent_2d_verdict_id": gate["parent_verdict_id"],
                "parent_2d_gate_basis": gate["gate_basis"],
                "export_params": dict(export_params or {}),
                "loras": [],
                "reference_hashes": [
                    {"ref_id": a.ref_id, "sha256": a.sha256} for a in anchors
                ],
                "batch_id": batch_id,
                "attempt_index": 1,
                "rework_adjustments": [],
            },
            "generated_at": utc_now_iso(),
            "file_sha256": digest,
            "license": {
                "status": license_status,
                "basis": f"{tool_key} 3D export bridged after verified 2D pre-gate",
                "attribution_required": False,
                "notes": "请核对当前 3D 工具订阅档位/开源模型许可证的商用授权条款，并保留前置 2D 资产溯源。",
            },
            "content_credentials": {
                "c2pa_present": False,
                "implicit_label_status": "pending",
                "notes": "GLB/3D 资产交付前需记录隐式来源标识并完成最终引擎校验。",
            },
        }

        errors = validate_provenance(provenance)
        if errors:
            raise ValueError("3D provenance failed schema validation:\n" + "\n".join(errors))

        prov_path = asset_dir / "provenance.json"
        prov_path.write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        compiled = CompiledPrompt(
            tool=tool_key,
            harness_ref=harness_ref,
            asset_type=asset_type,
            subject=f"3D asset bridged from {gate['parent_asset_id']}",
            positive_prompt="",
            negative_prompt="",
            parameters={
                "parent_asset_id": gate["parent_asset_id"],
                "parent_2d_gate_basis": gate["gate_basis"],
                "export_params": dict(export_params or {}),
            },
            anchor_references=anchors,
        )
        return AdapterResult(
            asset_id=asset_id,
            asset_type=asset_type,
            asset_dir=asset_dir,
            output_path=dest,
            provenance_path=prov_path,
            provenance=provenance,
            compiled=compiled,
        )
