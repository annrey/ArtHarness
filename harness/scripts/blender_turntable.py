"""Headless Blender turntable renderer scaffold for ArtHarness P3.

Usage:
    blender --background --python harness/scripts/blender_turntable.py -- \
        --input assets/character/chr_hero_v01/export/chr_hero_v01.glb \
        --output-dir assets/character/chr_hero_v01/renders/turntable/<sha12> \
        --views front,back,left,right,three_quarter,top \
        --resolution 512
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

try:
    import bpy  # type: ignore[import-not-found]
    from mathutils import Vector  # type: ignore[import-not-found]
except ImportError as exc:
    sys.stderr.write(
        "This script must be executed inside Blender (`blender --background --python ...`).\n"
    )
    raise SystemExit(1) from exc

VIEW_DIRECTIONS: dict[str, tuple[float, float, float]] = {
    "front": (0.0, -1.0, 0.12),
    "back": (0.0, 1.0, 0.12),
    "left": (-1.0, 0.0, 0.12),
    "right": (1.0, 0.0, 0.12),
    "three_quarter": (0.72, -0.72, 0.38),
    "top": (0.0, -0.15, 1.0),
    "closeup": (0.35, -1.0, 0.25),
}


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Render studio turntable views for a glTF/GLB asset.")
    parser.add_argument("--input", required=True, type=Path, help="Input .glb/.gltf path.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output directory for view PNGs.")
    parser.add_argument(
        "--views",
        default="front,back,left,right,three_quarter,top",
        help="Comma-separated canonical camera views.",
    )
    parser.add_argument("--resolution", default=512, type=int, help="Square render resolution in px.")
    return parser.parse_args(argv)


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _compute_world_bounds() -> tuple[Vector, Vector, float]:
    mesh_objs = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not mesh_objs:
        return Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), 1.5
    mins = [math.inf, math.inf, math.inf]
    maxs = [-math.inf, -math.inf, -math.inf]
    for obj in mesh_objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            for i in range(3):
                mins[i] = min(mins[i], wc[i])
                maxs[i] = max(maxs[i], wc[i])
    bmin = Vector(mins)
    bmax = Vector(maxs)
    center = (bmin + bmax) * 0.5
    size = max(maxs[i] - mins[i] for i in range(3))
    return bmin, bmax, max(size, 0.25)


def _setup_studio_lighting(center: Vector, radius: float) -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ArtHarnessStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        # Neutral desaturated warm paper background
        bg.inputs[0].default_value = (0.76, 0.74, 0.69, 1.0)
        bg.inputs[1].default_value = 0.65

    lights = [
        ("KeyLight", "AREA", (radius * 1.8, -radius * 1.9, radius * 2.2), 250.0 * radius),
        ("FillLight", "AREA", (-radius * 2.0, -radius * 1.2, radius * 1.0), 100.0 * radius),
        ("RimLight", "AREA", (0.0, radius * 2.2, radius * 1.8), 180.0 * radius),
    ]
    for name, ltype, loc, energy in lights:
        ldata = bpy.data.lights.new(name=name, type=ltype)
        ldata.energy = energy
        if ltype == "AREA":
            ldata.size = radius * 1.2
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = center + Vector(loc)
        direction = center - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _create_camera(center: Vector) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new(name="TurntableCam")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("TurntableCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    cam_obj.location = center + Vector((0.0, -3.0, 0.5))
    return cam_obj


def main() -> None:
    args = _parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    _clear_scene()

    bpy.ops.import_scene.gltf(filepath=str(args.input.resolve()))
    bmin, bmax, size = _compute_world_bounds()
    center = (bmin + bmax) * 0.5
    radius = size * 0.5
    _setup_studio_lighting(center, radius)
    cam_obj = _create_camera(center)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
    scene.render.resolution_x = args.resolution
    scene.render.resolution_y = args.resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = True

    views = [v.strip() for v in args.views.split(",") if v.strip()]
    base_dist = size * 2.15
    for view in views:
        raw_dir = VIEW_DIRECTIONS.get(view)
        if raw_dir is None:
            continue
        vec = Vector(raw_dir).normalized()
        dist = base_dist * 0.55 if view == "closeup" else base_dist
        target = center + Vector((0.0, 0.0, radius * 0.35)) if view == "closeup" else center
        cam_obj.location = target + vec * dist
        cam_obj.rotation_euler = (target - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str((args.output_dir / f"{view}.png").resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
