from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

from .base import BaseExtractor, ExtractorContext, ExtractorResult


def _scan_png_chunks(path: Path) -> list[str]:
    markers: list[str] = []
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return markers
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
        pos = payload_end + 4  # skip CRC
    return markers


def _scan_jpeg_segments(path: Path) -> list[str]:
    markers: list[str] = []
    data = path.read_bytes()
    if not data.startswith(b"\xff\xd8"):
        return markers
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
        if marker == 0xEB and (b"jumb" in seg_data.lower() or b"c2pa" in seg_data.lower()):
            markers.append("jpeg:APP11:JUMBF")
        pos += 2 + seg_len
    return markers


class C2paInspectExtractor(BaseExtractor):
    name = "c2pa_inspect"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        markers: list[str] = []
        suffix = ctx.asset_path.suffix.lower()
        if suffix == ".png":
            markers.extend(_scan_png_chunks(ctx.asset_path))
        elif suffix in (".jpg", ".jpeg"):
            markers.extend(_scan_jpeg_segments(ctx.asset_path))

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
        }
        evidence = {
            "backend": backend,
            "markers_found": markers,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
