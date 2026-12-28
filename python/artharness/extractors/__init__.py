from __future__ import annotations

from .base import BaseExtractor, ExtractorContext, ExtractorResult
from .c2pa_inspect import C2paInspectExtractor
from .color_palette import ColorPaletteLabExtractor
from .icon_readability import IconReadabilityExtractor
from .image_spec import ImageSpecExtractor
from .luminance import LuminanceHistogramExtractor
from .provenance_check import ProvenanceCheckExtractor
from .silhouette import SilhouetteExtractor
from .style_embedding import StyleEmbeddingExtractor
from .vlm_rubric import VlmRubricExtractor

EXTRACTOR_REGISTRY: dict[str, BaseExtractor] = {
    "image_spec_check": ImageSpecExtractor(),
    "color_palette_lab": ColorPaletteLabExtractor(),
    "luminance_histogram": LuminanceHistogramExtractor(),
    "silhouette_check": SilhouetteExtractor(),
    "icon_readability": IconReadabilityExtractor(),
    "style_embedding": StyleEmbeddingExtractor(),
    "vlm_rubric": VlmRubricExtractor(),
    "c2pa_inspect": C2paInspectExtractor(),
    "provenance_check": ProvenanceCheckExtractor(),
}

__all__ = [
    "BaseExtractor",
    "ExtractorContext",
    "ExtractorResult",
    "EXTRACTOR_REGISTRY",
]
