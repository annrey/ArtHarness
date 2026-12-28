from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ..engine import sha256_file, utc_now_iso
from ..schemas import validate_provenance
from .base import AdapterResult, CompiledPrompt, resolve_style_anchors
from .compiler import compile_prompt


class MidjourneyManualAdapter:
    """Manual bridge for Midjourney (no official public API — never scrapes or automates logins)."""

    def compile(
        self,
        spec: dict[str, Any],
        *,
        asset_type: str,
        subject: str,
        seed: int | None = None,
        rework_adjustments: list[str] | None = None,
        spec_dir: Path | None = None,
    ) -> CompiledPrompt:
        return compile_prompt(
            spec,
            tool="midjourney",
            asset_type=asset_type,
            subject=subject,
            seed=seed,
            rework_adjustments=rework_adjustments,
            spec_dir=spec_dir,
        )

    def ingest_manual(
        self,
        file_path: Path,
        *,
        spec: dict[str, Any],
        asset_type: str,
        asset_id: str,
        prompt: str,
        negative_prompt: str = "",
        seed: int | str | None = None,
        sref: str = "",
        license_status: str = "commercial_allowed_check_terms",
        root: Path = Path("."),
        parent_asset_id: str | None = None,
        batch_id: str | None = None,
        attempt_index: int = 1,
        spec_dir: Path | None = None,
        rework_adjustments: list[str] | None = None,
    ) -> AdapterResult:
        if not file_path.exists():
            raise FileNotFoundError(f"Asset file not found: {file_path}")

        compiled = compile_prompt(
            spec,
            tool="midjourney",
            asset_type=asset_type,
            subject=prompt,
            rework_adjustments=rework_adjustments,
            spec_dir=spec_dir,
        )
        anchors = resolve_style_anchors(spec, spec_dir=spec_dir)

        asset_dir = root.resolve() / "assets" / asset_type / asset_id
        export_dir = asset_dir / "export"
        export_dir.mkdir(parents=True, exist_ok=True)
        dest = export_dir / file_path.name
        shutil.copy2(file_path, dest)
        digest = sha256_file(dest)

        normalized_seed: int | str | None = seed
        if isinstance(seed, str) and not seed.strip():
            normalized_seed = None

        provenance: dict[str, Any] = {
            "schema_version": "1.0",
            "asset_id": asset_id,
            "asset_type": asset_type,
            "harness_ref": compiled.harness_ref,
            "parent_asset_id": parent_asset_id,
            "source_stage": "2d_manual_ingest",
            "generator": {
                "tool": "midjourney",
                "model": "midjourney-manual-export",
                "prompt": prompt.strip(),
                "negative_prompt": negative_prompt.strip(),
                "seed": normalized_seed,
                "sref": sref.strip() or None,
                "loras": [],
                "reference_hashes": [
                    {"ref_id": a.ref_id, "sha256": a.sha256} for a in anchors
                ],
                "batch_id": batch_id,
                "attempt_index": attempt_index,
                "rework_adjustments": list(rework_adjustments or []),
            },
            "generated_at": utc_now_iso(),
            "file_sha256": digest,
            "license": {
                "status": license_status,
                "basis": "manual Midjourney export + user-recorded provenance",
                "attribution_required": False,
                "notes": "请核对当前 Midjourney 订阅档位的商用授权与公开可见性条款。",
            },
            "content_credentials": {
                "c2pa_present": False,
                "implicit_label_status": "pending",
                "notes": "交付阶段需核验并保留或写入隐式标识。",
            },
        }
        errors = validate_provenance(provenance)
        if errors:
            raise ValueError("Midjourney provenance failed schema validation:\n" + "\n".join(errors))

        prov_path = asset_dir / "provenance.json"
        prov_path.write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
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
