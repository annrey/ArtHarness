from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .utils import repo_root


def _load_schema(relative_path: str) -> dict[str, Any]:
    path = repo_root() / relative_path
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _format_errors(validator: Draft202012Validator, payload: Any) -> list[str]:
    errors = sorted(validator.iter_errors(payload), key=lambda e: list(e.path))
    formatted: list[str] = []
    for err in errors:
        loc = ".".join(str(p) for p in err.path) or "<root>"
        formatted.append(f"{loc}: {err.message}")
    return formatted


def validate_against_schema(relative_path: str, payload: Any) -> list[str]:
    schema = _load_schema(relative_path)
    validator = Draft202012Validator(schema)
    return _format_errors(validator, payload)


def validate_harness_spec(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/harness-spec.schema.json", payload)


def validate_provenance(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/provenance.schema.json", payload)


def validate_verdict(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/verdict.schema.json", payload)


def validate_catalog(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/catalog/catalog.schema.json", payload)


def validate_delivery_manifest(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/delivery-manifest.schema.json", payload)


def validate_generation_brief(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/generation-brief.schema.json", payload)


def validate_vlm_review(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/vlm-review.schema.json", payload)


def validate_asset_card(payload: dict[str, Any]) -> list[str]:
    return validate_against_schema("harness/schemas/asset-card.schema.json", payload)
