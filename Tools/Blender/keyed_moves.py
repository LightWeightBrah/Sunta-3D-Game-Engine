"""
Blows keyed by hand over a standing pose (the character's own Idle): no motion capture had the move that was wanted
(the king's heavy follow-up as an overhead two-handed chop, chest to the foe all through - the library's chops whirl
round, hop, or swing an axe in one hand).

A blow is a list of keys over the clip's progress (0..1), eased from one to the next (smoothstep):
    grip   - where the weapon bone (the fist on the grip) is, in the character's space (meters: x right, y forward,
             z up from the ground)
    pitch  - degrees the weapon is turned from how the Idle holds it (its sideways lean taken out) around the swing's
             axis: + tips the blade back over the head, - forward and down
    tilt   - degrees the swing's axis is tipped from level about the forward axis: 0 a straight vertical chop, + a
             diagonal cut from the right shoulder down to the left
    lean   - degrees the trunk bends forward (Spine_Low, Spine and Chest share it); - leans back
    twist  - degrees the trunk turns about the up axis (+ turns the right shoulder forward)
    drop   - meters the hips sink (the knees bend: the feet stay where the Idle plants them)
    ahead  - meters the hips shift forward (the weight onto the front foot)
    travel - meters the blow has carried the character so far (keyed as its root curve: the engine moves the capsule)
    front, back - meters the front (left) and the back (right) foot have stepped along the ground so far; a foot that
             steps less than the travel is left behind (a lunge), and catches up later
    lift_front, lift_back - meters a foot is off the ground while it steps
The weapon hand is pinned to the grip (hand_pinning: the arm solved to reach it), the left fist is put on the haft
later by clip_finish.hold_left_on_haft, as for every clip.

Used by finish_character (FinishedCharacter.keyed): the clip is the Idle retargeted over the blow's length, then
keyed here before the usual finishing.
"""

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

import hand_pinning

WEAPON_BONE = "Weapon_R"
TRUNK = ("Spine_Low", "Spine", "Chest")
LEGS = (("Shin_L", "Foot_L"), ("Shin_R", "Foot_R"))
CHANNELS = ("grip", "pitch", "tilt", "lean", "twist", "drop", "ahead", "travel", "front", "back", "lift_front", "lift_back")


def smooth(t):
    return t * t * (3.0 - 2.0 * t)


def channel(keys, name, default):
    """(progress, value) keys of one channel: every key that sets it"""
    found = [(progress, values[name]) for progress, values in keys if name in values]
    return found or [(0.0, default), (1.0, default)]


def sample(points, progress):
    if progress <= points[0][0]:
        return points[0][1]
    for (start, first), (end, second) in zip(points, points[1:]):
        if progress <= end:
            t = smooth((progress - start) / max(end - start, 1e-6))
            if isinstance(first, Vector):
                return first.lerp(second, t)
            return first + (second - first) * t
    return points[-1][1]


def key_pose_bones(armature, matrices, frame):
    """The bones given their armature-space matrices (parents first), keyed"""
    for name in [b.name for b in armature.pose.bones if b.name in matrices]:
        bone = armature.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        bone.matrix = matrices[name]
        bpy.context.view_layer.update()
        bone.keyframe_insert("rotation_quaternion", frame=frame)
        bone.keyframe_insert("location", frame=frame)


def keyed_blow(armature, action, keys):
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    scene.frame_set(first)
    bones = armature.pose.bones
    world = armature.matrix_world
    right, forward, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

    # how the Idle holds the weapon: the hand relative to the weapon bone, the weapon's turn with its lean taken out
    weapon0 = world @ bones[WEAPON_BONE].matrix
    hand0 = world @ bones["Hand_R"].matrix
    hand_in_weapon = weapon0.inverted() @ hand0
    blade0 = weapon0.to_quaternion() @ Vector((0, 1, 0))
    level = Vector((0.0, blade0.y, blade0.z)).normalized()
    upright = blade0.rotation_difference(level) @ weapon0.to_quaternion()
    grip0 = weapon0.translation.copy()
    feet = {foot: (world @ bones[foot].matrix).copy() for _, foot in LEGS}

    curves = {name: channel(keys, name, Vector(grip0) if name == "grip" else 0.0) for name in CHANNELS}
    for name in ("grip",):
        curves[name] = [(p, Vector(v)) for p, v in curves[name]]

    # 1. the trunk and the hips, over the Idle
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        lean = math.radians(sample(curves["lean"], progress))
        twist = math.radians(sample(curves["twist"], progress))
        drop, ahead = sample(curves["drop"], progress), sample(curves["ahead"], progress)
        matrices = {}
        hips = bones["Hips"].matrix.copy()
        hips.translation += Vector((0.0, ahead, -drop))
        matrices["Hips"] = hips
        key_pose_bones(armature, matrices, frame)
        for name in TRUNK:
            bone = bones[name]
            head = bone.matrix.translation.copy()
            turn = (Quaternion(up, -twist / len(TRUNK)) @ Quaternion(right, -lean / len(TRUNK))).to_matrix().to_4x4()
            matrix = Matrix.Translation(head) @ turn @ Matrix.Translation(-head) @ bone.matrix
            key_pose_bones(armature, {name: matrix}, frame)

    # 2. the feet back where the Idle plants them (the knees bend as the hips sink), or stepping
    def foot_at(foot, progress):
        travel = sample(curves["travel"], progress)
        side = "front" if foot == "Foot_L" else "back"
        moved = sample(curves[side], progress) - travel
        lift = sample(curves["lift_" + side], progress)
        return Matrix.Translation(Vector((0.0, moved, lift))) @ feet[foot]
    keep_feet(armature, action, foot_at)
    travels = [sample(curves["travel"], (frame - first) / span) for frame in range(first, last + 1)]
    if any(abs(t) > 1e-4 for t in travels):
        import root_motion
        root_motion.ensure_properties(armature)
        root_motion.key_curve(action, "root_forward", travels)
        root_motion.key_curve(action, "root_right", [0.0] * len(travels))

    # 3. the weapon hand on its path
    def target(armature, progress):
        grip = sample(curves["grip"], progress)
        tilt = math.radians(sample(curves["tilt"], progress))
        pitch = math.radians(sample(curves["pitch"], progress))
        # (the vertical swing turned about the forward axis: + tips the raised blade over the right shoulder)
        turn = Quaternion(forward, tilt) @ Quaternion(right, pitch) @ upright
        weapon = Matrix.Translation(grip) @ turn.to_matrix().to_4x4()
        return weapon @ hand_in_weapon
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", target)])
    return {"frames": span + 1}


def keep_feet(armature, action, foot_at, weight=None):
    """Each foot put at foot_at(foot, progress), a world matrix (an IK constraint on the shin, evaluated and keyed as
    plain rotations); 'weight(progress)': how much (0..1, the legs as they are where 0)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    empties = []
    for shin, foot in LEGS:
        empty = bpy.data.objects.new("foot_target_" + foot, None)
        scene.collection.objects.link(empty)
        empties.append(empty)
        ik = bones[shin].constraints.new("IK")
        ik.target = empty
        ik.chain_count = 2
        ik.use_tail = True
        turn = bones[foot].constraints.new("COPY_ROTATION")
        turn.target = empty
    # the IK reaches the shin's tail, the foot's head: the targets are the feet's heads
    first, last = (int(f) for f in action.frame_range)
    names = [b.name for b in bones if b.name.startswith(("Thigh", "Shin", "Foot"))]
    solved = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        progress = (frame - first) / max(last - first, 1)
        share = 1.0 if weight is None else max(0.0, min(1.0, weight(progress)))
        for (shin, foot), empty in zip(LEGS, empties):
            empty.matrix_world = foot_at(foot, progress)
            for name in (shin, foot):
                for constraint in bones[name].constraints:
                    constraint.influence = share
        bpy.context.view_layer.update()
        solved[frame] = {name: bones[name].matrix.copy() for name in names}
    for shin, foot in LEGS:
        for name in (shin, foot):
            for constraint in list(bones[name].constraints):
                bones[name].constraints.remove(constraint)
    for empty in empties:
        bpy.data.objects.remove(empty)
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        key_pose_bones(armature, solved[frame], frame)


# ========== The blows ==========

IDLE_GRIP = (0.154, 0.404, 1.097)


def overhead_chop(head_room=1.76):
    """A two-handed overhead chop square to the foe: the blade raised straight back over the head (a held wind-up),
    brought down through the middle, the trunk bending into it and the knees sinking, then back to guard"""
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, lean=0.0, drop=0.0, ahead=0.0)),
        (0.12, dict(grip=(0.12, 0.48, 1.45), pitch=30.0, lean=-3.0, drop=0.02)),
        (0.26, dict(grip=(0.07, 0.30, head_room), pitch=100.0, lean=-7.0, drop=0.03, ahead=-0.02)),
        (0.36, dict(grip=(0.07, 0.28, head_room + 0.03), pitch=106.0, lean=-8.0, drop=0.04, ahead=-0.03)),
        (0.43, dict(grip=(0.06, 0.54, 1.38), pitch=10.0, lean=8.0, drop=0.08, ahead=0.05)),
        (0.48, dict(grip=(0.05, 0.62, 1.00), pitch=-97.0, lean=22.0, drop=0.16, ahead=0.10)),
        (0.56, dict(grip=(0.05, 0.62, 0.98), pitch=-99.0, lean=23.0, drop=0.17, ahead=0.10)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, lean=0.0, drop=0.0, ahead=0.0)),
    ]


def diagonal_cut(step=0.35):
    """A short cut from the right shoulder down across the foe's middle to the left hip, the front foot stepping in
    (the back foot left behind in the lunge, catching up in the recovery), then back to guard"""
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, lean=0.0, drop=0.0, travel=0.0, front=0.0,
                   back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.14, dict(lift_front=0.0)),
        (0.22, dict(grip=(0.30, 0.30, 1.52), pitch=40.0, tilt=40.0, twist=-25.0, lean=-2.0, drop=0.08)),
        (0.30, dict(grip=(0.31, 0.28, 1.56), pitch=48.0, tilt=40.0, twist=-27.0, drop=0.08, travel=step * 0.15,
                    front=step * 0.35, lift_front=0.06)),
        (0.42, dict(grip=(-0.10, 0.62, 0.98), pitch=-100.0, tilt=40.0, twist=18.0, lean=14.0, drop=0.08,
                    travel=step, front=step, lift_front=0.0)),
        (0.50, dict(grip=(-0.12, 0.60, 0.96), pitch=-104.0, tilt=40.0, twist=19.0, lean=14.0, drop=0.08)),
        (0.60, dict(back=0.0, lift_back=0.0)),
        (0.72, dict(lift_back=0.05)),
        (0.85, dict(back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, lean=0.0, drop=0.0, travel=step, front=step,
                   back=step)),
    ]


def thrust(step=0.3):
    """A two-handed thrust straight in from the front at the chest: the blade drawn back level at the right hip, driven
    in with a step, held in the foe, pulled out, back to guard (the finisher)"""
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, travel=0.0, front=0.0, back=0.0,
                   lift_front=0.0, lift_back=0.0)),
        (0.18, dict(grip=(0.24, 0.06, 1.12), pitch=-60.0, twist=-25.0, lean=-2.0, drop=0.04, lift_front=0.0)),
        (0.26, dict(grip=(0.25, 0.04, 1.12), pitch=-62.0, twist=-27.0, lift_front=0.05, travel=step * 0.1,
                    front=step * 0.3)),
        (0.36, dict(grip=(0.06, 0.78, 1.22), pitch=-66.0, twist=12.0, lean=12.0, drop=0.08, travel=step, front=step,
                    lift_front=0.0)),
        (0.60, dict(grip=(0.06, 0.74, 1.20), pitch=-66.0, twist=10.0, lean=12.0, drop=0.08, back=0.0, lift_back=0.0)),
        (0.72, dict(grip=(0.18, 0.36, 1.15), pitch=-50.0, twist=-4.0, lean=4.0, drop=0.05, lift_back=0.05)),
        (0.85, dict(back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, travel=step, front=step, back=step)),
    ]


def running_thrust(travel=1.6):
    """Out of a run: two quick steps and a lunge on the front foot, the blade drawn back level at the hip and driven
    in at the chest, then one return to guard (the back foot catching up)"""
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, travel=0.0, front=0.0, back=0.0,
                   lift_front=0.0, lift_back=0.0)),
        (0.09, dict(front=travel * 0.25, lift_front=0.07)),
        (0.18, dict(front=travel * 0.5, lift_front=0.0, back=0.0, lift_back=0.0)),
        (0.22, dict(grip=(0.24, 0.08, 1.14), pitch=-60.0, twist=-25.0, lean=4.0, drop=0.05)),
        (0.26, dict(back=travel * 0.45, lift_back=0.07)),
        (0.33, dict(back=travel * 0.75, lift_back=0.0, front=travel * 0.5, lift_front=0.0)),
        (0.38, dict(lift_front=0.08)),
        (0.48, dict(grip=(0.06, 0.80, 1.22), pitch=-66.0, twist=12.0, lean=14.0, drop=0.10, travel=travel,
                    front=travel * 1.2, lift_front=0.0)),
        (0.56, dict(grip=(0.06, 0.77, 1.20), pitch=-66.0, twist=11.0, lean=14.0, drop=0.10, back=travel * 0.75,
                    lift_back=0.0)),
        (0.70, dict(lift_back=0.05)),
        (0.85, dict(back=travel * 1.2, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, travel=travel * 1.2, front=travel * 1.2,
                   back=travel * 1.2)),
    ]


BLOWS = {"overhead_chop": overhead_chop, "diagonal_cut": diagonal_cut, "thrust": thrust,
         "running_thrust": running_thrust}


# ========== Passes over a clip made otherwise ==========

# How far the body's surface is from each bone's line (meters): the lowest of them touches the ground
SURFACE = (("Toe", 0.03), ("Foot", 0.05), ("Shin", 0.07), ("Thigh", 0.10), ("Hips", 0.14), ("Spine", 0.15),
           ("Chest", 0.16), ("Neck", 0.10), ("Head", 0.13), ("Shoulder", 0.10), ("UpperArm", 0.07),
           ("LowerArm", 0.06), ("Hand", 0.05))


def grounded(armature, action, hips_most=0.0, reference="Idle", smoothing=1.5):
    """Every frame moved up or down so the body's lowest part rests on the ground, the hips never more than
    'hips_most' over the reference's (unless that would sink a foot into the ground): a diving roll becomes a roll
    along the ground (the heavy-armoured 'fat' roll - the shoulder, the back and the hips touch down in turn, nothing
    flies), a hop back a dodge on both feet. The shifts are smoothed over time ('smoothing': a Gaussian's sigma in
    frames), so the body never pops when another part becomes the lowest"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    hips_top = (armature.matrix_world @ bones["Hips"].head).z + hips_most
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    parts = [(b, r) for b in bones for prefix, r in SURFACE
             if b.name.startswith(prefix) and not b.name.startswith(("Finger", "Cape", "Loin", "Weapon"))]
    lows, tops = [], []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        lows.append(min(min((armature.matrix_world @ b.head).z, (armature.matrix_world @ b.tail).z) - r
                        for b, r in parts))
        tops.append((armature.matrix_world @ bones["Hips"].head).z)
    def smoothed(values):
        reach = int(math.ceil(smoothing * 3)) if smoothing > 0 else 0
        weights = [math.exp(-0.5 * (k / smoothing) ** 2) for k in range(-reach, reach + 1)] if reach else [1.0]
        result = []
        for i in range(len(values)):
            total = weight_sum = 0.0
            for k, w in enumerate(weights):
                j = min(max(i + k - reach, 0), len(values) - 1)
                total += values[j] * w
                weight_sum += w
            result.append(total / weight_sum)
        return result

    # 1. the body down onto the ground (or up out of it)
    # (smoothed, but never leaving the body more than 3 cm off the ground or 3 cm into it)
    shifts = [min(max(shift, -low - 0.03), -low + 0.03) for shift, low in zip(smoothed([-low for low in lows]), lows)]
    hips = bones["Hips"]

    def lower_hips(frame, shift):
        scene.frame_set(frame)
        matrix = hips.matrix.copy()
        matrix.translation.z += shift
        hips.matrix = matrix
        hips.keyframe_insert("location", frame=frame)
    for frame, shift in zip(range(first, last + 1), shifts):
        lower_hips(frame, shift)
    # 2. the hips no higher than the stance's, the knees bending so the feet stay where they are
    caps = smoothed([min(0.0, hips_top - (top + shift)) for top, shift in zip(tops, shifts)])
    if min(caps) < -1e-3:
        feet = {}
        for frame in range(first, last + 1):
            scene.frame_set(frame)
            feet[frame] = {foot: (armature.matrix_world @ bones[foot].matrix).copy() for _, foot in LEGS}
        for frame, cap in zip(range(first, last + 1), caps):
            lower_hips(frame, cap)
        span = max(last - first, 1)
        keep_feet(armature, action, lambda foot, progress: feet[first + int(round(progress * span))][foot])
    return {"most_lifted": round(max(shifts), 3), "most_lowered": round(min(shifts), 3), "hips_capped": round(min(caps), 3)}


# ========== A roll keyed by hand ==========

def keyed_roll(armature, action, distance=2.4, side_angle=-45.0, reference="Idle"):
    """A heavy-armoured shoulder roll keyed over his guard (no library roll stayed on the ground: Mixamo's dive, a hop
    with both feet off the ground, the body flying level 0.3 m up). A crouch out of the stance with the feet planted
    (0-0.15), the right shoulder down by 0.25 with the hips ~0.35 m up, the body curled up rolling over its back round
    the hips (they never leave its middle: no pop), the feet planted again in a crouch by 0.7, up into the stance by the
    end. The sword held tight along the right flank, the tip back and down (pinned to the hips), back into the guard
    as he rises. 'distance': meters along the ground (the root curve; the engine scales a roll to its own roll speed);
    'side_angle': degrees the roll's axis turns from his right (over the right shoulder to the left hip)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    right, up = Vector((1, 0, 0)), Vector((0, 0, 1))
    axis = Quaternion(up, math.radians(side_angle)) @ right
    turn = [(0.0, 0.0), (0.12, 0.0), (0.24, 45.0), (0.33, 100.0), (0.45, 210.0), (0.57, 320.0), (0.67, 360.0), (1.0, 360.0)]
    curl = [(0.0, 0.0), (0.14, 0.15), (0.24, 0.9), (0.30, 1.0), (0.52, 1.0), (0.64, 0.45), (0.74, 0.3), (1.0, 0.0)]
    lean = [(0.0, 0.0), (0.14, 22.0), (0.26, 35.0), (0.56, 35.0), (0.66, 35.0), (0.76, 30.0), (1.0, 0.0)]
    yawing = [(0.0, 0.0), (0.10, 0.0), (0.24, 1.0), (0.60, 1.0), (0.80, 0.0), (1.0, 0.0)]
    # the shoulder the roll goes over taken down to the ground, the head out of the way
    bank = [(0.0, 0.0), (0.12, 0.0), (0.24, 60.0), (0.50, 60.0), (0.64, 10.0), (1.0, 0.0)]
    tuck = [(0.0, 0.0), (0.14, 30.0), (0.24, 70.0), (0.56, 70.0), (0.70, 10.0), (1.0, 0.0)]
    scene.frame_set(first)
    stance = (armature.matrix_world @ bones["Hips"].head).z
    # the hips' height where the feet carry him (in between, the curled body rests on the ground)
    height = [(0.0, stance), (0.14, stance - 0.35), (0.22, stance - 0.62), (0.62, stance - 0.50),
              (0.70, stance - 0.40), (0.78, stance - 0.30), (1.0, stance)]
    on_ground = hand_pinning.curve([(0.0, 0.0), (0.16, 0.0), (0.24, 1.0), (0.58, 1.0), (0.66, 0.0), (1.0, 0.0)])
    feet_weight = hand_pinning.curve([(0.0, 1.0), (0.17, 1.0), (0.23, 0.0), (0.58, 0.0), (0.66, 1.0), (1.0, 1.0)])
    travel = [(0.0, 0.0), (0.10, 0.0), (0.66, distance), (1.0, distance)]
    feet0 = {foot: (armature.matrix_world @ bones[foot].matrix).copy() for _, foot in LEGS}

    def rotate(name, quaternion):
        bone = bones[name]
        head = bone.matrix.translation.copy()
        matrix = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
        key_pose_bones(armature, {name: matrix}, frame)

    def raise_hips(frame, by):
        scene.frame_set(frame)
        hips = bones["Hips"].matrix.copy()
        hips.translation.z += by
        key_pose_bones(armature, {"Hips": hips}, frame)

    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        c = sample(curl, progress)
        # curled up: the back rounded, the head tucked, the knees drawn up to the chest
        for name in TRUNK:
            rotate(name, Quaternion(right, -math.radians(sample(lean, progress)) / len(TRUNK)))
        shoulder = math.copysign(math.radians(sample(bank, progress)), side_angle) / len(TRUNK)
        for name in TRUNK:
            rotate(name, Quaternion(Vector((0, 1, 0)), shoulder))
        rotate("Neck", Quaternion(right, -math.radians(sample(tuck, progress))))
        rotate("Neck", Quaternion(Vector((0, 1, 0)), -2.0 * shoulder * len(TRUNK) / 3.0))
        for side in ("_L", "_R"):
            rotate("Thigh" + side, Quaternion(right, math.radians(110.0 * c)))
            rotate("Shin" + side, Quaternion(right, -math.radians(130.0 * c)))
        # the whole body over, round the hips, the hips at their height
        # (turned so that the leading shoulder goes first: the roll's axis his right in the world, the body yawed)
        yaw = -math.radians(side_angle) * sample(yawing, progress)
        rotate("Hips", Quaternion(right, -math.radians(sample(turn, progress))) @ Quaternion(up, yaw))
        hips = bones["Hips"].matrix.copy()
        hips.translation.z += sample(height, progress) - (armature.matrix_world @ bones["Hips"].head).z
        key_pose_bones(armature, {"Hips": hips}, frame)

    # the feet planted where he starts (crouching) and where he ends (rising), free in between
    def foot_at(foot, progress):
        moved = (0.0 if progress < 0.4 else distance) - sample(travel, progress)
        return Matrix.Translation(Vector((0.0, moved, 0.0))) @ feet0[foot]
    keep_feet(armature, action, foot_at, feet_weight)

    # the sword tight along the right flank, the tip back and down, carried by the hips
    scene.frame_set(first)
    hips0 = armature.matrix_world @ bones["Hips"].matrix
    weapon0 = armature.matrix_world @ bones[WEAPON_BONE].matrix
    hand_in_weapon = weapon0.inverted() @ (armature.matrix_world @ bones["Hand_R"].matrix)
    blade0 = weapon0.to_quaternion() @ Vector((0, 1, 0))
    tucked = (Quaternion(up, math.radians(side_angle)) @ right + Vector((0.0, 0.0, -0.04))).normalized()
    held = (Matrix.Translation(Vector((0.38, 0.10, 1.04)))
            @ (blade0.rotation_difference(tucked) @ weapon0.to_quaternion()).to_matrix().to_4x4())
    in_hips = hips0.inverted() @ held @ hand_in_weapon
    weight = hand_pinning.curve([(0.0, 0.0), (0.12, 1.0), (0.70, 1.0), (0.92, 0.0)])
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin(
        "_R", lambda armature, progress: armature.matrix_world @ bones["Hips"].matrix @ in_hips, weight)])

    # the curled body on the ground: its lowest part touching it while it rolls, never under it; the hips moving
    # at most 0.05 m a frame (raised early rather than popped)
    blade_tip = 1.43
    parts = [(b, r) for b in bones for prefix, r in SURFACE
             if b.name.startswith(prefix) and not b.name.startswith(("Finger", "Cape", "Loin", "Weapon"))]
    wanted, now = [], []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        low, lowest = min((min((armature.matrix_world @ b.head).z,
                               (armature.matrix_world @ (b.head if b.name.endswith("_End") else b.tail)).z) - r, b.name)
                          for b, r in parts)
        tip = (armature.matrix_world @ bones[WEAPON_BONE].matrix @ Vector((0.0, blade_tip, 0.0))).z - 0.03
        if tip < low:
            low, lowest = tip, "tip"
        z = (armature.matrix_world @ bones["Hips"].head).z
        share = on_ground((frame - first) / span)
        now.append(z)
        wanted.append(z - low * share if low > 0.0 else z - low)
    for _ in range(len(wanted)):
        for i in range(len(wanted)):
            neighbours = [wanted[j] - 0.05 for j in (i - 1, i + 1) if 0 <= j < len(wanted)]
            wanted[i] = max([wanted[i]] + neighbours)
    for frame, z, goal in zip(range(first, last + 1), now, wanted):
        if abs(goal - z) > 1e-4:
            raise_hips(frame, goal - z)
    hips_heights = [round(z, 2) for z in wanted]

    travels = [sample(travel, (frame - first) / span) for frame in range(first, last + 1)]
    import root_motion
    root_motion.ensure_properties(armature)
    root_motion.key_curve(action, "root_forward", travels)
    root_motion.key_curve(action, "root_right", [0.0] * len(travels))
    return {"frames": span + 1, "hips": hips_heights}


PASSES = {"grounded": grounded, "keyed_roll": keyed_roll}


def apply(armature, action, blow, **settings):
    if blow in PASSES:
        return PASSES[blow](armature, action, **settings)
    return keyed_blow(armature, action, BLOWS[blow](**settings))
