"""Strips of a finished character's clips for reviewing how it moves: imports the exported glTF and its weapon (on
the hand's weapon bone), and for each clip renders 8 evenly spaced frames from the side and from the front, the whole
body in view, into one PNG per clip (<clip>_side.png, <clip>_front.png).

    blender --background --factory-startup --python Tools/Blender/clip_strip.py -- <character.gltf> <weapon.gltf or -> <out folder> Clip,Clip,...
"""
import bpy
import math
import os
import sys
from mathutils import Vector, Matrix

arguments = sys.argv[sys.argv.index("--") + 1:]
character_path, weapon_path, out = arguments[0], arguments[1], os.path.abspath(arguments[2])
clips = arguments[3].split(",")
os.makedirs(out, exist_ok=True)
FRAMES = 8

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=character_path)
armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
if weapon_path != "-":
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=weapon_path)
    weapon = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    bone = next(b.name for b in armature.data.bones if b.name.startswith("Weapon") and b.parent and b.parent.name.startswith("Hand"))
    for o in list(bpy.data.objects):
        if o not in before and o is not weapon:
            bpy.data.objects.remove(o)
    weapon.parent, weapon.parent_type, weapon.parent_bone = armature, "BONE", bone
    weapon.matrix_parent_inverse = Matrix.Translation((0.0, -armature.data.bones[bone].length, 0.0))
    weapon.location, weapon.rotation_euler = (0, 0, 0), (-math.pi / 2, 0, 0)

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x, scene.render.resolution_y = 300, 420
camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 3.0
scene.collection.objects.link(camera)
scene.camera = camera
bpy.ops.mesh.primitive_plane_add(size=40)


for clip in clips:
    action = bpy.data.actions.get(clip)
    if action is None:
        print("no clip", clip)
        continue
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    for view in ("side", "front"):
        paths = []
        for k in range(FRAMES):
            frame = first + int(round(k * (last - first) / (FRAMES - 1)))
            scene.frame_set(frame)
            hips = (armature.matrix_world @ armature.pose.bones["Hips"].matrix).translation
            at = Vector((hips.x, hips.y, 1.0))
            direction = Vector((1, 0, 0.1)) if view == "side" else Vector((0, -1, 0.1))
            camera.location = at + direction.normalized() * 6.0
            camera.rotation_euler = (at - camera.location).to_track_quat("-Z", "Y").to_euler()
            path = os.path.join(out, f"_{clip}_{view}_{k}.png")
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            paths.append(path)
print("CLIP_STRIPS_DONE")
