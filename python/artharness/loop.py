from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from .adapters import ComfyUiAdapter, GeminiImageAdapter
from .engine import evaluate_asset, load_spec
from .extractors.base import VlmCaller


def run_generation_loop(
    spec_path: Path,
    *,
    tool: str,
    asset_type: str,
    asset_id_prefix: str,
    subject: str,
    max_attempts: int = 3,
    seed: int | None = None,
    offline: bool = True,
    root: Path = Path("."),
    batch_id: str | None = None,
    stop_on_warn: bool = True,
    comfyui_url: str = "http://127.0.0.1:8188",
    license_status: str = "commercial_allowed_check_terms",
    adapter: ComfyUiAdapter | GeminiImageAdapter | None = None,
    vlm_caller: VlmCaller | None = None,
) -> dict[str, Any]:
    """Run generate -> check -> rework_ticket -> regenerate loop without mutating prior verdicts."""
    tool_key = tool.strip().lower()
    if tool_key not in ("comfyui", "gemini"):
        raise ValueError(
            f"Automated loop supports 'comfyui' or 'gemini', got {tool!r}. "
            "Use 'compile-prompt' + 'ingest-midjourney' for Midjourney."
        )
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    spec = load_spec(spec_path)
    harness_ref = f"{spec['id']}@{spec['version']}"
    resolved_batch_id = batch_id or f"batch-{uuid.uuid4().hex[:8]}"

    if adapter is None:
        if tool_key == "comfyui":
            adapter = ComfyUiAdapter(base_url=comfyui_url)
        else:
            adapter = GeminiImageAdapter()

    cache_dir = root.resolve() / ".artharness" / "cache"
    attempts: list[dict[str, Any]] = []
    prev_asset_id: str | None = None
    rework_adjustments: list[str] = []
    final_status = "untested"
    final_asset_id = asset_id_prefix

    stop_reason = "max_attempts_reached"
    for attempt_idx in range(1, max_attempts + 1):
        asset_id = (
            f"{asset_id_prefix}_a{attempt_idx}" if max_attempts > 1 else asset_id_prefix
        )
        attempt_seed = (seed + attempt_idx - 1) if seed is not None else None

        gen_res = adapter.generate(
            spec,
            asset_type=asset_type,
            asset_id=asset_id,
            subject=subject,
            root=root,
            seed=attempt_seed,
            rework_adjustments=rework_adjustments or None,
            parent_asset_id=prev_asset_id,
            batch_id=resolved_batch_id,
            attempt_index=attempt_idx,
            spec_dir=spec_path.parent,
            license_status=license_status,
        )

        verdict = evaluate_asset(
            gen_res.output_path,
            spec,
            asset_type=asset_type,
            asset_id=asset_id,
            asset_dir=gen_res.asset_dir,
            spec_dir=spec_path.parent,
            offline=offline,
            artifacts_dir=gen_res.asset_dir / "renders",
            cache_dir=cache_dir,
            vlm_caller=vlm_caller,
        )
        vrd_path = gen_res.asset_dir / "verdict.json"
        vrd_path.write_text(
            json.dumps(verdict, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        status = verdict["overall_status"]
        final_status = status
        final_asset_id = asset_id
        ticket = verdict.get("rework_ticket")
        failed_rules = list(ticket.get("failed_rules", [])) if ticket else []
        prompt_adjustments = list(ticket.get("prompt_adjustments", [])) if ticket else []
        next_adjustments: list[str] = []
        if ticket:
            next_adjustments = list(
                prompt_adjustments or ticket.get("suggestions") or []
            )

        attempts.append(
            {
                "attempt_index": attempt_idx,
                "asset_id": asset_id,
                "parent_asset_id": prev_asset_id,
                "overall_status": status,
                "output_path": str(gen_res.output_path),
                "provenance_path": str(gen_res.provenance_path),
                "verdict_path": str(vrd_path),
                "rework_adjustments_used": list(rework_adjustments),
                "failed_rules": failed_rules,
            }
        )

        if status == "pass":
            stop_reason = "passed"
            break
        if stop_on_warn and status == "warn":
            stop_reason = "warn_accepted"
            break
        if not failed_rules and not prompt_adjustments:
            # Fail-Closed preserved: final_status remains 'untested', but avoid useless retries
            stop_reason = "no_actionable_failures"
            break

        prev_asset_id = asset_id
        rework_adjustments = next_adjustments

    first_pass_succeeded = bool(attempts) and attempts[0]["overall_status"] == "pass"
    return {
        "batch_id": resolved_batch_id,
        "tool": tool_key,
        "asset_type": asset_type,
        "harness_ref": harness_ref,
        "max_attempts": max_attempts,
        "attempts": attempts,
        "attempt_count": len(attempts),
        "first_pass_succeeded": first_pass_succeeded,
        "stop_reason": stop_reason,
        "final_status": final_status,
        "final_asset_id": final_asset_id,
    }
