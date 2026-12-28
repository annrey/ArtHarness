from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .base import CompiledPrompt, resolve_style_anchors

SUPPORTED_TOOLS = ("comfyui", "gemini", "midjourney")


def _repo_root() -> Path:
    # python/artharness/adapters/compiler.py -> repo root
    return Path(__file__).resolve().parents[3]


def _resolve_workflow_template(
    template_rel: str, spec_dir: Path | None
) -> dict[str, Any]:
    raw = Path(template_rel)
    candidates: list[Path] = []
    if raw.is_absolute():
        candidates.append(raw)
    if spec_dir is not None:
        candidates.append(spec_dir.parent / raw)
        candidates.append(spec_dir / raw)
    candidates.append(_repo_root() / "harness" / raw)
    candidates.append(Path.cwd() / "harness" / raw)
    candidates.append(Path.cwd() / raw)

    for candidate in candidates:
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"ComfyUI workflow template not found: {template_rel!r}"
    )


def _replace_placeholders(node: Any, replacements: dict[str, Any]) -> Any:
    if isinstance(node, str):
        if node in replacements:
            return replacements[node]
        result = node
        for key, val in replacements.items():
            if key in result:
                result = result.replace(key, str(val))
        return result
    if isinstance(node, list):
        return [_replace_placeholders(item, replacements) for item in node]
    if isinstance(node, dict):
        return {k: _replace_placeholders(v, replacements) for k, v in node.items()}
    return node


def _build_palette_text(spec: dict[str, Any]) -> str:
    swatches = spec.get("style_dna", {}).get("palette", {}).get("swatches", [])
    return ", ".join(f"{s['name']} ({s['hex']})" for s in swatches)


def _infer_aspect_ratio(contract: dict[str, Any], default: str = "1:1") -> str:
    res = contract.get("resolution_px")
    if isinstance(res, list) and len(res) == 2 and res[0] > 0 and res[1] > 0:
        w, h = int(res[0]), int(res[1])
        g = math.gcd(w, h)
        return f"{w // g}:{h // g}"
    return default


def compile_prompt(
    spec: dict[str, Any],
    *,
    tool: str,
    asset_type: str,
    subject: str,
    seed: int | None = None,
    rework_adjustments: list[str] | None = None,
    spec_dir: Path | None = None,
) -> CompiledPrompt:
    tool_key = tool.strip().lower()
    if tool_key not in SUPPORTED_TOOLS:
        raise ValueError(
            f"Unsupported tool {tool!r}. Expected one of: {', '.join(SUPPORTED_TOOLS)}"
        )

    dna = spec.get("style_dna", {})
    directives = dna.get("directives", {})
    must_items: list[str] = list(directives.get("must", []))
    must_not_items: list[str] = list(directives.get("must_not", []))
    prefer_items: list[str] = list(directives.get("prefer", []))
    shape = dna.get("shape_language", {})
    contract = spec.get("asset_contracts", {}).get(asset_type, {})
    profile = spec.get("generation_profiles", {}).get(tool_key, {})
    adjustments = [a.strip() for a in (rework_adjustments or []) if a.strip()]

    harness_ref = f"{spec['id']}@{spec['version']}"
    palette_text = _build_palette_text(spec)
    anchors = resolve_style_anchors(spec, spec_dir=spec_dir)

    contract_notes: list[str] = []
    res = contract.get("resolution_px")
    if isinstance(res, list) and len(res) == 2:
        contract_notes.append(f"exact resolution {res[0]}x{res[1]} px")
    if contract.get("alpha_required"):
        contract_notes.append("clean transparent background with alpha channel")

    positive_parts: list[str] = []
    if profile.get("prompt_prefix"):
        positive_parts.append(str(profile["prompt_prefix"]).strip())
    positive_parts.append(f"subject: {subject.strip()}")
    if palette_text:
        positive_parts.append(f"palette: {palette_text}")
    if shape.get("silhouette"):
        positive_parts.append(str(shape["silhouette"]).strip())
    if contract_notes:
        positive_parts.append(", ".join(contract_notes))
    if prefer_items:
        positive_parts.append("prefer: " + "; ".join(prefer_items))
    if adjustments:
        positive_parts.append("rework fixes: " + "; ".join(adjustments))

    positive_prompt = ", ".join(p for p in positive_parts if p)

    negative_parts: list[str] = []
    if profile.get("negative_prompt"):
        negative_parts.append(str(profile["negative_prompt"]).strip())
    if must_not_items:
        negative_parts.extend(must_not_items)
    if dna.get("negative_description"):
        negative_parts.append(str(dna["negative_description"]).strip())
    negative_prompt = ", ".join(p for p in negative_parts if p)

    if tool_key == "comfyui":
        width, height = (1024, 1024)
        if isinstance(res, list) and len(res) == 2:
            width, height = int(res[0]), int(res[1])
        chosen_seed = int(seed) if seed is not None else 42
        cfg = float(profile.get("cfg", 6.5))
        checkpoint = str(profile.get("checkpoint", "sdxl_base.safetensors"))
        loras = list(profile.get("loras", []))
        primary_lora = loras[0] if loras else {"name": "none", "weight": 0.0}

        template_path = str(
            profile.get("workflow_template", "adapters/comfyui/concept_2d_v1.json")
        )
        template = _resolve_workflow_template(template_path, spec_dir=spec_dir)
        workflow = _replace_placeholders(
            template,
            {
                "__CHECKPOINT__": checkpoint,
                "__PROMPT__": positive_prompt,
                "__NEGATIVE_PROMPT__": negative_prompt,
                "__SEED__": chosen_seed,
                "__CFG__": cfg,
                "__WIDTH__": width,
                "__HEIGHT__": height,
                "__LORA_NAME__": primary_lora.get("name", "none"),
                "__LORA_WEIGHT__": float(primary_lora.get("weight", 0.0)),
                "__FILENAME_PREFIX__": f"{spec['id']}_{asset_type}",
            },
        )
        parameters: dict[str, Any] = {
            "width": width,
            "height": height,
            "seed": chosen_seed,
            "cfg": cfg,
            "checkpoint": checkpoint,
            "loras": loras,
            "ip_adapter_weight": profile.get("ip_adapter_weight"),
            "anchor_paths": [a.path for a in anchors],
            "workflow_template": template_path,
        }
        return CompiledPrompt(
            tool="comfyui",
            harness_ref=harness_ref,
            asset_type=asset_type,
            subject=subject.strip(),
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            parameters=parameters,
            workflow=workflow,
            anchor_references=anchors,
            rework_adjustments=adjustments,
        )

    if tool_key == "gemini":
        sys_template = str(
            profile.get(
                "system_instruction_template",
                "遵循项目《{name}》风格基因，严格遵守 must 与 must_not 列表。",
            )
        )
        sys_header = sys_template.format(name=spec.get("name", spec["id"]))
        must_lines = "\n".join(f"- {m}" for m in must_items) or "- (none)"
        must_not_lines = "\n".join(f"- {m}" for m in must_not_items) or "- (none)"
        system_instruction = (
            f"{sys_header}\n"
            f"Style DNA: {str(dna.get('positive_description', '')).strip()}\n"
            f"Palette (CIE Lab): {palette_text}\n"
            f"MUST:\n{must_lines}\n"
            f"MUST_NOT:\n{must_not_lines}"
        )
        aspect_ratio = _infer_aspect_ratio(
            contract, default=str(profile.get("aspect_ratio_default", "1:1"))
        )
        include_anchors = bool(profile.get("include_anchor_refs", True))
        used_anchors = anchors if include_anchors else []
        parameters = {
            "aspect_ratio": aspect_ratio,
            "include_anchor_refs": include_anchors,
            "anchor_count": len(used_anchors),
        }
        return CompiledPrompt(
            tool="gemini",
            harness_ref=harness_ref,
            asset_type=asset_type,
            subject=subject.strip(),
            positive_prompt=positive_prompt,
            negative_prompt=negative_prompt,
            system_instruction=system_instruction,
            parameters=parameters,
            anchor_references=used_anchors,
            rework_adjustments=adjustments,
        )

    # Midjourney (manual bridge — NO scraping or unofficial automation)
    aspect_ratio = _infer_aspect_ratio(contract, default="1:1")
    mj_template = str(
        profile.get(
            "prompt_template",
            "{subject}, {positive_keywords} --no {negative_keywords}",
        )
    )
    pos_keywords = ", ".join(
        p
        for p in [
            str(dna.get("positive_description", "")).strip().replace("\n", " "),
            f"palette: {palette_text}" if palette_text else "",
            ", ".join(contract_notes),
            "; ".join(adjustments),
        ]
        if p
    )
    neg_keywords = ", ".join(must_not_items) or "photorealistic, neon glow"
    mj_prompt = mj_template.format(
        subject=subject.strip(),
        positive_keywords=pos_keywords,
        negative_keywords=neg_keywords,
    )
    if "--ar " not in mj_prompt:
        mj_prompt = f"{mj_prompt} --ar {aspect_ratio}"

    sref_notes = str(
        profile.get("sref_notes", "请使用本规范 style_anchor 参考图生成 --sref 参数")
    )
    style_weight = profile.get("style_weight", "medium")
    manual_cmd = (
        f'artharness ingest-midjourney <exported.png> '
        f'--spec harness/styles/{spec["id"]}.yaml '
        f'--type {asset_type} --asset-id <asset_id> '
        f'--prompt "{subject.strip()}" --sref "<sref_url_or_code>" --check --offline'
    )
    manual_instructions = (
        f"Midjourney 无官方开放 API，请将下方提示词复制到官方客户端生成（{sref_notes}，style_weight={style_weight}）。\n"
        f"导出图片后执行以下命令入库并触发校验：\n{manual_cmd}"
    )
    parameters = {
        "aspect_ratio": aspect_ratio,
        "style_weight": style_weight,
        "sref_notes": sref_notes,
        "manual_ingest_required": True,
        "manual_ingest_command": manual_cmd,
    }
    return CompiledPrompt(
        tool="midjourney",
        harness_ref=harness_ref,
        asset_type=asset_type,
        subject=subject.strip(),
        positive_prompt=mj_prompt,
        negative_prompt=neg_keywords,
        parameters=parameters,
        anchor_references=anchors,
        manual_instructions=manual_instructions,
        rework_adjustments=adjustments,
    )


def format_compiled_prompt_text(compiled: CompiledPrompt) -> str:
    lines = [
        f"# Compiled Prompt ({compiled.tool}) — {compiled.harness_ref} / {compiled.asset_type}",
        f"- Subject: {compiled.subject}",
        "",
        "## Positive Prompt",
        compiled.positive_prompt,
        "",
        "## Negative Prompt",
        compiled.negative_prompt or "(none)",
    ]
    if compiled.system_instruction:
        lines.extend(["", "## System Instruction", compiled.system_instruction])
    if compiled.rework_adjustments:
        lines.extend(["", "## Rework Adjustments"])
        lines.extend(f"- {item}" for item in compiled.rework_adjustments)
    if compiled.anchor_references:
        lines.extend(["", "## Style Anchors"])
        lines.extend(
            f"- {a.ref_id}: {a.path} (sha256:{a.sha256[:12]}...)"
            for a in compiled.anchor_references
        )
    if compiled.manual_instructions:
        lines.extend(["", "## Manual Ingest Instructions", compiled.manual_instructions])
    return "\n".join(lines)
