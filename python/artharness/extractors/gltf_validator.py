from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..gltf_utils import parse_gltf
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _run_khronos_validator(path: Path, binary: str) -> tuple[list[str], list[str]] | None:
    try:
        proc = subprocess.run(
            [binary, "-o", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception:
        return None

    output = (proc.stdout or "").strip()
    if not output:
        return None
    try:
        report = json.loads(output)
    except Exception:
        return None

    messages = report.get("issues", {}).get("messages", [])
    errors: list[str] = []
    warnings: list[str] = []
    for msg in messages:
        sev = msg.get("severity", 2)
        code = msg.get("code", "UNKNOWN")
        text = msg.get("message", "")
        formatted = f"[khronos:{code}] {text}"
        if sev == 0:
            errors.append(formatted)
        elif sev == 1:
            warnings.append(formatted)
    return errors, warnings


class GltfValidatorExtractor(BaseExtractor):
    name = "gltf_validator"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        loaded = parse_gltf(ctx.asset_path)
        errors = list(loaded.structural_errors)
        warnings = list(loaded.structural_warnings)
        backend = "builtin_gltf2_validator"

        khronos_bin = shutil.which("gltf_validator")
        if khronos_bin:
            ext_res = _run_khronos_validator(ctx.asset_path, khronos_bin)
            if ext_res is not None:
                k_errors, k_warnings = ext_res
                errors.extend(k_errors)
                warnings.extend(k_warnings)
                backend = "khronos_gltf_validator+builtin"

        error_count = len(errors)
        warning_count = len(warnings)
        metrics: dict[str, Any] = {
            "error_count": error_count,
            "warning_count": warning_count,
            "is_valid": error_count == 0,
        }
        evidence: dict[str, Any] = {
            "backend": backend,
            "format": loaded.format,
            "errors": errors,
            "warnings": warnings,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
