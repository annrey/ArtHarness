from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..schemas import validate_vlm_review
from .base import BaseExtractor, ExtractorContext, ExtractorResult

REVIEW_FILENAME = "vlm_review.json"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class VlmRubricExtractor(BaseExtractor):
    """Deterministic reader for agent-authored, hash-bound visual rubric reviews.

    Visual VLM inspection is performed by the multimodal Gate Auditor agent
    (following `.agents/skills/art-review/SKILL.md`), which writes `vlm_review.json`
    bound to the exact `asset_sha256` and `harness_ref`. This extractor verifies
    integrity and Fails-Closed (`untested`) whenever evidence is missing or stale.
    """

    name = "vlm_rubric"
    supported_modality = "2d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if ctx.offline:
            return ExtractorResult(untested_reason="offline_mode", evidence={"offline": True})

        if ctx.vlm_caller is not None:
            try:
                first = ctx.vlm_caller(ctx.asset_path, ctx.spec, ctx.contract)
                second = ctx.vlm_caller(ctx.asset_path, ctx.spec, ctx.contract)
                v1, v2 = int(first.get("must_not_violations", 0)), int(second.get("must_not_violations", 0))
                reasons = list(dict.fromkeys(list(first.get("reasons", [])) + list(second.get("reasons", []))))
                overrides: dict[str, str] = {}
                disagreed = (v1 == 0) != (v2 == 0)
                if disagreed:
                    overrides["must_not_violations"] = "warn"
                violations = max(v1, v2)
                return ExtractorResult(
                    metrics={"must_not_violations": violations},
                    evidence={
                        "source": "injected_vlm_caller",
                        "votes": [v1, v2],
                        "vote_disagreement": disagreed,
                        "reasons": reasons,
                    },
                    status_overrides=overrides,
                )
            except Exception as exc:
                return ExtractorResult(untested_reason=f"vlm_caller_error: {exc}", evidence={"error": str(exc)})

        review_path = (
            ctx.asset_dir / REVIEW_FILENAME
            if ctx.asset_dir is not None
            else ctx.asset_path.parent / REVIEW_FILENAME
        )
        if not review_path.exists():
            return ExtractorResult(
                untested_reason="vlm_review_missing: run art-review skill to write vlm_review.json",
                evidence={"expected_review_path": str(review_path)},
            )

        try:
            review = json.loads(review_path.read_text(encoding="utf-8"))
            if not isinstance(review, dict):
                raise ValueError("vlm_review.json must be a JSON object")
        except Exception as exc:
            return ExtractorResult(
                untested_reason=f"vlm_review_invalid: {exc}",
                evidence={"review_path": str(review_path)},
            )

        schema_errors = validate_vlm_review(review)
        if schema_errors:
            return ExtractorResult(
                untested_reason=f"vlm_review_schema_invalid: {schema_errors[0]}",
                evidence={"review_path": str(review_path), "schema_errors": schema_errors},
            )

        expected_sha = _sha256_file(ctx.asset_path)
        recorded_sha = str(review.get("asset_sha256", "")).strip()
        if recorded_sha != expected_sha:
            return ExtractorResult(
                untested_reason="vlm_review_stale_sha256: asset changed after review",
                evidence={
                    "expected_sha256": expected_sha,
                    "recorded_sha256": recorded_sha,
                },
            )

        expected_ref = f"{ctx.spec.get('id', '')}@{ctx.spec.get('version', '')}"
        recorded_ref = str(review.get("harness_ref", "")).strip()
        if recorded_ref and recorded_ref != expected_ref:
            return ExtractorResult(
                untested_reason="vlm_review_stale_harness_ref: spec version mismatch",
                evidence={
                    "expected_harness_ref": expected_ref,
                    "recorded_harness_ref": recorded_ref,
                },
            )

        if "must_not_violations" not in review:
            return ExtractorResult(
                untested_reason="vlm_review_missing_violations_field",
                evidence={"review_path": str(review_path)},
            )

        violations = int(review["must_not_violations"])
        reasons = [str(r) for r in review.get("reasons", [])]
        metrics: dict[str, Any] = {"must_not_violations": violations}
        if isinstance(review.get("overall_style_score"), (int, float)):
            metrics["overall_style_score"] = round(float(review["overall_style_score"]), 2)
        return ExtractorResult(
            metrics=metrics,
            evidence={
                "source": "agent_vlm_review",
                "review_path": str(review_path),
                "reviewer_agent": str(review.get("reviewer_agent", "gate-auditor")),
                "asset_sha256": expected_sha,
                "must_not_violations": violations,
                "reasons": reasons,
                "dimensions": review.get("dimensions", {}),
                "rework_actions": [str(a) for a in review.get("rework_actions", [])],
                "pass": bool(review.get("pass", violations == 0)),
            },
        )
