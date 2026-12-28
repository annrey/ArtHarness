from __future__ import annotations

import base64
import io
import json
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

GLB_MAGIC = b"glTF"
GLB_VERSION_2 = 2
CHUNK_TYPE_JSON = 0x4E4F534A  # b"JSON"
CHUNK_TYPE_BIN = 0x004E4942   # b"BIN\x00"

COMPONENT_DTYPES: dict[int, tuple[np.dtype, int, float | None]] = {
    5120: (np.dtype("<i1"), 1, 127.0),     # BYTE
    5121: (np.dtype("<u1"), 1, 255.0),     # UNSIGNED_BYTE
    5122: (np.dtype("<i2"), 2, 32767.0),   # SHORT
    5123: (np.dtype("<u2"), 2, 65535.0),   # UNSIGNED_SHORT
    5125: (np.dtype("<u4"), 4, None),      # UNSIGNED_INT
    5126: (np.dtype("<f4"), 4, None),      # FLOAT
}

TYPE_COMPONENT_COUNTS: dict[str, int] = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


@dataclass
class LoadedGltf:
    path: Path
    format: str  # "glb" or "gltf"
    gltf: dict[str, Any] = field(default_factory=dict)
    buffers: list[bytes] = field(default_factory=list)
    structural_errors: list[str] = field(default_factory=list)
    structural_warnings: list[str] = field(default_factory=list)


def _decode_data_uri(uri: str) -> bytes | None:
    if not uri.startswith("data:"):
        return None
    header, sep, payload = uri.partition(",")
    if not sep:
        return None
    if ";base64" in header:
        return base64.b64decode(payload)
    return payload.encode("latin1")


def _load_external_buffers(
    gltf: dict[str, Any], base_dir: Path, bin_chunk: bytes | None, errors: list[str]
) -> list[bytes]:
    buffers: list[bytes] = []
    raw_buffers = gltf.get("buffers", [])
    if not isinstance(raw_buffers, list):
        errors.append("gltf.buffers must be a list")
        return buffers

    for idx, buf in enumerate(raw_buffers):
        if not isinstance(buf, dict):
            errors.append(f"buffers[{idx}] must be an object")
            buffers.append(b"")
            continue
        uri = buf.get("uri")
        if uri is None:
            if idx == 0 and bin_chunk is not None:
                buffers.append(bin_chunk)
            else:
                errors.append(f"buffers[{idx}] missing uri and no BIN chunk available")
                buffers.append(b"")
        elif isinstance(uri, str) and uri.startswith("data:"):
            try:
                decoded = _decode_data_uri(uri)
                if decoded is None:
                    errors.append(f"buffers[{idx}] invalid data URI")
                    buffers.append(b"")
                else:
                    buffers.append(decoded)
            except Exception as exc:
                errors.append(f"buffers[{idx}] failed to decode data URI: {exc}")
                buffers.append(b"")
        elif isinstance(uri, str):
            target = (base_dir / uri).resolve()
            if not target.exists():
                errors.append(f"buffers[{idx}] external file not found: {uri}")
                buffers.append(b"")
            else:
                buffers.append(target.read_bytes())
        else:
            errors.append(f"buffers[{idx}].uri must be a string")
            buffers.append(b"")

    if not raw_buffers and bin_chunk is not None:
        buffers.append(bin_chunk)
    return buffers


def _validate_structure(loaded: LoadedGltf) -> None:
    gltf = loaded.gltf
    errors = loaded.structural_errors
    warnings = loaded.structural_warnings

    asset = gltf.get("asset")
    if not isinstance(asset, dict):
        errors.append("missing or invalid asset object")
    else:
        version = str(asset.get("version", ""))
        if not version.startswith("2."):
            errors.append(f"unsupported glTF asset.version: {version!r} (expected 2.x)")

    buffer_views = gltf.get("bufferViews", [])
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])
    nodes = gltf.get("nodes", [])
    skins = gltf.get("skins", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])

    # Buffers byteLength consistency
    for i, buf in enumerate(gltf.get("buffers", [])):
        if isinstance(buf, dict):
            declared = buf.get("byteLength")
            if not isinstance(declared, int) or declared < 0:
                errors.append(f"buffers[{i}].byteLength must be a non-negative integer")
            elif i < len(loaded.buffers) and len(loaded.buffers[i]) < declared:
                errors.append(
                    f"buffers[{i}] truncated: actual {len(loaded.buffers[i])} bytes < declared {declared}"
                )

    # BufferViews bounds
    for i, bv in enumerate(buffer_views):
        if not isinstance(bv, dict):
            errors.append(f"bufferViews[{i}] must be an object")
            continue
        buf_idx = bv.get("buffer")
        byte_offset = bv.get("byteOffset", 0)
        byte_length = bv.get("byteLength")
        if not isinstance(buf_idx, int) or not (0 <= buf_idx < len(loaded.buffers)):
            errors.append(f"bufferViews[{i}].buffer index out of range: {buf_idx!r}")
            continue
        if not isinstance(byte_offset, int) or byte_offset < 0:
            errors.append(f"bufferViews[{i}].byteOffset must be >= 0")
            continue
        if not isinstance(byte_length, int) or byte_length <= 0:
            errors.append(f"bufferViews[{i}].byteLength must be > 0")
            continue
        if byte_offset + byte_length > len(loaded.buffers[buf_idx]):
            errors.append(
                f"bufferViews[{i}] out of buffer[{buf_idx}] bounds "
                f"({byte_offset} + {byte_length} > {len(loaded.buffers[buf_idx])})"
            )

    # Accessors integrity
    for i, acc in enumerate(accessors):
        if not isinstance(acc, dict):
            errors.append(f"accessors[{i}] must be an object")
            continue
        comp_type = acc.get("componentType")
        acc_type = acc.get("type")
        count = acc.get("count")
        if comp_type not in COMPONENT_DTYPES:
            errors.append(f"accessors[{i}].componentType invalid: {comp_type!r}")
            continue
        if acc_type not in TYPE_COMPONENT_COUNTS:
            errors.append(f"accessors[{i}].type invalid: {acc_type!r}")
            continue
        if not isinstance(count, int) or count < 0:
            errors.append(f"accessors[{i}].count must be >= 0")
            continue

        bv_idx = acc.get("bufferView")
        if bv_idx is None:
            continue
        if not isinstance(bv_idx, int) or not (0 <= bv_idx < len(buffer_views)):
            errors.append(f"accessors[{i}].bufferView index out of range: {bv_idx!r}")
            continue
        bv = buffer_views[bv_idx]
        if not isinstance(bv, dict):
            continue
        _, comp_size, _ = COMPONENT_DTYPES[comp_type]
        elem_size = comp_size * TYPE_COMPONENT_COUNTS[acc_type]
        stride = bv.get("byteStride") or elem_size
        if stride < elem_size:
            errors.append(f"accessors[{i}] bufferView byteStride {stride} < element size {elem_size}")
            continue
        acc_offset = acc.get("byteOffset", 0)
        if not isinstance(acc_offset, int) or acc_offset < 0:
            errors.append(f"accessors[{i}].byteOffset must be >= 0")
            continue
        bv_len = bv.get("byteLength", 0)
        if count > 0:
            required = acc_offset + stride * (count - 1) + elem_size
            if required > bv_len:
                errors.append(
                    f"accessors[{i}] exceeds bufferView[{bv_idx}] length ({required} > {bv_len})"
                )

    # Meshes & primitives
    for m_idx, mesh in enumerate(meshes):
        if not isinstance(mesh, dict):
            errors.append(f"meshes[{m_idx}] must be an object")
            continue
        prims = mesh.get("primitives", [])
        if not isinstance(prims, list):
            errors.append(f"meshes[{m_idx}].primitives must be a list")
            continue
        for p_idx, prim in enumerate(prims):
            if not isinstance(prim, dict):
                errors.append(f"meshes[{m_idx}].primitives[{p_idx}] must be an object")
                continue
            attrs = prim.get("attributes", {})
            if not isinstance(attrs, dict) or "POSITION" not in attrs:
                errors.append(f"meshes[{m_idx}].primitives[{p_idx}] missing POSITION attribute")
                pos_count = None
            else:
                pos_idx = attrs["POSITION"]
                if not isinstance(pos_idx, int) or not (0 <= pos_idx < len(accessors)):
                    errors.append(
                        f"meshes[{m_idx}].primitives[{p_idx}].attributes.POSITION out of range: {pos_idx!r}"
                    )
                    pos_count = None
                else:
                    pos_count = accessors[pos_idx].get("count")

            if isinstance(attrs, dict):
                for attr_name, acc_idx in attrs.items():
                    if not isinstance(acc_idx, int) or not (0 <= acc_idx < len(accessors)):
                        errors.append(
                            f"meshes[{m_idx}].primitives[{p_idx}].attributes.{attr_name} out of range: {acc_idx!r}"
                        )

            ind_idx = prim.get("indices")
            if ind_idx is not None:
                if not isinstance(ind_idx, int) or not (0 <= ind_idx < len(accessors)):
                    errors.append(
                        f"meshes[{m_idx}].primitives[{p_idx}].indices out of range: {ind_idx!r}"
                    )
                elif pos_count is not None:
                    try:
                        inds = read_accessor(loaded, ind_idx).reshape(-1)
                        if inds.size > 0 and int(np.max(inds)) >= int(pos_count):
                            errors.append(
                                f"meshes[{m_idx}].primitives[{p_idx}] index {int(np.max(inds))} "
                                f">= POSITION count {pos_count}"
                            )
                    except Exception as exc:
                        errors.append(
                            f"meshes[{m_idx}].primitives[{p_idx}] failed reading indices: {exc}"
                        )

            mat_idx = prim.get("material")
            if mat_idx is not None and (
                not isinstance(mat_idx, int) or not (0 <= mat_idx < len(materials))
            ):
                errors.append(
                    f"meshes[{m_idx}].primitives[{p_idx}].material index out of range: {mat_idx!r}"
                )

    # Nodes & cycle detection
    for n_idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"nodes[{n_idx}] must be an object")
            continue
        mesh_idx = node.get("mesh")
        if mesh_idx is not None and (
            not isinstance(mesh_idx, int) or not (0 <= mesh_idx < len(meshes))
        ):
            errors.append(f"nodes[{n_idx}].mesh index out of range: {mesh_idx!r}")
        skin_idx = node.get("skin")
        if skin_idx is not None and (
            not isinstance(skin_idx, int) or not (0 <= skin_idx < len(skins))
        ):
            errors.append(f"nodes[{n_idx}].skin index out of range: {skin_idx!r}")
        for child_idx in node.get("children", []):
            if not isinstance(child_idx, int) or not (0 <= child_idx < len(nodes)):
                errors.append(f"nodes[{n_idx}].children index out of range: {child_idx!r}")

    # Cycle detection via DFS coloring (0=unvisited, 1=visiting, 2=done)
    color = [0] * len(nodes)

    def _visit(idx: int) -> None:
        if color[idx] == 1:
            errors.append(f"scene graph cycle detected involving node {idx}")
            return
        if color[idx] == 2:
            return
        color[idx] = 1
        node = nodes[idx]
        if isinstance(node, dict):
            for c in node.get("children", []):
                if isinstance(c, int) and 0 <= c < len(nodes):
                    _visit(c)
        color[idx] = 2

    for i in range(len(nodes)):
        if color[i] == 0:
            _visit(i)

    # Skins
    for s_idx, skin in enumerate(skins):
        if not isinstance(skin, dict):
            errors.append(f"skins[{s_idx}] must be an object")
            continue
        joints = skin.get("joints", [])
        if not isinstance(joints, list) or len(joints) == 0:
            errors.append(f"skins[{s_idx}].joints must be a non-empty list")
            continue
        for j in joints:
            if not isinstance(j, int) or not (0 <= j < len(nodes)):
                errors.append(f"skins[{s_idx}].joints contains invalid node index: {j!r}")
        ibm_idx = skin.get("inverseBindMatrices")
        if ibm_idx is not None:
            if not isinstance(ibm_idx, int) or not (0 <= ibm_idx < len(accessors)):
                errors.append(f"skins[{s_idx}].inverseBindMatrices out of range: {ibm_idx!r}")
            else:
                ibm_count = accessors[ibm_idx].get("count")
                if ibm_count != len(joints):
                    errors.append(
                        f"skins[{s_idx}].inverseBindMatrices count ({ibm_count}) "
                        f"!= joints count ({len(joints)})"
                    )

    # Textures & images
    for t_idx, tex in enumerate(textures):
        if not isinstance(tex, dict):
            errors.append(f"textures[{t_idx}] must be an object")
            continue
        src_idx = tex.get("source")
        if src_idx is not None and (
            not isinstance(src_idx, int) or not (0 <= src_idx < len(images))
        ):
            errors.append(f"textures[{t_idx}].source index out of range: {src_idx!r}")

    for img_idx, img in enumerate(images):
        if not isinstance(img, dict):
            errors.append(f"images[{img_idx}] must be an object")
            continue
        bv_idx = img.get("bufferView")
        if bv_idx is not None and (
            not isinstance(bv_idx, int) or not (0 <= bv_idx < len(buffer_views))
        ):
            errors.append(f"images[{img_idx}].bufferView index out of range: {bv_idx!r}")
        elif bv_idx is None and not img.get("uri"):
            warnings.append(f"images[{img_idx}] has neither bufferView nor uri")


def parse_gltf(path: Path) -> LoadedGltf:
    """Parse a binary .glb/.vrm or JSON .gltf file without crashing on corrupted inputs."""
    suffix = path.suffix.lower()
    fmt = "glb" if suffix in (".glb", ".vrm") else "gltf"
    loaded = LoadedGltf(path=path, format=fmt)

    if not path.exists():
        loaded.structural_errors.append(f"file not found: {path}")
        return loaded

    try:
        raw = path.read_bytes()
    except Exception as exc:
        loaded.structural_errors.append(f"failed reading file: {exc}")
        return loaded

    if fmt == "glb" or raw[:4] == GLB_MAGIC:
        loaded.format = "glb"
        if len(raw) < 12:
            loaded.structural_errors.append(f"GLB header truncated ({len(raw)} < 12 bytes)")
            return loaded
        magic = raw[:4]
        version, total_length = struct.unpack_from("<II", raw, 4)
        if magic != GLB_MAGIC:
            loaded.structural_errors.append(f"invalid GLB magic: {magic!r} (expected b'glTF')")
            return loaded
        if version != GLB_VERSION_2:
            loaded.structural_errors.append(f"unsupported GLB version: {version} (expected 2)")
            return loaded
        if total_length > len(raw):
            loaded.structural_errors.append(
                f"GLB file truncated: declared length {total_length} > actual {len(raw)}"
            )
            return loaded
        if total_length < 12:
            loaded.structural_errors.append(f"GLB declared total length invalid: {total_length}")
            return loaded

        offset = 12
        json_chunk: bytes | None = None
        bin_chunk: bytes | None = None
        while offset < total_length:
            if offset + 8 > total_length:
                loaded.structural_errors.append(
                    f"GLB chunk header truncated at byte {offset}"
                )
                return loaded
            chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
            offset += 8
            if offset + chunk_len > total_length:
                loaded.structural_errors.append(
                    f"GLB chunk exceeds declared length ({offset + chunk_len} > {total_length})"
                )
                return loaded
            chunk_data = raw[offset : offset + chunk_len]
            offset += chunk_len
            if chunk_type == CHUNK_TYPE_JSON and json_chunk is None:
                json_chunk = chunk_data
            elif chunk_type == CHUNK_TYPE_BIN and bin_chunk is None:
                bin_chunk = chunk_data

        if json_chunk is None:
            loaded.structural_errors.append("GLB missing JSON chunk")
            return loaded
        try:
            parsed = json.loads(json_chunk.decode("utf-8"))
        except Exception as exc:
            loaded.structural_errors.append(f"GLB JSON chunk parse error: {exc}")
            return loaded
        if not isinstance(parsed, dict):
            loaded.structural_errors.append("GLB JSON chunk must decode to an object")
            return loaded
        loaded.gltf = parsed
        loaded.buffers = _load_external_buffers(
            parsed, path.parent, bin_chunk, loaded.structural_errors
        )
    else:
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            loaded.structural_errors.append(f"glTF JSON parse error: {exc}")
            return loaded
        if not isinstance(parsed, dict):
            loaded.structural_errors.append("glTF root must be a JSON object")
            return loaded
        loaded.gltf = parsed
        loaded.buffers = _load_external_buffers(
            parsed, path.parent, None, loaded.structural_errors
        )

    _validate_structure(loaded)
    return loaded


def read_accessor(loaded: LoadedGltf, accessor_idx: int) -> np.ndarray:
    """Decode a glTF accessor into a numpy array of shape (count,) or (count, n_comp)."""
    accessors = loaded.gltf.get("accessors", [])
    buffer_views = loaded.gltf.get("bufferViews", [])
    acc = accessors[accessor_idx]
    comp_type = int(acc["componentType"])
    acc_type = str(acc["type"])
    count = int(acc["count"])
    normalized = bool(acc.get("normalized", False))

    dtype, comp_size, norm_scale = COMPONENT_DTYPES[comp_type]
    n_comp = TYPE_COMPONENT_COUNTS[acc_type]
    if count == 0:
        out_dtype = np.float64 if normalized else dtype
        shape = (0,) if n_comp == 1 else (0, n_comp)
        return np.empty(shape, dtype=out_dtype)

    bv_idx = acc.get("bufferView")
    if bv_idx is None:
        out_dtype = np.float64 if normalized else dtype
        shape = (count,) if n_comp == 1 else (count, n_comp)
        return np.zeros(shape, dtype=out_dtype)

    bv = buffer_views[int(bv_idx)]
    buf = loaded.buffers[int(bv["buffer"])]
    bv_offset = int(bv.get("byteOffset", 0))
    acc_offset = int(acc.get("byteOffset", 0))
    elem_size = comp_size * n_comp
    stride = int(bv.get("byteStride") or elem_size)
    start = bv_offset + acc_offset

    if stride == elem_size:
        arr = np.frombuffer(buf, dtype=dtype, count=count * n_comp, offset=start).copy()
        arr = arr.reshape((count, n_comp))
    else:
        arr = np.empty((count, n_comp), dtype=dtype)
        for i in range(count):
            row_start = start + i * stride
            arr[i] = np.frombuffer(buf, dtype=dtype, count=n_comp, offset=row_start)

    if normalized and norm_scale is not None:
        arr = np.clip(arr.astype(np.float64) / norm_scale, -1.0, 1.0)
    if n_comp == 1:
        return arr.reshape((count,))
    return arr


def decode_image(loaded: LoadedGltf, image_idx: int) -> Image.Image | None:
    """Decode an embedded or external glTF image into a Pillow Image."""
    images = loaded.gltf.get("images", [])
    if not (0 <= image_idx < len(images)):
        return None
    img_def = images[image_idx]
    if not isinstance(img_def, dict):
        return None

    img_bytes: bytes | None = None
    bv_idx = img_def.get("bufferView")
    if isinstance(bv_idx, int):
        bvs = loaded.gltf.get("bufferViews", [])
        if 0 <= bv_idx < len(bvs):
            bv = bvs[bv_idx]
            buf_idx = bv.get("buffer")
            if isinstance(buf_idx, int) and 0 <= buf_idx < len(loaded.buffers):
                off = int(bv.get("byteOffset", 0))
                length = int(bv.get("byteLength", 0))
                img_bytes = loaded.buffers[buf_idx][off : off + length]
    elif isinstance(img_def.get("uri"), str):
        uri = img_def["uri"]
        if uri.startswith("data:"):
            img_bytes = _decode_data_uri(uri)
        else:
            target = (loaded.path.parent / uri).resolve()
            if target.exists():
                img_bytes = target.read_bytes()

    if not img_bytes:
        return None
    with Image.open(io.BytesIO(img_bytes)) as im:
        return im.copy()


def _quat_to_mat4(q: list[float] | tuple[float, ...]) -> np.ndarray:
    x, y, z, w = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    n = x * x + y * y + z * z + w * w
    if n > 0.0:
        s = 2.0 / n
    else:
        return np.eye(4, dtype=np.float64)
    xx, yy, zz = x * x * s, y * y * s, z * z * s
    xy, xz, yz = x * y * s, x * z * s, y * z * s
    wx, wy, wz = w * x * s, w * y * s, w * z * s
    return np.array(
        [
            [1.0 - (yy + zz), xy - wz, xz + wy, 0.0],
            [xy + wz, 1.0 - (xx + zz), yz - wx, 0.0],
            [xz - wy, yz + wx, 1.0 - (xx + yy), 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def _node_local_matrix(node: dict[str, Any]) -> np.ndarray:
    if "matrix" in node and isinstance(node["matrix"], list) and len(node["matrix"]) == 16:
        # glTF stores matrices in column-major order
        return np.array(node["matrix"], dtype=np.float64).reshape((4, 4), order="F")

    t = node.get("translation", [0.0, 0.0, 0.0])
    r = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = node.get("scale", [1.0, 1.0, 1.0])

    t_mat = np.eye(4, dtype=np.float64)
    t_mat[0, 3], t_mat[1, 3], t_mat[2, 3] = float(t[0]), float(t[1]), float(t[2])
    r_mat = _quat_to_mat4(r)
    s_mat = np.diag([float(s[0]), float(s[1]), float(s[2]), 1.0])
    return t_mat @ r_mat @ s_mat


def compute_node_world_transforms(gltf: dict[str, Any]) -> dict[int, np.ndarray]:
    """Compute world 4x4 float64 transform matrices for all nodes."""
    nodes = gltf.get("nodes", [])
    if not isinstance(nodes, list) or not nodes:
        return {}

    child_set: set[int] = set()
    for node in nodes:
        if isinstance(node, dict):
            for c in node.get("children", []):
                if isinstance(c, int) and 0 <= c < len(nodes):
                    child_set.add(c)

    scenes = gltf.get("scenes", [])
    default_scene = gltf.get("scene")
    roots: list[int] = []
    if isinstance(default_scene, int) and 0 <= default_scene < len(scenes):
        roots = [
            n for n in scenes[default_scene].get("nodes", []) if isinstance(n, int) and 0 <= n < len(nodes)
        ]
    if not roots:
        roots = [i for i in range(len(nodes)) if i not in child_set]

    world: dict[int, np.ndarray] = {}

    def _traverse(idx: int, parent_mat: np.ndarray, stack: set[int]) -> None:
        if idx in stack:
            return
        stack.add(idx)
        node = nodes[idx]
        if isinstance(node, dict):
            mat = parent_mat @ _node_local_matrix(node)
            world[idx] = mat
            for c in node.get("children", []):
                if isinstance(c, int) and 0 <= c < len(nodes):
                    _traverse(c, mat, stack)
        stack.remove(idx)

    identity = np.eye(4, dtype=np.float64)
    for r in roots:
        _traverse(r, identity, set())

    # Include any disconnected nodes not reachable from default scene
    for i in range(len(nodes)):
        if i not in world:
            _traverse(i, identity, set())
    return world


def primitive_triangle_indices(
    loaded: LoadedGltf, prim: dict[str, Any], vertex_count: int
) -> np.ndarray:
    """Return (T, 3) int64 triangle indices for a glTF mesh primitive."""
    mode = int(prim.get("mode", 4))
    if mode not in (4, 5, 6):
        return np.empty((0, 3), dtype=np.int64)

    ind_idx = prim.get("indices")
    if isinstance(ind_idx, int):
        raw = read_accessor(loaded, ind_idx).reshape(-1).astype(np.int64)
    else:
        raw = np.arange(vertex_count, dtype=np.int64)

    n = int(raw.shape[0])
    if mode == 4:  # TRIANGLES
        tri_count = n // 3
        if tri_count == 0:
            return np.empty((0, 3), dtype=np.int64)
        return raw[: tri_count * 3].reshape((tri_count, 3))
    if mode == 5:  # TRIANGLE_STRIP
        if n < 3:
            return np.empty((0, 3), dtype=np.int64)
        tris = []
        for i in range(n - 2):
            if i % 2 == 0:
                tris.append([raw[i], raw[i + 1], raw[i + 2]])
            else:
                tris.append([raw[i + 1], raw[i], raw[i + 2]])
        return np.array(tris, dtype=np.int64)
    # mode == 6: TRIANGLE_FAN
    if n < 3:
        return np.empty((0, 3), dtype=np.int64)
    return np.array([[raw[0], raw[i], raw[i + 1]] for i in range(1, n - 1)], dtype=np.int64)
