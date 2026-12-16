"""
A motion capture file shown as it was taken (no retarget): each bone of its skeleton a tapered block, rendered as a
strip of six stills (and a video) from the same sides as anim_lab / moveset_lab, to compare a clip on our character
with its source. The skeleton is turned to face +Y (as our characters do) from its hips and shoulders.

    blender --background --factory-startup --python Tools/Blender/source_strip.py -- <file.fbx> <out.mp4> [speed]
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_lab  # noqa: E402

SIDES = (((0.75, 1.0, 0.35), "_strip", True), ((-0.8, 0.7, 0.3), "_left", False), ((0.0, -1.0, 0.25), "_back", False))


def bone_blocks(armature):
    blocks = []
    material = bpy.data.materials.new("bones")
    material.diffuse_color = (0.55, 0.55, 0.6, 1.0)
    for bone in armature.data.bones:
        length = bone.length * armature.matrix_world.to_scale()[0]
        if length < 0.02 or "End" in bone.name or "Top" in bone.name:
            continue
        thick = min(max(length * 0.18, 0.025), 0.07)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=thick, radius2=thick * 0.6, depth=length)
        block = bpy.context.active_object
        block.data.materials.append(material)
        # the cone stands along its Z: turned onto the bone's Y, its middle at the bone's middle
        block.parent = armature
        block.parent_type = "BONE"
        block.parent_bone = bone.name
        block.matrix_parent_inverse = Matrix.Identity(4)
        scale = 1.0 / armature.matrix_world.to_scale()[0]
        block.matrix_basis = (Matrix.Translation((0.0, -bone.length / 2, 0.0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
                              @ Matrix.Scale(scale, 4))
        blocks.append(block)
    return blocks


def face_plus_y(armature):
    bpy.context.scene.frame_set(0)
    bones = armature.pose.bones
    left = next(b for b in bones if b.name.endswith(("LeftUpLeg", "Thigh_L")))
    right = next(b for b in bones if b.name.endswith(("RightUpLeg", "Thigh_R")))
    across = (armature.matrix_world @ right.head) - (armature.matrix_world @ left.head)
    across.z = 0
    forward = Vector((0, 0, 1)).cross(across.normalized())
    turn = math.atan2(forward.x, forward.y)
    armature.matrix_world = Matrix.Rotation(turn, 4, "Z") @ armature.matrix_world


def main():
    source, out = sys.argv[sys.argv.index("--") + 1:][:2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    anim_lab.set_up_scene(420)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.fbx(filepath=source)
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    action = armature.animation_data.action
    first, last = (int(f) for f in action.frame_range)
    face_plus_y(armature)
    blocks = bone_blocks(armature)
    bpy.context.view_layer.update()
    for direction, suffix, video in SIDES:
        anim_lab.render_video(out, blocks, last, 420, direction, video, suffix)
    print("SOURCE", source, last, flush=True)


main()
