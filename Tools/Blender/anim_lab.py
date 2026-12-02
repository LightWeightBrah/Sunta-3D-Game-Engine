"""
Animation candidates for one move, to be judged by eye before anything goes into a game: each source clip
(Kimodo BVH, Mixamo FBX, ...) is retargeted onto the rigged character, rendered as a short video with the weapon in
hand, and all of them are written into one glTF so weight_check can test every candidate's poses.

    blender --background --factory-startup --python Tools/Blender/anim_lab.py -- \
        --character out/rig_parts/S1/model.gltf \
        --weapon Projects/GraveCrown/res/Models/Characters/GraveKing/grave_greatsword.gltf \
        --sources "Kimodo/slash1/diag/diag_00.bvh:soma,Kimodo/slash1/step/step_01.bvh:soma" \
        --out out/anim_lab/slash1

Source paths are relative to Tools/Blender, ':soma' / ':mixamo' / ':smpl' names the source skeleton.
Writes <out>/<name>.mp4 for each candidate and <out>/candidates.gltf (only these clips)
"""

import argparse
import math
import os
import sys

import bpy
import numpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_polish  # noqa: E402
import mocap_retarget  # noqa: E402
import motion_retarget  # noqa: E402

RIGS = {"soma": motion_retarget.SOMA, "mixamo": motion_retarget.MIXAMO, "smpl": motion_retarget.SMPL,
        "mixamo_native": motion_retarget.MIXAMO_NATIVE}
FPS = 30


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--character", required=True)
    parser.add_argument("--weapon", default="")
    parser.add_argument("--weapon-bone", default="Weapon_R")
    parser.add_argument("--sources", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=480)
    parser.add_argument("--polish", action="store_true", help="also a Sekiro-timed version of each (anim_polish)")
    parser.add_argument("--grip", default="", help="a model of the same skeleton whose Idle clip gives the fingers' grip")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def candidate_name(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    return stem.replace(" ", "_")


def attach_weapon(path, armature, bone_name):
    """The weapon hangs on its bone: the model's up (glTF +Y, the blade from the grip) along the bone"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    weapon = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
    for obj in [o for o in bpy.data.objects if o not in before and o != weapon]:
        bpy.data.objects.remove(obj)
    weapon.parent = None
    weapon.rotation_mode = "XYZ"
    weapon.matrix_world = Matrix.Identity(4)
    bone = armature.pose.bones[bone_name]
    weapon.parent = armature
    weapon.parent_type = "BONE"
    weapon.parent_bone = bone_name
    # a bone child sits at the bone's tail, with the bone's axes; the model's Z (its up after import) turned onto Y
    weapon.matrix_parent_inverse = Matrix.Identity(4)
    weapon.matrix_basis = Matrix.Translation((0.0, -bone.bone.length, 0.0)) @ Matrix.Rotation(math.radians(-90), 4, "X")
    return weapon


def frame_bounds(objects, frames):
    low = numpy.full(3, numpy.inf)
    high = numpy.full(3, -numpy.inf)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        for obj in objects:
            evaluated = obj.evaluated_get(depsgraph)
            for corner in evaluated.bound_box:
                world = numpy.array(tuple(obj.matrix_world @ Vector(corner)))
                low = numpy.minimum(low, world)
                high = numpy.maximum(high, world)
    return low, high


def render_video(path, objects, last_frame, size):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, last_frame
    low, high = frame_bounds(objects, range(0, last_frame + 1, 3))
    center = Vector(((low + high) / 2).tolist())
    extent = float(max(high[0] - low[0], high[1] - low[1], high[2] - low[2])) * 1.15
    camera = scene.camera
    # three quarters from the front-right, a little from above (the character faces +Y)
    direction = Vector((0.75, 1.0, 0.35)).normalized()
    camera.data.ortho_scale = extent
    camera.location = center + direction * extent * 4
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera.data.clip_end = extent * 20
    scene.render.filepath = path
    bpy.ops.render.render(animation=True)
    # a strip of stills (for checking without a video player): six moments side by side
    settings = scene.render.image_settings
    media = getattr(settings, "media_type", None)
    if media is not None:
        settings.media_type = "IMAGE"
    settings.file_format = "PNG"
    stills = []
    for k in range(6):
        scene.frame_set(int(round(last_frame * k / 5)))
        still = path[:-4] + f"_s{k}.png"
        scene.render.filepath = still
        bpy.ops.render.render(write_still=True)
        stills.append(still)
    images = [bpy.data.images.load(still) for still in stills]
    width, height = images[0].size
    strip = numpy.concatenate([numpy.array(img.pixels[:]).reshape(height, width, 4) for img in images], axis=1)
    out = bpy.data.images.new("strip", strip.shape[1], height)
    out.pixels.foreach_set(strip.astype(numpy.float32).ravel())
    out.filepath_raw = path[:-4] + "_strip.png"
    out.file_format = "PNG"
    out.save()
    for img in images + [out]:
        bpy.data.images.remove(img)
    for still in stills:
        os.remove(still)
    if media is not None:
        settings.media_type = "VIDEO"
    settings.file_format = "FFMPEG"


def set_up_scene(size):
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = size
    scene.render.resolution_y = int(size * 1.15)
    # (Blender 5: a video is a media type of its own)
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.09, 0.09, 0.1)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    # a floor line: a big flat plane
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))


def main():
    options = arguments()
    os.makedirs(options.out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    set_up_scene(options.size)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(options.character))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == armature]
    # the character's own clips stay only for sources named '<clip>:action'
    wanted_own = {s.strip().partition(":")[0] for s in options.sources.split(",") if s.strip().endswith(":action")}
    for action in list(bpy.data.actions):
        if action.name not in wanted_own:
            bpy.data.actions.remove(action)
    if armature.animation_data is None:
        armature.animation_data_create()
    for pose in armature.pose.bones:
        pose.rotation_mode = "QUATERNION"
        pose.matrix_basis.identity()
    weapon = attach_weapon(options.weapon, armature, options.weapon_bone) if options.weapon else None

    made = []
    for item in [s.strip() for s in options.sources.split(",") if s.strip()]:
        path, _, rig = item.partition(":")
        name = candidate_name(path)
        if rig == "action":
            action = bpy.data.actions[path]
            action.use_fake_user = True
            last = int(action.frame_range[1] - action.frame_range[0])
        else:
            action = bpy.data.actions.new(name)
            action.use_fake_user = True
        if rig == "action":
            pass
        elif rig == "mediapipe":
            # landmarks from a video (Tools/Video/video_pose.py), a path from the repository's root
            last = mocap_retarget.retarget_landmarks(armature, os.path.abspath(path), action,
                                                     grip_from=os.path.abspath(options.grip) if options.grip else None)
        else:
            clip = motion_retarget.MotionClip(path, rig=RIGS[rig or "soma"], keeps_facing=True)
            last = motion_retarget.retarget(armature, clip, action)
        made.append((name, last))
        render_video(os.path.join(os.path.abspath(options.out), name + ".mp4"),
                     meshes + ([weapon] if weapon else []), last, options.size)
        print(f"[anim_lab] {name}: {last + 1} frames ({(last + 1) / FPS:.2f} s)", flush=True)
        if options.polish:
            polished, last_polished, _ = anim_polish.polish(armature, action, FPS)
            made.append((polished.name, last_polished))
            render_video(os.path.join(os.path.abspath(options.out), polished.name + ".mp4"),
                         meshes + ([weapon] if weapon else []), last_polished, options.size)

    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    if weapon:
        bpy.data.objects.remove(weapon)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj == armature or obj in meshes)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.export_scene.gltf(filepath=os.path.join(os.path.abspath(options.out), "candidates.gltf"),
                              export_format="GLTF_SEPARATE", use_selection=True, export_skins=True,
                              export_animations=True, export_animation_mode="ACTIONS")
    print("[anim_lab] done", made, flush=True)


main()
