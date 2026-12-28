from __future__ import annotations

import re
from typing import Any

from ..gltf_utils import parse_gltf
from .base import BaseExtractor, ExtractorContext, ExtractorResult

HUMANOID_CORE_ALIASES: dict[str, tuple[str, ...]] = {
    "hips": ("hips", "pelvis", "mixamorig:hips", "root_hips"),
    "spine": ("spine", "spine1", "spine2", "chest", "torso", "mixamorig:spine"),
    "head": ("head", "mixamorig:head"),
    "left_arm": (
        "leftarm",
        "leftupperarm",
        "upperarm_l",
        "upper_arm_l",
        "arm_l",
        "l_arm",
        "l_upperarm",
        "left_arm",
        "left_upper_arm",
        "mixamorig:leftarm",
    ),
    "right_arm": (
        "rightarm",
        "rightupperarm",
        "upperarm_r",
        "upper_arm_r",
        "arm_r",
        "r_arm",
        "r_upperarm",
        "right_arm",
        "right_upper_arm",
        "mixamorig:rightarm",
    ),
    "left_leg": (
        "leftupleg",
        "leftupperleg",
        "thigh_l",
        "upperleg_l",
        "upper_leg_l",
        "leg_l",
        "l_leg",
        "l_thigh",
        "left_leg",
        "left_upper_leg",
        "left_thigh",
        "mixamorig:leftupleg",
    ),
    "right_leg": (
        "rightupleg",
        "rightupperleg",
        "thigh_r",
        "upperleg_r",
        "upper_leg_r",
        "leg_r",
        "r_leg",
        "r_thigh",
        "right_leg",
        "right_upper_leg",
        "right_thigh",
        "mixamorig:rightupleg",
    ),
}


def _normalize_bone_name(raw: str) -> str:
    return re.sub(r"[^a-z0-9_:]", "", raw.strip().lower())


def _matches_group(norm_name: str, aliases: tuple[str, ...]) -> bool:
    # Strip common rig namespaces like "mixamorig:" or "armature." before matching
    base = norm_name.split(":")[-1]
    stripped = base.replace("_", "")
    tokens = [t for t in base.split("_") if t]
    for alias in aliases:
        alias_base = alias.split(":")[-1]
        alias_stripped = alias_base.replace("_", "")
        if norm_name == alias or base == alias_base or stripped == alias_stripped:
            return True
        # Allow delimiter-separated prefix (e.g. "j_left_upper_arm" or "bip01_r_arm")
        if base.endswith("_" + alias_base):
            return True
        if len(tokens) >= 2 and alias_base == "_".join(tokens[-2:]):
            return True
    return False


class RigContractCheckExtractor(BaseExtractor):
    name = "rig_contract_check"
    supported_modality = "3d"

    def extract(self, ctx: ExtractorContext) -> ExtractorResult:
        if not ctx.asset_path.exists():
            return ExtractorResult(untested_reason=f"file_not_found:{ctx.asset_path}")

        loaded = parse_gltf(ctx.asset_path)
        if not loaded.gltf:
            return ExtractorResult(
                error="gltf_parse_failed:" + "; ".join(loaded.structural_errors or ["empty gltf"])
            )

        skins = loaded.gltf.get("skins", [])
        nodes = loaded.gltf.get("nodes", [])
        has_skin = bool(skins)

        joint_indices: list[int] = []
        for skin in skins:
            if isinstance(skin, dict):
                for j in skin.get("joints", []):
                    if isinstance(j, int) and 0 <= j < len(nodes):
                        joint_indices.append(j)
        unique_joints = sorted(set(joint_indices))
        bone_count = len(unique_joints)
        bone_names = [
            str(nodes[j].get("name", f"node_{j}")) for j in unique_joints
        ]

        # VRM 1.0 (`VRMC_vrm`) and VRM 0.x (`VRM`) humanoid extension support
        extensions = loaded.gltf.get("extensions", {})
        vrm_bone_keys: list[str] = []
        vrm_detected = False
        if isinstance(extensions, dict):
            vrm1 = extensions.get("VRMC_vrm")
            if isinstance(vrm1, dict):
                vrm_detected = True
                hb1 = vrm1.get("humanoid", {}).get("humanBones", {})
                if isinstance(hb1, dict):
                    vrm_bone_keys.extend(str(k) for k in hb1.keys())
            vrm0 = extensions.get("VRM")
            if isinstance(vrm0, dict):
                vrm_detected = True
                hb0 = vrm0.get("humanoid", {}).get("humanBones", [])
                if isinstance(hb0, list):
                    for entry in hb0:
                        if isinstance(entry, dict) and entry.get("bone"):
                            vrm_bone_keys.append(str(entry["bone"]))

        combined_names = list(bone_names)
        for vk in vrm_bone_keys:
            if vk not in combined_names:
                combined_names.append(vk)
        norm_names = [_normalize_bone_name(name) for name in combined_names]

        rig_standard = ctx.contract.get("rig_standard")
        if not rig_standard:
            return ExtractorResult(
                metrics={
                    "has_skin": has_skin,
                    "vrm_detected": vrm_detected,
                    "bone_count": bone_count,
                    "missing_required_bones_count": 0,
                    "rig_contract_violations": 0,
                },
                evidence={
                    "rig_standard": None,
                    "vrm_detected": vrm_detected,
                    "vrm_humanoid_bones": vrm_bone_keys,
                    "bone_names": bone_names,
                    "missing_bones": [],
                },
            )

        max_bones = int(ctx.contract.get("max_bones", 128))
        missing_bones: list[str] = []
        matched_bones: dict[str, str] = {}
        violations = 0
        issues: list[str] = []

        if not has_skin:
            issues.append("missing_skin")
            violations += 1

        if rig_standard == "humanoid_standard":
            for group, aliases in HUMANOID_CORE_ALIASES.items():
                hit = next(
                    (
                        combined_names[i]
                        for i, nname in enumerate(norm_names)
                        if _matches_group(nname, aliases)
                    ),
                    None,
                )
                if hit is not None:
                    matched_bones[group] = hit
                else:
                    missing_bones.append(group)
            violations += len(missing_bones)
        elif not has_skin:
            missing_bones.append("skin")

        if bone_count > max_bones:
            issues.append(f"bone_count_exceeds_max({bone_count}>{max_bones})")
            violations += 1

        metrics: dict[str, Any] = {
            "has_skin": has_skin,
            "vrm_detected": vrm_detected,
            "bone_count": bone_count,
            "missing_required_bones_count": len(missing_bones),
            "rig_contract_violations": violations,
        }
        evidence: dict[str, Any] = {
            "rig_standard": rig_standard,
            "vrm_detected": vrm_detected,
            "vrm_humanoid_bones": vrm_bone_keys,
            "max_bones": max_bones,
            "bone_names": bone_names,
            "matched_bones": matched_bones,
            "missing_bones": missing_bones,
            "issues": issues,
        }
        return ExtractorResult(metrics=metrics, evidence=evidence)
