from __future__ import annotations

import io
import json
import struct
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

CHUNK_TYPE_JSON = 0x4E4F534A
CHUNK_TYPE_BIN = 0x004E4942

HUMANOID_BONE_NAMES = [
    "hips",
    "spine",
    "head",
    "left_arm",
    "right_arm",
    "left_leg",
    "right_leg",
]


def _align4(buf: bytearray, pad_byte: bytes = b"\x00") -> None:
    rem = len(buf) % 4
    if rem:
        buf.extend(pad_byte * (4 - rem))


def _encode_png(rgb: tuple[int, int, int], size: int) -> bytes:
    img = Image.new("RGB", (size, size), color=rgb)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def pack_glb(gltf_dict: dict[str, Any], bin_data: bytes) -> bytes:
    json_bytes = bytearray(json.dumps(gltf_dict, separators=(",", ":")).encode("utf-8"))
    _align4(json_bytes, b" ")
    bin_bytes = bytearray(bin_data)
    _align4(bin_bytes, b"\x00")

    chunks = struct.pack("<II", len(json_bytes), CHUNK_TYPE_JSON) + bytes(json_bytes)
    if bin_bytes:
        chunks += struct.pack("<II", len(bin_bytes), CHUNK_TYPE_BIN) + bytes(bin_bytes)

    total_len = 12 + len(chunks)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    return header + chunks


def build_test_glb(
    dest: Path,
    *,
    num_quads: int = 2,
    texture_size: int = 128,
    base_color_rgb: tuple[int, int, int] = (200, 192, 175),
    metallic_factor: float = 0.05,
    roughness_factor: float = 0.85,
    mr_texture_rgb: tuple[int, int, int] | None = None,
    material_count: int = 1,
    y_offset: float = 0.0,
    node_scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    include_uv: bool = True,
    uv_scale: float = 1.0,
    include_skin: bool = True,
    bone_names: list[str] | None = None,
    corrupt_bytes: bool = False,
) -> Path:
    """Synthesize a real GLB 2.0 binary file for deterministic P3 testing."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if corrupt_bytes:
        # Invalid GLB magic + truncated JSON chunk
        dest.write_bytes(b"NOPE" + struct.pack("<II", 2, 16) + b"\x00\x00\x00\x00")
        return dest

    bin_buf = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []

    def _add_bv(data: bytes, target: int | None = None) -> int:
        _align4(bin_buf, b"\x00")
        off = len(bin_buf)
        bin_buf.extend(data)
        bv: dict[str, Any] = {
            "buffer": 0,
            "byteOffset": off,
            "byteLength": len(data),
        }
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    # Build non-overlapping tiled quads grounded at y=0 (height 1.8m for character feel)
    positions: list[list[float]] = []
    normals: list[list[float]] = []
    uvs: list[list[float]] = []
    indices: list[int] = []

    cols = max(1, int(np.ceil(np.sqrt(num_quads))))
    rows = max(1, int(np.ceil(num_quads / cols)))
    cell_u = uv_scale / cols
    cell_v = uv_scale / rows

    for q in range(num_quads):
        col = q % cols
        row = q // cols
        x0 = -0.5 + (col / cols)
        x1 = x0 + (0.8 / cols)
        y0 = y_offset + (row / rows) * 1.8
        y1 = y0 + (1.6 / rows)
        z = (q % 3) * 0.01

        base = len(positions)
        positions.extend(
            [
                [x0, y0, z],
                [x1, y0, z],
                [x1, y1, z],
                [x0, y1, z],
            ]
        )
        normals.extend([[0.0, 0.0, 1.0]] * 4)

        u0 = col * cell_u
        u1 = (col + 0.9) * cell_u
        v0 = row * cell_v
        v1 = (row + 0.9) * cell_v
        uvs.extend([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    pos_arr = np.array(positions, dtype="<f4")
    norm_arr = np.array(normals, dtype="<f4")
    ind_arr = np.array(indices, dtype="<u4")

    pos_bv = _add_bv(pos_arr.tobytes(), target=34962)
    pos_acc = len(accessors)
    accessors.append(
        {
            "bufferView": pos_bv,
            "componentType": 5126,
            "count": int(pos_arr.shape[0]),
            "type": "VEC3",
            "min": [float(v) for v in np.min(pos_arr, axis=0)],
            "max": [float(v) for v in np.max(pos_arr, axis=0)],
        }
    )

    norm_bv = _add_bv(norm_arr.tobytes(), target=34962)
    norm_acc = len(accessors)
    accessors.append(
        {
            "bufferView": norm_bv,
            "componentType": 5126,
            "count": int(norm_arr.shape[0]),
            "type": "VEC3",
        }
    )

    attrs: dict[str, int] = {"POSITION": pos_acc, "NORMAL": norm_acc}
    if include_uv:
        uv_arr = np.array(uvs, dtype="<f4")
        uv_bv = _add_bv(uv_arr.tobytes(), target=34962)
        uv_acc = len(accessors)
        accessors.append(
            {
                "bufferView": uv_bv,
                "componentType": 5126,
                "count": int(uv_arr.shape[0]),
                "type": "VEC2",
            }
        )
        attrs["TEXCOORD_0"] = uv_acc

    ind_bv = _add_bv(ind_arr.tobytes(), target=34963)
    ind_acc = len(accessors)
    accessors.append(
        {
            "bufferView": ind_bv,
            "componentType": 5125,
            "count": int(ind_arr.shape[0]),
            "type": "SCALAR",
        }
    )

    # Embedded baseColor texture
    bc_bytes = _encode_png(base_color_rgb, texture_size)
    bc_bv = _add_bv(bc_bytes)
    images: list[dict[str, Any]] = [{"bufferView": bc_bv, "mimeType": "image/png"}]
    textures: list[dict[str, Any]] = [{"source": 0}]

    mr_tex_info: dict[str, Any] | None = None
    if mr_texture_rgb is not None:
        mr_bytes = _encode_png(mr_texture_rgb, min(texture_size, 64))
        mr_bv = _add_bv(mr_bytes)
        images.append({"bufferView": mr_bv, "mimeType": "image/png"})
        textures.append({"source": 1})
        mr_tex_info = {"index": 1}

    materials: list[dict[str, Any]] = []
    for i in range(material_count):
        pbr: dict[str, Any] = {
            "baseColorTexture": {"index": 0},
            "metallicFactor": metallic_factor,
            "roughnessFactor": roughness_factor,
        }
        if mr_tex_info is not None:
            pbr["metallicRoughnessTexture"] = mr_tex_info
        materials.append({"name": f"mat_{i}", "pbrMetallicRoughness": pbr})

    nodes: list[dict[str, Any]] = [
        {
            "name": "character_mesh",
            "mesh": 0,
            "scale": list(node_scale),
        }
    ]
    scene_nodes = [0]
    skins: list[dict[str, Any]] = []

    if include_skin:
        names = bone_names if bone_names is not None else list(HUMANOID_BONE_NAMES)
        joint_ids: list[int] = []
        for idx, bname in enumerate(names):
            node_obj: dict[str, Any] = {"name": bname}
            if idx + 1 < len(names):
                node_obj["children"] = [len(nodes) + 1]
            nodes.append(node_obj)
            joint_ids.append(len(nodes) - 1)
        nodes[0]["skin"] = 0
        scene_nodes.append(joint_ids[0])
        ibm = np.tile(np.eye(4, dtype="<f4").reshape(-1), (len(joint_ids), 1))
        ibm_bv = _add_bv(ibm.tobytes())
        ibm_acc = len(accessors)
        accessors.append(
            {
                "bufferView": ibm_bv,
                "componentType": 5126,
                "count": len(joint_ids),
                "type": "MAT4",
            }
        )
        skins.append(
            {
                "name": "humanoid_rig",
                "joints": joint_ids,
                "inverseBindMatrices": ibm_acc,
            }
        )

    gltf_dict: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "artharness-test-factory"},
        "scene": 0,
        "scenes": [{"nodes": scene_nodes}],
        "nodes": nodes,
        "meshes": [
            {
                "name": "body",
                "primitives": [
                    {
                        "attributes": attrs,
                        "indices": ind_acc,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": materials,
        "textures": textures,
        "images": images,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }
    if skins:
        gltf_dict["skins"] = skins

    dest.write_bytes(pack_glb(gltf_dict, bytes(bin_buf)))
    return dest
