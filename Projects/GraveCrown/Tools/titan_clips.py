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
  Stomp              hand keys: the weight onto the left leg, the right foot raised high, held, and driven down
                     beside the left (impact at STOMP_HIT)
  Sweep              hand keys: a low sweep of the right arm across its front, the trunk bowing into it
  Stagger            hand keys: the seal's blow rocks it back a step, it lurches forward and settles
  Kneel              hand keys: the right foot steps back (toes first), the hips lowered onto the right knee by IK,
                     the left foot flat where it stood, the trunk kept nearly upright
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
    "Collapse": MotionClip(MUTANT + "Dying.fbx", speed=0.6),
}
# Clips whose travel along the ground stays in the hips (no root motion: the titan's entity never moves by itself, so
# a fall forward must be in the body; taken out, the feet slid by it - 15 times over in the scene)
KEEP_TRAVEL = ("Collapse",)
# The walk stands the hips 0.25 m (3.7 m in the scene) taller than the crouched Idle: lowered to the Idle's height,
# the feet kept on their own tracks (the knees bend more) - no pop of the whole body going from standing to walking
WALK_LOWER = 0.22

# The hand-keyed clips: their lengths (seconds) and the moments the scene needs (parts of the clip)
# (x15 in the scene: the body's accelerations are kept under ~1.3 m/s^2 here, ~20 m/s^2 there - every shift of the
# weight takes a second or more, a raised foot falls for most of a second)
STOMP_SECONDS = 4.4
STOMP_WEIGHT = (0.0, 0.27)   # the weight goes onto the left leg (1.2 s)
STOMP_RAISE = (0.16, 0.42)   # the right foot rises (from the ball of the foot) to its top
STOMP_HIT = 0.62             # the foot lands (2.73 s): it falls from 0.45 (0.75 s), faster and faster
STOMP_FALL = 0.45
KNEEL_SECONDS = 3.33         # titan_fight.lua's KNEEL_SECONDS
KNEEL_STEP = (0.10, 0.45)    # the right foot's step back (lifted, toes landing first)
KNEEL_DOWN = (0.06, 0.92)    # the hips' way down onto the right knee
KNEEL_DROP = 0.63            # how far the hips go down (m of the 3 m model)
KNEEL_BACK = 0.12            # and back (over the knee that comes down)
KNEEL_STEP_BACK = 1.00       # the ball of the right foot's way back
KNEEL_STEP_LIFT = 0.10
KNEEL_OVER_KNEE = 0.10       # the hips end over the right knee (to their right)
KNEEL_PELVIS_TIP = 8.0       # degrees, the right hip lower
KNEEL_FOOT_PITCH = 20.0      # the right heel raised (degrees; the toes stay flat, bent under)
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
SHAKE_HZ = 0.85           # the shake's swings a second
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


def cosine(progress, start, end):
    """0 to 1 between start and end, a half cosine (its greatest acceleration ~4.9 x distance / time^2)"""
    t = min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def falling(progress, start, end):
    """1 down to 0 between start and end, faster and faster (a weight let go: 1 - t^2)"""
    t = min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0)
    return 1.0 - t * t


# ---------- the hand-keyed clips ----------

def stomp(armature, idle):
    """The right foot raised high and driven down beside the left - the impact at STOMP_HIT. Slow and heavy: the
    weight goes onto the left leg first (the hips over it, 1.2 s), the trunk leans back and the arms rise out for
    balance as the foot comes up from its ball; held a beat; then the foot falls (0.75 s, faster and faster) to land
    where it stood, the hips sinking with it and the trunk pitching forward into the blow, the arms swinging down. It
    recovers into the Idle; the landed foot never moves again"""
    frames = int(STOMP_SECONDS * FPS)
    first, last = clip_frames(idle)
    action = new_from(idle, "Stomp", frames, lambda frame: first + frame % max(last - first, 1))
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    hit, fall = STOMP_HIT, STOMP_FALL
    w0, w1 = STOMP_WEIGHT
    r0, r1 = STOMP_RAISE
    # the weight onto the left leg and back (a quarter of the way to the left foot); the body rising a little on the
    # left leg as the foot goes up, then sinking with the falling foot and into the blow (meters of the 3 m model)
    left_x = (feet["Foot_L"].translation - feet["Foot_R"].translation).dot(right) * 0.25

    def weight(p):
        return cosine(p, w0, w1) * (1.0 - cosine(p, hit + 0.04, 0.95))

    def sink(p):
        return (-0.03 * cosine(p, r0, r1) * (1.0 - cosine(p, fall, hit))
                + 0.10 * cosine(p, fall - 0.04, hit + 0.08) * (1.0 - cosine(p, hit + 0.12, 0.97)))
    move_hips(armature, action, lambda p: right * (left_x * weight(p)) - up * sink(p))
    # the trunk: back in the wind-up, forward into the blow
    lean = hand_pinning.curve([(0.0, 0.0), (w1, -2.0), (r1, -7.0), (fall, -7.0), (hit + 0.08, 8.0),
                               (hit + 0.2, 7.0), (0.95, 0.0), (1.0, 0.0)])
    # the shoulders follow the weight over the left leg (a roll to the left side)
    roll = hand_pinning.curve([(0.0, 0.0), (w1, 4.0), (hit + 0.04, 4.0), (0.95, 0.0), (1.0, 0.0)])
    for bone, share in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        turn(armature, action, bone, "right", lambda p, s=share: -lean(p) * s)
        turn(armature, action, bone, "forward", lambda p, s=share: -roll(p) * s)
    # the arms rise out for balance, then swing down with the foot
    arms = hand_pinning.curve([(0.0, 0.0), (r1, 22.0), (fall, 24.0), (hit + 0.06, -5.0), (hit + 0.2, -3.0),
                               (0.95, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: arms(p))
    turn(armature, action, "UpperArm_R", "forward", lambda p: -arms(p))
    # the head pitched down towards the foot as it lands
    look = hand_pinning.curve([(0.0, 0.0), (r1, -4.0), (fall, -3.0), (hit + 0.08, 10.0), (0.85, 3.0), (1.0, 0.0)])
    turn(armature, action, "Neck", "right", lambda p: -look(p))
    # the feet: the left planted; the right raised high and a little forward (its toes up), held, let fall to land
    # where it stood

    def raised(p):
        return cosine(p, r0, r1) * (falling(p, fall, hit) if p < hit else 0.0)
    from mathutils import Matrix, Quaternion

    def foot_at(foot, progress):
        if foot == "Foot_L":
            return feet[foot]
        up_by = raised(progress)
        ankle = feet[foot].translation
        place = ankle + up * (0.60 * up_by) + forward * (0.24 * up_by)
        return (Matrix.Translation(place) @ Quaternion(right, math.radians(16.0 * up_by)).to_matrix().to_4x4()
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
    """The upper body thrashed: the trunk rolled side to side in big slow swings (SHAKE_HZ, a colossus's heave),
    twisted against it, the shoulders and arms flung behind it, the head lagging - every bone from Spine02 up; the
    hips and the legs stay as 'base' has them (planted), so the climbable plates on the lower back ride a smaller arc
    than the shoulders. Eased in and out of the base's pose; it ends on the base's first frame (Kneel_Hold's or the
    Idle's), so the base takes over where it begins"""
    frames = int(seconds * FPS)
    first, last = clip_frames(base)
    span = max(last - first, 1)
    action = new_from(base, name, frames, lambda frame: first + (frame - frames) % span)
    cycles = SHAKE_HZ * seconds

    def wave(p, amplitude, phase=0.0):
        return amplitude * strength * envelope(p, 0.15, 0.25) * math.sin(2.0 * math.pi * (cycles * p + phase))

    for bone, share in (("Spine02", 0.35), ("Spine", 0.35), ("Chest", 0.3)):
        turn(armature, action, bone, "forward", lambda p, s=share: wave(p, 13.0) * s)
        turn(armature, action, bone, "up", lambda p, s=share: wave(p, 8.0, 0.25) * s)
        turn(armature, action, bone, "right", lambda p, s=share: wave(p, 4.0, 0.1) * s - 3.0 * s * envelope(p))
    turn(armature, action, "Neck", "forward", lambda p: -wave(p, 9.0, 0.15))
    for side, sign in (("_L", 1.0), ("_R", -1.0)):
        # (the arms swing together like pendulums behind the trunk's roll, spread out a little)
        turn(armature, action, "Shoulder" + side, "forward", lambda p: wave(p, 6.0, 0.3))
        turn(armature, action, "UpperArm" + side, "forward", lambda p, s=sign: wave(p, 20.0, 0.35) + 12.0 * s * envelope(p))
        turn(armature, action, "LowerArm" + side, "up", lambda p: wave(p, 12.0, 0.45))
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


def lowest_soles(armature, body, indices):
    """The lowest point of the skin under each foot now (its left side, its right side): over 'indices', the vertices
    of the feet"""
    dg = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(dg)
    mesh = evaluated.to_mesh()
    right, forward, up = keyed_moves.body_axes(armature)
    sides = [[], []]
    for index in indices:
        point = body.matrix_world @ mesh.vertices[index].co
        sides[0 if point.dot(right) < 0.0 else 1].append(point.dot(up))
    evaluated.to_mesh_clear()
    return [min(side) for side in sides]


def lower_walk(armature, body, walk, idle, drop=WALK_LOWER):
    """The walk lowered by 'drop', and each frame by as much again as the lower of its feet stands above (or below)
    where the feet stand in the Idle, measured on the skin (the take floats at its ends and its rolling feet dip in:
    the whole body comes down or up, the foot that carries it on the ground; averaged over 5 frames around the loop,
    so nothing pops)"""
    right, forward, up = keyed_moves.body_axes(armature)
    scene = bpy.context.scene
    indices = [v.index for v in body.data.vertices if (body.matrix_world @ v.co).dot(up) < 0.6]
    armature.animation_data.action = idle
    scene.frame_set(clip_frames(idle)[0])
    standing = lowest_soles(armature, body, indices)
    armature.animation_data.action = walk
    first, last = clip_frames(walk)
    tracks = {foot: [] for _, foot in keyed_moves.LEGS}
    above = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        for foot in tracks:
            tracks[foot].append((armature.matrix_world @ armature.pose.bones[foot].matrix).copy())
        above.append(min(low - rest for low, rest in zip(lowest_soles(armature, body, indices), standing)))
    count = last - first + 1
    loop = count - 1      # (the last frame repeats the first)
    ground = [sum(above[(i + k) % loop] for k in range(-2, 3)) / 5.0 for i in range(loop)] + [0.0]
    ground[-1] = ground[0]

    def at(p):
        return ground[int(round(p * (count - 1)))]
    move_hips(armature, walk, lambda p: -up * (drop + at(p)))
    from mathutils import Matrix
    keyed_moves.keep_feet(armature, walk, lambda foot, p: Matrix.Translation(-up * at(p)) @
                          tracks[foot][int(round(p * (count - 1)))])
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
    # (no key closer than ~0.4 s to the next where the body moves: a 45 m body is rocked, not snapped)
    back = hand_pinning.curve([(0.0, 0.0), (0.24, 0.08), (0.42, 0.15), (0.62, 0.11), (0.86, 0.02), (1.0, 0.0)])
    sink = hand_pinning.curve([(0.0, 0.0), (0.2, -0.015), (0.42, 0.06), (0.64, 0.045), (0.88, 0.0), (1.0, 0.0)])
    move_hips(armature, action, lambda p: -forward * back(p) - up * sink(p))
    pitch = hand_pinning.curve([(0.0, 0.0), (0.22, -11.0), (0.4, -6.0), (0.62, 6.0), (0.82, 2.0), (1.0, 0.0)])
    twist = hand_pinning.curve([(0.0, 0.0), (0.22, 6.0), (0.4, 4.0), (0.62, -2.0), (0.85, 0.0), (1.0, 0.0)])
    for bone, share in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        turn(armature, action, bone, "right", lambda p, s=share: -pitch(p) * s)
        turn(armature, action, bone, "up", lambda p, s=share: twist(p) * s)
    head = hand_pinning.curve([(0.0, 0.0), (0.2, -9.0), (0.38, -5.0), (0.58, 3.0), (0.8, 1.0), (1.0, 0.0)])
    turn(armature, action, "Neck", "right", lambda p: -head(p))
    fling = hand_pinning.curve([(0.0, 0.0), (0.18, 24.0), (0.4, 16.0), (0.62, 4.0), (0.85, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: fling(p))
    turn(armature, action, "UpperArm_R", "forward", lambda p: -fling(p))
    turn(armature, action, "UpperArm_L", "right", lambda p: 0.5 * fling(p))
    turn(armature, action, "UpperArm_R", "right", lambda p: 0.5 * fling(p))
    step = hand_pinning.curve([(0.0, 0.0), (0.14, 0.0), (0.4, 0.30), (0.58, 0.30), (0.84, 0.0), (1.0, 0.0)])
    lift = hand_pinning.curve([(0.0, 0.0), (0.14, 0.0), (0.27, 0.12), (0.4, 0.0), (0.58, 0.0), (0.71, 0.08),
                               (0.84, 0.0), (1.0, 0.0)])
    from mathutils import Matrix

    def foot_at(foot, progress):
        if foot == "Foot_L":
            return feet[foot]
        return Matrix.Translation(-forward * step(progress) + up * lift(progress)) @ feet[foot]
    keyed_moves.keep_feet(armature, action, foot_at)
    return action


def cap_wrist(armature, action, side, most):
    """The hand turned no further than 'most' degrees from its forearm (bend and twist together): its own rotation
    against its rest is scaled back where it goes past it"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    hand = armature.pose.bones["Hand" + side]
    first, last = clip_frames(action)
    from mathutils import Quaternion
    capped = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        rotation = hand.rotation_quaternion.copy()
        angle = math.degrees(rotation.angle)
        if angle > 180.0:
            rotation.negate()
            angle = math.degrees(rotation.angle)
        if angle > most:
            capped[frame] = Quaternion().slerp(rotation, most / angle)
    for frame, rotation in capped.items():
        hand.rotation_quaternion = rotation
        hand.keyframe_insert("rotation_quaternion", frame=frame)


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
    cap_wrist(armature, action, "_R", 50.0)
    # the left arm out for balance, then braced towards the ground
    left = hand_pinning.curve([(0.0, 0.0), (0.32, 15.0), (a, 15.0), (b, 5.0), (0.95, 0.0), (1.0, 0.0)])
    turn(armature, action, "UpperArm_L", "forward", lambda p: left(p))
    keyed_moves.keep_feet(armature, action, lambda foot, progress: feet[foot])
    return action


def kneel(armature, idle):
    """Down onto the right knee, slowly (the hips never fall faster than they would be lowered): the weight goes onto
    the left leg, the right foot steps back - lifted, its toes landing first - and the hips sink and go back over it
    while the right heel rises (the toes bent under, flat on the ground) until the right knee rests on the ground; the
    left foot stays flat where it stood, its knee folding forward. The trunk leans in a little on the way down and
    comes back nearly upright (the plates on the back stay walkable), the head bowed"""
    frames = int(round(KNEEL_SECONDS * FPS))
    first, last = clip_frames(idle)
    action = new_from(idle, "Kneel", frames, lambda frame: first + frame % max(last - first, 1))
    right, forward, up = keyed_moves.body_axes(armature)
    feet = stance_feet(armature, action, 0)
    ball = (armature.matrix_world @ armature.pose.bones["RightToeBase"].head).copy()
    s0, s1 = KNEEL_STEP
    d0, d1 = KNEEL_DOWN

    def hips(p):
        # onto the left leg while the right foot steps, then over the right knee as it goes down
        side = (-0.06 * cosine(p, 0.0, s0 + 0.05) * (1.0 - cosine(p, s1, d1))
                + KNEEL_OVER_KNEE * cosine(p, s1, d1))
        return -up * (KNEEL_DROP * cosine(p, d0, d1)) - forward * (KNEEL_BACK * cosine(p, d0 + 0.1, d1)) + right * side
    move_hips(armature, action, hips)
    # the pelvis tipped down on the kneeling side (+ about forward lowers its right), the trunk kept level over it
    tip = lambda p: KNEEL_PELVIS_TIP * cosine(p, s1, d1)
    turn(armature, action, "Hips", "forward", tip)
    turn(armature, action, "Spine02", "forward", lambda p: -tip(p))
    lean = hand_pinning.curve([(0.0, 0.0), (0.3, 4.0), (0.6, 9.0), (d1, 4.0), (1.0, 4.0)])
    for bone, share in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        turn(armature, action, bone, "right", lambda p, s=share: -lean(p) * s)
    look = hand_pinning.curve([(0.0, 0.0), (0.5, 4.0), (d1, 10.0), (1.0, 10.0)])
    turn(armature, action, "Neck", "right", lambda p: -look(p))
    # the long arms brought forward and the elbows bent a little, the fists kept just off the ground (about right, +
    # swings a hanging arm forward)
    arms = hand_pinning.curve([(0.0, 0.0), (0.5, 12.0), (d1, 10.0), (1.0, 10.0)])
    elbows = hand_pinning.curve([(0.0, 0.0), (0.4, 0.0), (d1, 18.0), (1.0, 18.0)])
    for side in ("_L", "_R"):
        turn(armature, action, "UpperArm" + side, "right", lambda p: arms(p))
        turn(armature, action, "LowerArm" + side, "right", lambda p: elbows(p))

    def heel(p):
        """the right heel raised (degrees about the ball of the foot): a little for the toes to land first, then more
        as the knee comes down"""
        return KNEEL_FOOT_PITCH * (0.35 * cosine(p, s0, s1) + 0.65 * cosine(p, s1, d1))
    from mathutils import Matrix, Quaternion

    def foot_at(foot, progress):
        if foot == "Foot_L":
            return feet[foot]
        t = min(max((progress - s0) / (s1 - s0), 0.0), 1.0)
        place = ball - forward * (KNEEL_STEP_BACK * cosine(progress, s0, s1)) + up * (KNEEL_STEP_LIFT * math.sin(math.pi * t))
        return (Matrix.Translation(place) @ Quaternion(right, -math.radians(heel(progress))).to_matrix().to_4x4()
                @ Matrix.Translation(-ball) @ feet[foot])
    keyed_moves.keep_feet(armature, action, foot_at)
    # the toes kept flat (bent under the raised heel)
    turn(armature, action, "RightToeBase", "right", lambda p: heel(p))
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

    lower_walk(armature, body, by_name["Walk"], idle)
    clip_finish.settle_into(armature, by_name["Collapse"], share=0.1, at_start=True)

    made = [stomp(armature, idle), brace(armature, idle), stagger(armature, idle), sweep(armature, idle)]
    down = kneel(armature, idle)
    held = kneel_hold(armature, down)
    made += [down, held, get_up(down), shake(armature, idle, "Shake"),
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
