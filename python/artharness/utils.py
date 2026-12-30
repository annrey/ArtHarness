from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_REV_RE = re.compile(r"^r([0-9]{2,})$")


def repo_root() -> Path:
    """Return the ArtHarness repository root directory."""
    return Path(__file__).resolve().parents[2]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_safe_segment(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned or cleaned in (".", "..") or not _SAFE_SEGMENT_RE.match(cleaned):
        raise ValueError(f"Invalid {label}: {value!r} (must match [A-Za-z0-9._-]+)")
    return cleaned


def load_asset_card(directory: Path) -> dict[str, Any] | None:
    card_path = directory / "asset.yaml"
    if not card_path.exists():
        return None
    data = yaml.safe_load(card_path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def find_asset_card(asset_dir: Path) -> tuple[Path | None, dict[str, Any] | None]:
    """Find asset.yaml either at asset_dir or two levels up (logical/revisions/rNN)."""
    card = load_asset_card(asset_dir)
    if card is not None:
        return asset_dir, card
    if asset_dir.parent.name == "revisions":
        card = load_asset_card(asset_dir.parent.parent)
        if card is not None:
            return asset_dir.parent.parent, card
    return None, None


def resolve_active_dir(target: Path) -> Path:
    """Resolve a logical asset directory (with asset.yaml) to its active revision dir."""
    if not target.is_dir():
        return target
    card = load_asset_card(target)
    if card and isinstance(card.get("active_rev"), str):
        rev_dir = target / "revisions" / card["active_rev"]
        if rev_dir.exists():
            return rev_dir
    return target


def next_revision_id(revisions_dir: Path) -> str:
    max_num = 0
    if revisions_dir.exists():
        for child in revisions_dir.iterdir():
            m = _REV_RE.match(child.name) if child.is_dir() else None
            if m:
                max_num = max(max_num, int(m.group(1)))
    return f"r{max_num + 1:02d}"
