"""
Pictures for judging a new rig by eye: the same clips and frames of two versions of a character side by side
(e.g. the old weights and the new ones), whole figure and a close-up of the shoulders, front and back.

    blender --background --factory-startup --python Tools/Blender/rig_compare.py -- \
        --before Projects/GraveCrown/res/Models/Characters/GraveKing/grave_king.gltf \
        --after out/rerig/GraveKing/grave_king.gltf --out out/rerig/GraveKing/compare \
        --clips Attack_Light_1,Attack_Heavy,Block,Run,Idle

For every clip three moments (a quarter, half and three quarters through) are rendered; each picture is one PNG
with the 'before' on the left and the 'after' on the right. Plain grey studio light: the shape is what is judged
"""

import argparse
import os
import sys

import bpy
import numpy
from mathutils import Vector


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--clips", required=True)
    parser.add_argument("--moments", default="0.25,0.5,0.75")
    parser.add_argument("--size", type=int, default=640)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def load(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    new = [o for o in bpy.data.objects if o not in before]
    armature = next(o for o in new if o.type == "ARMATURE")
    meshes = [o for o in new if o.type == "MESH"]
    actions = {}
    for action in bpy.data.actions:
        if action.get("rig_compare_owner") is None:
            action["rig_compare_owner"] = name
        if action["rig_compare_owner"] == name:
            actions[action.name.split(".")[0] if action.name.count(".") and action.name.rsplit(".", 1)[1].isdigit()
                    else action.name] = action
    return {"armature": armature, "meshes": meshes, "actions": actions}


def show_only(character, everyone):
    for other in everyone:
        for obj in [other["armature"]] + other["meshes"]:
            obj.hide_render = other is not character


def points_of(character):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = []
    for mesh in character["meshes"]:
        evaluated = mesh.evaluated_get(depsgraph)
        co = numpy.empty(len(evaluated.data.vertices) * 3)
        evaluated.data.vertices.foreach_get("co", co)
        matrix = numpy.array(mesh.matrix_world)
        result.append(co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3])
    return numpy.vstack(result)


def bone_position(character, name):
    armature = character["armature"]
    return armature.matrix_world @ armature.pose.bones[name].head


def aim(center, size, direction):
    camera = bpy.context.scene.camera
    camera.data.ortho_scale = size
    camera.location = center + direction * (size * 3)
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera.data.clip_end = size * 10


def render_to(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def side_by_side(left, right, out):
    a = bpy.data.images.load(left)
    b = bpy.data.images.load(right)
    width, height = a.size
    pa = numpy.array(a.pixels[:]).reshape(height, width, 4)
    pb = numpy.array(b.pixels[:]).reshape(height, width, 4)
    gap = numpy.ones((height, 8, 4))
    joined = numpy.concatenate([pa, gap, pb], axis=1)
    image = bpy.data.images.new("joined", joined.shape[1], height, alpha=False)
    image.pixels.foreach_set(joined.astype(numpy.float32).ravel())
    image.filepath_raw = out
    image.file_format = "PNG"
    image.save()
    for img in (a, b, image):
        bpy.data.images.remove(img)
    os.remove(left)
    os.remove(right)


def main():
    options = arguments()
    os.makedirs(options.out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    characters = [load(options.before, "before"), load(options.after, "after")]
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.7, 0.7, 0.68)
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = scene.render.resolution_y = options.size
    scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.08, 0.08, 0.09)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    moments = [float(m) for m in options.moments.split(",")]
    written = []
    for clip in [c.strip() for c in options.clips.split(",") if c.strip()]:
        if any(clip not in c["actions"] for c in characters):
            print("[rig_compare] missing clip", clip, flush=True)
            continue
        for moment in moments:
            views = {}
            for index, character in enumerate(characters):
                action = character["actions"][clip]
                character["armature"].animation_data.action = action
                start, end = action.frame_range
                frame = int(round(start + (end - start) * moment))
                scene.frame_set(frame)
                show_only(character, characters)
                points = points_of(character)
                low, high = points.min(axis=0), points.max(axis=0)
                whole = Vector(((low + high) / 2).tolist())
                size = float(max(high - low)) * 1.08
                chest = (bone_position(character, "Shoulder_L") + bone_position(character, "Shoulder_R")) / 2
                # the character faces +Y
                shots = {"front": (whole, size, Vector((0, 1, 0))), "back": (whole, size, Vector((0, -1, 0))),
                         "shoulders_front": (chest, 0.9, Vector((0, 1, 0))), "shoulders_back": (chest, 0.9, Vector((0, -1, 0)))}
                for view, (center, scale, direction) in shots.items():
                    path = os.path.join(os.path.abspath(options.out), f"_{index}_{view}.png")
                    aim(center, scale, direction)
                    render_to(path)
                    views.setdefault(view, []).append(path)
            for view, (left, right) in views.items():
                name = f"{clip}_{int(moment * 100):02d}_{view}.png"
                side_by_side(left, right, os.path.join(os.path.abspath(options.out), name))
                written.append(name)
    print("[rig_compare] wrote", len(written), flush=True)


main()
