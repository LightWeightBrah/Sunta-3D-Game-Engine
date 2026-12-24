"""
A game character from a model rigged in parts (rig_parts.py: the body, the cape on chains, rigid plates, the weapon
bone fitted into the fist) and its clips finished for a two-handed weapon (clip_finish.py): every clip retargeted from
its source, the fists closed as in the model's Idle, attacks retimed (anim_polish, Sekiro-like), the blade kept out
of the body, the left fist on the haft, the hands' twist spread up the arms. Every clip is measured; the report is
written next to the model and the generator stops when a clip still has the blade in the body or the fist off the
haft (unless allowed).

Used by a game's characters_generator (e.g. Projects/GraveCrown/Tools/characters_generator.py, the king):
    finish_character.make(FinishedCharacter(...), out_folder)
"""

import json
import os
from dataclasses import dataclass, field

import bpy

import anim_lab
import anim_polish
import character_from_mesh
import clip_finish
import hand_pinning
import keyed_moves
import motion_retarget
import root_motion
import strike_windows
from sunta_blender import clear_scene, export_gltf

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FPS = 30


@dataclass
class FinishedCharacter:
    model: str                     # the rigged parts model (glTF from rig_parts.py), from the repository's root
    folder: str                    # the game's folder of the character (in res/Models/Characters)
    name: str                      # the files and the model in the engine
    clips: dict                    # name -> MotionClip (paths from Tools/Blender)
    weapon: str                    # the weapon's glTF (as the game hangs it), from the repository's root
    polished: dict = field(default_factory=dict)   # name -> anim_polish timing options ({} = defaults)
    one_hand: tuple = ()           # clips where the left hand leaves the haft (riding, drinking, dying)
    in_guard: tuple = ()           # clips made without a weapon (a roll, a dodge): the weapon carried as the Idle holds it
    spacing: float = 0.13          # the left fist this far from the right one on the haft (m)
    brightness: float = 1.0
    reference: str = "Idle"        # the clip whose first frame gives the fists and how the left one holds the haft
    unspin: tuple = ()             # clips whose whirls are taken out (clip_finish.unspin: the body keeps facing ahead)
    mirror_hand: str = ""          # "_R": the left hand's weights copied, mirrored, from the right one
    lean: tuple = ()               # heavy blows that chop: the trunk bends into the strike (clip_finish.lean_into_strike)
    across: tuple = ()             # blocks held across the front of the chest (clip_finish.guard_across)
    wrist_most: float = clip_finish.WEAPON_WRIST_MOST_BEND   # the weapon wrist bent at most this (degrees)
    face_ahead: tuple = ()         # cuts out of a combo: they start and end facing ahead (clip_finish.face_ahead)
    across_keys: dict = field(default_factory=dict)  # name -> (progress, share) keys: a parry snaps the guard across and back
    recoil: dict = field(default_factory=dict)       # name -> (degrees, drop, keys): a blow taken on the guard (clip_finish.recoil)
    settle: dict = field(default_factory=dict)       # name -> share: the clip's end eased into the reference pose (clip_finish.settle_into)
    across_settings: dict = field(default_factory=dict)  # name -> guard_across's settings (where the grip is, where the blade points)
    keyed: dict = field(default_factory=dict)        # name -> (blow or pass of keyed_moves, its settings): applied after retargeting
    root_scale: dict = field(default_factory=dict)   # name -> factor: how much farther (or less far) the clip carries the character
    free_wrist: tuple = ()          # clips whose weapon wrist is left as keyed (a keyed pose that holds the blade off the ground)
    # clips where both hands hold something else (a wall, a rope) and the weapon is put away by the engine: no weapon
    # wrist straightened, no blade kept out of the body, no left fist on the haft - the hands stay where the clip has them
    empty_hands: tuple = ()
    # clips made apart from the others (added later): the pose they leave behind is put back after each pass over them,
    # so the clips made before them come out exactly as they did (a channel a clip does not key keeps whatever value the
    # clip before it left - a climbing clip keying the shoulders' places moved every two-handed clip's left arm)
    isolated: tuple = ()
    joint_keys: dict = field(default_factory=dict)  # clip -> (first frame, local rotations per joint) after pinning


def remove_actions():
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)


def make(character, out_root):
    clear_scene()
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, character.model))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == armature]
    for obj in [o for o in bpy.data.objects if o.type == "MESH" and o not in meshes]:
        bpy.data.objects.remove(obj)
    body = max(meshes, key=lambda m: len(m.data.vertices))
    if character.mirror_hand:
        print("MIRRORED HAND", mirror_hand_weights(body, character.mirror_hand), flush=True)
    if armature.animation_data is None:
        armature.animation_data_create()
    for pose in armature.pose.bones:
        pose.rotation_mode = "QUATERNION"

    # the fists of the model's own Idle (rig_parts fitted the weapon bone into them)
    reference = bpy.data.actions.get(character.reference)
    armature.animation_data.action = reference
    bpy.context.scene.frame_set(0)
    fists = {b.name: b.rotation_quaternion.copy() for b in armature.pose.bones if b.name.startswith("Finger")}
    remove_actions()
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.view_layer.update()

    capsules = clip_finish.body_capsules(armature, body)
    weapon = anim_lab.attach_weapon(os.path.join(REPO, character.weapon), armature, clip_finish.WEAPON_BONE)
    geometry = clip_finish.weapon_geometry(weapon, armature)
    bpy.data.objects.remove(weapon)

    actions = []
    for name, clip in character.clips.items():
        kept = pose_snapshot(armature) if name in character.isolated else None
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        last = motion_retarget.retarget(armature, clip, action)
        action.frame_range = (0, last)
        key_fists(armature, action, fists)
        if name in character.keyed:
            blow, settings = character.keyed[name]
            print(f"KEYED {name}: {blow} {keyed_moves.apply(armature, action, blow, **settings)}", flush=True)
        if name in character.polished:
            polished, _, _ = anim_polish.polish(armature, action, FPS, **character.polished[name])
            bpy.data.actions.remove(action)
            polished.name = name
            action = polished
        actions.append(action)
        if kept is not None:
            pose_restore(armature, kept)

    two_handed = [a for a in actions if a.name not in character.one_hand and a.name not in character.empty_hands]
    report = {}
    for action in actions:
        kept = pose_snapshot(armature) if action.name in character.isolated else None
        finish_clip(character, armature, action, capsules, geometry, report)
        if kept is not None:
            pose_restore(armature, kept)
    # the reference clip first (every other clip's left hand copies how it holds the haft): pinned last
    ordered = [a for a in two_handed if a.name != character.reference]
    reference_action = bpy.data.actions[character.reference]
    left = clip_finish.hold_left_on_haft(armature, ordered, character.spacing, geometry, character.reference)
    clip_finish.hold_left_on_haft(armature, [reference_action], character.spacing, geometry, character.reference)
    shared = [a for a in actions if a.name not in character.isolated]
    hand_pinning.spread_twist(armature, shared)
    for action in shared:
        if action.name in character.joint_keys:
            hand_pinning.key_joint_rotations(armature, action, *character.joint_keys[action.name])
        grip = left if action in two_handed else None
        report.setdefault(action.name, {})["after"] = clip_finish.measure(armature, action, capsules, geometry, grip)
        print(f"FINISHED {action.name}: {report[action.name]['after']}", flush=True)
    apart = [a for a in actions if a.name in character.isolated]
    if apart:
        kept = pose_snapshot(armature)
        hand_pinning.spread_twist(armature, apart)
        for action in apart:
            grip = left if action in two_handed else None
            report.setdefault(action.name, {})["after"] = clip_finish.measure(armature, action, capsules, geometry, grip)
            print(f"FINISHED {action.name}: {report[action.name]['after']}", flush=True)
        pose_restore(armature, kept)
    finished_clips(character, armature, body, actions, geometry, report, out_root)
    return report


def pose_snapshot(armature):
    """The armature's action, frame and every pose bone's channels as they are now"""
    return (armature.animation_data.action, bpy.context.scene.frame_current,
            {b.name: (b.location.copy(), b.rotation_quaternion.copy(), b.rotation_euler.copy(), b.scale.copy())
             for b in armature.pose.bones})


def pose_restore(armature, kept):
    action, frame, channels = kept
    for name, (location, quaternion, euler, scale) in channels.items():
        bone = armature.pose.bones[name]
        bone.location, bone.rotation_quaternion, bone.rotation_euler, bone.scale = location, quaternion, euler, scale
    armature.animation_data.action = action
    bpy.context.scene.frame_set(frame)


def finish_clip(character, armature, action, capsules, geometry, report):
    """One clip's own finishing passes (before the left fist is put on the haft)"""
    if True:  # (kept indented as it was in make's loop)
        report[action.name] = {"before": clip_finish.measure(armature, action, capsules, geometry)}
        if action.name in character.settle:
            clip_finish.settle_into(armature, action, character.reference, character.settle[action.name])
        if action.name in character.unspin:
            report[action.name]["unspin"] = clip_finish.unspin(armature, action)
        if action.name in character.face_ahead:
            report[action.name]["face_ahead"] = clip_finish.face_ahead(armature, action, character.reference)
        if action.name in character.lean:
            report[action.name]["lean"] = clip_finish.lean_into_strike(armature, action, 12.0, 0.05)
        if action.name in character.in_guard:
            clip_finish.carry_in_guard(armature, action, character.reference)
        if action.name in character.recoil:
            degrees, drop, keys = character.recoil[action.name]
            clip_finish.recoil(armature, action, degrees, drop, keys)
        if action.name in character.across:
            clip_finish.guard_across(armature, action, character.reference, keys=character.across_keys.get(action.name),
                                     **character.across_settings.get(action.name, {}))
        if action.name in character.empty_hands:
            return
        if action.name not in character.free_wrist:
            clip_finish.straighten_weapon_wrist(armature, action, most=character.wrist_most)
        report[action.name]["stuck"] = clip_finish.keep_blade_out(armature, action, capsules, geometry)


def finished_clips(character, armature, body, actions, geometry, report, out_root):
    """The measures printed and written, the model and its clips exported"""
    folder = os.path.join(out_root, character.folder)
    os.makedirs(folder, exist_ok=True)
    reach = geometry.tip
    rest_item = hand_pinning.rest_world_matrix(armature, clip_finish.WEAPON_BONE)
    # (strike_windows measures along the item's +Z: the weapon bone's +Y is the blade, as glTF's item frame)
    blender_to_gltf = rest_item.copy()
    import mathutils
    blender_to_gltf = rest_item @ mathutils.Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    strike_windows.print_strike_windows(armature, clip_finish.WEAPON_BONE, blender_to_gltf, reach, actions)
    strike_windows.print_stride_speeds(armature, actions)
    with open(os.path.join(folder, character.name + "_clips.json"), "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)

    for name, factor in character.root_scale.items():
        for curve in root_motion.curves_of(bpy.data.actions[name]).values():
            for point in curve.keyframe_points:
                point.co.y *= factor
            curve.update()
    if root_motion.ENABLED:
        root_motion.write_root_file(armature, actions, os.path.join(folder, character.name + "_root.json"), FPS)
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    body.name = character.name
    character_from_mesh.make_engine_textures(body, folder, character.name, character.brightness)
    export_gltf(os.path.join(folder, character.name + ".gltf"), [armature, body], with_animations=True)
    return report


def key_fists(armature, action, fists):
    first, last = (int(f) for f in action.frame_range)
    armature.animation_data.action = action
    for frame in range(first, last + 1):
        for name, rotation in fists.items():
            bone = armature.pose.bones[name]
            bone.rotation_quaternion = rotation
            bone.keyframe_insert("rotation_quaternion", frame=frame)


HAND_BONES = ("Hand", "Finger")


def mirror_hand_weights(mesh, source="_R"):
    """The other hand's skin weights copied from this one, mirrored across the body's middle: the weights of a
    generated model's fist come out different on each side (bone heat on a mitten), and one side then tears at the
    fingers in every clip. Each vertex of the other hand takes the weights of the nearest mirrored vertex of this one
    (only vertices on the hand or its fingers; the forearm is left as it is)"""
    from mathutils.kdtree import KDTree
    target = "_L" if source == "_R" else "_R"
    names = {g.index: g.name for g in mesh.vertex_groups}

    def hand_share(vertex, side):
        return sum(s.weight for s in vertex.groups
                   if names[s.group].startswith(HAND_BONES) and names[s.group].endswith(side))
    sources = [v for v in mesh.data.vertices if hand_share(v, source) > 0.5]
    tree = KDTree(len(sources))
    for k, v in enumerate(sources):
        world = mesh.matrix_world @ v.co
        tree.insert((-world.x, world.y, world.z), k)
    tree.balance()
    changed = 0
    for vertex in mesh.data.vertices:
        if hand_share(vertex, target) <= 0.5:
            continue
        _, index, distance = tree.find(mesh.matrix_world @ vertex.co)
        if index is None or distance > 0.025:
            continue
        weights = {names[s.group][:-len(source)] + target: s.weight for s in sources[index].groups
                   if names[s.group].endswith(source)}
        weights.update({names[s.group]: s.weight for s in sources[index].groups if not names[s.group].endswith(source)})
        for slot in list(vertex.groups):
            mesh.vertex_groups[slot.group].remove([vertex.index])
        for name, weight in weights.items():
            group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
            group.add([vertex.index], weight, "REPLACE")
        changed += 1
    return changed
