from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

from ..gltf_utils import parse_gltf
from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _scan_png_chunks(path: Path) -> tuple[list[str], bool]:
    markers: list[str] = []
    implicit_present = False
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return markers, implicit_present
    pos = 8
    total = len(data)
    while pos + 8 <= total:
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8].decode("latin1", errors="ignore")
        payload_start = pos + 8
        payload_end = payload_start + length
        if payload_end > total:
            break
        payload = data[payload_start:payload_end]
        if chunk_type == "caBX":
            markers.append("png:caBX")
        elif chunk_type in ("iTXt", "tEXt", "zTXt"):
            lowered = payload.lower()
            if b"c2pa" in lowered or b"jumbf" in lowered or b"contentcredentials" in lowered:
                markers.append(f"png:{chunk_type}:c2pa")
            if b"aigc" in lowered or b"artharness" in lowered:
                markers.append(f"png:{chunk_type}:implicit_label")
                implicit_present = True
        pos = payload_end + 4  # skip CRC
    return markers, implicit_present


def _scan_jpeg_segments(path: Path) -> tuple[list[str], bool]:
    markers: list[str] = []
    implicit_present = False
    data = path.read_bytes()
    if not data.startswith(b"\xff\xd8"):
        return markers, implicit_present
    pos = 2
    total = len(data)
    while pos + 4 <= total:
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker == 0xDA:  # Start of Scan
            break
        seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        seg_data = data[pos + 4 : pos + 2 + seg_len]
        lowered = seg_data.lower()
        if marker == 0xEB and (b"jumb" in lowered or b"c2pa" in lowered):
            markers.append("jpeg:APP11:JUMBF")
        if marker == 0xEB and (b"aigc" in lowered or b"artharness" in lowered):
            markers.append("jpeg:APP11:implicit_label")
            implicit_present = True
        pos += 2 + seg_len
    return markers, implicit_present


def _scan_glb_extras(path: Path) -> tuple[list[str], bool]:
    markers: list[str] = []
    implicit_present = False
    loaded = parse_gltf(path)
    if not loaded.gltf:
        return markers, implicit_present
    extras = loaded.gltf.get("asset", {}).get("extras", {})
    if isinstance(extras, dict):
        keys_lower = {str(k).lower() for k in extras.keys()}
        if "c2pa" in keys_lower or "c2pa_artharness" in keys_lower:
            markers.append(f"{loaded.format}:asset.extras:c2pa")
        if "aigc" in keys_lower or "artharness_implicit_label" in keys_lower or "c2pa_artharness" in keys_lower:
            markers.append(f"{loaded.format}:asset.extras:implicit_label")
            implicit_present = True
    return markers, implicit_present


class C2paInspectExtractor(BaseExtractor):
    name = "c2pa_inspect"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        markers: list[str] = []
        implicit_present = False
        suffix = ctx.asset_path.suffix.lower()
        if suffix == ".png":
            found, imp = _scan_png_chunks(ctx.asset_path)
            markers.extend(found)
            implicit_present = implicit_present or imp
        elif suffix in (".jpg", ".jpeg"):
            found, imp = _scan_jpeg_segments(ctx.asset_path)
            markers.extend(found)
            implicit_present = implicit_present or imp
        elif suffix in (".glb", ".vrm", ".gltf"):
            found, imp = _scan_glb_extras(ctx.asset_path)
            markers.extend(found)
            implicit_present = implicit_present or imp

        backend = "binary_chunk_scanner"
        c2patool = shutil.which("c2patool")
        if c2patool:
            try:
                proc = subprocess.run(
                    [c2patool, str(ctx.asset_path)],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    markers.append("c2patool:manifest_found")
                    backend = "c2patool+chunk_scanner"
            except Exception:
                pass

        present = len(markers) > 0
        metrics = {
            "c2pa_present": present,
            "implicit_label_present": implicit_present,
        }
        evidence = {
            "backend": backend,
            "markers_found": markers,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
