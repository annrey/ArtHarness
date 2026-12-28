"""ArtHarness P4 Unreal Engine Data Validation template.

Can be used in two modes:
1. Inside Unreal Engine 5 Editor Python plugin (`try: import unreal`):
   registers `ArtHarnessAssetValidator` (EditorValidatorBase).
2. Standalone Python (CI / pre-import check):
   call `validate_asset_metadata(asset_path, strict=True)`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

INVALID_LICENSES = {"", "unknown", "observation_only"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_meta_dir(asset_path: Path) -> tuple[Path, Path | None]:
    if asset_path.is_dir():
        export_dir = asset_path / "export"
        if export_dir.exists():
            files = sorted(p for p in export_dir.iterdir() if p.is_file())
            return asset_path, (files[0] if files else None)
        files = sorted(
            p
            for p in asset_path.iterdir()
            if p.is_file()
            and p.name not in ("provenance.json", "verdict.json", "delivery_receipt.json")
            and not p.name.endswith(".c2pa.json")
        )
        return asset_path, (files[0] if files else None)

    parent = asset_path.parent
    if (parent / "verdict.json").exists() or (parent / "provenance.json").exists():
        return parent, asset_path
    if parent.name == "export" and (
        (parent.parent / "verdict.json").exists() or (parent.parent / "provenance.json").exists()
    ):
        return parent.parent, asset_path
    return parent, asset_path


def validate_asset_metadata(asset_path: str | Path, *, strict: bool = True) -> dict[str, Any]:
    """Fail-closed validation of ArtHarness provenance.json, verdict.json, and SHA-256 hash chain."""
    target = Path(asset_path)
    meta_dir, asset_file = _resolve_meta_dir(target)
    errors: list[str] = []
    warnings: list[str] = []

    if asset_file is None or not asset_file.exists():
        errors.append(f"asset_file_not_found:{target}")
        return {"allowed": False, "meta_dir": str(meta_dir), "errors": errors, "warnings": warnings}

    prov_path = meta_dir / "provenance.json"
    vrd_path = meta_dir / "verdict.json"
    receipt_path = meta_dir / "delivery_receipt.json"

    prov: dict[str, Any] | None = None
    if not prov_path.exists():
        errors.append("missing_provenance_json")
    else:
        try:
            prov = json.loads(prov_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"provenance_parse_error:{exc}")
        else:
            lic_status = str(prov.get("license", {}).get("status", "")).strip()
            if lic_status in INVALID_LICENSES:
                errors.append(f"invalid_license_status:{lic_status or 'empty'}")
            imp_status = str(prov.get("content_credentials", {}).get("implicit_label_status", "pending"))
            if imp_status not in ("embedded", "preserved"):
                warnings.append("implicit_ai_label_pending")

    vrd: dict[str, Any] | None = None
    if not vrd_path.exists():
        errors.append("missing_verdict_json")
    else:
        try:
            vrd = json.loads(vrd_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"verdict_parse_error:{exc}")
        else:
            overall = str(vrd.get("overall_status", "untested"))
            overrides = vrd.get("human_overrides", [])
            has_exception = any(
                isinstance(ov, dict) and ov.get("decision") == "approve_exception"
                for ov in overrides
            )
            if overall == "pass":
                pass
            elif overall == "warn":
                warnings.append("verdict_status_warn")
            elif has_exception:
                warnings.append("approved_exception_override_used")
            elif strict or overall == "fail":
                errors.append(f"verdict_not_approved:{overall}")
            else:
                warnings.append(f"verdict_not_approved:{overall}")

    if prov is not None and vrd is not None:
        actual_sha = _sha256_file(asset_file)
        vrd_sha = str(vrd.get("asset_file_sha256", ""))
        prov_sha = str(prov.get("file_sha256", ""))
        receipt_ok = False
        if receipt_path.exists():
            try:
                rc = json.loads(receipt_path.read_text(encoding="utf-8"))
                receipt_ok = (
                    rc.get("delivered_sha256") == actual_sha
                    and rc.get("source_sha256") == vrd_sha
                    and rc.get("source_sha256") == prov_sha
                )
            except Exception:
                receipt_ok = False
        if not ((actual_sha == vrd_sha and actual_sha == prov_sha) or receipt_ok):
            errors.append("sha256_mismatch_with_verdict_or_provenance")

    return {
        "allowed": len(errors) == 0,
        "meta_dir": str(meta_dir),
        "asset_file": str(asset_file),
        "errors": errors,
        "warnings": warnings,
    }


try:
    import unreal  # type: ignore[import-not-found]

    @unreal.uclass()
    class ArtHarnessAssetValidator(unreal.EditorValidatorBase):
        def _can_validate_asset(self, asset: object) -> bool:
            return asset is not None

        def _validate_loaded_asset(self, asset: object) -> object:
            # Resolve source import filename if available on StaticMesh/SkeletalMesh/Texture2D
            import_data = getattr(asset, "asset_import_data", None)
            src_file = ""
            if import_data is not None and hasattr(import_data, "get_first_filename"):
                src_file = str(import_data.get_first_filename() or "")
            if not src_file:
                self.asset_warning(asset, "[ArtHarness] No source filename recorded; skipping local metadata check.")
                return unreal.DataValidationResult.NOT_VALIDATED

            res = validate_asset_metadata(src_file, strict=True)
            for msg in res["warnings"]:
                self.asset_warning(asset, f"[ArtHarness] {msg}")
            if not res["allowed"]:
                for msg in res["errors"]:
                    self.asset_fails(asset, f"[ArtHarness] {msg}")
                return unreal.DataValidationResult.INVALID
            return unreal.DataValidationResult.VALID

except ImportError:
    # Standalone Python / CI mode: only `validate_asset_metadata` is exposed.
    pass
