"""
The Earth Titan's clips (plan item 28, AIContext/autonomy/DESIGN_TITAN_CLIMB.md): its Meshy rig
(Tools/Blender/Generated/GraveCrown/earth_titan_rigged.glb, loaded exactly as titan_meshy.py loads it - the same
skeleton, so titan_layout's bone children keep their places) driven by Mixamo motion capture where the library has a
fitting take, and by hand keys over its own stance where it has none. The titan is 3 m here and ~45 m in the scene
(x15): every move is slow and heavy, and the bones the climbable pieces hang on (Hips, Spine02, Spine, Chest, Neck)
never jerk - a centimetre here is 15 cm under the king's hands.

    blender --background --factory-startup --python Projects/GraveCrown/Tools/titan_clips.py -- \
        [--out out/anim_lab/titan] [--install]

--out: where the model with its clips is written (earth_titan.gltf/.bin and a copy of its textures);
--install: then its .gltf and .bin are copied over res/Models/Titan/earth_titan/ (the textures there, made by
titan_meshy.py with the titan's own glow map, are left as they are).

Clips (30 fps; the names titan_fight.lua plays):
  Idle        loop   Mixamo Mutant Breathing Idle, slowed
  Walk        loop   Mixamo Mutant Walking, slowed, its hips lowered to the Idle's (in place: the script moves it)
  Stomp              hand keys: the right foot raised high and slammed down beside the left (impact at STOMP_HIT)
  Sweep              hand keys: a low sweep of the right arm across its front, the trunk bowing into it
  Stagger            hand keys: the seal's blow rocks it back a step, it lurches forward and settles
  Kneel              Mixamo Kneeling Down (its way down only), slowed: onto the right knee, the trunk upright
  Kneel_Hold  loop   Kneel's last pose held, breathing
  Get_Up             Kneel played backwards (it rises from Kneel_Hold's pose into Idle's)
  Brace       loop   hand keys over the Idle: knees bent, the trunk hunched forward a little and held still
  Shake              hand keys: the upper body thrashes side to side (the feet and hips planted), to throw climbers off
  Shake_Kneel        the same shake from Kneel_Hold's pose (the legs stay folded)
  Collapse           Mixamo Mutant Dying, slowed: it falls and lies on the ground
"""

import argparse
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
BLENDER = os.path.join(ROOT, "Tools", "Blender")
sys.path.insert(0, BLENDER)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import character_from_mesh  # noqa: E402
import clip_finish  # noqa: E402
import hand_pinning  # noqa: E402
import keyed_moves  # noqa: E402
import knight_generator  # noqa: E402
import motion_retarget  # noqa: E402
from motion_retarget import MotionClip  # noqa: E402
from sunta_blender import clear_scene, export_gltf, make_textured_material  # noqa: E402

GENERATED = os.path.join(BLENDER, "Generated", "GraveCrown")
INSTALLED = os.path.join(ROOT, "Projects", "GraveCrown", "res", "Models", "Titan", "earth_titan")
NAME = "earth_titan"
TITAN_HEIGHT = 3.0
MUTANT = "Mixamo/Brawl/Mutant "

# The motion-captured clips (Mixamo, already in Tools/Blender/Mixamo); speeds well under 1: a 45 m colossus
TITAN = {
    "Idle":     MotionClip(MUTANT + "Breathing Idle.fbx", speed=0.6),
    "Walk":     MotionClip(MUTANT + "Walking.fbx", speed=0.45),
    # (the take first stands up tall from a crouch, then goes down onto the right knee: only its way down, from where
    # its hips pass the Idle's height - eased out of the Idle - so the titan never rises before it sinks)
    "Kneel":    MotionClip("Mixamo/Kneeling Down.fbx", 44, None, speed=0.4),
    "Collapse": MotionClip(MUTANT + "Dying.fbx", speed=0.6),
}
# Clips whose travel along the ground stays in the hips (no root motion: the titan's entity never moves by itself, so
# a fall forward must be in the body; taken out, the feet slid by it - 15 times over in the scene)
KEEP_TRAVEL = ("Kneel", "Collapse")
# The walk stands the hips 0.25 m (3.7 m in the scene) taller than the crouched Idle: lowered to the Idle's height,
# the feet kept on their own tracks (the knees bend more) - no pop of the whole body going from standing to walking
WALK_LOWER = 0.22

# The hand-keyed clips: their lengths (seconds) and the moments the scene needs (parts of the clip)
STOMP_SECONDS = 3.2
STOMP_HIT = 0.47          # the foot lands
SWEEP_SECONDS = 4.0
SWEEP_STRIKE = (0.47, 0.64)  # the trunk twists and bows through these parts of the clip
SWEEP_HIT = (0.50, 0.66)     # the hand sweeps low across its front (from its right to its left)
# the right hand's way (the titan's own space: x its right, y forward, z up; meters of the 3 m model)
SWEEP_HAND_REST = (0.80, 0.46, 1.05)
SWEEP_PATH = ((0.30, (1.30, -0.15, 1.62), False), (0.44, (1.36, -0.25, 1.70), True),
              (0.52, (1.20, 0.70, 0.85), False), (0.58, (0.30, 1.20, 0.50), False),
              (0.65, (-0.65, 0.95, 0.55), False), (0.75, (-0.90, 0.50, 0.85), True))
STAGGER_SECONDS = 2.2     # titan_fight.lua's STAGGER_SECONDS
SHAKE_SECONDS = 2.6       # titan_fight.lua's SHAKE_SECONDS
KNEEL_HOLD_SECONDS = 4.0
FPS = 30


# ---------- tools ----------

def clip_frames(action):
    first, last = (int(f) for f in action.frame_range)
    return first, last


def new_from(source, name, frames, sample):
    """A new action 'name' of 'frames' frames (0..frames), each curve of 'source' sampled at sample(frame) (a source
    frame): the base a hand-keyed clip is keyed over"""
    action = source.copy()
    action.name = name
    action.use_fake_user = True
    src = {(c.data_path, c.array_index): c for c in clip_finish.channel_curves(source)}
    for curve in clip_finish.channel_curves(action):
        original = src[(curve.data_path, curve.array_index)]
        values = [original.evaluate(sample(frame)) for frame in range(frames + 1)]
        curve.keyframe_points.clear()
        for frame, value in enumerate(values):
            curve.keyframe_points.insert(frame, value, options={"FAST"})
        curve.update()
    action.frame_range = (0, frames)
    return action


def axis_in_armature(armature, about):
    right, forward, up = keyed_moves.body_axes(armature)
    axis = {"up": up, "right": right, "forward": forward}[about]
    return tuple((armature.matrix_world.to_3x3().inverted() @ axis).normalized())


def turn(armature, action, bone, about, degrees):
    """'bone' turned about the body's axis by degrees(progress) on top of the clip, the world's right-hand rule (the
    titan faces +Y, its right is +X): about right, + tips what stands up backwards (- pitches forward); about forward,
    + rolls the top to its right; about up, + turns it to its left"""
    hand_pinning.add_turn(armature, action, bone, axis_in_armature(armature, about), degrees)


def stance_feet(armature, action, frame=None):
    scene = bpy.context.scene
    armature.animation_data.action = action
    scene.frame_set(clip_frames(action)[0] if frame is None else frame)
    return {foot: (armature.matrix_world @ armature.pose.bones[foot].matrix).copy() for _, foot in keyed_moves.LEGS}


def move_hips(armature, action, offset):
    """The hips moved by offset(progress) (a world vector) on top of the clip"""
    rest = hand_pinning.rest_world_matrix(armature, "Hips").to_quaternion().inverted()
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = clip_frames(action)
    hips = armature.pose.bones["Hips"]
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        hips.location = hips.location + rest @ offset((frame - first) / max(last - first, 1))
        hips.keyframe_insert("location", frame=frame)


def eased(progress, start, end):
    t = min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def envelope(progress, rise=0.15, fall=0.2):
    return eased(progress, 0.0, rise) * (1.0 - eased(progress, 1.0 - fall, 1.0))


# ---------- the hand-keyed clips ----------

def stomp(armature, idle):
    """The right foot raised high (the knee up to the hips' height), held a beat over the ground, then driven down
    beside the left foot - the impact at STOMP_HIT; the weight goes onto the left leg first (the hips over it), the
    trunk leans back and the arms rise out for balance in the wind-up, then everything comes down with the foot: the
    hips sink into the blow, the trunk pitches forward, the arms swing down. It recovers into the Idle"""
    frames = int(STOMP_SECONDS * FPS)
    first, last = clip_frames(idle)
    action = new_from(idle, "Stomp", frames, lambda frame: first + frame % max(last - first, 1))
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    hit = STOMP_HIT
    # the weight onto the left leg and back; the sink into the blow (meters of the 3 m model)
    weight = hand_pinning.curve([(0.0, 0.0), (0.18, 1.0), (hit, 0.9), (hit + 0.12, 0.3), (0.85, 0.0), (1.0, 0.0)])
    sink = hand_pinning.curve([(0.0, 0.0), (0.12, 0.03), (0.36, -0.02), (hit - 0.02, 0.0), (hit + 0.05, 0.13),
                               (hit + 0.18, 0.10), (0.85, 0.02), (1.0, 0.0)])
    left_x = (feet["Foot_L"].translation - feet["Foot_R"].translation).dot(right) * 0.3
    move_hips(armature, action, lambda p: right * (left_x * weight(p)) - up * sink(p))
    # the trunk: back in the wind-up, forward into the blow
    lean = hand_pinning.curve([(0.0, 0.0), (0.18, -2.0), (0.38, -7.0), (hit - 0.03, -5.0), (hit + 0.06, 9.0),
                               (hit + 0.2, 7.0), (0.88, 0.0), (1.0, 0.0)])
    # the shoulders follow the weight over the left leg (a roll to the left side)
    roll = hand_pinning.curve([(0.0, 0.0), (0.2, 5.0), (hit, 4.0), (hit + 0.15, 0.0), (1.0, 0.0)])
    for bone, share in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        turn(armature, action, bone, "right", lambda p, s=share: -lean(p) * s)
        turn(armature, action, bone, "forward", lambda p, s=share: -roll(p) * s)
    # the arms rise out for balance, then swing down with the foot
    arms = hand_pinning.curve([(0.0, 0.0), (0.22, 18.0), (0.4, 26.0), (hit - 0.03, 22.0), (hit + 0.05, -6.0),
                               (hit + 0.2, -3.0), (0.85, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: arms(p))
    turn(armature, action, "UpperArm_R", "forward", lambda p: -arms(p))
    # the head pitched down towards the foot as it lands
    look = hand_pinning.curve([(0.0, 0.0), (0.4, -4.0), (hit + 0.05, 10.0), (0.8, 3.0), (1.0, 0.0)])
    turn(armature, action, "Neck", "right", lambda p: -look(p))
    # the feet: the left planted; the right lifted high and a little forward, slammed down where it stood
    lift = hand_pinning.curve([(0.0, 0.0), (0.1, 0.0), (0.3, 0.55), (0.4, 0.62), (hit - 0.045, 0.45), (hit, 0.0),
                               (1.0, 0.0)])
    ahead = hand_pinning.curve([(0.0, 0.0), (0.1, 0.0), (0.3, 0.22), (0.4, 0.26), (hit, 0.05), (1.0, 0.05)])
    toes = hand_pinning.curve([(0.0, 0.0), (0.12, 0.0), (0.3, 18.0), (hit - 0.05, 10.0), (hit, 0.0), (1.0, 0.0)])
    from mathutils import Matrix, Quaternion

    def foot_at(foot, progress):
        if foot == "Foot_L":
            return feet[foot]
        ankle = feet[foot].translation
        place = ankle + up * lift(progress) + forward * ahead(progress)
        return (Matrix.Translation(place) @ Quaternion(right, math.radians(toes(progress))).to_matrix().to_4x4()
                @ Matrix.Translation(-ankle) @ feet[foot])
    keyed_moves.keep_feet(armature, action, foot_at)
    return action


def brace(armature, idle):
    """The Idle (its breathing kept, so the loop stays seamless) with the knees bent, the hips lowered and the trunk
    hunched forward a little, the arms brought in before it, the head down: it holds still while the king climbs. The
    back's pitch is kept modest - the plates, the plateau and the shrine on it stay walkable"""
    first, last = clip_frames(idle)
    action = new_from(idle, "Brace", last - first, lambda frame: first + frame)
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    move_hips(armature, action, lambda p: -up * 0.16 - forward * 0.05)
    turn(armature, action, "Hips", "right", lambda p: -6.0)
    for bone, degrees in (("Spine02", 5.0), ("Spine", 4.0), ("Chest", 3.0)):
        turn(armature, action, bone, "right", lambda p, d=degrees: -d)
    turn(armature, action, "Neck", "right", lambda p: -8.0)
    for side, sign in (("_L", 1.0), ("_R", -1.0)):
        turn(armature, action, "UpperArm" + side, "right", lambda p: -14.0)
        turn(armature, action, "UpperArm" + side, "forward", lambda p, s=sign: -4.0 * s)
    keyed_moves.keep_feet(armature, action, lambda foot, progress: feet[foot])
    return action


def shake(armature, base, name, seconds=SHAKE_SECONDS, strength=1.0, legs=True):
    """The upper body thrashed: the trunk rolled side to side (~1.6 a second, dying out), twisted against it, the
    shoulders and arms flung out of phase, the head lagging - every bone from Spine02 up; the hips and the legs stay
    as 'base' has them (planted), so the climbable plates on the lower back ride a smaller arc than the shoulders.
    Eased in and out of the base's pose"""
    frames = int(seconds * FPS)
    first, last = clip_frames(base)
    span = max(last - first, 1)
    action = new_from(base, name, frames, lambda frame: first + frame % span)
    cycles = 1.6 * seconds

    def wave(p, amplitude, phase=0.0, cycles_=cycles):
        return amplitude * strength * envelope(p, 0.12, 0.22) * math.sin(2.0 * math.pi * (cycles_ * p + phase))

    for bone, share in (("Spine02", 0.35), ("Spine", 0.35), ("Chest", 0.3)):
        turn(armature, action, bone, "forward", lambda p, s=share: wave(p, 9.0) * s)
        turn(armature, action, bone, "up", lambda p, s=share: wave(p, 6.0, 0.25) * s)
        turn(armature, action, bone, "right", lambda p, s=share: wave(p, 3.0, 0.1, cycles * 2.0) * s - 3.0 * s * envelope(p))
    turn(armature, action, "Neck", "forward", lambda p: -wave(p, 7.0, 0.15))
    for side, sign in (("_L", 1.0), ("_R", -1.0)):
        # (the arms swing together like pendulums behind the trunk's roll, spread out a little)
        turn(armature, action, "Shoulder" + side, "forward", lambda p: wave(p, 5.0, 0.3))
        turn(armature, action, "UpperArm" + side, "forward", lambda p, s=sign: wave(p, 16.0, 0.35) + 12.0 * s * envelope(p))
        turn(armature, action, "LowerArm" + side, "up", lambda p: wave(p, 10.0, 0.45))
    return action


def feet_tracks(armature, action):
    """Each foot's world matrix at every frame of the clip as it is now"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = clip_frames(action)
    tracks = {foot: [] for _, foot in keyed_moves.LEGS}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        for foot in tracks:
            tracks[foot].append((armature.matrix_world @ armature.pose.bones[foot].matrix).copy())
    return lambda foot, progress: tracks[foot][int(round(progress * (len(tracks[foot]) - 1)))]


def lower_walk(armature, walk, drop=WALK_LOWER):
    right, forward, up = keyed_moves.body_axes(armature)
    feet = feet_tracks(armature, walk)
    move_hips(armature, walk, lambda p: -up * drop)
    keyed_moves.keep_feet(armature, walk, feet)
    return walk


def stagger(armature, idle):
    """The seal's blow at its heel rocks the whole colossus: the trunk thrown back and twisted, the head snapping
    back, the arms flung out; the right foot steps back to catch the weight (the hips following it and sinking as it
    lands), then it lurches forward over its feet, the foot comes back into its stance and it settles into the Idle"""
    frames = int(STAGGER_SECONDS * FPS)
    first, last = clip_frames(idle)
    action = new_from(idle, "Stagger", frames, lambda frame: first + frame % max(last - first, 1))
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    back = hand_pinning.curve([(0.0, 0.0), (0.12, 0.10), (0.38, 0.22), (0.55, 0.16), (0.8, 0.02), (1.0, 0.0)])
    sink = hand_pinning.curve([(0.0, 0.0), (0.1, -0.03), (0.3, 0.02), (0.42, 0.09), (0.6, 0.06), (0.85, 0.01), (1.0, 0.0)])
    move_hips(armature, action, lambda p: -forward * back(p) - up * sink(p))
    pitch = hand_pinning.curve([(0.0, 0.0), (0.1, -16.0), (0.25, -12.0), (0.42, -4.0), (0.58, 8.0), (0.75, 3.0),
                                (1.0, 0.0)])
    twist = hand_pinning.curve([(0.0, 0.0), (0.1, 8.0), (0.3, 6.0), (0.55, -3.0), (0.8, 0.0), (1.0, 0.0)])
    for bone, share in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        turn(armature, action, bone, "right", lambda p, s=share: -pitch(p) * s)
        turn(armature, action, bone, "up", lambda p, s=share: twist(p) * s)
    head = hand_pinning.curve([(0.0, 0.0), (0.08, -14.0), (0.22, -8.0), (0.45, 4.0), (0.7, 2.0), (1.0, 0.0)])
    turn(armature, action, "Neck", "right", lambda p: -head(p))
    fling = hand_pinning.curve([(0.0, 0.0), (0.1, 28.0), (0.3, 20.0), (0.55, 4.0), (0.8, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: fling(p))
    turn(armature, action, "UpperArm_R", "forward", lambda p: -fling(p))
    turn(armature, action, "UpperArm_L", "right", lambda p: 0.5 * fling(p))
    turn(armature, action, "UpperArm_R", "right", lambda p: 0.5 * fling(p))
    step = hand_pinning.curve([(0.0, 0.0), (0.1, 0.0), (0.34, 0.34), (0.55, 0.34), (0.8, 0.0), (1.0, 0.0)])
    lift = hand_pinning.curve([(0.0, 0.0), (0.1, 0.0), (0.22, 0.14), (0.34, 0.0), (0.55, 0.0), (0.67, 0.09),
                               (0.8, 0.0), (1.0, 0.0)])
    from mathutils import Matrix

    def foot_at(foot, progress):
        if foot == "Foot_L":
            return feet[foot]
        return Matrix.Translation(-forward * step(progress) + up * lift(progress)) @ feet[foot]
    keyed_moves.keep_feet(armature, action, foot_at)
    return action


def sweep(armature, idle):
    """A ground sweep at whoever is at its feet: the right arm raised out and drawn back as the trunk winds up to the
    right (the hips sinking, the weight on the right leg); then the trunk twists through to the left and bows low,
    the arm swinging across its front with the hand a little over the ground (SWEEP_STRIKE); it follows through to
    its left, holds a beat and rises back into the Idle. The feet stay planted"""
    frames = int(SWEEP_SECONDS * FPS)
    first, last = clip_frames(idle)
    action = new_from(idle, "Sweep", frames, lambda frame: first + frame % max(last - first, 1))
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    a, b = SWEEP_STRIKE
    sink = hand_pinning.curve([(0.0, 0.0), (0.3, 0.08), (a, 0.12), (b, 0.3), (0.75, 0.3), (0.95, 0.0), (1.0, 0.0)])
    shift = hand_pinning.curve([(0.0, 0.0), (0.3, 0.12), (a, 0.1), (b, -0.12), (0.75, -0.12), (0.95, 0.0), (1.0, 0.0)])
    move_hips(armature, action, lambda p: right * shift(p) - up * sink(p))
    # (about up: + turns the trunk to its left)
    twist = hand_pinning.curve([(0.0, 0.0), (0.32, -20.0), (a, -22.0), (b, 16.0), (0.75, 20.0), (0.95, 0.0), (1.0, 0.0)])
    bow = hand_pinning.curve([(0.0, 0.0), (0.32, 8.0), (a, 12.0), (b, 42.0), (0.75, 44.0), (0.95, 0.0), (1.0, 0.0)])
    turn(armature, action, "Hips", "right", lambda p: -0.35 * bow(p))
    for bone, share in (("Spine02", 0.35), ("Spine", 0.35), ("Chest", 0.3)):
        turn(armature, action, bone, "up", lambda p, s=share: twist(p) * s)
        turn(armature, action, bone, "right", lambda p, s=share: -0.65 * bow(p) * s)
    turn(armature, action, "Neck", "right", lambda p: 0.4 * bow(p))
    # the right hand along its path (the arm reaching by IK, the hand turned as the trunk carries it): drawn up and
    # back over the right shoulder, then down and across the front a little over the ground, through to the left
    path = [(0.0, Vector(SWEEP_HAND_REST), True)] + [(t, Vector(point), held) for t, point, held in SWEEP_PATH] + \
           [(1.0, Vector(SWEEP_HAND_REST), True)]

    def hand_target(armature_, progress):
        matrix = hand_pinning.world_matrix(armature_, "Hand_R").copy()
        matrix.translation = keyed_moves.spline(path, progress)
        return matrix
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin(
        "_R", hand_target, lambda p: eased(p, 0.0, 0.1) * (1.0 - eased(p, 0.88, 1.0)))])
    # the left arm out for balance, then braced towards the ground
    left = hand_pinning.curve([(0.0, 0.0), (0.32, 15.0), (a, 15.0), (b, 5.0), (0.95, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: left(p))
    keyed_moves.keep_feet(armature, action, lambda foot, progress: feet[foot])
    return action


def kneel_hold(armature, kneel):
    """Kneel's last pose held (KNEEL_HOLD_SECONDS, a loop): breathing in the chest and the shoulders, the hips and
    the legs still"""
    first, last = clip_frames(kneel)
    frames = int(KNEEL_HOLD_SECONDS * FPS)
    action = new_from(kneel, "Kneel_Hold", frames, lambda frame: last)
    turn(armature, action, "Chest", "right", lambda p: 1.2 * math.sin(2.0 * math.pi * p))
    turn(armature, action, "Spine", "right", lambda p: 0.6 * math.sin(2.0 * math.pi * p))
    for side, sign in (("_L", 1.0), ("_R", -1.0)):
        turn(armature, action, "Shoulder" + side, "forward", lambda p, s=sign: 1.0 * s * math.sin(2.0 * math.pi * p))
    return action


def get_up(kneel):
    action = kneel.copy()
    action.name = "Get_Up"
    action.use_fake_user = True
    action.frame_range = kneel.frame_range
    clip_finish.reverse(action)
    return action


# ---------- making ----------

def load_titan():
    our_names = {theirs: ours for ours, theirs in motion_retarget.MESHY.bone_of.items()}
    armature, body = character_from_mesh.load_rigged_character(
        os.path.join(GENERATED, NAME + "_rigged.glb"), TITAN_HEIGHT, our_names)
    body.name = NAME
    armature.name = NAME + "_rig"
    # its own textures, made by titan_meshy.py (with the glow map), referenced by name and not made again
    image = bpy.data.images.load(os.path.join(INSTALLED, NAME + "_diffuse.png"), check_existing=False)
    image.name = NAME + "_diffuse"
    body.data.materials.clear()
    body.data.materials.append(make_textured_material(NAME, image))
    return armature, body


def make(out, install):
    clear_scene()
    bpy.context.scene.render.fps = FPS
    armature, body = load_titan()
    original = motion_retarget.add_hips_sway

    def keep_travel(character, action, sways, as_is=False):
        return original(character, action, sways, as_is=as_is or action.name in KEEP_TRAVEL)
    motion_retarget.add_hips_sway = keep_travel
    actions = knight_generator.create_animations(armature, TITAN, {})
    motion_retarget.add_hips_sway = original
    by_name = {a.name: a for a in actions}
    idle = by_name["Idle"]

    lower_walk(armature, by_name["Walk"])
    clip_finish.settle_into(armature, by_name["Kneel"], share=0.3, at_start=True)
    clip_finish.settle_into(armature, by_name["Collapse"], share=0.1, at_start=True)

    made = [stomp(armature, idle), brace(armature, idle), stagger(armature, idle), sweep(armature, idle)]
    held = kneel_hold(armature, by_name["Kneel"])
    made += [held, get_up(by_name["Kneel"]), shake(armature, idle, "Shake"),
             shake(armature, held, "Shake_Kneel", strength=0.8)]
    clip_finish.settle_into(armature, made[0], share=0.15)
    for action in made:
        keyed_moves.continuous_quaternions(action)
    actions += made
    for action in actions:
        keyed_moves.continuous_quaternions(action)
        print("TITAN_CLIP {} frames {} seconds {:.2f}".format(action.name, int(action.frame_range[1]) + 1,
                                                            action.frame_range[1] / FPS), flush=True)
    # (the order in the file: the Idle first, an Animator's default)
    knight_generator.reset_to_rest_pose(armature)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, NAME + ".gltf")
    export_gltf(path, [armature, body], with_animations=True)
    print("TITAN_CLIPS_WRITTEN", path, flush=True)
    if install:
        for extension in (".gltf", ".bin"):
            shutil.copyfile(os.path.join(out, NAME + extension), os.path.join(INSTALLED, NAME + extension))
        print("TITAN_CLIPS_INSTALLED", INSTALLED, flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(ROOT, "out", "anim_lab", "titan"))
    parser.add_argument("--install", action="store_true")
    arguments = parser.parse_args(argv)
    make(os.path.abspath(arguments.out), arguments.install)
    print("TITAN_CLIPS_DONE", flush=True)


if __name__ == "__main__":
    main()
