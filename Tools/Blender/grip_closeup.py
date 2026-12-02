"""Close-ups of how a finished character's fists hold its weapon: imports the exported glTF (the character and its
weapon on the hand's bone), poses chosen clips at a few points of their length and renders the hands from the front
and the side, the camera aimed at the middle between the fists. Read by eye: both fists around the grip, between the
pommel's knob and the guard.

    blender --background --factory-startup --python Tools/Blender/grip_closeup.py -- <character.gltf> <weapon.gltf> <out folder> [Clip,Clip,...]
"""
import bpy
import math
import os
import sys
from mathutils import Vector, Matrix

arguments = sys.argv[sys.argv.index("--") + 1:]
character_path, weapon_path, out = arguments[0], arguments[1], arguments[2]
clips = (arguments[3] if len(arguments) > 3 else "Idle,Walk,Attack_Light_1,Attack_Light_2,Attack_Heavy,Block").split(",")
out = os.path.abspath(out)
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=character_path)
armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=weapon_path)
weapon = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
weapon_bone = next(b.name for b in armature.data.bones if b.name.startswith("Weapon") and b.parent and b.parent.name == "Hand_R")
for o in list(bpy.data.objects):
    if o not in before and o is not weapon:
        bpy.data.objects.remove(o)
weapon.parent = armature
weapon.parent_type = "BONE"
weapon.parent_bone = weapon_bone
# glTF's item frame on the bone: the item's +Y up the blade is the bone's +Y (the bone's tail end holds the head)
weapon.matrix_parent_inverse = Matrix.Translation((0.0, -armature.data.bones[weapon_bone].length, 0.0))
weapon.location = (0, 0, 0)
# (the weapon's blade is Blender's +Z after the import, the bone's axis its +Y)
weapon.rotation_euler = (-math.pi / 2, 0, 0)

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x, scene.render.resolution_y = 400, 400
camera_data = bpy.data.cameras.new("cam")
camera_data.lens = 50
camera = bpy.data.objects.new("cam", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
for actions in (bpy.data.actions,):
    pass

def look(at, direction, distance=1.1):
    camera.location = at + direction.normalized() * distance
    camera.rotation_euler = (at - camera.location).to_track_quat("-Z", "Y").to_euler()

names = []
for clip in clips:
    action = bpy.data.actions.get(clip) or next((a for a in bpy.data.actions if a.name.startswith(clip + "_") or a.name.endswith(clip)), None)
    if action is None:
        print("no clip", clip)
        continue
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    for share in ((0.0,) if clip in ("Idle", "Block") else (0.3, 0.55)):
        frame = first + int(round(share * (last - first)))
        scene.frame_set(frame)
        right = (armature.matrix_world @ armature.pose.bones["Hand_R"].matrix).translation
        left = (armature.matrix_world @ armature.pose.bones["Hand_L"].matrix).translation
        middle = (right + left) * 0.5
        forward = armature.matrix_world.to_3x3() @ Vector((0.0, -1.0, 0.0))
        side = armature.matrix_world.to_3x3() @ Vector((1.0, 0.0, 0.0))
        for view, direction in (("front", forward + side * 0.4 + Vector((0, 0, 0.2))), ("right", side + forward * 0.3 + Vector((0, 0, 0.1))), ("left", -side + forward * 0.5 + Vector((0, 0, 0.1)))):
            look(middle, direction)
            name = f"{clip}_{int(share*100):02d}_{view}.png"
            scene.render.filepath = os.path.join(out, name)
            bpy.ops.render.render(write_still=True)
            names.append(name)
print("GRIP_CLOSEUPS", len(names))
