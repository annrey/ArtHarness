from pathlib import Path

import yaml

from artharness.schemas import validate_catalog, validate_harness_spec

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_sample_spec_validates_against_schema() -> None:
    spec_path = REPO_ROOT / "harness" / "styles" / "ink-tactics.yaml"
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    assert validate_harness_spec(data) == []


def test_structured_catalogs_validate_and_enforce_observation_boundary() -> None:
    cat_dir = REPO_ROOT / "harness" / "catalog"
    tools = yaml.safe_load((cat_dir / "tools.yaml").read_text(encoding="utf-8"))
    refs = yaml.safe_load((cat_dir / "references.yaml").read_text(encoding="utf-8"))

    assert validate_catalog(tools) == []
    assert validate_catalog(refs) == []
    assert len(tools["items"]) >= 25
    assert len(refs["items"]) >= 12

    for item in tools["items"] + refs["items"]:
        if item["type"] == "aesthetic_benchmark" or item["license_status"] == "observation_only":
            assert item["usage_boundary"] == "never_ship_asset", f"Unsafe boundary on {item['id']}"

    # Schema must reject an observation_only item claiming commercial usage
    bad_payload = {
        "schema_version": "1.0",
        "source_doc": "docs/art-reference-index.md",
        "items": [
            {
                "id": "bad-entry",
                "name": "Bad Entry",
                "category": "test",
                "type": "aesthetic_benchmark",
                "license_status": "observation_only",
                "usage_boundary": "commercial_allowed_check_terms",
                "evidence_level": "aesthetic_only",
                "urls": ["https://example.com"],
                "notes": "Should fail schema validation.",
            }
        ],
    }
    assert len(validate_catalog(bad_payload)) > 0
