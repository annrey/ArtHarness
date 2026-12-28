from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


VlmCaller = Callable[[Path, dict[str, Any], dict[str, Any]], dict[str, Any]]
TurntableRenderer = Callable[[Path, Path, list[str]], list[Path]]
EmbeddingFn = Callable[[Path], Any]


@dataclass
class ExtractorContext:
    asset_path: Path
    asset_dir: Path | None
    asset_id: str
    asset_type: str
    contract: dict[str, Any]
    spec: dict[str, Any]
    spec_dir: Path | None = None
    offline: bool = False
    artifacts_dir: Path | None = None
    cache_dir: Path | None = None
    vlm_caller: VlmCaller | None = None
    turntable_renderer: TurntableRenderer | None = None
    embedding_fn: EmbeddingFn | None = None


@dataclass
class ExtractorResult:
    metrics: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)
    error: str | None = None
    untested_reason: str | None = None
    status_overrides: dict[str, str] = field(default_factory=dict)
    duration_ms: float = 0.0


class BaseExtractor:
    name: str = ""
    supported_modality: str = "any"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        raise NotImplementedError
