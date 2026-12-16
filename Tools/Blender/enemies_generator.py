"""
Generates the enemies of the example game (Scrap Souls) from their generated, rigged models: the hollow ghoul, the ash cultist,
the executioner and the skeleton spearman, each with its weapons as separate models

Run (from the repository root, the Mixamo files of knight_generator.py must be downloaded):
    blender --background --factory-startup --python Tools/Blender/enemies_generator.py -- --out Projects/ScrapSouls/res/Models/Enemies

Writes <out>/<Folder>/<name>.gltf for every enemy and weapon (+ .bin, _diffuse.png, _specular.png). They are the game's
models, not the engine's: the engine loads every model in the game's folder by its file name, so a scene uses them
with "model_name": "<name>". Prints the hitbox of every weapon (for its entity in the scene)
Optional: --preview <folder> renders pictures, --only <name> makes one enemy

Where they come from (see Generated/meshy_log.json): the concepts Concepts/Enemies/enemy_<name>.png (Meshy Text to Image,
approved by the user), the same character with empty hands and every weapon alone (Meshy Image to Image), textured models
of those (Meshy Image to 3D) and the bodies rigged by Meshy: Generated/Enemies/<name>_rigged.glb and <weapon>.glb.
The hands are closed into fists around the grips (character_from_mesh.make_fist), the weapons hang on bones in the fists
"""

import argparse
import math
import os
import sys
from dataclasses import dataclass, field

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_generator  # noqa: E402
import character_from_mesh  # noqa: E402
import finger_rig  # noqa: E402
import hand_pinning  # noqa: E402
import held_item_check  # noqa: E402
import strike_windows  # noqa: E402
import knight_generator  # noqa: E402
import motion_retarget  # noqa: E402
import root_motion  # noqa: E402
from hand_pinning import HandPin  # noqa: E402
from motion_retarget import MotionClip  # noqa: E402
from sunta_blender import (clear_scene, export_gltf, place_preview_camera, render_hand_closeups,  # noqa: E402
                           setup_preview_render, show_only)

BLENDER_FOLDER = os.path.dirname(os.path.abspath(__file__))
ENEMIES_FOLDER = os.path.join(BLENDER_FOLDER, "Generated", "Enemies")

# Mixamo's sword-and-shield moves (the knights') for one-handed weapons, the Great Sword Pack's (the boss's) for two hands
ONE_HANDED = knight_generator.ANIMATIONS
TWO_HANDED = {name: clip for name, clip in boss_generator.BOSS_ANIMATIONS.items()
              if name not in ("Attack_Leap", "Phase_Two", "Intro") and not name.startswith("Fury_")}

# The executioner: a butcher sure of himself, the cleaver in one hand, the other free (Mixamo's Pro Melee Axe Pack: one
# axe, so one hand). Chops down, across and back up, a heavy combo of two blows, and thumping his chest with the cleaver
# (a taunt a script can play). Quaternius' Universal Animation Library (CC0, from Mesh2Motion, see below) stays for
# other enemies
AXE = "Mixamo/ProMeleeAxe/"
# Download (not in the repository, 13 MB): https://app.mesh2motion.org/animations/human-base-animations.glb and
# .../human-addon-animations.glb into Tools/Blender/Mesh2Motion/
QUATERNIUS_BASE = "Mesh2Motion/human-base-animations.glb"
QUATERNIUS_ADDON = "Mesh2Motion/human-addon-animations.glb"
EXECUTIONER = {
    "Idle":           MotionClip(AXE + "standing idle.fbx"),
    "Walk":           MotionClip(AXE + "standing walk forward.fbx"),
    "Run":            MotionClip(AXE + "standing run forward.fbx"),
    "Walk_Back":      MotionClip(AXE + "standing walk back.fbx"),
    "Strafe_Left":    MotionClip(AXE + "standing walk left.fbx"),
    "Strafe_Right":   MotionClip(AXE + "standing walk right.fbx"),
    "Attack_Light_1": MotionClip(AXE + "standing melee attack downward.fbx"),
    "Attack_Light_2": MotionClip(AXE + "standing melee attack horizontal.fbx"),
    "Attack_Light_3": MotionClip(AXE + "standing melee attack backhand.fbx"),
    # Three blows: a cut from the side, back across, and a great chop down from over the head ("ver. 1" threw the
    # whole body forward and the free arm back: it looked odd)
    "Attack_Heavy":   MotionClip(AXE + "standing melee combo attack ver. 2.fbx"),
    "Taunt":          MotionClip(AXE + "standing taunt chest thump.fbx"),
    "Hit":            MotionClip(AXE + "standing react large gut.fbx"),
    "Parried":        MotionClip(AXE + "standing react large from left.fbx", speed=0.7),
    "Death":          TWO_HANDED["Death"],
}


# The ash cultist: a mage (Mixamo's Pro Magic Pack) with a staff upright in its left hand. Its blows push the staff
# forward with both hands and slam it into the ground (a burst of fire there: the shockwave of its heavy attack);
# Cast_Spell throws a spell with the right hand
MAGIC = "Mixamo/ProMagic/"
CULTIST = {
    "Idle":           MotionClip(MAGIC + "standing idle.fbx"),
    "Walk":           MotionClip(MAGIC + "Standing Walk Forward.fbx"),
    "Run":            MotionClip(MAGIC + "Standing Run Forward.fbx"),
    "Walk_Back":      MotionClip(MAGIC + "Standing Walk Back.fbx"),
    "Strafe_Left":    MotionClip(MAGIC + "Standing Walk Left.fbx"),
    "Strafe_Right":   MotionClip(MAGIC + "Standing Walk Right.fbx"),
    "Attack_Light_1": MotionClip(MAGIC + "Standing 2H Magic Attack 01.fbx"),
    "Attack_Light_2": MotionClip(MAGIC + "Standing 2H Magic Attack 02.fbx"),
    "Attack_Light_3": MotionClip(MAGIC + "Standing 2H Magic Attack 01.fbx", speed=1.2),
    "Attack_Heavy":   MotionClip(MAGIC + "Standing 2H Magic Area Attack 01.fbx"),
    "Cast_Spell":     MotionClip(MAGIC + "Standing 1H Magic Attack 01.fbx"),
    "Hit":            MotionClip(MAGIC + "Standing React Small From Front.fbx"),
    "Parried":        MotionClip(MAGIC + "Standing React Large From Front.fbx", speed=0.8),
    "Death":          MotionClip(MAGIC + "Standing React Death Backward.fbx"),
}

# Where the cultist holds its staff at rest (meters for a 1.9 m cultist, the character's space): at the left side,
# the forearm forward. In its blows the fist goes this part of the way to where the clip has it
STAFF_HAND_POINT = (-0.27, 0.33, 1.13)
STAFF_FOLLOWS_BLOWS = 0.65
# The slam into the ground: the clip's hands go down to the knees, the staff only plants itself before the cultist
STAFF_FOLLOWS_SLAM = 0.3
STAFF_BONE = "Weapon_L"


@dataclass
class Weapon:
    """A weapon model held in a fist. Meshy made it standing upright, its edge (or face) towards -X"""
    source: str               # in Generated/Enemies
    name: str                 # the files and the model in the engine
    length: float             # meters, end to end
    grip: float               # where the fist holds it: this part of the length from the handle's end
    is_handle_on_top: bool = False
    is_shield: bool = False   # held on the back of the fist, its face outwards (instead of through the fist)
    # (x, y) of the shaft in the model as Meshy made it, where the bounds' middle is not on it (a hooked blade to one
    # side): the fist closes on the shaft. None: the middle of the bounds
    shaft: tuple = None
    # Degrees the model is turned about its length after that (a sickle's hook made pointing to +X: 180 puts its
    # point on the edge side, -X, leading the swing)
    turn_degrees: float = 0.0


@dataclass
class Enemy:
    source: str               # in Generated/Enemies
    folder: str
    name: str
    height: float             # meters, to the top of the head
    animations: dict
    right_hand: Weapon
    left_hand: Weapon = None
    is_left_fist: bool = False  # two-handed weapons: the left hand closes around the haft too
    is_two_handed: bool = False  # the left hand stays on the haft in every animation (where the Idle holds it)
    is_staff_in_left: bool = False  # the weapon is a staff held upright in the left fist (the right hand casts spells)
    one_hand_actions: tuple = ()  # two-handed: actions whose left hand stays free (riding: it holds the reins)
    straight_spine: bool = False  # the rig's spine joints put back on the line from the hips to the head (see straighten_spine)
    cape: bool = False  # a cape behind the legs follows the hips, not the legs (see cape_follows_hips)
    proxy_heat: object = False  # True, or the bones that take them (a tuple): skin weights from bone heat on a closed copy of the body (see reskin_by_proxy)
    smooth_weights: int = 0  # times the generated rig's skin weights are blurred (hard patches crush bulky armor; 0 = as rigged)
    # A skin Mixamo's Auto-Rigger made (an .fbx in Tools/Blender, downloaded with its skin): its skeleton, weights and
    # fingers instead of the generated rig, 'source' only lends its materials (the same mesh). Its clips are Mixamo's
    # own for this skeleton (rig=MIXAMO_NATIVE), the fingers close around the grip with the finger bones
    mixamo_skin: str = ""
    skirt: bool = False  # a loincloth between the legs hangs from the hips (see skirt_between_legs)
    turn_ahead: tuple = ()  # clips standing side-on turned to face ahead (clip_finish.turn_ahead)
    unspin: tuple = ()  # blows whose turn is held within ~55 degrees of ahead (clip_finish.unspin: no back to the foe)
    unspin_most: dict = None  # name -> degrees its turn is held within, where not ~55 (a heavy blow swings wider)
    passes: dict = None  # name -> (pass of keyed_moves, its settings), or a list of them: applied before the guard is held across
    both_hands_on: tuple = ()  # one-handed weapon: clips whose left fist joins the right on the haft (is_left_fist)
    recoil: dict = None  # name -> (degrees, drop, keys): a blow taken on the guard knocks the trunk back (clip_finish.recoil)
    reverse: tuple = ()  # clips played backwards (clip_finish.reverse: a walk forward as the walk back)
    mirror: dict = None  # name -> clip it is the mirror of (clip_finish.mirror: a step left as the step right)
    face_ahead: tuple = ()  # clips that start and end facing ahead as the Idle does (clip_finish.face_ahead)
    across: tuple = ()  # guards held across the front of the chest (clip_finish.guard_across)
    across_keys: dict = None  # name -> (progress, share) keys: a parry snaps the guard across and back
    across_settings: dict = None  # name -> guard_across's settings (where the grip is, where the blade points)
    append: dict = None  # name -> a clip played on after it (clip_finish.append_clip: a cut and its recovery); dropped
    settle: dict = None  # name -> (start share, end share) eased out of / into the Idle (clip_finish.settle_into)
    cloth_bones: bool = False  # bones for the cape and the loincloth the engine swings (see add_cloth_bones)
    brightness: float = 1.3
    weapons: list = field(default_factory=list)


ENEMIES = [
    Enemy("hollow_ghoul_rigged.glb", "HollowGhoul", "hollow_ghoul", 1.8, ONE_HANDED,
          Weapon("ghoul_cleaver.glb", "ghoul_cleaver", 0.55, 0.18)),
    Enemy("ash_cultist_rigged.glb", "AshCultist", "ash_cultist", 1.9, CULTIST,
          Weapon("cultist_staff.glb", "cultist_staff", 1.9, 0.42), is_staff_in_left=True, brightness=1.7),
    Enemy("executioner_rigged.glb", "Executioner", "executioner", 2.1, EXECUTIONER,
          Weapon("executioner_cleaver.glb", "executioner_cleaver", 1.6, 0.1, is_handle_on_top=True)),
    Enemy("skeleton_spearman_rigged.glb", "SkeletonSpearman", "skeleton_spearman", 1.8, ONE_HANDED,
          Weapon("skeleton_spear.glb", "skeleton_spear", 2.2, 0.4),
          left_hand=Weapon("skeleton_shield.glb", "skeleton_shield", 0.62, 0.5, is_shield=True)),
]

SHIELD_GAP = 0.008

# How far the hand holding a shield may bend from its forearm in any animation (degrees)
SHIELD_WRIST_MOST_BEND = 8.0

# How far an arm bone may turn between two frames (degrees): faster than that is a jump, not a swing
MOST_ARM_TURN_PER_FRAME = 75.0


def parse_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--preview", default="")
    parser.add_argument("--only", default="")
    parser.add_argument("--preview-actions", default="Idle,Walk,Attack_Light_1,Attack_Heavy")
    parser.add_argument("--preview-steps", type=int, default=3)
    parser.add_argument("--hands", default="", help="a folder for close-ups of the hands in the preview actions")
    return parser.parse_args(argv)


# ========== Weapons ==========


def load_weapon(weapon, folder, brightness):
    """The weapon with its grip at the origin: along +Z (the handle below), its edge towards -X.
    A shield: its middle at the origin, its face towards -Y and its top along +Z"""
    objects_before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ENEMIES_FOLDER, weapon.source))
    imported = [obj for obj in bpy.data.objects if obj not in objects_before]
    model = next(obj for obj in imported if obj.type == "MESH")
    world_matrix = model.matrix_world.copy()
    model.parent = None
    for obj in imported:
        if obj is not model:
            bpy.data.objects.remove(obj)
    model.data.transform(world_matrix)
    model.matrix_world = Matrix.Identity(4)

    if weapon.is_handle_on_top:
        model.data.transform(Matrix.Rotation(3.14159265, 4, "X"))
    if weapon.shaft is not None:
        model.data.transform(Matrix.Translation((-weapon.shaft[0], -weapon.shaft[1], 0.0)))
    if weapon.turn_degrees:
        model.data.transform(Matrix.Rotation(math.radians(weapon.turn_degrees), 4, "Z"))

    points = [vertex.co for vertex in model.data.vertices]
    lowest, highest = min(p.z for p in points), max(p.z for p in points)
    middle_x = (min(p.x for p in points) + max(p.x for p in points)) * 0.5
    middle_y = (min(p.y for p in points) + max(p.y for p in points)) * 0.5
    if weapon.shaft is not None:
        middle_x = middle_y = 0.0
    scale = weapon.length / (highest - lowest)
    grip = weapon.length * weapon.grip
    model.data.transform(Matrix.Translation((0.0, 0.0, -grip)) @ Matrix.Scale(scale, 4)
                         @ Matrix.Translation((-middle_x, -middle_y, -lowest)))

    model.name = weapon.name
    os.makedirs(folder, exist_ok=True)
    character_from_mesh.make_engine_textures(model, folder, weapon.name, brightness)
    export_gltf(os.path.join(folder, weapon.name + ".gltf"), [model], with_animations=False)

    # The hitbox in the engine (glTF axes: +Z here is +Y there): from the fist to the tip
    points = [vertex.co for vertex in model.data.vertices]
    reach = max(p.z for p in points)
    half_x = (max(p.x for p in points) - min(p.x for p in points)) * 0.5
    half_y = (max(p.y for p in points) - min(p.y for p in points)) * 0.5
    print("WEAPON_HITBOX {} local_offset (0, {:.3f}, 0) half_extents ({:.3f}, {:.3f}, {:.3f})".format(
        weapon.name, reach * 0.5, half_x, reach * 0.5, half_y))
    return model


def weapon_in_fist(weapon, grip):
    """Where the weapon stands in the rest pose: through the fist towards the thumb, its edge where the fingers pointed"""
    return grip.item_matrix(-grip.fingers, grip.fingers.cross(grip.along), grip.along)


def shield_on_fist(armature, body, grip, weapon, thickness):
    """Its back just outside the back of the fist, its face outwards, lying along the forearm (turned around the grip
    until the forearm stays behind it, see character_from_mesh.shield_along_forearm)"""
    # The fist is behind the shield (towards +Y of the shield, whose face looks at -Y)
    middle = Vector((0.0, grip.back_of_fist + SHIELD_GAP + thickness * 0.5, 0.0))

    def make_matrix(face):
        top = face.cross(grip.along).normalized()
        return grip.item_matrix(grip.along, -face, top, middle)

    return character_from_mesh.shield_along_forearm(armature, body, grip, "_L", make_matrix, Vector((0.0, -1.0, 0.0)),
                                                    weapon.length * 0.5, thickness * 0.5)


# ========== Enemies ==========


def take_materials(body, model_path):
    """The materials of another model of the same mesh (the same texture coordinates) put on 'body'"""
    objects_before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=model_path)
    imported = [obj for obj in bpy.data.objects if obj not in objects_before]
    donor = next(obj for obj in imported if obj.type == "MESH")
    body.data.materials.clear()
    for material in donor.data.materials:
        body.data.materials.append(material)
    for obj in imported:
        bpy.data.objects.remove(obj)


def grip_of_finger_bones(armature, hand, height):
    """The Grip of a hand with finger bones: the middle of the hole its fingers make when posed into a fist (halfway
    between the knuckles and the curled middle fingertip), the hole towards the thumb"""
    rotations = finger_rig.pose_rotations(armature, hand, "fist")
    for name, rotation in rotations.items():
        bone = armature.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = rotation
    bpy.context.view_layer.update()
    # (a mitten hand has one finger chain for all four)
    knuckle_fingers = [finger for finger in ("Index", "Middle", "Ring") if finger in hand.bones]
    knuckles = sum((armature.matrix_world @ armature.pose.bones[hand.bones[finger][0]].head
                    for finger in knuckle_fingers), Vector()) / len(knuckle_fingers)
    middle = "Middle" if "Middle" in hand.bones else knuckle_fingers[0]
    tip = armature.matrix_world @ armature.pose.bones[hand.bones[middle][-1]].tail
    for name in rotations:
        armature.pose.bones[name].rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    center = (knuckles + tip) * 0.5
    return character_from_mesh.Grip(center, hand.across.normalized(), hand.fingers.normalized(), hand.palm.normalized(),
                                    0.045 * height / 1.8)


def make_enemy(enemy, arguments):
    clear_scene()
    out_folder = os.path.join(os.path.abspath(arguments.out), enemy.folder)
    os.makedirs(out_folder, exist_ok=True)

    rig = None
    if enemy.mixamo_skin:
        armature, body = character_from_mesh.load_rigged_character(
            os.path.join(BLENDER_FOLDER, enemy.mixamo_skin), enemy.height, motion_retarget.mixamo_native_names())
        take_materials(body, os.path.join(ENEMIES_FOLDER, enemy.source))
        rig = finger_rig.hands_from_skeleton(armature)
    else:
        our_names = {theirs: ours for ours, theirs in motion_retarget.MESHY.bone_of.items()}
        armature, body = character_from_mesh.load_rigged_character(os.path.join(ENEMIES_FOLDER, enemy.source), enemy.height, our_names)
    if enemy.straight_spine and not rig:
        character_from_mesh.straighten_spine(armature)
    if enemy.proxy_heat and not rig:
        upper = None if enemy.proxy_heat is True else set(enemy.proxy_heat)
        print("PROXY_HEAT", character_from_mesh.reskin_by_proxy(body, armature, only_bones=upper))
    # (blurred first: the cape's own weights are set after)
    if enemy.smooth_weights:
        character_from_mesh.smooth_skin_weights(body, enemy.smooth_weights)
    if enemy.cape:
        character_from_mesh.cape_follows_hips(armature, body)
    if enemy.skirt:
        character_from_mesh.skirt_between_legs(armature, body)
    if enemy.cloth_bones:
        character_from_mesh.add_cloth_bones(armature, body)
    body.name = enemy.name
    character_from_mesh.make_engine_textures(body, out_folder, enemy.name, enemy.brightness)

    # The fists: the mesh's fingers bent around the grip (a rig without finger bones), or the finger bones' fist
    make_fist = (lambda side: grip_of_finger_bones(armature, rig[side], enemy.height)) if rig else         (lambda side: character_from_mesh.make_fist(armature, body, side))
    if enemy.is_staff_in_left:
        # The right hand stays open (it casts), the staff goes through the left fist
        weapon_bone = STAFF_BONE
        staff_fist = make_fist("_L")
        held = [(STAFF_BONE, "Hand_L", weapon_in_fist(enemy.right_hand, staff_fist))]
    else:
        weapon_bone = knight_generator.WEAPON_BONE
        right = make_fist("_R")
        held = [(knight_generator.WEAPON_BONE, knight_generator.WEAPON_PARENT_BONE, weapon_in_fist(enemy.right_hand, right))]
    weapons = [(enemy.right_hand, held[0])]

    left = None
    if enemy.left_hand or enemy.is_left_fist:
        left = make_fist("_L")
        if enemy.left_hand:
            shield = load_weapon(enemy.left_hand, out_folder, enemy.brightness)
            thickness = max(v.co.y for v in shield.data.vertices) - min(v.co.y for v in shield.data.vertices)
            held.append((knight_generator.SHIELD_BONE, knight_generator.SHIELD_PARENT_BONE, shield_on_fist(armature, body, left, enemy.left_hand, thickness)))
            weapons.append((enemy.left_hand, held[1]))
            bpy.data.objects.remove(shield)

    character_from_mesh.add_held_item_bones(armature, held)
    # The fists turn as the clips' hands do (the weapons lie in them as the motion capture held its props)
    grips = {"_R": None if enemy.is_staff_in_left else right, "_L": staff_fist if enemy.is_staff_in_left else left}
    actions = knight_generator.create_animations(armature, enemy.animations, character_from_mesh.hand_frames(armature, grips))
    if enemy.append:
        import clip_finish
        by_name = {action.name: action for action in actions}
        for name, extra in enemy.append.items():
            # (the cut's own end read first: root_motion.append lengthens the root curves, and so the action's range -
            # done before append_clip it put the recovery that much later, a hold and a pop at the seam: the second
            # review of the moves in a fight)
            last = int(by_name[name].frame_range[1])
            join = clip_finish.append_clip(by_name[name], by_name[extra])
            root_motion.append(by_name[name], by_name[extra], last=last)
            seam = clip_finish.smooth_join(armature, by_name[name], join)
            print("APPENDED {} to {} (from frame {}; the seam bridged over frames {}-{}, its step {} m)".format(
                extra, name, join, *seam), flush=True)
        for extra in set(enemy.append.values()):
            actions.remove(by_name[extra])
            bpy.data.actions.remove(by_name[extra])
    if enemy.reverse or enemy.mirror:
        import clip_finish
        by_name = {action.name: action for action in actions}
        for name in enemy.reverse:
            clip_finish.reverse(by_name[name])
            print("REVERSED {}".format(name), flush=True)
        for name, source in (enemy.mirror or {}).items():
            print("MIRRORED {} from {} {}".format(name, source, clip_finish.mirror(armature, by_name[source], by_name[name])), flush=True)
    # (turned ahead first: a blow on the guard knocks it back from where it faces)
    if enemy.turn_ahead:
        import clip_finish
        for action in actions:
            if action.name in enemy.turn_ahead:
                travels = action.name in ("Walk", "Walk_Back", "Run", "Strafe_Left", "Strafe_Right", "Backstep", "Roll")
                print("TURNED AHEAD {} {}".format(action.name, clip_finish.turn_ahead(armature, action, travels=travels)), flush=True)
    if enemy.unspin or enemy.recoil:
        import clip_finish
        for action in actions:
            if action.name in enemy.unspin:
                most = (enemy.unspin_most or {}).get(action.name, clip_finish.MOST_BODY_TURN)
                print("UNSPUN {} {}".format(action.name, clip_finish.unspin(armature, action, most)), flush=True)
            if enemy.recoil and action.name in enemy.recoil:
                clip_finish.recoil(armature, action, *enemy.recoil[action.name])
    if enemy.passes:
        import keyed_moves
        for action in actions:
            if action.name in enemy.passes:
                # (one pass, or a list of them applied in turn)
                passes = enemy.passes[action.name]
                for name, settings in (passes if isinstance(passes, list) else [passes]):
                    print("PASS {} {} {}".format(action.name, name, keyed_moves.apply(armature, action, name, **settings)), flush=True)
    if enemy.across:
        import clip_finish
        for action in actions:
            if action.name in enemy.across:
                clip_finish.guard_across(armature, action, keys=(enemy.across_keys or {}).get(action.name),
                                         **(enemy.across_settings or {}).get(action.name, {}))
    if enemy.face_ahead:
        import clip_finish
        for action in actions:
            if action.name in enemy.face_ahead:
                print("FACED AHEAD {} {}".format(action.name, clip_finish.face_ahead(armature, action)), flush=True)
    if enemy.settle:
        import clip_finish
        for action in actions:
            if action.name in enemy.settle:
                start, end = enemy.settle[action.name]
                if start:
                    clip_finish.settle_into(armature, action, share=start, at_start=True)
                if end:
                    clip_finish.settle_into(armature, action, share=end)
    if rig:
        # Every clip closes both hands around the hafts (the clips' own fingers hold props of other sizes)
        for action in actions:
            finger_rig.key_poses(armature, rig, action, {side: "fist" for side in ("_R", "_L") if rig[side].bones})
    if enemy.is_two_handed:
        # The left fist one fist from the right one on the haft (on the side the Idle holds it, see hold_with_both_hands)
        spacing = hand_pinning.FIST_SPACING * enemy.height / 1.8
        made_by_text = [name for name, clip in enemy.animations.items() if clip.rig is motion_retarget.SMPL]
        hand_pinning.straight_hands(armature, [action for action in actions if action.name in made_by_text])
        both_hands = [action for action in actions if action.name not in enemy.one_hand_actions]
        hand_pinning.hold_with_both_hands(armature, knight_generator.WEAPON_BONE, both_hands, left, right.along,
                                          right.center, spacing, aimed_actions=made_by_text)
    if enemy.is_staff_in_left:
        scale = enemy.height / 1.9
        point = tuple(value * scale for value in STAFF_HAND_POINT)
        free_turn = hand_pinning.staff_free_turn(armature, staff_fist, "_L")
        for action in actions:
            follow = STAFF_FOLLOWS_BLOWS if action.name.startswith(("Attack", "Cast")) else 0.0
            if action.name == "Attack_Heavy":
                follow = STAFF_FOLLOWS_SLAM
            weight = hand_pinning.fade(0.0, 0.35) if action.name == "Death" else (lambda progress: 1.0)
            hand_pinning.pin_hands(armature, action, [HandPin("_L", hand_pinning.staff_upright(staff_fist, "_L", point, follow),
                                                              weight, free_turn=free_turn)])
    if enemy.both_hands_on and left is not None and not enemy.is_two_handed:
        # (the left fist on the haft beside the right one, toward wherever the clip has the left hand: the honour
        # guard's hands one under the other at the top of the planted sword, the right on the pommel)
        spacing = hand_pinning.FIST_SPACING * enemy.height / 1.8
        for action in actions:
            if action.name in enemy.both_hands_on:
                hand_pinning.hold_with_both_hands(armature, knight_generator.WEAPON_BONE, [action], left, right.along,
                                                  right.center, spacing, reference_action=action.name, toward_top=False)
    shield = None
    if enemy.left_hand:
        # The shield lies along the forearm and never cuts through the body (see characters_generator, the knight)
        shield = (knight_generator.SHIELD_BONE, held[1][2], enemy.left_hand.length * 0.5, thickness * 0.5, Vector((0.0, -1.0, 0.0)))
        hand_pinning.straighten_wrist(armature, actions, "_L", SHIELD_WRIST_MOST_BEND)
        held_item_check.push_shield_out_of_body(armature, body, actions, shield)
    # Last: the twists of the hands spread up the arms (after every pin, which set the hands), and no arm bone jumps
    # further than a fast swing turns it in one frame
    hand_pinning.spread_twist(armature, actions)
    if not rig:
        # (motion capture made for this very skeleton keeps its own fast turns)
        hand_pinning.smooth_jerks(armature, actions, MOST_ARM_TURN_PER_FRAME)
    held_item_check.check_actions(armature, body, actions, shield=shield)
    held_item_check.check_arms(armature, actions)
    weapon = enemy.right_hand
    reach = weapon.length * (1.0 - weapon.grip)
    strike_windows.print_strike_windows(armature, weapon_bone, held[0][2], reach, actions)
    strike_windows.print_stride_speeds(armature, actions)
    # How much farther (or less far) a clip carries the character than its motion capture did: 'root_scale' set on the
    # enemy by its game's generator (name -> factor), as finish_character's
    for name, factor in (getattr(enemy, "root_scale", None) or {}).items():
        if name in bpy.data.actions:
            for curve in root_motion.curves_of(bpy.data.actions[name]).values():
                for point in curve.keyframe_points:
                    point.co.y *= factor
                curve.update()
    if root_motion.ENABLED:
        root_motion.write_root_file(armature, actions, os.path.join(out_folder, enemy.name + "_root.json"),
                                    bpy.context.scene.render.fps)
    knight_generator.reset_to_rest_pose(armature)
    export_gltf(os.path.join(out_folder, enemy.name + ".gltf"), [armature, body], with_animations=True)

    weapon_object = load_weapon(enemy.right_hand, out_folder, enemy.brightness)
    if arguments.preview:
        shown = [body, weapon_object]
        knight_generator.hang_on_bone(weapon_object, armature, weapon_bone, held[0][2])
        if enemy.left_hand:
            shield = load_weapon(enemy.left_hand, out_folder, enemy.brightness)
            knight_generator.hang_on_bone(shield, armature, knight_generator.SHIELD_BONE, held[1][2])
            shown.append(shield)
        render_previews(os.path.abspath(arguments.preview), armature, shown, enemy, arguments.preview_actions.split(","),
                        arguments.preview_steps)
        if arguments.hands:
            render_hand_closeups(os.path.abspath(arguments.hands), enemy.name + "_", armature,
                                 arguments.preview_actions.split(","), arguments.preview_steps)


def render_previews(folder, armature, shown, enemy, actions, steps):
    os.makedirs(folder, exist_ok=True)
    show_only(shown)
    camera = setup_preview_render(360, 440)
    scene = bpy.context.scene
    size = enemy.height / 1.8
    for action_name in actions:
        armature.animation_data.action = bpy.data.actions[action_name]
        start, end = (int(frame) for frame in armature.animation_data.action.frame_range)
        for step in range(steps):
            scene.frame_set(start + round((end - start) * step / max(steps - 1, 1)))
            place_preview_camera(camera, 35, distance=4.2 * size, height=1.2 * size, target_height=1.0 * size)
            scene.render.filepath = os.path.join(folder, "{}_{}_{}.png".format(enemy.name, action_name, step))
            bpy.ops.render.render(write_still=True)


def main():
    arguments = parse_arguments()
    for enemy in ENEMIES:
        if not arguments.only or arguments.only == enemy.name:
            make_enemy(enemy, arguments)
    print("ENEMIES_GENERATOR_DONE")


if __name__ == "__main__":
    main()
