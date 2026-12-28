from __future__ import annotations

from .base import BaseExtractor, ExtractorContext, ExtractorResult, TurntableRenderer
from .blender_turntable import BlenderTurntableExtractor
from .c2pa_inspect import C2paInspectExtractor
from .color_palette import ColorPaletteLabExtractor
from .gltf_inspect import GltfInspectExtractor
from .gltf_validator import GltfValidatorExtractor
from .godot_material import GodotMaterialExtractor
from .icon_readability import IconReadabilityExtractor
from .image_spec import ImageSpecExtractor
from .luminance import LuminanceHistogramExtractor
from .pbr_channel_stats import PbrChannelStatsExtractor
from .provenance_check import ProvenanceCheckExtractor
from .rig_contract_check import RigContractCheckExtractor
from .silhouette import SilhouetteExtractor
from .style_embedding import StyleEmbeddingExtractor
from .transform_check import TransformCheckExtractor
from .uv_sanity_check import UvSanityCheckExtractor
from .vlm_rubric import VlmRubricExtractor

EXTRACTOR_REGISTRY: dict[str, BaseExtractor] = {
    # 2D extractors
    "image_spec_check": ImageSpecExtractor(),
    "color_palette_lab": ColorPaletteLabExtractor(),
    "luminance_histogram": LuminanceHistogramExtractor(),
    "silhouette_check": SilhouetteExtractor(),
    "icon_readability": IconReadabilityExtractor(),
    "style_embedding": StyleEmbeddingExtractor(),
    "vlm_rubric": VlmRubricExtractor(),
    # 3D extractors
    "gltf_validator": GltfValidatorExtractor(),
    "gltf_inspect": GltfInspectExtractor(),
    "pbr_channel_stats": PbrChannelStatsExtractor(),
    "rig_contract_check": RigContractCheckExtractor(),
    "uv_sanity_check": UvSanityCheckExtractor(),
    "transform_check": TransformCheckExtractor(),
    "blender_turntable": BlenderTurntableExtractor(),
    # Engine material extractors
    "godot_material_check": GodotMaterialExtractor(),
    # Cross-modal provenance & content credentials
    "c2pa_inspect": C2paInspectExtractor(),
    "provenance_check": ProvenanceCheckExtractor(),
}

__all__ = [
    "BaseExtractor",
    "ExtractorContext",
    "ExtractorResult",
    "TurntableRenderer",
    "EXTRACTOR_REGISTRY",
]
