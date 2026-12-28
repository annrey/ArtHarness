from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..engine import sha256_file


@dataclass
class AnchorReference:
    ref_id: str
    path: str
    sha256: str


@dataclass
class CompiledPrompt:
    tool: str
    harness_ref: str
    asset_type: str
    subject: str
    positive_prompt: str
    negative_prompt: str
    system_instruction: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    workflow: dict[str, Any] | None = None
    anchor_references: list[AnchorReference] = field(default_factory=list)
    manual_instructions: str = ""
    rework_adjustments: list[str] = field(default_factory=list)
    universal_brief: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AdapterResult:
    asset_id: str
    asset_type: str
    asset_dir: Path
    output_path: Path
    provenance_path: Path
    provenance: dict[str, Any]
    compiled: CompiledPrompt


def resolve_style_anchors(
    spec: dict[str, Any],
    spec_dir: Path | None = None,
) -> list[AnchorReference]:
    """Resolve ONLY usage=='style_anchor' references existing on disk.

    Explicitly excludes observation_only and negative_anchor entries so
    benchmark/third-party references cannot leak into generation inputs.
    """
    refs = spec.get("style_dna", {}).get("references", [])
    anchors = [r for r in refs if r.get("usage") == "style_anchor"]
    if not anchors:
        return []

    search_bases: list[Path] = []
    if spec_dir is not None:
        search_bases.append(spec_dir)
        search_bases.append(spec_dir.parent)
        if len(spec_dir.parents) >= 2:
            search_bases.append(spec_dir.parents[1])
    search_bases.append(Path.cwd())

    resolved: list[AnchorReference] = []
    for ref in anchors:
        raw_path = Path(ref["path"])
        target: Path | None = None
        if raw_path.is_absolute() and raw_path.exists():
            target = raw_path
        else:
            for base in search_bases:
                candidate = base / raw_path
                if candidate.exists():
                    target = candidate.resolve()
                    break
        if target is not None:
            resolved.append(
                AnchorReference(
                    ref_id=str(ref["id"]),
                    path=str(target),
                    sha256=sha256_file(target),
                )
            )
    return resolved
