from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Protocol

from ..engine import sha256_file, utc_now_iso
from ..schemas import validate_provenance
from .base import AdapterResult
from .compiler import compile_prompt


class ComfyHttpClient(Protocol):
    def post_prompt(self, base_url: str, workflow: dict[str, Any]) -> str: ...
    def get_history(self, base_url: str, prompt_id: str) -> dict[str, Any]: ...
    def get_image(
        self, base_url: str, filename: str, subfolder: str, folder_type: str
    ) -> bytes: ...


class _UrllibComfyClient:
    def post_prompt(self, base_url: str, workflow: dict[str, Any]) -> str:
        url = f"{base_url.rstrip('/')}/prompt"
        req = urllib.request.Request(
            url,
            data=json.dumps({"prompt": workflow}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return str(body["prompt_id"])

    def get_history(self, base_url: str, prompt_id: str) -> dict[str, Any]:
        url = f"{base_url.rstrip('/')}/history/{urllib.parse.quote(prompt_id)}"
        with urllib.request.urlopen(url, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get_image(
        self, base_url: str, filename: str, subfolder: str, folder_type: str
    ) -> bytes:
        qs = urllib.parse.urlencode(
            {"filename": filename, "subfolder": subfolder, "type": folder_type}
        )
        url = f"{base_url.rstrip('/')}/view?{qs}"
        with urllib.request.urlopen(url, timeout=60) as resp:
            return resp.read()


class ComfyUiAdapter:
    """Translates Harness Spec into ComfyUI workflow JSON, submits to local API, and records provenance.json."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8188",
        *,
        http_client: ComfyHttpClient | None = None,
        poll_interval_s: float = 0.5,
        timeout_s: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.http_client: ComfyHttpClient = http_client or _UrllibComfyClient()
        self.poll_interval_s = poll_interval_s
        self.timeout_s = timeout_s

    def _extract_first_image_meta(
        self, history_payload: dict[str, Any], prompt_id: str
    ) -> dict[str, str] | None:
        record = history_payload.get(prompt_id, history_payload)
        outputs = record.get("outputs", {}) if isinstance(record, dict) else {}
        for node_output in outputs.values():
            images = node_output.get("images", []) if isinstance(node_output, dict) else []
            if images:
                first = images[0]
                return {
                    "filename": str(first["filename"]),
                    "subfolder": str(first.get("subfolder", "")),
                    "type": str(first.get("type", "output")),
                }
        return None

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
        workflow_override: dict[str, Any] | None = None,
    ) -> AdapterResult:
        compiled = compile_prompt(
            spec,
            tool="comfyui",
            asset_type=asset_type,
            subject=subject,
            seed=seed,
            rework_adjustments=rework_adjustments,
            spec_dir=spec_dir,
        )
        active_workflow = workflow_override if workflow_override is not None else compiled.workflow
        assert active_workflow is not None
        compiled.workflow = active_workflow

        prompt_id = self.http_client.post_prompt(self.base_url, active_workflow)

        deadline = time.monotonic() + self.timeout_s
        image_meta: dict[str, str] | None = None
        while time.monotonic() <= deadline:
            history = self.http_client.get_history(self.base_url, prompt_id)
            image_meta = self._extract_first_image_meta(history, prompt_id)
            if image_meta is not None:
                break
            time.sleep(self.poll_interval_s)

        if image_meta is None:
            raise TimeoutError(f"ComfyUI prompt {prompt_id} did not finish within {self.timeout_s}s")

        image_bytes = self.http_client.get_image(
            self.base_url,
            image_meta["filename"],
            image_meta["subfolder"],
            image_meta["type"],
        )

        asset_dir = root.resolve() / "assets" / asset_type / asset_id
        export_dir = asset_dir / "export"
        source_dir = asset_dir / "source"
        export_dir.mkdir(parents=True, exist_ok=True)
        source_dir.mkdir(parents=True, exist_ok=True)

        workflow_path = source_dir / "workflow.json"
        workflow_path.write_text(
            json.dumps(compiled.workflow, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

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
                "tool": "comfyui",
                "model": str(compiled.parameters.get("checkpoint", "")),
                "model_version": f"prompt_id:{prompt_id}",
                "prompt": compiled.positive_prompt,
                "negative_prompt": compiled.negative_prompt,
                "seed": compiled.parameters.get("seed"),
                "loras": list(compiled.parameters.get("loras", [])),
                "reference_hashes": [
                    {"ref_id": a.ref_id, "sha256": a.sha256}
                    for a in compiled.anchor_references
                ],
                "batch_id": batch_id,
                "attempt_index": attempt_index,
                "workflow_path": str(workflow_path.relative_to(asset_dir)),
                "rework_adjustments": list(compiled.rework_adjustments),
            },
            "generated_at": utc_now_iso(),
            "file_sha256": digest,
            "license": {
                "status": license_status,
                "basis": "self-operated local ComfyUI workflow",
                "attribution_required": False,
                "notes": "请核对所用底座 checkpoint 与 LoRA 模型权重许可条款。",
            },
            "content_credentials": {
                "c2pa_present": False,
                "implicit_label_status": "pending",
                "notes": "交付阶段需按适用标识要求写入隐式元数据。",
            },
        }
        errors = validate_provenance(provenance)
        if errors:
            raise ValueError("ComfyUI provenance failed schema validation:\n" + "\n".join(errors))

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
