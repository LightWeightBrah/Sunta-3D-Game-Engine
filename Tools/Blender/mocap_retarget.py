"""
Motion from video landmarks (Tools/Video/video_pose.py: MediaPipe's 33 body points per frame) keyed onto our
skeleton (the generic names: Hips, Spine_Low, Spine, Chest, Neck, Head, Shoulder/UpperArm/LowerArm/Hand_L/R,
Thigh/Shin/Foot/Toe_L/R).

How each bone is turned:
    Hips, Chest, Head - whole frames from the points: up the body and across it (hips, shoulders, ears)
    Spine_Low, Spine, Neck - in between (a third / two thirds from the hips to the chest, half from chest to head)
    upper and lower arms and legs, hands, feet - the shortest turn that lays the bone along its two points, from where
        its parent carried it (no twist of their own)
    the collarbones follow the chest; the fingers hold a grip copied from a pose of the same skeleton (a fist)
The body moves over the ground by its steps: while a foot is planted (the lower one) it stays where it is, and the
hips go up and down with the points. The whole take is turned so the first frame faces +Y, scaled to our legs, and
smoothed a little in time (MediaPipe jitters)
"""

import math

import bpy
import numpy
from mathutils import Matrix, Quaternion, Vector

import motion_retarget as mr

NOSE, L_EAR, R_EAR = 0, 7, 8
L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST = 11, 12, 13, 14, 15, 16
L_PINKY, R_PINKY, L_INDEX, R_INDEX = 17, 18, 19, 20
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 23, 24, 25, 26, 27, 28
L_HEEL, R_HEEL, L_TOE, R_TOE = 29, 30, 31, 32

# our bone -> (from point(s), to point(s)); a list of points means their middle
LIMBS = {
    "UpperArm_L": ([L_SHOULDER], [L_ELBOW]), "LowerArm_L": ([L_ELBOW], [L_WRIST]), "Hand_L": ([L_WRIST], [L_INDEX, L_PINKY]),
    "UpperArm_R": ([R_SHOULDER], [R_ELBOW]), "LowerArm_R": ([R_ELBOW], [R_WRIST]), "Hand_R": ([R_WRIST], [R_INDEX, R_PINKY]),
    "Thigh_L": ([L_HIP], [L_KNEE]), "Shin_L": ([L_KNEE], [L_ANKLE]), "Foot_L": ([L_ANKLE], [L_TOE]),
    "Thigh_R": ([R_HIP], [R_KNEE]), "Shin_R": ([R_KNEE], [R_ANKLE]), "Foot_R": ([R_ANKLE], [R_TOE]),
}


def load_points(path, smooth_frames=1.0):
    """The landmarks in Blender's axes (x: the person's right... see below), smoothed in time; and the frame rate"""
    data = numpy.load(path)
    world = data["world"].astype(float)
    # MediaPipe: x to the picture's right (the person's left when facing the camera), y down, z away from the camera.
    # Ours: the person's right +X, up +Z, the front (towards the camera) +Y
    points = numpy.stack([-world[:, :, 0], -world[:, :, 2], -world[:, :, 1]], axis=2)
    if smooth_frames > 0:
        radius = int(math.ceil(smooth_frames * 3))
        kernel = numpy.exp(-0.5 * (numpy.arange(-radius, radius + 1) / smooth_frames) ** 2)
        kernel /= kernel.sum()
        padded = numpy.concatenate([points[:1].repeat(radius, 0), points, points[-1:].repeat(radius, 0)], axis=0)
        points = numpy.stack([numpy.apply_along_axis(lambda s: numpy.convolve(s, kernel, mode="valid"), 0, padded[:, j, k])
                              for j in range(points.shape[1]) for k in range(3)], axis=1).reshape(points.shape)
    return points, float(data["fps"])


def middle(points, ids):
    return points[ids].mean(axis=0)


def v(a):
    return Vector(tuple(float(x) for x in a))


def frame_of(up, side):
    """A rotation from the body's up and its side to the right (up exactly, side as close as it can be)"""
    up = up.normalized()
    forward = up.cross(side).normalized()
    side = forward.cross(up)
    return Matrix((side, forward, up)).transposed().to_quaternion()


def heading_turn(points):
    """The turn around the up axis that makes the first frame's hips face +Y (their right on +X)"""
    side = points[0, R_HIP] - points[0, L_HIP]
    angle = math.atan2(side[1], side[0])
    return Matrix.Rotation(-angle, 3, "Z")


def rest_head(character, name):
    return mr.world_rest_head(character, name)


def rest_rot(character, name):
    return mr.world_rest_rotation(character, name)


def rest_direction(character, name, child):
    return (rest_head(character, child) - rest_head(character, name)).normalized()


CHILD = {"UpperArm_L": "LowerArm_L", "LowerArm_L": "Hand_L", "UpperArm_R": "LowerArm_R", "LowerArm_R": "Hand_R",
         "Thigh_L": "Shin_L", "Shin_L": "Foot_L", "Thigh_R": "Shin_R", "Shin_R": "Foot_R",
         # (the foot bones of this skeleton end off to a side: the toe joint shows where a foot points)
         "Foot_L": "Toe_L", "Foot_R": "Toe_R"}


def bone_rest_direction(character, name):
    if name in CHILD and CHILD[name] in character.data.bones:
        return rest_direction(character, name, CHILD[name])
    bone = character.data.bones[name]
    return (character.matrix_world @ bone.tail_local - character.matrix_world @ bone.head_local).normalized()


def grip_pose(path, clip="Idle", frame=0):
    """Local rotations of the finger bones in one frame of a clip of the same skeleton (a fist round a hilt)"""
    if not path:
        return {}
    before_objects = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before_objects]
    armature = next(o for o in new if o.type == "ARMATURE")
    action = next((a for a in bpy.data.actions if a not in before_actions and a.name.startswith(clip)), None)
    pose = {}
    if action:
        armature.animation_data.action = action
        bpy.context.scene.frame_set(frame)
        pose = {b.name: b.rotation_quaternion.copy() for b in armature.pose.bones if b.name.startswith("Finger")}
    for obj in new:
        bpy.data.objects.remove(obj)
    for a in set(bpy.data.actions) - before_actions:
        bpy.data.actions.remove(a)
    return pose


def hand_middle(points, side):
    ids = [L_WRIST, L_INDEX, L_PINKY] if side == "L" else [R_WRIST, R_INDEX, R_PINKY]
    return points[ids].mean(axis=0)


def blade_on_hilt(character, hand_rotation, hand, weapon_bone, points, previous_blade, upper="R", closest=0.3):
    """A two-handed weapon lies on the line from the lower hand (at the pommel) to the upper one (at the guard): the
    hand holding the weapon bone turns so the bone points along that line, when the hands are close enough to share
    a hilt ('closest' meters in the take). The turn of the blade's edge stays as the arm gave it"""
    if weapon_bone not in character.data.bones:
        return hand_rotation
    lower = "L" if upper == "R" else "R"
    line = v(hand_middle(points, upper) - hand_middle(points, lower))
    if line.length > closest:
        return hand_rotation
    # a fist round a hilt: the hilt runs across the palm, from the little finger's side to the index's (towards the
    # guard) - both hands say so; the line between the hands adds to it when they are apart (when they lie one on the
    # other it is too short to trust)
    across = v(points[R_INDEX] - points[R_PINKY]) + v(points[L_INDEX] - points[L_PINKY])
    trust = min(line.length / 0.12, 1.0)
    blade = across.normalized() * (1.0 - 0.5 * trust) + (line.normalized() * trust if line.length > 1e-4 else Vector())
    if blade.length < 1e-4:
        return hand_rotation
    blade_wanted = blade.normalized()
    # where the weapon bone points with the hand as it is
    hand_delta = hand_rotation @ rest_rot(character, hand).inverted()
    blade_now = (hand_delta @ rest_rot(character, weapon_bone)) @ Vector((0.0, 1.0, 0.0))
    # (a weapon flips when the hands pass each other: keep it from turning more than a half turn a frame)
    if previous_blade and previous_blade[0] is not None and blade_wanted.dot(previous_blade[0]) < -0.2:
        blade_wanted = -blade_wanted
    if previous_blade is not None:
        previous_blade[:] = [blade_wanted]
    return blade_now.rotation_difference(blade_wanted) @ hand_rotation


def retarget_landmarks(character, npz_path, action, grip_from=None, smooth_frames=1.0, keep_steps=True,
                       weapon_hand="Hand_R", weapon_bone="Weapon_R", blade_along_hands=True):
    """Keys 'action' on the character from the landmarks file. Returns the last frame"""
    points, fps = load_points(npz_path, smooth_frames)
    turn = heading_turn(points)
    points = points @ numpy.array(turn).T
    scene = bpy.context.scene
    scene_fps = scene.render.fps / scene.render.fps_base
    step = fps / scene_fps
    frames = int((len(points) - 1) / step)

    # scale: our legs over the take's (hip to ankle, the median over the take)
    our_leg = ((rest_head(character, "Thigh_L") - rest_head(character, "Shin_L")).length
               + (rest_head(character, "Shin_L") - rest_head(character, "Foot_L")).length)
    their_leg = numpy.median(numpy.linalg.norm(points[:, L_HIP] - points[:, L_KNEE], axis=1)
                             + numpy.linalg.norm(points[:, L_KNEE] - points[:, L_ANKLE], axis=1))
    scale = our_leg / max(their_leg, 1e-6)

    # rest frames of ours, built from the same points the video gives: the shoulder and hip joints
    sh_l, sh_r = rest_head(character, "UpperArm_L"), rest_head(character, "UpperArm_R")
    hip_l, hip_r = rest_head(character, "Thigh_L"), rest_head(character, "Thigh_R")
    mid_sh_rest, mid_hip_rest = (sh_l + sh_r) / 2, (hip_l + hip_r) / 2
    hips_rest = frame_of(mid_sh_rest - mid_hip_rest, hip_r - hip_l)
    chest_rest = frame_of(mid_sh_rest - (mid_hip_rest + mid_sh_rest) / 2, sh_r - sh_l)
    # the head has no such points on a skeleton: its turn against the chest is measured from the take's first frame
    # (held as the head's rest)
    p0 = points[0]
    head_first = None
    grip = grip_pose(grip_from)

    character.animation_data.action = action
    previous = {}
    previous_blade = [None]
    # which hand holds the hilt at the guard: the higher one in the first frame (a take starts in a guard stance, the
    # blade up) - the other one is at the pommel
    upper_hand = "R" if hand_middle(points[0], "R")[2] >= hand_middle(points[0], "L")[2] else "L"
    translation = Vector()
    planted = None
    last_feet = None
    hips_height_rest = rest_head(character, "Hips").z - mr.lowest_rest_point(character)
    for frame in range(frames + 1):
        t = frame * step
        k = min(int(t), len(points) - 2)
        f = t - k
        p = points[k] * (1 - f) + points[k + 1] * f

        mid_hip = middle(p, [L_HIP, R_HIP])
        mid_sh = middle(p, [L_SHOULDER, R_SHOULDER])
        hips_now = frame_of(v(mid_sh - mid_hip), v(p[R_HIP] - p[L_HIP]))
        chest_now = frame_of(v(mid_sh - (mid_hip + mid_sh) / 2), v(p[R_SHOULDER] - p[L_SHOULDER]))
        head_now = frame_of(v(middle(p, [L_EAR, R_EAR]) - mid_sh), v(p[R_EAR] - p[L_EAR]))
        d_hips = hips_now @ hips_rest.inverted()
        d_chest = chest_now @ chest_rest.inverted()
        relative = chest_now.inverted() @ head_now
        if head_first is None:
            head_first = relative
        # the head's own turn beyond the first frame's (in the world), on top of the chest's
        d_head = (chest_now @ relative @ head_first.inverted() @ chest_now.inverted()) @ d_chest

        rotations = {}
        deltas = {"Hips": d_hips, "Spine_Low": d_hips.slerp(d_chest, 1 / 3), "Spine": d_hips.slerp(d_chest, 2 / 3),
                  "Chest": d_chest, "Neck": d_chest.slerp(d_head, 0.5), "Head": d_head}
        for bone in mr.parent_first(character):
            name = bone.name
            parent = bone.parent.name if bone.parent else None
            parent_delta = (rotations[parent] @ rest_rot(character, parent).inverted()) if parent else Quaternion()
            if name in deltas:
                rotations[name] = deltas[name] @ rest_rot(character, name)
            elif name in LIMBS:
                start, end = LIMBS[name]
                wanted = v(middle(p, end) - middle(p, start)).normalized()
                carried = parent_delta @ bone_rest_direction(character, name)
                swing = carried.rotation_difference(wanted)
                rotations[name] = swing @ parent_delta @ rest_rot(character, name)
                if name == weapon_hand and blade_along_hands:
                    rotations[name] = blade_on_hilt(character, rotations[name], name, weapon_bone, p, previous_blade,
                                                    upper_hand)
            else:
                rotations[name] = parent_delta @ rest_rot(character, name)

        # the hips over the ground: the planted (lower) foot stays put
        feet = {"L": p[[L_HEEL, L_TOE, L_ANKLE]], "R": p[[R_HEEL, R_TOE, R_ANKLE]]}
        lowest = min(feet, key=lambda side: feet[side][:, 2].min())
        if keep_steps and last_feet is not None and planted == lowest:
            moved = feet[lowest].mean(axis=0) - last_feet[lowest].mean(axis=0)
            translation -= Vector((moved[0], moved[1], 0.0)) * scale
        planted = lowest
        last_feet = feet
        ground = min(feet["L"][:, 2].min(), feet["R"][:, 2].min())
        height = (mid_hip[2] - ground) * scale
        offset = translation + Vector((0.0, 0.0, height - hips_height_rest))

        mr.key_frame(character, rotations, offset, frame, previous)
        for name, rotation in grip.items():
            if name in character.pose.bones:
                pose = character.pose.bones[name]
                pose.rotation_mode = "QUATERNION"
                pose.rotation_quaternion = rotation
                pose.keyframe_insert("rotation_quaternion", frame=frame)
    mr.put_on_ground(character, action, frames)
    return frames
