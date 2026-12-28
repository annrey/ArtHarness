from __future__ import annotations

import base64
import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Callable

from ..engine import sha256_file, utc_now_iso
from ..schemas import validate_provenance
from .base import AdapterResult, CompiledPrompt
from .compiler import compile_prompt

DEFAULT_GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image-preview"
GeminiApiCaller = Callable[[CompiledPrompt, str], tuple[bytes, dict[str, Any]]]


def _build_gemini_request_payload(
    compiled: CompiledPrompt, model: str
) -> dict[str, Any]:
    """Build Gemini generateContent payload with open generation_config pass-through and aspectRatio."""
    parts: list[dict[str, Any]] = [{"text": compiled.positive_prompt}]
    for anchor in compiled.anchor_references:
        anchor_path = Path(anchor.path)
        if anchor_path.exists():
            mime = "image/png" if anchor_path.suffix.lower() == ".png" else "image/jpeg"
            parts.append(
                {
                    "inline_data": {
                        "mime_type": mime,
                        "data": base64.b64encode(anchor_path.read_bytes()).decode("ascii"),
                    }
                }
            )

    raw_gen_cfg = compiled.parameters.get("generation_config", {})
    gen_config: dict[str, Any] = dict(raw_gen_cfg) if isinstance(raw_gen_cfg, dict) else {}
    gen_config.setdefault("responseModalities", ["IMAGE", "TEXT"])

    aspect_ratio = compiled.parameters.get("aspect_ratio")
    if isinstance(aspect_ratio, str) and aspect_ratio.strip():
        image_cfg = dict(gen_config.get("imageConfig", {})) if isinstance(gen_config.get("imageConfig"), dict) else {}
        image_cfg.setdefault("aspectRatio", aspect_ratio.strip())
        gen_config["imageConfig"] = image_cfg

    return {
        "system_instruction": {"parts": [{"text": compiled.system_instruction}]},
        "contents": [{"parts": parts}],
        "generationConfig": gen_config,
    }


def _default_gemini_call(
    compiled: CompiledPrompt, model: str, api_key: str
) -> tuple[bytes, dict[str, Any]]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )
    payload = _build_gemini_request_payload(compiled, model)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    for cand in body.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                raw = base64.b64decode(inline["data"])
                return raw, {"model": model, "mime_type": inline.get("mimeType") or inline.get("mime_type")}
    raise ValueError("Gemini API response did not contain inline image bytes")


class GeminiImageAdapter:
    """Official Gemini API adapter — supports open generation_config pass-through and records provenance."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        api_caller: GeminiApiCaller | None = None,
    ) -> None:
        self.api_key = (
            api_key
            or os.environ.get("ARTHARNESS_GEMINI_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or ""
        )
        self.explicit_model = model
        self.api_caller = api_caller

    def _resolve_model(self, spec: dict[str, Any]) -> str:
        if self.explicit_model:
            return self.explicit_model
        profile_model = spec.get("generation_profiles", {}).get("gemini", {}).get("model")
        if isinstance(profile_model, str) and profile_model.strip():
            return profile_model.strip()
        return os.environ.get("ARTHARNESS_GEMINI_IMAGE_MODEL", DEFAULT_GEMINI_IMAGE_MODEL)

    def generate(
        self,
        spec: dict[str, Any],
        *,
        asset_type: str,
        asset_id: str,
        subject: str,
        root: Path = Path("."),
        seed: int | None = None,
        rework_adjustments: list[str] | None = None,
        parent_asset_id: str | None = None,
        batch_id: str | None = None,
        attempt_index: int = 1,
        spec_dir: Path | None = None,
        license_status: str = "commercial_allowed_check_terms",
    ) -> AdapterResult:
        if self.api_caller is None and not self.api_key:
            raise RuntimeError(
                "Missing Gemini API key (set GEMINI_API_KEY or ARTHARNESS_GEMINI_API_KEY)."
            )

        compiled = compile_prompt(
            spec,
            tool="gemini",
            asset_type=asset_type,
            subject=subject,
            seed=seed,
            rework_adjustments=rework_adjustments,
            spec_dir=spec_dir,
        )
        resolved_model = self._resolve_model(spec)

        if self.api_caller is not None:
            image_bytes, meta = self.api_caller(compiled, resolved_model)
        else:
            image_bytes, meta = _default_gemini_call(compiled, resolved_model, self.api_key)

        asset_dir = root.resolve() / "assets" / asset_type / asset_id
        export_dir = asset_dir / "export"
        export_dir.mkdir(parents=True, exist_ok=True)
        out_path = export_dir / f"{asset_id}.png"
        out_path.write_bytes(image_bytes)
        digest = sha256_file(out_path)

        provenance: dict[str, Any] = {
            "schema_version": "1.0",
            "asset_id": asset_id,
            "asset_type": asset_type,
            "harness_ref": compiled.harness_ref,
            "parent_asset_id": parent_asset_id,
            "source_stage": "2d_generated",
            "generator": {
                "tool": "gemini",
                "model": str(meta.get("model", resolved_model)),
                "model_version": str(meta.get("model_version", meta.get("model", resolved_model))),
                "prompt": compiled.positive_prompt,
                "negative_prompt": compiled.negative_prompt,
                "seed": seed,
                "loras": [],
                "reference_hashes": [
                    {"ref_id": a.ref_id, "sha256": a.sha256}
                    for a in compiled.anchor_references
                ],
                "batch_id": batch_id,
                "attempt_index": attempt_index,
                "rework_adjustments": list(compiled.rework_adjustments),
            },
            "generated_at": utc_now_iso(),
            "file_sha256": digest,
            "license": {
                "status": license_status,
                "basis": "Gemini official API generation with owned style anchors",
                "attribution_required": False,
                "notes": "请按 Google API 服务条款与发布地区标识要求复核。",
            },
            "content_credentials": {
                "c2pa_present": False,
                "implicit_label_status": "pending",
                "notes": "交付阶段需按适用标识要求保留或写入隐式元数据。",
            },
        }
        errors = validate_provenance(provenance)
        if errors:
            raise ValueError("Gemini provenance failed schema validation:\n" + "\n".join(errors))

        prov_path = asset_dir / "provenance.json"
        prov_path.write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return AdapterResult(
            asset_id=asset_id,
            asset_type=asset_type,
            asset_dir=asset_dir,
            output_path=out_path,
            provenance_path=prov_path,
            provenance=provenance,
            compiled=compiled,
        )
