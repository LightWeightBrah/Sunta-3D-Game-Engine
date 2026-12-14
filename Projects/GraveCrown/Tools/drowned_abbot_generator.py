"""
The Drowned Abbot, the mini-boss of the sunken monastery (plan item 24): a bloated, waterlogged abbot of the gods'
church, ~2.4 m, in a rotten mitre and sodden vestments, violet spectral fire under the skin, swinging a heavy bronze
censer on a chain as a flail. Made by the shared machinery (enemies_generator.make_enemy), as the other enemies of
characters_generator.py, but in a file of its own

Run from the repository root:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/drowned_abbot_generator.py -- --out Projects/GraveCrown/res/Models/Characters
    (--preview <folder>: the abbot from three sides in his clips, the range of motion and close-ups of the censer's
     hand; --hands <folder>: enemies_generator's own hand close-ups)

Writes <out>/DrownedAbbot/drowned_abbot.gltf (+ .bin, _diffuse, _specular, _emissive, _root.json) and
drowned_abbot_censer.gltf (the weapon, hung on the right fist's weapon bone by the scene, as every enemy's).

Where he comes from (Tools/Blender/Generated/meshy_log.json, Projects/GraveCrown/Tools/monastery_meshy.py):
Concepts/ThirdGame/Variants/drowned_abbot_v1.png (Meshy Text to Image, picked over v2: bloated, the clearest
silhouette - the tall mitre, the open stole, the belly), drowned_abbot_body.png (the same abbot in an A-pose, hands empty,
Image to Image) -> Image to 3D -> Rigging (Generated/GraveCrown/drowned_abbot.glb, drowned_abbot_rigged.glb);
drowned_abbot_censer.png (the censer alone, its flames taken out) -> weapon_abbot_censer.glb.

His moves for now (a gc-animator refines them): Mixamo's Pro Melee Axe Pack - the Scrap Souls executioner's heavy
one-handed chops down, across and back, his two-blow combo and the chest thump as a taunt - played slower for his
weight; the great sword pack's death
"""

import dataclasses
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Tools", "Blender"))
sys.path.insert(0, BLENDER)

import bpy  # noqa: E402
import numpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import character_from_mesh  # noqa: E402
import enemies_generator  # noqa: E402
import root_motion  # noqa: E402
from enemies_generator import Enemy, Weapon  # noqa: E402
from sunta_blender import show_only  # noqa: E402

# The models of this game live in their own folder; blows and steps carry him by root motion (as characters_generator)
enemies_generator.ENEMIES_FOLDER = os.path.join(BLENDER, "Generated", "GraveCrown")
root_motion.ENABLED = True

HEIGHT = 2.4

# The executioner's set, heavier: the blows ~15% slower (a 2.4 m drowned body), the walk a slow trudge
AXE = enemies_generator.AXE
ABBOT_MOVES = {name: dataclasses.replace(clip) for name, clip in enemies_generator.EXECUTIONER.items()}
ABBOT_MOVES.update({
    "Walk":           dataclasses.replace(enemies_generator.EXECUTIONER["Walk"], speed=0.85),
    "Attack_Light_1": dataclasses.replace(enemies_generator.EXECUTIONER["Attack_Light_1"], speed=0.85),
    "Attack_Light_2": dataclasses.replace(enemies_generator.EXECUTIONER["Attack_Light_2"], speed=0.85),
    "Attack_Light_3": dataclasses.replace(enemies_generator.EXECUTIONER["Attack_Light_3"], speed=0.85),
    "Attack_Heavy":   dataclasses.replace(enemies_generator.EXECUTIONER["Attack_Heavy"], speed=0.8),
    # (the whirl of the censer round him, his perilous blow for the animator to tune: the pack's 360 sweep)
    "Attack_Spin":    enemies_generator.MotionClip(AXE + "standing melee attack 360 high.fbx", speed=0.8),
    "Taunt":          enemies_generator.MotionClip(AXE + "standing taunt battlecry.fbx"),
})

# The censer (weapon_abbot_censer.glb, made hanging: the ring on top): 0.98 m from the ring to the foot of the ball,
# the fist through the ring. (1.35 m, as the concept draws it, hung 0.2-0.33 m into the floor: the fist is 0.97-1.13 m
# up in his Idle - now the ball's foot clears the floor by 3 cm at the lowest)
CENSER_LENGTH = 0.98
CENSER_GRIP = 0.04

ABBOT = Enemy("drowned_abbot_rigged.glb", "DrownedAbbot", "drowned_abbot", HEIGHT, ABBOT_MOVES,
              Weapon("weapon_abbot_censer.glb", "drowned_abbot_censer", CENSER_LENGTH, CENSER_GRIP, is_handle_on_top=True),
              # (the split chasuble keeps Meshy's own weights, blurred twice: its panels part round each stepping leg
              # as split vestments do. Tried and dropped, by range-of-motion renders of the walk, the light blows and
              # the spin from four sides: the shared cape_follows_hips + skirt_between_legs - the back panel on the
              # hips tore where it met the cloth left on the thighs (shards at the knees, a heel and the toes dragged
              # into a slab behind a step), and blurring that seam still left torn strips)
              smooth_weights=2, straight_spine=True, brightness=1.1)

# The violet of the spectral fire (hue degrees) in his veins and in the censer's ball: the emissive textures
VIOLET = (255.0, 305.0)

_shared_weapon_in_fist = enemies_generator.weapon_in_fist


def censer_in_fist(weapon, grip):
    """A flail hangs out of the fist along the hand, not through the fist like a sword's grip: the ring in the fist,
    the chain and the ball going on from the knuckles in the line of the forearm - hanging when the arm hangs, trailing
    out along the arm in a swing"""
    if weapon.name != ABBOT.right_hand.name:
        return _shared_weapon_in_fist(weapon, grip)
    along = grip.along.normalized()
    out = (grip.fingers - along * grip.fingers.dot(along)).normalized()
    return grip.item_matrix(along, out.cross(along), out)


enemies_generator.weapon_in_fist = censer_in_fist

# His thumb (the review, 2026-12-14: "the right thumb pokes out of the fist"): make_fist curls only the fingers - the
# vertices past the knuckles - and his thumb, which leaves the hand beside the index finger, stayed straight, a plank
# standing out along the fingers. Folded here over the front of the curled fingers (meters at his 2.4 m, measured
# from the rigged mesh around the fist's grip: the thumb lies beyond THUMB_FROM along the knuckles' line, from
# THUMB_ROOT along the fingers)
THUMB_FROM = 0.095
THUMB_ROOT = -0.05
THUMB_FOLD_DEGREES = 100.0
THUMB_LIFT = 0.08  # how far its tip comes over to the palm's side (onto the curled fingers)


def fold_thumb(armature, mesh, side, grip):
    """The thumb (the hand's vertices beyond THUMB_FROM on the thumb's side of the fist, past THUMB_ROOT) bent on an
    arc across the front of the fist, its tip over the curled fingers"""
    group = mesh.vertex_groups["Hand" + side].index
    to_world, to_mesh = mesh.matrix_world, mesh.matrix_world.inverted()
    along, fingers, palm = grip.along.normalized(), grip.fingers.normalized(), grip.palm.normalized()
    base = grip.center + along * (THUMB_FROM + 0.015) + fingers * THUMB_ROOT
    thumb = []
    for vertex in mesh.data.vertices:
        if not any(slot.group == group and slot.weight >= 0.05 for slot in vertex.groups):
            continue
        offset = to_world @ vertex.co - grip.center
        if offset.length > 0.3 or offset.dot(along) < THUMB_FROM or offset.dot(fingers) < THUMB_ROOT:
            continue
        thumb.append(vertex)
    if not thumb:
        return 0
    length = max((to_world @ v.co - base).dot(fingers) for v in thumb)
    radius = max(length, 1e-3) / math.radians(THUMB_FOLD_DEGREES)
    for vertex in thumb:
        offset = to_world @ vertex.co - base
        s = max(0.0, offset.dot(fingers))
        sideways, up = offset.dot(along), offset.dot(palm)
        angle = s / radius
        share = min(1.0, s / max(length, 1e-3))
        bent = (base + fingers * (radius * math.sin(angle)) - along * (radius * (1.0 - math.cos(angle)))
                + (fingers * math.sin(angle) + along * math.cos(angle)) * sideways + palm * (up + THUMB_LIFT * share))
        vertex.co = to_mesh @ bent
    mesh.data.update()
    return len(thumb)


_shared_make_fist = character_from_mesh.make_fist


def _make_fist_thumb_folded(armature, mesh, side):
    grip = _shared_make_fist(armature, mesh, side)
    if side == "_R":
        print("THUMB folded over the fist: {} vertices".format(fold_thumb(armature, mesh, side, grip)), flush=True)
    return grip


character_from_mesh.make_fist = _make_fist_thumb_folded

# The censer's place in the fist, kept to turn it once the clips are made (see hang_from_idle)
_censer_matrix = []
_shared_censer_in_fist = censer_in_fist


def _remembered_censer_in_fist(weapon, grip):
    matrix = _shared_censer_in_fist(weapon, grip)
    if weapon.name == ABBOT.right_hand.name:
        _censer_matrix[:] = [matrix]
    return matrix


enemies_generator.weapon_in_fist = _remembered_censer_in_fist

import hand_pinning  # noqa: E402

# His wrists and the pops of his arms (HELD_CHECK / ARMS_CHECK of the first make, 2026-12-14: the axe pack's chops bent
# the censer's wrist 62-86 degrees - a broken wrist with a flail hanging from it - and its fast swings turned a hand or
# an arm 36-75 degrees in one frame): each wrist bent at most WRIST_MOST from its forearm (the hand turned back toward
# the forearm's line, so the chain leaves the fist nearer the line of the arm), then, after make_enemy spreads the
# hands' twist up the arms, no arm bone turned more than ARM_TURN_MOST in a frame (the rest of the turn carried into
# the next frames: a flail's swing smeared over two frames instead of a snap in one)
WRIST_MOST = 50.0
ARM_TURN_MOST = 24.0
_shared_spread_twist = hand_pinning.spread_twist


def _straight_wrists_then_spread(armature, actions):
    for side in ("_R", "_L"):
        hand_pinning.straighten_wrist(armature, actions, side, WRIST_MOST)
    return _shared_spread_twist(armature, actions)


hand_pinning.spread_twist = _straight_wrists_then_spread
enemies_generator.MOST_ARM_TURN_PER_FRAME = ARM_TURN_MOST

import knight_generator  # noqa: E402

_shared_create_animations = knight_generator.create_animations


def hang_from_idle(armature, actions):
    """The chain turned in the fist (about the ring) so that in the Idle's first frame it hangs straight down: a chain
    held at rest hangs, it doesn't stand out stiffly along the hand. The weapon bone has no keys of its own (it rides
    on the hand), so its rest is changed in place; the held matrix is changed in place too, so the previews and the
    strike windows read the same"""
    if not _censer_matrix or "Idle" not in bpy.data.actions:
        return
    item = _censer_matrix[0]
    bone_name = knight_generator.WEAPON_BONE
    keyed = [curve.data_path for action in actions for curve in getattr(action, "fcurves", [])
             if '"{}"'.format(bone_name) in curve.data_path]
    if keyed:
        print("HANG_FROM_IDLE skipped: the weapon bone is keyed", keyed[:3], flush=True)
        return
    armature.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_set(int(bpy.data.actions["Idle"].frame_range[0]))
    hand = armature.pose.bones[knight_generator.WEAPON_PARENT_BONE]
    posed = (armature.matrix_world @ hand.matrix).to_3x3()
    rest = (armature.matrix_world @ hand.bone.matrix_local).to_3x3()
    down_at_rest = (rest @ posed.inverted() @ Vector((0.0, 0.0, -1.0))).normalized()
    old_z = item.to_3x3().col[2].normalized()
    turn = old_z.rotation_difference(down_at_rest)
    rotation = turn.to_matrix() @ item.to_3x3()
    new = rotation.to_4x4()
    new.translation = item.translation
    for row in range(4):
        item[row] = new[row]
    armature.animation_data.action = None
    character_from_mesh.select_only([armature])
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    armature.data.edit_bones[bone_name].matrix = knight_generator.get_held_item_bone_matrix(item)
    bpy.ops.object.mode_set(mode="OBJECT")
    print("HANG_FROM_IDLE the chain turned {:.0f} degrees in the fist".format(math.degrees(turn.angle)), flush=True)


def _create_animations(armature, animations=None, hand_frames=None):
    actions = _shared_create_animations(armature, animations, hand_frames)
    if animations is ABBOT_MOVES:
        hang_from_idle(armature, actions)
    return actions


knight_generator.create_animations = _create_animations


def write_glow(folder, name, least_saturation=0.32):
    """<name>_emissive.png: the violet, saturated and bright parts of the diffuse texture"""
    path = os.path.join(folder, name + "_diffuse.png")
    image = bpy.data.images.load(path)
    pixels = character_from_mesh.image_pixels(image)
    rgb = pixels[..., :3]
    maximum, minimum = rgb.max(axis=-1), rgb.min(axis=-1)
    delta = maximum - minimum
    safe = numpy.where(delta > 1e-6, delta, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = numpy.where(maximum == r, ((g - b) / safe) % 6.0,
                      numpy.where(maximum == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0)) * 60.0
    saturation = numpy.where(maximum > 1e-6, delta / numpy.maximum(maximum, 1e-6), 0.0)
    mask = ((hue >= VIOLET[0]) & (hue <= VIOLET[1])) * numpy.clip((saturation - least_saturation) / 0.15, 0.0, 1.0) \
        * numpy.clip((maximum - 0.3) / 0.25, 0.0, 1.0)
    glow = numpy.zeros_like(pixels)
    glow[..., :3] = numpy.clip(rgb * 2.2 * mask[..., None], 0.0, 1.0)
    glow[..., 3] = 1.0
    character_from_mesh.save_image(name + "_emissive", folder, glow, is_color=True)
    print("GLOW {}: {:.2%} of the texture shines".format(name, float((mask > 0.1).mean())), flush=True)


# ========== Previews ==========


def look_at(camera, target, angle, distance, elevation):
    yaw, pitch = math.radians(angle), math.radians(elevation)
    camera.location = target + Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch),
                                       math.sin(pitch))) * distance
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def previews(folder):
    """Three sides of him in each clip (start, middle, strike, end), and close-ups of the right fist on the censer's
    ring from outside, inside and behind"""
    os.makedirs(folder, exist_ok=True)
    armature = next(obj for obj in bpy.data.objects if obj.type == "ARMATURE")
    body = bpy.data.objects[ABBOT.name]
    censer = bpy.data.objects.get(ABBOT.right_hand.name)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    world = bpy.data.worlds.new("Preview")
    world.color = (0.16, 0.15, 0.18)
    scene.world = world
    camera = scene.camera
    if camera is None:
        camera = bpy.data.objects.new("PreviewCamera", bpy.data.cameras.new("PreviewCamera"))
        scene.collection.objects.link(camera)
        scene.camera = camera
    camera.data.lens = 50
    show_only([body] + ([censer] if censer else []))

    middle = Vector((0.0, 0.0, HEIGHT * 0.52))
    clips = ("Idle", "Walk", "Attack_Light_1", "Attack_Light_2", "Attack_Heavy", "Attack_Spin", "Hit", "Death")
    scene.render.resolution_x, scene.render.resolution_y = 420, 520
    for clip in clips:
        if clip not in bpy.data.actions:
            continue
        armature.animation_data.action = bpy.data.actions[clip]
        start, end = (int(frame) for frame in armature.animation_data.action.frame_range)
        for step, share in enumerate((0.0, 0.35, 0.55, 1.0) if clip != "Idle" else (0.0,)):
            scene.frame_set(start + round((end - start) * share))
            for label, angle in (("front", 20.0), ("side", 95.0), ("back", 200.0)):
                look_at(camera, middle, angle, HEIGHT * 2.3, 8.0)
                render(os.path.join(folder, "abbot_{}_{}_{}.png".format(clip, step, label)))
    # the hands on the censer: the right fist from outside, inside, behind and above, in the Idle and the blows
    scene.render.resolution_x, scene.render.resolution_y = 360, 360
    for clip in ("Idle", "Attack_Light_1", "Attack_Heavy"):
        armature.animation_data.action = bpy.data.actions[clip]
        start, end = (int(frame) for frame in armature.animation_data.action.frame_range)
        for step, share in enumerate((0.0, 0.5) if clip != "Idle" else (0.0,)):
            scene.frame_set(start + round((end - start) * share))
            bone = armature.pose.bones["Hand_R"]
            center = armature.matrix_world @ ((bone.head + bone.tail) * 0.5)
            for angle in (70.0, -70.0, 180.0, 0.0):
                look_at(camera, center, angle, 0.85, 15.0)
                render(os.path.join(folder, "abbot_hand_{}_{}_{:.0f}.png".format(clip, step, angle)))
    # the whole censer hanging in the Idle (the chain's line from the fist to the ball)
    armature.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(int(armature.animation_data.action.frame_range[0]))
    bone = armature.pose.bones["Hand_R"]
    center = armature.matrix_world @ bone.head - Vector((0.0, 0.0, 0.6))
    for angle in (60.0, -30.0):
        look_at(camera, center, angle, 2.0, 5.0)
        render(os.path.join(folder, "abbot_censer_hanging_{:.0f}.png".format(angle)))


def main():
    arguments = enemies_generator.parse_arguments()
    enemies_generator.make_enemy(ABBOT, arguments)
    folder = os.path.join(os.path.abspath(arguments.out), ABBOT.folder)
    write_glow(folder, ABBOT.name)
    write_glow(folder, ABBOT.right_hand.name, least_saturation=0.3)
    if arguments.preview:
        previews(os.path.abspath(arguments.preview))
    print("DROWNED_ABBOT_DONE")


if __name__ == "__main__":
    main()
