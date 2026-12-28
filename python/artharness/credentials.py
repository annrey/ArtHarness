from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path
from typing import Any

from PIL import Image, PngImagePlugin

from .engine import sha256_file, utc_now_iso
from .gltf_utils import CHUNK_TYPE_BIN, CHUNK_TYPE_JSON, parse_gltf

JPEG_APP11_PREFIX = b"c2pa\x00artharness\x00"


def _align4(buf: bytearray, pad_byte: bytes) -> None:
    rem = len(buf) % 4
    if rem:
        buf.extend(pad_byte * (4 - rem))


def _pack_glb(gltf_dict: dict[str, Any], bin_data: bytes) -> bytes:
    json_bytes = bytearray(
        json.dumps(gltf_dict, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    _align4(json_bytes, b" ")
    chunks = struct.pack("<II", len(json_bytes), CHUNK_TYPE_JSON) + bytes(json_bytes)

    if bin_data:
        bin_bytes = bytearray(bin_data)
        _align4(bin_bytes, b"\x00")
        chunks += struct.pack("<II", len(bin_bytes), CHUNK_TYPE_BIN) + bytes(bin_bytes)

    total_len = 12 + len(chunks)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    return header + chunks


def build_implicit_label_payload(
    provenance: dict[str, Any],
    *,
    verdict: dict[str, Any] | None = None,
    producer: str = "ArtHarness",
) -> dict[str, Any]:
    """Build dual-aligned implicit AI content metadata (CN 2025 AIGC + C2PA assertion summary)."""
    asset_id = str(provenance.get("asset_id", "unknown"))
    asset_type = str(provenance.get("asset_type", "unknown"))
    harness_ref = str(provenance.get("harness_ref", "unknown@0.0.0"))
    file_sha256 = str(provenance.get("file_sha256", ""))
    gen = provenance.get("generator", {}) if isinstance(provenance.get("generator"), dict) else {}
    tool = str(gen.get("tool", "unknown"))
    model = str(gen.get("model", ""))
    lic_status = str(provenance.get("license", {}).get("status", "unknown"))
    labeled_at = utc_now_iso()
    produce_id = f"{asset_id}:{file_sha256[:12]}" if file_sha256 else asset_id
    propagate_id = f"{harness_ref}:{asset_id}"

    aigc_block: dict[str, Any] = {
        "Label": "1",
        "ContentProducer": producer,
        "ProduceID": produce_id,
        "ReservedCode1": "",
        "ContentPropagator": producer,
        "PropagateID": propagate_id,
        "ReservedCode2": "",
    }
    c2pa_summary: dict[str, Any] = {
        "schema_version": "1.0",
        "asset_id": asset_id,
        "asset_type": asset_type,
        "harness_ref": harness_ref,
        "tool": tool,
        "model": model,
        "file_sha256": file_sha256,
        "parent_asset_id": provenance.get("parent_asset_id"),
        "license_status": lic_status,
        "verdict_id": verdict.get("verdict_id") if verdict else None,
        "overall_status": verdict.get("overall_status") if verdict else None,
        "generated_at": provenance.get("generated_at", ""),
        "labeled_at": labeled_at,
        "eu_ai_act_transparency": "ai_generated_or_assisted",
    }
    return {
        "AIGC": aigc_block,
        "c2pa_artharness": c2pa_summary,
    }


def _embed_png(src_path: Path, dest_path: Path, payload: dict[str, Any]) -> None:
    with Image.open(src_path) as img:
        pnginfo = PngImagePlugin.PngInfo()
        # Preserve existing text chunks except ones we overwrite
        existing_info = getattr(img, "text", {}) or {}
        for key, value in existing_info.items():
            if key not in ("AIGC", "c2pa.artharness.manifest") and isinstance(value, str):
                pnginfo.add_itxt(key, value)
        pnginfo.add_itxt("AIGC", json.dumps(payload["AIGC"], ensure_ascii=False))
        pnginfo.add_itxt(
            "c2pa.artharness.manifest",
            json.dumps(payload, ensure_ascii=False),
        )
        img.save(dest_path, format="PNG", pnginfo=pnginfo)


def _embed_jpeg(src_path: Path, dest_path: Path, payload: dict[str, Any]) -> None:
    raw = src_path.read_bytes()
    if not raw.startswith(b"\xff\xd8"):
        raise ValueError(f"Not a valid JPEG file: {src_path}")
    body = JPEG_APP11_PREFIX + json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    seg_len = len(body) + 2
    if seg_len > 65535:
        raise ValueError(f"Implicit label payload too large for JPEG APP11 segment ({seg_len} bytes)")
    segment = b"\xff\xeb" + struct.pack(">H", seg_len) + body
    # Losslessly insert APP11 immediately after SOI without recompressing image data
    dest_path.write_bytes(raw[:2] + segment + raw[2:])


def _embed_glb(src_path: Path, dest_path: Path, payload: dict[str, Any]) -> None:
    loaded = parse_gltf(src_path)
    if not loaded.gltf:
        raise ValueError(
            f"Cannot embed label into invalid GLB {src_path}: "
            + "; ".join(loaded.structural_errors or ["empty glTF"])
        )
    gltf_dict = json.loads(json.dumps(loaded.gltf))
    asset = gltf_dict.setdefault("asset", {"version": "2.0"})
    extras = asset.setdefault("extras", {})
    extras["AIGC"] = payload["AIGC"]
    extras["c2pa_artharness"] = payload["c2pa_artharness"]
    bin_chunk = loaded.buffers[0] if loaded.buffers else b""
    dest_path.write_bytes(_pack_glb(gltf_dict, bin_chunk))


def _embed_gltf(src_path: Path, dest_path: Path, payload: dict[str, Any]) -> None:
    data = json.loads(src_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid glTF root object in {src_path}")
    asset = data.setdefault("asset", {"version": "2.0"})
    extras = asset.setdefault("extras", {})
    extras["AIGC"] = payload["AIGC"]
    extras["c2pa_artharness"] = payload["c2pa_artharness"]
    dest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def embed_implicit_label(
    src_path: Path,
    dest_path: Path,
    provenance: dict[str, Any],
    *,
    verdict: dict[str, Any] | None = None,
    producer: str = "ArtHarness",
    write_sidecar: bool = True,
) -> dict[str, Any]:
    """Embed implicit AI content metadata losslessly into PNG, JPEG, GLB, or glTF files.

    Never claims cryptographic C2PA signing when `c2patool` + signing keys are unavailable.
    """
    if not src_path.exists():
        raise FileNotFoundError(f"Source file not found: {src_path}")

    source_sha = sha256_file(src_path)
    payload = build_implicit_label_payload(provenance, verdict=verdict, producer=producer)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = src_path.suffix.lower()

    if suffix == ".png":
        _embed_png(src_path, dest_path, payload)
    elif suffix in (".jpg", ".jpeg"):
        _embed_jpeg(src_path, dest_path, payload)
    elif suffix in (".glb", ".vrm"):
        _embed_glb(src_path, dest_path, payload)
    elif suffix == ".gltf":
        _embed_gltf(src_path, dest_path, payload)
    else:
        raise ValueError(
            f"Unsupported format for implicit label embedding: {suffix!r} "
            "(supported: .png, .jpg, .jpeg, .glb, .vrm, .gltf)"
        )

    c2pa_signing_mode = "unsigned_metadata_embed"
    if shutil.which("c2patool"):
        c2pa_signing_mode = "unsigned_metadata_embed (c2patool detected; no signing cert configured)"

    sidecar_path: Path | None = None
    if write_sidecar:
        sidecar_path = Path(f"{dest_path}.c2pa.json")
        sidecar = {
            "c2pa_signing_mode": c2pa_signing_mode,
            "claim_generator": producer,
            "source_sha256": source_sha,
            "delivered_sha256": sha256_file(dest_path),
            "assertions": [
                {"label": "c2pa.actions.v2", "data": {"actions": [{"action": "c2pa.created"}]}},
                {"label": "artharness.provenance", "data": payload["c2pa_artharness"]},
                {"label": "org.cn.aigc.implicit_label", "data": payload["AIGC"]},
            ],
        }
        sidecar_path.write_text(
            json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    delivered_sha = sha256_file(dest_path)
    return {
        "dest_path": str(dest_path),
        "source_sha256": source_sha,
        "delivered_sha256": delivered_sha,
        "implicit_label_status": "embedded",
        "c2pa_present": True,
        "c2pa_signing_mode": c2pa_signing_mode,
        "sidecar_path": str(sidecar_path) if sidecar_path else None,
        "payload": payload,
    }


def read_embedded_implicit_label(path: Path) -> dict[str, Any] | None:
    """Read and parse embedded ArtHarness implicit AI label metadata from PNG, JPEG, GLB, or glTF."""
    if not path.exists():
        return None
    suffix = path.suffix.lower()

    try:
        if suffix == ".png":
            with Image.open(path) as img:
                text_map = getattr(img, "text", {}) or {}
                if "c2pa.artharness.manifest" in text_map:
                    parsed = json.loads(text_map["c2pa.artharness.manifest"])
                    if isinstance(parsed, dict):
                        return parsed
                if "AIGC" in text_map:
                    aigc = json.loads(text_map["AIGC"])
                    return {"AIGC": aigc}
            return None

        if suffix in (".jpg", ".jpeg"):
            raw = path.read_bytes()
            if not raw.startswith(b"\xff\xd8"):
                return None
            pos = 2
            total = len(raw)
            while pos + 4 <= total:
                if raw[pos] != 0xFF:
                    break
                marker = raw[pos + 1]
                if marker == 0xDA:
                    break
                seg_len = struct.unpack_from(">H", raw, pos + 2)[0]
                seg_data = raw[pos + 4 : pos + 2 + seg_len]
                if marker == 0xEB and seg_data.startswith(JPEG_APP11_PREFIX):
                    body = seg_data[len(JPEG_APP11_PREFIX) :].decode("utf-8")
                    parsed = json.loads(body)
                    if isinstance(parsed, dict):
                        return parsed
                pos += 2 + seg_len
            return None

        if suffix in (".glb", ".vrm", ".gltf"):
            loaded = parse_gltf(path)
            if not loaded.gltf:
                return None
            extras = loaded.gltf.get("asset", {}).get("extras", {})
            if isinstance(extras, dict) and (
                "AIGC" in extras or "c2pa_artharness" in extras
            ):
                result: dict[str, Any] = {}
                if "AIGC" in extras:
                    result["AIGC"] = extras["AIGC"]
                if "c2pa_artharness" in extras:
                    result["c2pa_artharness"] = extras["c2pa_artharness"]
                return result
            return None
    except Exception:
        return None
    return None
