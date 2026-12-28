from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .base import BaseExtractor, ExtractorContext, ExtractorResult

RUBRIC_PROMPT_VERSION = "v1.1"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OPENAI_VLM_MODEL = "gpt-4o-mini"


def _resolve_style_anchor_paths(
    spec: dict[str, Any], spec_dir: Path | None, limit: int = 3
) -> list[Path]:
    """Resolve ONLY usage=='style_anchor' images (strictly excludes observation_only)."""
    refs = spec.get("style_dna", {}).get("references", [])
    anchors = [r for r in refs if r.get("usage") == "style_anchor"]
    if not anchors:
        return []

    search_bases: list[Path] = []
    if spec_dir is not None:
        search_bases.append(spec_dir)
        search_bases.append(spec_dir.parent)
        if len(spec_dir.parents) >= 2:
            search_bases.append(spec_dir.parents[1])
    search_bases.append(Path.cwd())

    resolved: list[Path] = []
    for ref in anchors:
        raw_path = Path(ref["path"])
        if raw_path.is_absolute() and raw_path.exists():
            resolved.append(raw_path)
        else:
            for base in search_bases:
                candidate = base / raw_path
                if candidate.exists():
                    resolved.append(candidate.resolve())
                    break
        if len(resolved) >= limit:
            break
    return resolved


def _mime_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return "image/jpeg"


def _build_prompt(spec: dict[str, Any], anchor_count: int = 0) -> str:
    dna = spec.get("style_dna", {})
    directives = dna.get("directives", {})
    must_list = "\n".join(f"- {item}" for item in directives.get("must", []))
    must_not_list = "\n".join(f"- {item}" for item in directives.get("must_not", []))
    anchor_note = (
        f"\n{anchor_count} approved style_anchor reference image(s) are attached BEFORE the candidate image. "
        "Compare brushwork, silhouette clarity, and rendering style against the anchors as well as the rules.\n"
        if anchor_count > 0
        else "\n"
    )
    return (
        "You are an objective game art style gatekeeper."
        f"{anchor_note}"
        f"Style positive DNA: {dna.get('positive_description', '')}\n"
        f"Style negative DNA: {dna.get('negative_description', '')}\n"
        f"MUST:\n{must_list}\n"
        f"MUST_NOT:\n{must_not_list}\n"
        "Respond strictly with JSON: "
        '{"must_not_violations": <int>, "reasons": [<string>], "pass": <bool>}.'
    )


def _build_gemini_vlm_payload(
    asset_path: Path, spec: dict[str, Any], anchor_paths: list[Path]
) -> dict[str, Any]:
    parts: list[dict[str, Any]] = [{"text": _build_prompt(spec, anchor_count=len(anchor_paths))}]
    for ap in anchor_paths:
        if ap.exists():
            parts.append({"text": f"[STYLE_ANCHOR: {ap.name}]"})
            parts.append(
                {
                    "inline_data": {
                        "mime_type": _mime_for(ap),
                        "data": base64.b64encode(ap.read_bytes()).decode("ascii"),
                    }
                }
            )
    parts.append({"text": f"[CANDIDATE: {asset_path.name}]"})
    parts.append(
        {
            "inline_data": {
                "mime_type": _mime_for(asset_path),
                "data": base64.b64encode(asset_path.read_bytes()).decode("ascii"),
            }
        }
    )
    return {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }


def _build_openai_vlm_payload(
    asset_path: Path, spec: dict[str, Any], anchor_paths: list[Path], model: str
) -> dict[str, Any]:
    content: list[dict[str, Any]] = [
        {"type": "text", "text": _build_prompt(spec, anchor_count=len(anchor_paths))}
    ]
    for ap in anchor_paths:
        if ap.exists():
            b64 = base64.b64encode(ap.read_bytes()).decode("ascii")
            content.append({"type": "text", "text": f"[STYLE_ANCHOR: {ap.name}]"})
            content.append(
                {"type": "image_url", "image_url": {"url": f"data:{_mime_for(ap)};base64,{b64}"}}
            )
    cand_b64 = base64.b64encode(asset_path.read_bytes()).decode("ascii")
    content.append({"type": "text", "text": f"[CANDIDATE: {asset_path.name}]"})
    content.append(
        {"type": "image_url", "image_url": {"url": f"data:{_mime_for(asset_path)};base64,{cand_b64}"}}
    )
    return {
        "model": model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": content}],
    }


def _call_gemini(
    asset_path: Path, spec: dict[str, Any], api_key: str, anchor_paths: list[Path]
) -> dict[str, Any]:
    model = os.environ.get("ARTHARNESS_VLM_MODEL", DEFAULT_GEMINI_MODEL)
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )
    payload = _build_gemini_vlm_payload(asset_path, spec, anchor_paths)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text)
    parsed["vlm_model"] = model
    return parsed


def _call_openai_compat(
    asset_path: Path,
    spec: dict[str, Any],
    base_url: str,
    api_key: str,
    anchor_paths: list[Path],
) -> dict[str, Any]:
    model = os.environ.get("ARTHARNESS_VLM_MODEL", DEFAULT_OPENAI_VLM_MODEL)
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = _build_openai_vlm_payload(asset_path, spec, anchor_paths, model)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["choices"][0]["message"]["content"]
    parsed = json.loads(text)
    parsed["vlm_model"] = model
    return parsed


class VlmRubricExtractor(BaseExtractor):
    name = "vlm_rubric"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if ctx.offline:
            return ExtractorResult(untested_reason="offline_mode")
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        openai_base_url = os.environ.get("ARTHARNESS_VLM_BASE_URL", "").strip()
        api_key = (
            os.environ.get("ARTHARNESS_VLM_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or ""
        )
        if ctx.vlm_caller is None and not api_key and not openai_base_url:
            return ExtractorResult(untested_reason="vlm_credentials_missing")

        anchor_paths = _resolve_style_anchor_paths(ctx.spec, ctx.spec_dir, limit=3)
        votes = 3
        vote_results: list[dict[str, Any]] = []
        prompt = _build_prompt(ctx.spec, anchor_count=len(anchor_paths))
        try:
            for idx in range(votes):
                if ctx.vlm_caller is not None:
                    res = ctx.vlm_caller(
                        ctx.asset_path,
                        ctx.spec,
                        {
                            "vote_index": idx,
                            "temperature": 0.0,
                            "prompt_version": RUBRIC_PROMPT_VERSION,
                            "prompt": prompt,
                            "anchor_paths": [str(p) for p in anchor_paths],
                        },
                    )
                elif openai_base_url:
                    res = _call_openai_compat(
                        ctx.asset_path, ctx.spec, openai_base_url, api_key, anchor_paths
                    )
                else:
                    res = _call_gemini(ctx.asset_path, ctx.spec, api_key, anchor_paths)
                vote_results.append(res)
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, OSError) as exc:
            return ExtractorResult(error=f"vlm_call_failed:{exc}")

        violation_flags = [int(r.get("must_not_violations", 0)) > 0 for r in vote_results]
        violation_counts = [int(r.get("must_not_violations", 0)) for r in vote_results]
        disagreement = len(set(violation_flags)) > 1
        majority_violated = sum(violation_flags) > (votes / 2)
        final_violations = max(violation_counts) if majority_violated else 0

        reasons: list[str] = []
        for r in vote_results:
            for reason in r.get("reasons", []):
                if reason not in reasons:
                    reasons.append(str(reason))

        model_name = str(
            vote_results[0].get(
                "vlm_model",
                os.environ.get(
                    "ARTHARNESS_VLM_MODEL",
                    DEFAULT_OPENAI_VLM_MODEL if openai_base_url else DEFAULT_GEMINI_MODEL,
                ),
            )
        )

        status_overrides: dict[str, str] = {}
        if disagreement:
            # Per planning guide §11.3: downgrade unstable split votes to warn
            status_overrides["must_not_violations"] = "warn"

        metrics = {
            "must_not_violations": final_violations,
        }
        evidence = {
            "vlm_model": model_name,
            "vlm_provider": "custom" if ctx.vlm_caller else ("openai_compat" if openai_base_url else "gemini"),
            "rubric_prompt_version": RUBRIC_PROMPT_VERSION,
            "temperature": 0.0,
            "anchor_count": len(anchor_paths),
            "anchor_paths": [str(p) for p in anchor_paths],
            "votes": votes,
            "vote_counts": violation_counts,
            "vote_disagreement": disagreement,
            "reasons": reasons,
        }
        return ExtractorResult(
            metrics=metrics,
            evidence=evidence,
            status_overrides=status_overrides,
        )
