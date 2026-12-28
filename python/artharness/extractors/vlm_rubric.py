from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .base import BaseExtractor, ExtractorContext, ExtractorResult

RUBRIC_PROMPT_VERSION = "v1.0"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def _build_prompt(spec: dict[str, Any]) -> str:
    dna = spec.get("style_dna", {})
    directives = dna.get("directives", {})
    must_list = "\n".join(f"- {item}" for item in directives.get("must", []))
    must_not_list = "\n".join(f"- {item}" for item in directives.get("must_not", []))
    return (
        "You are an objective game art style gatekeeper.\n"
        f"Style positive DNA: {dna.get('positive_description', '')}\n"
        f"Style negative DNA: {dna.get('negative_description', '')}\n"
        f"MUST:\n{must_list}\n"
        f"MUST_NOT:\n{must_not_list}\n"
        "Respond strictly with JSON: "
        '{"must_not_violations": <int>, "reasons": [<string>], "pass": <bool>}.'
    )


def _call_gemini(asset_path: Path, spec: dict[str, Any], api_key: str) -> dict[str, Any]:
    model = os.environ.get("ARTHARNESS_VLM_MODEL", DEFAULT_GEMINI_MODEL)
    img_b64 = base64.b64encode(asset_path.read_bytes()).decode("ascii")
    mime = "image/png" if asset_path.suffix.lower() == ".png" else "image/jpeg"
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": _build_prompt(spec)},
                    {"inline_data": {"mime_type": mime, "data": img_b64}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }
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


class VlmRubricExtractor(BaseExtractor):
    name = "vlm_rubric"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if ctx.offline:
            return ExtractorResult(untested_reason="offline_mode")
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        api_key = os.environ.get("ARTHARNESS_VLM_API_KEY") or os.environ.get(
            "GEMINI_API_KEY"
        )
        if ctx.vlm_caller is None and not api_key:
            return ExtractorResult(untested_reason="vlm_credentials_missing")

        votes = 3
        vote_results: list[dict[str, Any]] = []
        prompt = _build_prompt(ctx.spec)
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
                        },
                    )
                else:
                    res = _call_gemini(ctx.asset_path, ctx.spec, api_key or "")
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
                "vlm_model", os.environ.get("ARTHARNESS_VLM_MODEL", DEFAULT_GEMINI_MODEL)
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
            "rubric_prompt_version": RUBRIC_PROMPT_VERSION,
            "temperature": 0.0,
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
