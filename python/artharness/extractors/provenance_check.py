from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..schemas import validate_provenance
from .base import BaseExtractor, ExtractorContext, ExtractorResult

_INVALID_LICENSE_STATUSES = {"", "unknown", "observation_only"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class ProvenanceCheckExtractor(BaseExtractor):
    name = "provenance_check"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        prov_path: Path | None = None
        if ctx.asset_dir is not None and (ctx.asset_dir / "provenance.json").exists():
            prov_path = ctx.asset_dir / "provenance.json"
        elif (ctx.asset_path.parent / "provenance.json").exists():
            prov_path = ctx.asset_path.parent / "provenance.json"

        if prov_path is None:
            return ExtractorResult(
                metrics={
                    "has_license_status": False,
                    "license_status": None,
                    "harness_ref_matches": False,
                    "file_sha256_matches": False,
                },
                evidence={"provenance_found": False},
            )

        try:
            payload = json.loads(prov_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return ExtractorResult(error=f"provenance_parse_error:{exc}")

        schema_errors = validate_provenance(payload)
        lic_status = str(payload.get("license", {}).get("status", "")).strip()
        has_lic = bool(lic_status) and lic_status not in _INVALID_LICENSE_STATUSES

        expected_ref = f"{ctx.spec.get('id', '')}@{ctx.spec.get('version', '')}"
        ref_matches = payload.get("harness_ref") == expected_ref

        sha_matches = False
        actual_sha = None
        if ctx.asset_path.exists():
            actual_sha = _sha256_file(ctx.asset_path)
            sha_matches = payload.get("file_sha256") == actual_sha

        metrics = {
            "has_license_status": has_lic and len(schema_errors) == 0,
            "license_status": lic_status or None,
            "harness_ref_matches": ref_matches,
            "file_sha256_matches": sha_matches,
        }
        evidence = {
            "provenance_found": True,
            "provenance_path": str(prov_path),
            "schema_errors": schema_errors,
            "expected_harness_ref": expected_ref,
            "actual_harness_ref": payload.get("harness_ref"),
            "actual_file_sha256": actual_sha,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
