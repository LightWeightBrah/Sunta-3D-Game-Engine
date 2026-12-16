"""
The stride speed (m/s at the model's own size) of every walking clip of the characters' glTFs: how fast the foot
standing on the ground slides back under the body. The scene's walk_animation_speed / run_animation_speed should be
these times the entity's scale, and the controller's walk / run speeds close to them (the engine plays a clip faster or
slower to match, 0.5x..1.6x: far from 1x the steps look hurried or the feet slide)

    blender --background --factory-startup --python Tools/Blender/measure_strides.py -- <model.gltf> [...]
"""
import sys

import bpy

FOOT_NAMES = (("Foot_L", "Foot_R"), ("LeftFoot", "RightFoot"), ("foot.L", "foot.R"), ("Foot.L", "Foot.R"))
CLIPS = ("Walk", "Run", "Walk_Back", "Strafe_Left", "Strafe_Right")


def feet_of(armature):
    names = [b.name for b in armature.pose.bones]
    for left, right in FOOT_NAMES:
        found_left = next((n for n in names if n.endswith(left)), None)
        found_right = next((n for n in names if n.endswith(right)), None)
        if found_left and found_right:
            return found_left, found_right
    return None


def stride(armature, action, feet):
    scene = bpy.context.scene
    fps = scene.render.fps / scene.render.fps_base
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    points = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        points.append([(armature.matrix_world @ armature.pose.bones[f].head) for f in feet])
    speeds = []
    for before, after in zip(points, points[1:]):
        planted = 0 if before[0].z <= before[1].z else 1
        step = after[planted] - before[planted]
        speeds.append((step.x ** 2 + step.y ** 2) ** 0.5 * fps)
    speeds.sort()
    middle = speeds[len(speeds) // 4: max(len(speeds) * 3 // 4, len(speeds) // 4 + 1)]
    return sum(middle) / len(middle), (last - first) / fps


def main():
    paths = sys.argv[sys.argv.index("--") + 1:]
    for path in paths:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        bpy.ops.import_scene.gltf(filepath=path)
        armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        if armature.animation_data is None:
            armature.animation_data_create()
        feet = feet_of(armature)
        height = max((armature.matrix_world @ b.head).z for b in armature.pose.bones)
        for action in bpy.data.actions:
            name = action.name.split("|")[-1]
            if name in CLIPS and feet:
                speed, seconds = stride(armature, action, feet)
                print(f"STRIDE {path.split('/')[-1]:<24} {name:<13} {speed:.2f} m/s  cycle {seconds:.2f} s  (rig height {height:.2f})", flush=True)


main()
