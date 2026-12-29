from pathlib import Path

from PIL import Image, ImageDraw, PngImagePlugin

from artharness.engine import load_spec
from artharness.extractors import EXTRACTOR_REGISTRY, ExtractorContext

SPEC_PATH = Path(__file__).resolve().parents[2] / "harness" / "styles" / "ink-tactics.yaml"


def _make_ink_icon(path: Path, size: int = 256, mode: str = "RGBA") -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 5
    draw.rectangle([pad, pad, size - pad, size - pad], fill=(230, 223, 208, 255))
    inner = size // 3
    draw.rectangle([inner, inner, size - inner, size - inner], fill=(38, 40, 43, 255))
    focal = int(size * 0.43)
    draw.ellipse([focal, focal, size - focal, size - focal], fill=(184, 59, 42, 255))
    if mode != "RGBA":
        img = img.convert(mode)
    img.save(path)


def _make_neon_icon(path: Path, size: int = 256) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([32, 32, size - 32, size - 32], fill=(255, 0, 255, 255))
    draw.ellipse([72, 72, size - 72, size - 72], fill=(0, 255, 255, 255))
    img.save(path)


def test_compliant_ink_icon_extractors(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    icon_path = tmp_path / "ui_sword_v01.png"
    _make_ink_icon(icon_path)

    ctx = ExtractorContext(
        asset_path=icon_path,
        asset_dir=None,
        asset_id="ui_sword_v01",
        asset_type="ui_icon",
        contract=spec["asset_contracts"]["ui_icon"],
        spec=spec,
        artifacts_dir=tmp_path / "renders",
    )

    spec_res = EXTRACTOR_REGISTRY["image_spec_check"].extract(ctx)
    assert spec_res.metrics["exact_size_px"] == [256, 256]
    assert spec_res.metrics["has_alpha_channel"] is True
    assert spec_res.metrics["naming_matches_contract"] is True

    pal_res = EXTRACTOR_REGISTRY["color_palette_lab"].extract(ctx)
    assert pal_res.metrics["median_ciede2000_to_palette"] <= 14.0

    lum_res = EXTRACTOR_REGISTRY["luminance_histogram"].extract(ctx)
    assert lum_res.metrics["clipped_black_ratio"] <= 0.08

    sil_res = EXTRACTOR_REGISTRY["silhouette_check"].extract(ctx)
    assert 0.18 <= sil_res.metrics["foreground_fill_ratio"] <= 0.78

    icon_res = EXTRACTOR_REGISTRY["icon_readability"].extract(ctx)
    assert icon_res.metrics["fg_bg_contrast_ratio"] >= 2.0
    assert len(icon_res.artifacts) == 1
    assert Path(icon_res.artifacts[0]).exists()


def test_violating_neon_clipped_black_and_missing_alpha(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)

    neon = tmp_path / "ui_neon_v01.png"
    _make_neon_icon(neon)
    ctx_neon = ExtractorContext(
        asset_path=neon,
        asset_dir=None,
        asset_id="ui_neon_v01",
        asset_type="ui_icon",
        contract=spec["asset_contracts"]["ui_icon"],
        spec=spec,
    )
    pal_res = EXTRACTOR_REGISTRY["color_palette_lab"].extract(ctx_neon)
    assert pal_res.metrics["median_ciede2000_to_palette"] > 20.0

    dark = tmp_path / "ui_dark_v01.png"
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 255))
    img.save(dark)
    ctx_dark = ExtractorContext(
        asset_path=dark,
        asset_dir=None,
        asset_id="ui_dark_v01",
        asset_type="ui_icon",
        contract=spec["asset_contracts"]["ui_icon"],
        spec=spec,
    )
    lum_res = EXTRACTOR_REGISTRY["luminance_histogram"].extract(ctx_dark)
    assert lum_res.metrics["clipped_black_ratio"] > 0.9

    rgb_only = tmp_path / "ui_noalpha_v01.png"
    _make_ink_icon(rgb_only, mode="RGB")
    ctx_rgb = ExtractorContext(
        asset_path=rgb_only,
        asset_dir=None,
        asset_id="ui_noalpha_v01",
        asset_type="ui_icon",
        contract=spec["asset_contracts"]["ui_icon"],
        spec=spec,
    )
    spec_res = EXTRACTOR_REGISTRY["image_spec_check"].extract(ctx_rgb)
    assert spec_res.metrics["has_alpha_channel"] is False

    # Degenerate fully transparent image returns fail-closed untested_reason
    empty = tmp_path / "ui_empty_v01.png"
    Image.new("RGBA", (64, 64), (0, 0, 0, 0)).save(empty)
    ctx_empty = ExtractorContext(
        asset_path=empty,
        asset_dir=None,
        asset_id="ui_empty_v01",
        asset_type="ui_icon",
        contract=spec["asset_contracts"]["ui_icon"],
        spec=spec,
    )
    empty_res = EXTRACTOR_REGISTRY["color_palette_lab"].extract(ctx_empty)
    assert empty_res.untested_reason == "no_opaque_foreground_pixels"


def test_c2pa_inspect_detects_png_marker(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    clean = tmp_path / "clean.png"
    _make_ink_icon(clean)
    res_clean = EXTRACTOR_REGISTRY["c2pa_inspect"].extract(
        ExtractorContext(clean, None, "clean", "ui_icon", {}, spec)
    )
    assert res_clean.metrics["c2pa_present"] is False

    marked = tmp_path / "marked.png"
    img = Image.new("RGBA", (64, 64), (230, 223, 208, 255))
    info = PngImagePlugin.PngInfo()
    info.add_text("C2PA", "jumbf-manifest-placeholder")
    img.save(marked, pnginfo=info)
    res_marked = EXTRACTOR_REGISTRY["c2pa_inspect"].extract(
        ExtractorContext(marked, None, "marked", "ui_icon", {}, spec)
    )
    assert res_marked.metrics["c2pa_present"] is True
    assert any("c2pa" in m for m in res_marked.evidence["markers_found"])


def test_style_embedding_untested_without_anchors_and_scores_similarity(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    target = tmp_path / "ui_target_v01.png"
    _make_ink_icon(target)

    # Default spec has no anchor references => fail-closed untested
    res_none = EXTRACTOR_REGISTRY["style_embedding"].extract(
        ExtractorContext(target, None, "ui_target_v01", "ui_icon", {}, spec)
    )
    assert res_none.untested_reason == "no_style_anchor_references_configured"

    anchor = tmp_path / "anchor.png"
    _make_ink_icon(anchor)
    neon = tmp_path / "neon.png"
    _make_neon_icon(neon)

    spec_with_anchor = {
        **spec,
        "style_dna": {
            **spec["style_dna"],
            "references": [
                {
                    "id": "ref_01",
                    "path": str(anchor),
                    "source": "self",
                    "license": "owned",
                    "usage": "style_anchor",
                }
            ],
        },
    }
    res_match = EXTRACTOR_REGISTRY["style_embedding"].extract(
        ExtractorContext(
            target, None, "ui_target_v01", "ui_icon", {}, spec_with_anchor, cache_dir=tmp_path / "cache"
        )
    )
    res_neon = EXTRACTOR_REGISTRY["style_embedding"].extract(
        ExtractorContext(
            neon, None, "neon", "ui_icon", {}, spec_with_anchor, cache_dir=tmp_path / "cache"
        )
    )
    assert res_match.metrics["cosine_similarity_to_anchor_centroid"] > 0.99
    assert (
        res_neon.metrics["cosine_similarity_to_anchor_centroid"]
        < res_match.metrics["cosine_similarity_to_anchor_centroid"]
    )


def test_vlm_rubric_offline_unconfigured_and_majority_vote(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ARTHARNESS_VLM_API_KEY", raising=False)

    spec = load_spec(SPEC_PATH)
    icon = tmp_path / "ui_vlm_v01.png"
    _make_ink_icon(icon)

    res_offline = EXTRACTOR_REGISTRY["vlm_rubric"].extract(
        ExtractorContext(icon, None, "ui_vlm_v01", "ui_icon", {}, spec, offline=True)
    )
    assert res_offline.untested_reason == "offline_mode"

    res_nocreds = EXTRACTOR_REGISTRY["vlm_rubric"].extract(
        ExtractorContext(icon, None, "ui_vlm_v01", "ui_icon", {}, spec, offline=False)
    )
    assert res_nocreds.untested_reason is not None and res_nocreds.untested_reason.startswith("vlm_review_missing")

    # Unanimous pass
    res_pass = EXTRACTOR_REGISTRY["vlm_rubric"].extract(
        ExtractorContext(
            icon,
            None,
            "ui_vlm_v01",
            "ui_icon",
            {},
            spec,
            vlm_caller=lambda _p, _s, _m: {"must_not_violations": 0, "reasons": []},
        )
    )
    assert res_pass.metrics["must_not_violations"] == 0
    assert res_pass.status_overrides == {}

    # Split vote => downgraded to warn
    votes = iter(
        [
            {"must_not_violations": 1, "reasons": ["neon rim"]},
            {"must_not_violations": 0, "reasons": []},
            {"must_not_violations": 0, "reasons": []},
        ]
    )
    res_split = EXTRACTOR_REGISTRY["vlm_rubric"].extract(
        ExtractorContext(
            icon,
            None,
            "ui_vlm_v01",
            "ui_icon",
            {},
            spec,
            vlm_caller=lambda _p, _s, _m: next(votes),
        )
    )
    assert res_split.evidence["vote_disagreement"] is True
    assert res_split.status_overrides.get("must_not_violations") == "warn"
