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
    twist  - degrees the trunk turns about the up axis (+ turns it to the right: the right shoulder back, the left one
             forward - measured, 2026-12-15: +40 takes the right shoulder 0.23 m back)
    drop   - meters the hips sink (the knees bend: the feet stay where the Idle plants them)
    ahead  - meters the hips shift forward (the weight onto the front foot)
    travel - meters the blow has carried the character so far (keyed as its root curve: the engine moves the capsule)
    front, back - meters the front (left) and the back (right) foot have stepped along the ground so far; a foot that
             steps less than the travel is left behind (a lunge), and catches up later
    lift_front, lift_back - meters a foot is off the ground while it steps
    turn   - degrees the hips turn about the up axis (as twist: + to the right, the right hip back; the feet stay
             planted, the legs turning under them), the trunk turning with them
    spin   - degrees the whole body turns about the up axis (+ to the right, as turn), the feet with it: a spinning
             blow. It turns about a point 'spin_pivot' of the way from the middle to the front foot (a key's constant:
             1 pivots on the front foot, as a body spinning to the left does) - the weapon, the hips and the feet go
             round with it
    spin_front, spin_back - degrees each foot's place has turned so far (by default with the spin): a foot that
             turns less than the body is left behind, and steps round after it (lift it meanwhile)
    held   - (a key's flag, flowing blows only) the motion stops at this key
A flowing blow (FLOWING) passes through its keys at speed: the arms, the blade and the trunk (grip, pitch, tilt, twist,
turn, lean) on a smooth curve through them (spline), stopping only at held keys and the ends - a cut keyed out of its
wind-up, through the foe and into its follow-through never slows at the foe; the hips and the feet as for every blow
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
CHANNELS = ("grip", "pitch", "tilt", "lean", "twist", "drop", "ahead", "travel", "front", "back", "lift_front", "lift_back",
            "turn", "spin", "spin_front", "spin_back", "yaw")
# the channels a flowing blow passes through on a spline
SPLINED = ("grip", "pitch", "tilt", "lean", "twist", "turn", "spin")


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


def keyed_blow(armature, action, keys, flowing=False):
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
    # a spinning blow turns about a point between the middle and the front foot
    pivot_share = next((values["spin_pivot"] for _, values in keys if "spin_pivot" in values), 0.0)
    front_foot = feet["Foot_L"].translation
    pivot = Vector((front_foot.x * pivot_share, front_foot.y * pivot_share, 0.0))
    spins = any("spin" in values for _, values in keys)
    yawed = any("yaw" in values for _, values in keys)

    def spun(degrees):
        """The body turned 'degrees' about the pivot (+ to the right)"""
        turn = Quaternion(up, -math.radians(degrees)).to_matrix().to_4x4()
        return Matrix.Translation(pivot) @ turn @ Matrix.Translation(-pivot)

    curves = {name: channel(keys, name, Vector(grip0) if name == "grip" else 0.0) for name in CHANNELS}
    for name in ("grip",):
        curves[name] = [(p, Vector(v)) for p, v in curves[name]]
    if flowing:
        held = {progress for progress, values in keys if values.get("held")}
        splined = {name: [(p, v, p in held) for p, v in curves[name]] for name in SPLINED}

        def sample_channel(name, progress):
            if name in splined:
                return spline(splined[name], progress)
            return sample(curves[name], progress)
    else:
        def sample_channel(name, progress):
            return sample(curves[name], progress)

    # 1. the trunk and the hips, over the Idle
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        lean = math.radians(sample_channel("lean", progress))
        twist = math.radians(sample_channel("twist", progress))
        turned = math.radians(sample_channel("turn", progress))
        drop, ahead = sample(curves["drop"], progress), sample(curves["ahead"], progress)
        matrices = {}
        hips = bones["Hips"].matrix.copy()
        if abs(turned) > 1e-6:
            head = hips.translation.copy()
            hips = Matrix.Translation(head) @ Quaternion(up, -turned).to_matrix().to_4x4() @ Matrix.Translation(-head) @ hips
        hips.translation += Vector((0.0, ahead, -drop))
        if spins:
            hips = spun(sample_channel("spin", progress)) @ hips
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
        placed = Matrix.Translation(Vector((0.0, moved, lift))) @ feet[foot]
        if not spins:
            return placed
        own = "spin_" + side
        keyed = any(own in values for _, values in keys)
        return spun(sample(curves[own], progress) if keyed else sample_channel("spin", progress)) @ placed
    keep_feet(armature, action, foot_at)
    travels = [sample(curves["travel"], (frame - first) / span) for frame in range(first, last + 1)]
    if any(abs(t) > 1e-4 for t in travels):
        import root_motion
        root_motion.ensure_properties(armature)
        root_motion.key_curve(action, "root_forward", travels)
        root_motion.key_curve(action, "root_right", [0.0] * len(travels))

    # 3. the weapon hand on its path
    def target(armature, progress):
        grip = sample_channel("grip", progress)
        tilt = math.radians(sample_channel("tilt", progress))
        pitch = math.radians(sample_channel("pitch", progress))
        # (the vertical swing turned about the forward axis: + tips the raised blade over the right shoulder; a keyed
        # 'yaw' turns the whole about the up axis, + the point out to the right)
        turn = Quaternion(forward, tilt) @ Quaternion(right, pitch) @ upright
        if yawed:
            turn = Quaternion(up, -math.radians(sample_channel("yaw", progress))) @ turn
        weapon = Matrix.Translation(grip) @ turn.to_matrix().to_4x4()
        if spins:
            weapon = spun(sample_channel("spin", progress)) @ weapon
        return weapon @ hand_in_weapon
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", target)])
    if spins:
        continuous_quaternions(action)
    return {"frames": span + 1}


def continuous_quaternions(action):
    """Each bone's rotation keys kept on one side of the sphere (q and -q are the same turn): a body spun round
    flips the sign of its keys half-way, and a curve between the two would pass through nothing"""
    curves = {}
    every = [curve for layer in action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves]
    for curve in every:
        if curve.data_path.endswith("rotation_quaternion"):
            curves.setdefault(curve.data_path, {})[curve.array_index] = curve
    for parts in curves.values():
        if len(parts) != 4:
            continue
        points = [parts[i].keyframe_points for i in range(4)]
        count = min(len(p) for p in points)
        previous = None
        for k in range(count):
            q = [points[i][k].co.y for i in range(4)]
            if previous is not None and sum(a * b for a, b in zip(q, previous)) < 0.0:
                q = [-v for v in q]
                for i in range(4):
                    points[i][k].co.y = q[i]
                    points[i][k].handle_left.y = q[i]
                    points[i][k].handle_right.y = q[i]
            previous = q
        for part in parts.values():
            part.update()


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


def stealth_thrust(step=0.4, back_off=0.3):
    """A deathblow from stealth, a lunging thrust into an unaware foe's back from 1.6 m behind (1.9 s; the game draws
    the king to that spacing as it starts - Character Actions' stealthStandDistance - as a riposte's): out of the
    crouch's low guard (the point out past the right knee), rising with a short silent step in as the blade is drawn
    back at the right hip, its point raised short of his back, then one two-handed drive through it, the weight
    following it in - the blade there ~0.45 s after the press; borne down with him as he sinks in his death, then
    drawn straight back out along its line (the pitch held) with a step back, held until he is down, and raised over
    him into guard"""
    return [
        (0.0, dict(grip=(0.33, 0.14, 0.86), pitch=-108.0, yaw=26.0, twist=-14.0, lean=6.0, drop=0.24, travel=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.10, dict(grip=(0.25, 0.10, 1.04), pitch=-72.0, yaw=10.0, twist=-26.0, lean=1.0, drop=0.09, lift_front=0.06,
                    travel=step * 0.4, front=step * 0.6)),
        (0.15, dict(grip=(0.26, 0.02, 1.08), pitch=-60.0, yaw=13.0, twist=-32.0, lean=-2.0, drop=0.05,
                    travel=step * 0.7, front=step, lift_front=0.0)),
        (0.18, dict(grip=(0.27, 0.0, 1.08), pitch=-61.0, yaw=13.0, twist=-34.0, lean=-2.0, drop=0.05)),
        (0.23, dict(grip=(0.04, 0.74, 1.24), pitch=-74.0, yaw=0.0, twist=12.0, lean=16.0, drop=0.17, travel=step)),
        (0.27, dict(grip=(0.03, 0.80, 1.20), pitch=-77.0, twist=14.0, lean=19.0, drop=0.19)),
        (0.30, dict(grip=(0.04, 0.80, 1.17), pitch=-82.0, twist=16.0, lean=20.0, drop=0.20)),
        (0.62, dict(grip=(0.06, 0.74, 1.02), pitch=-102.0, twist=22.0, lean=25.0, drop=0.27, travel=step, front=step,
                    back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.67, dict(lift_front=0.06)),
        (0.73, dict(grip=(0.16, 0.10, 1.10), pitch=-102.0, twist=-6.0, lean=6.0, drop=0.14, travel=step - back_off,
                    front=step - back_off, lift_front=0.0)),
        (0.80, dict(grip=(0.17, 0.08, 1.11), pitch=-100.0, twist=-6.0, lean=5.0, drop=0.13, back=0.0)),
        (0.87, dict(lift_back=0.05)),
        (0.94, dict(back=step - back_off, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, yaw=0.0, twist=0.0, lean=0.0, drop=0.0, travel=step - back_off,
                   front=step - back_off, back=step - back_off)),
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


def thrown_back(travel=0.65, frames=36, carried_by=0.5):
    """Thrown back by a blow at the chest (a giant's shockwave): the trunk snapped back from the chest, the blade
    jolted up and back, the weight onto the back foot; the front foot stumbles back past it to catch him, the knees
    give, the back foot steps back behind it into his stance and the trunk comes forward again into guard. 'travel'
    meters back along the ground, fast at first and slowing to a stop by 'carried_by' (as the engine's push: its root
    curve; keyed on each of the clip's 'frames', so the travel never eases in and out between keys - stepwise it
    stuttered), the blade held in both fists all through. (A front foot planted while the body was carried back past
    it could no longer reach the ground: it was dragged off it - the front foot goes first)"""
    t = -travel

    def carried(progress):
        return t * (1.0 - (1.0 - min(progress / carried_by, 1.0)) ** 2.2)
    keys = [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, ahead=0.0, front=0.0, back=0.0,
                   lift_front=0.0, lift_back=0.0)),
        # the blow lands: the chest thrown back, the blade jolted up, the front foot already leaving the ground
        (0.08, dict(grip=(0.17, 0.30, 1.22), pitch=18.0, twist=-8.0, lean=-20.0, drop=0.02, ahead=-0.04,
                    lift_front=0.07)),
        (0.16, dict(lean=-28.0, ahead=-0.05, front=t * 0.45)),
        # the first stumble: the front foot lands behind, the knees give
        (0.30, dict(grip=(0.18, 0.30, 1.18), pitch=14.0, twist=-6.0, lean=-12.0, drop=0.10, ahead=-0.02, front=t,
                    lift_front=0.0, back=0.0, lift_back=0.0)),
        # the second: the back foot steps back behind it into his stance
        (0.40, dict(lean=-4.0, drop=0.12, lift_back=0.06)),
        (0.50, dict(grip=(0.16, 0.36, 1.12), pitch=6.0, twist=-2.0, lean=2.0, drop=0.13, ahead=0.03, back=t,
                    lift_back=0.0)),
        # caught: up into guard, the trunk coming forward over the feet
        (0.70, dict(lean=3.0, drop=0.07)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, twist=0.0, lean=0.0, drop=0.0, ahead=0.0, front=t, back=t)),
    ]
    keys += [(frame / frames, dict(travel=carried(frame / frames))) for frame in range(frames + 1)]
    return sorted(keys, key=lambda key: key[0])


# ---------- A sword skill: three heavy cuts in one flowing chain, and the weapon's change of form ----------
# (flowing blows: each starts and ends in his guard, the next begun by the game at the last one's cancel point. The
# blade's direction in the swing's plane: tilt tips the plane, pitch turns the blade in it - with the Idle's blade 62
# degrees above level ahead, a pitch of -62 points it straight ahead, and a tilt of -90 lays the plane level)

def arc_rising(step=0.3):
    """The first cut: the point dropped past the right knee and drawn out low to the right side (the tip off the
    ground, the body wound round to the right), a short charge, then a rising diagonal cut up across the foe's middle to high over the left
    shoulder, the front foot stepping in and the hips turning into it; the back foot catches up as he comes back to
    guard"""
    loaded = dict(grip=(0.20, 0.32, 1.06), pitch=-170.0, tilt=-60.0, twist=50.0, turn=14.0, lean=5.0, drop=0.10,
                  ahead=-0.03, held=True)
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, travel=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        # the point swung down past the right knee, out to the side
        (0.13, dict(grip=(0.28, 0.40, 1.08), pitch=-120.0, tilt=-45.0, twist=20.0, turn=8.0, lean=3.0)),
        (0.23, dict(loaded, lift_front=0.0, front=0.0)),
        (0.28, dict(loaded, pitch=-172.0, lift_front=0.05, front=step * 0.3)),
        # the blade low past the right knee, the hands already coming forward and up
        (0.33, dict(grip=(0.14, 0.48, 1.12), pitch=-130.0, tilt=-52.0, twist=14.0, turn=5.0, lean=8.0)),
        (0.40, dict(grip=(0.10, 0.60, 1.22), pitch=-62.0, tilt=-48.0, twist=-4.0, turn=-4.0, lean=11.0, drop=0.12,
                    ahead=0.07, travel=step * 0.8, front=step, lift_front=0.0)),
        (0.48, dict(grip=(-0.14, 0.56, 1.46), pitch=36.0, tilt=-50.0, twist=-28.0, turn=-10.0, lean=3.0, drop=0.09,
                    ahead=0.05, travel=step, held=True)),
        (0.57, dict(grip=(-0.15, 0.55, 1.48), pitch=42.0, tilt=-50.0, twist=-30.0, turn=-10.0, lean=2.0, held=True,
                    back=0.0, lift_back=0.0)),
        (0.72, dict(lift_back=0.05)),
        (0.86, dict(back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   travel=step, front=step, back=step)),
    ]


def arc_cleave(step=0.2):
    """The second cut: the blade tipped back onto the right shoulder and swung out behind it, cocked high (the body
    wound round to the right), then one level cleave right to left at the waist through everything in front of him,
    the hips and the shoulders unwinding ~100 degrees round, the front foot stepping across, the blade carried on
    round past the left hip; up beside the left shoulder and back to guard as the back foot catches up. (The pitch
    keeps turning the same way all through - 360 is the guard again - so the blade never swings back through the
    front)"""
    loaded = dict(grip=(0.22, 0.20, 1.34), pitch=168.0, tilt=-150.0, twist=56.0, turn=24.0, lean=2.0, drop=0.10,
                  ahead=-0.04, held=True)
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, travel=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        # shouldered: the blade back over the right shoulder
        (0.12, dict(grip=(0.24, 0.24, 1.40), pitch=113.0, tilt=0.0, twist=34.0, turn=12.0, lean=0.0, drop=0.05)),
        (0.24, dict(loaded, lift_front=0.0, front=0.0)),
        (0.30, dict(loaded, pitch=171.0, lift_front=0.05, front=step * 0.4)),
        # down and round to level beside him, then straight through the front
        (0.35, dict(grip=(0.30, 0.42, 1.20), pitch=218.0, tilt=-95.0, twist=22.0, turn=12.0, lean=6.0, drop=0.13)),
        (0.40, dict(grip=(0.04, 0.64, 1.16), pitch=298.0, tilt=-90.0, twist=-8.0, turn=-5.0, lean=8.0, drop=0.14,
                    ahead=0.06, travel=step * 0.8, front=step, lift_front=0.0)),
        (0.50, dict(grip=(-0.28, 0.36, 1.18), pitch=416.0, tilt=-75.0, twist=-50.0, turn=-24.0, lean=6.0, drop=0.13,
                    ahead=0.04, travel=step, held=True)),
        (0.58, dict(grip=(-0.29, 0.35, 1.19), pitch=420.0, tilt=-75.0, twist=-53.0, turn=-25.0, lean=5.0, held=True,
                    back=0.0, lift_back=0.0)),
        (0.72, dict(lift_back=0.05)),
        (0.86, dict(back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=360.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   travel=step, front=step, back=step)),
    ]


def arc_finisher(step=0.45):
    """The third cut, the finisher: the blade swept up high over the head in both fists (a held apex), a long step in
    and one overhead chop down through the foe to just above the ground, the knees deep and the trunk bent over it,
    planted there a long beat; then up and back to guard, the back foot catching up"""
    apex = dict(grip=(0.06, 0.24, 1.88), pitch=118.0, tilt=0.0, twist=8.0, turn=4.0, lean=-10.0, drop=0.04,
                ahead=-0.04, held=True)
    planted = dict(grip=(0.03, 0.92, 0.86), pitch=-92.0, tilt=0.0, twist=-2.0, turn=-2.0, lean=30.0, drop=0.24,
                   ahead=0.13, held=True)
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, travel=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.13, dict(grip=(0.09, 0.42, 1.72), pitch=40.0, lean=-4.0, drop=0.02, twist=6.0, turn=2.0)),
        (0.24, dict(apex, lift_front=0.0, front=0.0)),
        (0.29, dict(apex, grip=(0.06, 0.22, 1.90), pitch=121.0, lift_front=0.08, front=step * 0.3)),
        (0.36, dict(grip=(0.04, 0.70, 1.46), pitch=12.0, lean=14.0, drop=0.14, ahead=0.08, travel=step * 0.7,
                    front=step * 0.85, lift_front=0.03)),
        (0.42, dict(planted, travel=step, front=step, lift_front=0.0)),
        (0.66, dict(planted, lean=31.0, drop=0.25, back=0.0, lift_back=0.0)),
        (0.78, dict(lift_back=0.05)),
        (0.90, dict(back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   travel=step, front=step, back=step)),
    ]


def weapon_whirl(step=0.12):
    """The weapon's change of form, itself a blow: the blade snapped out and down to the right side, the hands
    forward (as blood is shaken off a blade), whipped round level through the front (the form changes ~0.45 in, as it
    passes to the left), on up beside the left shoulder and over the head in one wheel, and down into guard"""
    out = dict(grip=(0.36, 0.48, 1.18), pitch=-132.0, tilt=-59.0, twist=30.0, turn=12.0, lean=2.0, drop=0.06,
               held=True)
    return [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, travel=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.15, dict(out)),
        (0.23, dict(out, pitch=-135.0, lift_front=0.0, front=0.0)),
        (0.37, dict(grip=(0.06, 0.66, 1.22), pitch=-62.0, tilt=-90.0, twist=-6.0, turn=-4.0, lean=6.0, drop=0.08,
                    ahead=0.05, travel=step, front=step)),
        (0.48, dict(grip=(-0.30, 0.52, 1.36), pitch=33.0, tilt=-50.0, twist=-24.0, turn=-10.0, lean=3.0, drop=0.07)),
        (0.62, dict(grip=(0.04, 0.44, 1.80), pitch=40.0, tilt=0.0, twist=-6.0, turn=-2.0, lean=-6.0, drop=0.04,
                    back=0.0, lift_back=0.0)),
        (0.72, dict(lift_back=0.04)),
        (0.80, dict(grip=(0.16, 0.40, 1.25), pitch=6.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.02,
                    back=step, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   travel=step, front=step, back=step)),
    ]


def grave_whirl(pivot=0.3, step=0.15, frames=78):
    """The chain blade's skill: one whole turn round to the left with the whip flown out wide at the waist. The
    wind-up sinks low and winds the body round to the right, the arms and the blade out level to the right side (a
    held charge you can read; loaded behind the hip, the whip lay round his back and wrapped his head as it unwound);
    it unwinds through the front and the whole body turns once round on the spot (about a point a third of the way to
    the front foot: the hips stray ~0.2 m from the capsule; 'step' meters of root so the engine's own step of a blow
    stays out - it carried him 0.73 m into a foe), the back foot stepping round after it in four steps, the arms
    reaching out, the blade a little ahead of them and tipped up, so the whip flies wide of the head and the legs;
    the spin stops hard past the left side, the knees deep (the weight of it), the blade tipped down so the chain drops
    and settles, and only then is it reeled back up into guard - slowly, over 0.6 s through a pose half-way, the trunk
    turned back from the left little by little ('frames': the clip; reeled up in 0.3 s the chain flew up from the ground
    over his head in 0.1 s and lashed about for 0.6 s more, and the trunk swung 60 degrees back to the front at once).
    The spin and the stop keep their timing (keyed in 66 frames' progress), the reel takes the frames added"""
    loaded = dict(grip=(0.40, 0.18, 1.02), pitch=-164.0, tilt=-78.0, twist=54.0, turn=24.0, lean=6.0, drop=0.17,
                  ahead=-0.03, held=True)
    # the blade's place while the body spins: out ahead and a little to the left, tipped up, the arms reaching
    out = dict(grip=(-0.06, 0.62, 1.16), pitch=-45.0, tilt=-78.0, twist=-18.0, turn=-8.0, lean=6.0, drop=0.14)
    # stopped, then the blade tipped down: the chain falls and settles before the reel back
    stopped = dict(grip=(-0.26, 0.46, 1.06), pitch=18.0, tilt=-86.0, twist=-42.0, turn=-18.0, lean=12.0, drop=0.20,
                   ahead=0.0, spin=-360.0, held=True)
    dropped = dict(grip=(-0.30, 0.40, 0.92), pitch=20.0, tilt=-114.0, twist=-38.0, turn=-22.0, lean=12.0, drop=0.20,
                   held=True)
    # half-way up: the hand coming back to the front, the blade rising out of the hang
    halfway = dict(grip=((-0.30 + IDLE_GRIP[0]) * 0.5, (0.40 + IDLE_GRIP[1]) * 0.5, (0.92 + IDLE_GRIP[2]) * 0.5),
                   pitch=10.0, tilt=-57.0, twist=-19.0, turn=-11.0, lean=6.0, drop=0.10, ahead=0.0, held=False)
    old = 66.0 / frames
    keys = [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, spin=0.0,
                   spin_back=0.0, lift_back=0.0, spin_pivot=pivot, travel=0.0, front=0.0, back=0.0)),
        (0.12, dict(grip=(0.32, 0.36, 1.04), pitch=-115.0, tilt=-72.0, twist=26.0, turn=11.0, lean=4.0, drop=0.08)),
        (0.24, dict(loaded)),
        (0.30, dict(loaded, pitch=-168.0, twist=56.0, turn=23.0, drop=0.18, spin=0.0, travel=0.0, front=0.0,
                    back=0.0)),
        # unwound through the front, the spin begun
        (0.37, dict(grip=(0.14, 0.64, 1.12), pitch=-70.0, tilt=-84.0, twist=-4.0, turn=-4.0, lean=8.0, drop=0.16,
                    ahead=0.02, spin=-25.0)),
        (0.42, dict(travel=step, front=step, back=step)),
        (0.44, dict(out, spin=-100.0)),
        (0.53, dict(out, spin=-205.0)),
        (0.62, dict(out, spin=-300.0)),
        (0.70, dict(grip=(-0.08, 0.54, 1.10), pitch=-10.0, tilt=-82.0, twist=-26.0, turn=-11.0, lean=9.0, drop=0.17,
                    spin=-345.0)),
        (0.76, dict(stopped)),
        (0.81, dict(dropped)),
        (0.86, dict(dropped, drop=0.19)),
    ]
    keys = [(progress * old, key) for progress, key in keys]
    idle = dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, spin=-360.0,
                travel=step, front=step, back=step)
    keys += [(0.84, dict(halfway)), (0.95, dict(idle)), (1.0, dict(idle))]
    # the back foot steps round after the body: four quarter turns, lifted as it goes
    for start, end, turned in ((0.36, 0.44, -90.0), (0.46, 0.53, -180.0), (0.55, 0.62, -270.0), (0.64, 0.72, -360.0)):
        keys += [(start * old, dict(spin_back=turned + 90.0, lift_back=0.0)),
                 ((start + end) * 0.5 * old, dict(lift_back=0.07)),
                 (end * old, dict(spin_back=turned, lift_back=0.0))]
    keys.append((1.0, dict(spin_back=-360.0)))
    return sorted(keys, key=lambda key: key[0])


def crownfall(travel=1.0, frames=69):
    """The great sword's skill: a crouch with the blade drawn back over the right shoulder (held: the coil), a leap
    forward up into the air with the blade raised high over the head in both fists - it hangs there at the top a
    moment (0.8-0.93 s: the crown over him reads from the game's camera) - then the blade drops with the fall in
    three frames into one two-handed slam into the ground ahead: the knees deep, the trunk bent over the blade, planted a
    long beat (the shockwave goes off here: build_scene's Crownfall Shockwave); heavily back up into guard, the back
    foot catching up. 'travel' meters forward through the air, keyed on each of the clip's 'frames' (eased in and
    out once: keyed between the poses it stuttered), none after the landing (it crept 0.22 m on)"""
    coiled = dict(grip=(0.18, 0.32, 1.40), pitch=96.0, tilt=18.0, twist=25.0, turn=8.0, lean=14.0, drop=0.24,
                  ahead=-0.02, held=True)
    apex = dict(grip=(0.08, 0.28, 2.16), pitch=104.0, tilt=8.0, twist=10.0, turn=2.0, lean=-8.0, drop=-0.50,
                ahead=0.04, held=True)
    planted = dict(grip=(0.03, 0.88, 0.90), pitch=-90.0, tilt=0.0, twist=-2.0, turn=-2.0, lean=36.0, drop=0.34,
                   ahead=0.14, held=True)
    leap_from, landing = 0.25, 0.45

    def carried(progress):
        u = min(max((progress - leap_from) / (landing - leap_from), 0.0), 1.0)
        return travel * u * u * (3.0 - 2.0 * u)
    keys = [
        (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.10, dict(grip=(0.22, 0.30, 1.30), pitch=60.0, tilt=10.0, twist=15.0, turn=4.0, lean=4.0, drop=0.08)),
        (0.20, dict(coiled)),
        (0.25, dict(coiled, drop=0.26, lean=15.0, front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        # off the ground: the blade swept up over the head
        (0.30, dict(grip=(0.12, 0.30, 1.98), pitch=100.0, tilt=14.0, twist=18.0, turn=5.0, lean=-2.0, drop=-0.32,
                    ahead=0.05, front=carried(0.30) + 0.04, back=carried(0.30) - 0.04, lift_front=0.30,
                    lift_back=0.36)),
        # the top of the leap: the blade held high over the head a moment
        (0.35, dict(apex, front=carried(0.35) + 0.04, back=carried(0.35) - 0.04, lift_front=0.52, lift_back=0.60)),
        (0.405, dict(apex, grip=(0.08, 0.30, 2.12), pitch=108.0, drop=-0.44, lean=-6.0,
                     front=carried(0.405) + 0.04, back=carried(0.405) - 0.06, lift_front=0.42, lift_back=0.50)),
        # the drop: down with the fall in three frames
        (0.427, dict(grip=(0.05, 0.58, 1.78), pitch=20.0, tilt=0.0, twist=0.0, turn=0.0, lean=16.0, drop=-0.20,
                     ahead=0.08, front=carried(0.427) + 0.02, back=carried(0.427) - 0.12, lift_front=0.16,
                     lift_back=0.22)),
        (landing, dict(planted, front=travel, back=travel - 0.25, lift_front=0.0, lift_back=0.0)),
        (0.68, dict(planted, lean=37.0, drop=0.35, back=travel - 0.25, lift_back=0.0)),
        (0.80, dict(lift_back=0.05)),
        (0.92, dict(back=travel, lift_back=0.0)),
        (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0,
                   front=travel, back=travel)),
    ]
    keys += [(frame / frames, dict(travel=carried(frame / frames))) for frame in range(frames + 1)]
    return sorted(keys, key=lambda key: key[0])


def _idle_key(step=0.0, **more):
    return dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, turn=0.0, lean=0.0, drop=0.0, ahead=0.0, travel=step,
                front=step, back=step, lift_front=0.0, lift_back=0.0, **more)


def chain_sweep(step=0.15):
    """The Chain Blade's first lash: the hilt drawn back low past the right hip (the whip dragged back along the ground
    on the right; the weight sits back on the rear foot), held a beat, then one flat sweep through the front to the
    left at the waist, the weight thrown onto the front foot as it slides in; the hand stops hard past the left side,
    out wide of the legs and a little high (held), so the whip cracks on round after it clear of his own knees, and
    comes back to guard. The hilt's line - what hurts - crosses the front at 0.37-0.48 (tilt -86: the swing plane
    level, pitch -150 back right, -62 ahead, +15 left). (Wound round behind his back instead, the left fist had to bend
    117 degrees on the haft and the forearm stayed wound a turn)"""
    return [
        (0.0, _idle_key()),
        (0.22, dict(grip=(0.40, 0.22, 1.10), pitch=-150.0, tilt=-84.0, twist=40.0, turn=18.0, lean=2.0, drop=0.10,
                    ahead=-0.06, held=True)),
        (0.30, dict(grip=(0.41, 0.20, 1.10), pitch=-156.0, tilt=-84.0, twist=42.0, turn=19.0, lean=2.0, drop=0.11,
                    ahead=-0.07, travel=0.0, front=0.0, back=0.0, lift_front=0.0, held=True)),
        (0.36, dict(lift_front=0.05)),
        (0.42, dict(grip=(0.12, 0.62, 1.14), pitch=-62.0, tilt=-86.0, twist=0.0, turn=0.0, lean=9.0, drop=0.12,
                    ahead=0.08, travel=step, front=step * 1.6, lift_front=0.0)),
        (0.52, dict(grip=(-0.30, 0.52, 1.16), pitch=15.0, tilt=-86.0, twist=-34.0, turn=-16.0, lean=10.0, drop=0.13,
                    ahead=0.09, held=True)),
        (0.64, dict(grip=(-0.30, 0.51, 1.15), pitch=17.0, tilt=-90.0, twist=-34.0, turn=-16.0, lean=10.0, drop=0.13,
                    ahead=0.07, back=step * 0.4, lift_back=0.0)),
        (0.76, dict(lift_back=0.04)),
        (0.88, dict(back=step, lift_back=0.0, front=step, ahead=0.02)),
        (1.0, _idle_key(step)),
    ]


def chain_backhand(step=0.15):
    """The second lash: from where the sweep left it, the hilt drawn on back low past the left hip, tipped a little
    down (the whip trailing behind on the left along the ground), the hips
    turned away and sat down onto the back foot, then a backhand sweep through the front out to the right at the
    waist, the hips rising and driving forward over the front foot (its own weight shift, not the sweep's); the hand
    stops past the right hip (held) and the whip cracks round after it. The hilt's line crosses the front at
    0.36-0.48"""
    return [
        # (it only follows the sweep: it starts where the sweep's hand stopped, the hilt out level to the left - from
        # the guard the hilt stood up and the springs snapped the whip up through his head - review round 2)
        (0.0, dict(grip=(-0.30, 0.51, 1.15), pitch=17.0, tilt=-90.0, twist=-34.0, turn=-16.0, lean=10.0, drop=0.13,
                   ahead=0.07, travel=0.0, front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.22, dict(grip=(-0.16, 0.44, 1.08), pitch=26.0, tilt=-96.0, twist=-34.0, turn=-16.0, lean=1.0, drop=0.16,
                    ahead=-0.09, held=True)),
        (0.30, dict(grip=(-0.17, 0.43, 1.08), pitch=30.0, tilt=-96.0, twist=-35.0, turn=-17.0, lean=1.0, drop=0.17,
                    ahead=-0.10, travel=0.0, front=0.0, back=0.0, lift_front=0.0, held=True)),
        (0.36, dict(lift_front=0.05)),
        (0.42, dict(grip=(0.10, 0.62, 1.12), pitch=-62.0, tilt=-86.0, twist=0.0, turn=0.0, lean=7.0, drop=0.08,
                    ahead=0.10, travel=step, front=step * 1.6, lift_front=0.0)),
        (0.52, dict(grip=(0.40, 0.40, 1.08), pitch=-145.0, tilt=-86.0, twist=34.0, turn=15.0, lean=6.0, drop=0.07,
                    ahead=0.11, held=True)),
        (0.64, dict(grip=(0.40, 0.39, 1.07), pitch=-147.0, tilt=-90.0, twist=34.0, turn=15.0, lean=6.0, drop=0.07,
                    ahead=0.08, back=step * 0.4, lift_back=0.0)),
        (0.76, dict(lift_back=0.04)),
        (0.88, dict(back=step, lift_back=0.0, front=step, ahead=0.02)),
        (1.0, _idle_key(step)),
    ]


def chain_crack(step=0.3):
    """The third lash: the hilt raised back over the right shoulder (the whip falling behind him, held a beat, the
    weight back), then brought down in front with a step in and the weight thrown forward - the hand comes down to the
    waist with the hilt's line ahead at the foe's chest (contact 0.45-0.50), then on down till the line points at the
    ground a pace or two ahead (held, 0.56-0.70), so the whip comes over the head, cracks across the foe and lies
    along the ground in front of him, reeled in from there. (Stopped with the line still level, the chain stood up
    over the foe for 0.4 s - the review of round 5)"""
    return [
        (0.0, _idle_key()),
        (0.22, dict(grip=(0.18, 0.24, 1.70), pitch=98.0, tilt=12.0, twist=16.0, turn=6.0, lean=-4.0, drop=0.04,
                    ahead=-0.06, held=True)),
        (0.32, dict(grip=(0.17, 0.22, 1.74), pitch=104.0, tilt=10.0, twist=18.0, turn=6.0, lean=-5.0, drop=0.05,
                    ahead=-0.07, travel=0.0, front=0.0, back=0.0, lift_front=0.0, held=True)),
        (0.39, dict(grip=(0.14, 0.44, 1.64), pitch=20.0, tilt=6.0, twist=8.0, turn=3.0, lean=6.0, drop=0.10,
                    ahead=0.03, lift_front=0.06)),
        (0.45, dict(grip=(0.09, 0.68, 1.24), pitch=-64.0, tilt=0.0, twist=-4.0, turn=-2.0, lean=16.0, drop=0.16,
                    ahead=0.10, travel=step, front=step * 1.5, lift_front=0.0)),
        (0.50, dict(grip=(0.08, 0.68, 1.14), pitch=-76.0, tilt=0.0, twist=-4.0, turn=-2.0, lean=19.0, drop=0.18,
                    ahead=0.12)),
        (0.56, dict(grip=(0.07, 0.68, 1.04), pitch=-82.0, tilt=0.0, twist=-4.0, turn=-2.0, lean=22.0, drop=0.20,
                    ahead=0.12, held=True)),
        (0.70, dict(grip=(0.07, 0.67, 1.03), pitch=-82.0, tilt=0.0, twist=-4.0, turn=-2.0, lean=21.0, drop=0.20,
                    ahead=0.10, back=step * 0.5, lift_back=0.0)),
        (0.80, dict(lift_back=0.05)),
        (0.90, dict(back=step, lift_back=0.0, front=step, ahead=0.03)),
        (1.0, _idle_key(step)),
    ]


def chain_lash(step=0.4):
    """The heavy lash: a long wind-up - the knees deep, the trunk wound back to the right and the weight back on the
    rear foot, the hilt drawn high back over the right shoulder so the whip lies out behind him (held, you can read it
    coming) - then the whole body thrown forward, the hips driven a hand's breadth ahead over the striding front foot,
    the hilt whipped down past level (0.50) and stopped pointing straight ahead at the chest (held): the whip, lagging
    the hand, comes over and lies level at its full 4 m at contact. A heavy, slow recovery"""
    return [
        (0.0, _idle_key()),
        (0.16, dict(grip=(0.26, 0.18, 1.50), pitch=110.0, tilt=20.0, twist=34.0, turn=14.0, lean=-2.0, drop=0.12,
                    ahead=-0.02)),
        (0.30, dict(grip=(0.30, 0.06, 1.56), pitch=128.0, tilt=24.0, twist=46.0, turn=20.0, lean=-6.0, drop=0.18,
                    ahead=-0.03, travel=0.0, front=0.0, back=0.0, lift_front=0.0, held=True)),
        (0.38, dict(grip=(0.30, 0.05, 1.56), pitch=132.0, tilt=24.0, twist=48.0, turn=21.0, lean=-7.0, drop=0.19,
                    ahead=-0.03, held=True)),
        # (over the top: the hilt carried up and forward past the head, so the throw takes five frames, not one - it
        # flipped from behind to ahead in a frame and the whip could not follow)
        (0.44, dict(grip=(0.20, 0.44, 1.62), pitch=20.0, tilt=6.0, twist=6.0, turn=4.0, lean=8.0, drop=0.20,
                    ahead=0.06, lift_front=0.07)),
        (0.50, dict(grip=(0.10, 0.80, 1.24), pitch=-70.0, tilt=0.0, twist=-10.0, turn=-4.0, lean=22.0, drop=0.22,
                    ahead=0.16, travel=step, front=step * 1.4, lift_front=0.0)),
        (0.56, dict(grip=(0.09, 0.76, 1.26), pitch=-64.0, tilt=0.0, twist=-8.0, turn=-3.0, lean=21.0, drop=0.23,
                    ahead=0.17, held=True)),
        (0.72, dict(grip=(0.09, 0.74, 1.24), pitch=-68.0, tilt=0.0, twist=-8.0, turn=-3.0, lean=20.0, drop=0.23,
                    ahead=0.15, back=step * 0.6, lift_back=0.0)),
        (0.82, dict(lift_back=0.06)),
        (0.92, dict(back=step, lift_back=0.0, front=step, ahead=0.04)),
        (1.0, _idle_key(step)),
    ]


BLOWS = {"overhead_chop": overhead_chop, "diagonal_cut": diagonal_cut, "thrust": thrust, "stealth_thrust": stealth_thrust,
         "running_thrust": running_thrust, "thrown_back": thrown_back, "arc_rising": arc_rising,
         "arc_cleave": arc_cleave, "arc_finisher": arc_finisher, "weapon_whirl": weapon_whirl,
         "grave_whirl": grave_whirl, "crownfall": crownfall, "chain_sweep": chain_sweep,
         "chain_backhand": chain_backhand, "chain_crack": chain_crack, "chain_lash": chain_lash}
# blows keyed through at speed (keyed_blow's 'flowing')
FLOWING = ("arc_rising", "arc_cleave", "arc_finisher", "weapon_whirl", "grave_whirl", "crownfall", "chain_sweep",
           "chain_backhand", "chain_crack", "chain_lash")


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
    # (rising, the sword comes from the flank back up into his guard as he stands it, carried along with the hips -
    # let go of while he still crouched, the arm's guard leaned with the trunk and the blade lay on the ground before
    # him: the review of the hand-keyed roll)
    guard0 = armature.matrix_world @ bones["Hand_R"].matrix
    into_guard = hand_pinning.curve([(0.0, 0.0), (0.60, 0.0), (0.88, 1.0), (1.0, 1.0)])

    def sword_at(armature, progress):
        hips = armature.matrix_world @ bones["Hips"].matrix
        tucked_hand = hips @ in_hips
        guard = Matrix.Translation(hips.translation - hips0.translation) @ guard0
        share = into_guard(progress)
        rotation = tucked_hand.to_quaternion().slerp(guard.to_quaternion(), share)
        place = tucked_hand.translation.lerp(guard.translation, share)
        return Matrix.Translation(place) @ rotation.to_matrix().to_4x4()
    weight = hand_pinning.curve([(0.0, 0.0), (0.12, 1.0), (0.94, 1.0), (1.0, 0.0)])
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", sword_at, weight)])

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


# ========== A standing pose over the rest pose ==========

KEEP_AS_THE_CLIP = ("Shoulder", "UpperArm", "LowerArm", "Hand", "Weapon", "Shield", "Staff", "Cape", "Cloth", "Loin",
                    "Finger", "Thumb")


def stand_upright(armature, action, feet_in=3.0, breath=1.2, sway=0.004, slide=0.0, shoulders_down=0.0,
                  shoulders_forward=0.0):
    """A guard standing at attention (the crypt's honour guard): the trunk, the head and the legs straight as the rest
    pose stands (the clip's hunch and its wide fighting stance taken out), the feet drawn in 'feet_in' degrees at the
    hips, a slow breath ('breath' degrees of the chest over the clip, the hips 'sway' m down and up). The arms stay as
    the clip has them, to be pinned afterwards (the sword planted before him: clip_finish.guard_across). 'slide': m the
    weapon slides down through the fist towards its point (the fist up at the pommel: an arm hanging from a soldier's
    shoulder does not reach down to the grip's middle of a sword planted on the floor); 'shoulders_down' /
    '_forward': degrees the collarbones drop and come forward (the hands reach the pommel in front of the armour)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    names = [b.name for b in bones if not b.name.startswith(KEEP_AS_THE_CLIP)]
    # (the body's own axes, in the armature's space: an enemy's armature need not face +Y)
    to_armature = armature.matrix_world.to_3x3().inverted()
    right = (armature.data.bones["Thigh_R"].head_local - armature.data.bones["Thigh_L"].head_local).normalized()
    up = (to_armature @ Vector((0, 0, 1))).normalized()
    right = (right - up * right.dot(up)).normalized()
    forward = up.cross(right)
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        wave = math.sin(2.0 * math.pi * (frame - first) / span)
        for name in names:
            bone = bones[name]
            bone.rotation_mode = "QUATERNION"
            bone.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        for side, sign in (("_L", -1.0), ("_R", 1.0)):
            if "Thigh" + side in bones:
                bone = bones["Thigh" + side]
                head = bone.matrix.translation.copy()
                turn = Quaternion(forward, math.radians(feet_in) * sign)
                bone.matrix = Matrix.Translation(head) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
                bpy.context.view_layer.update()
            if "Foot" + side in bones:
                # (the soles kept flat on the floor)
                bone = bones["Foot" + side]
                head = bone.matrix.translation.copy()
                turn = Quaternion(forward, -math.radians(feet_in) * sign)
                bone.matrix = Matrix.Translation(head) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
                bpy.context.view_layer.update()
        for side, sign in (("_L", -1.0), ("_R", 1.0)):
            if "Shoulder" + side in bones and (shoulders_down or shoulders_forward):
                bone = bones["Shoulder" + side]
                head = bone.matrix.translation.copy()
                turn = (Quaternion(up, math.radians(shoulders_forward) * sign)
                        @ Quaternion(forward, math.radians(shoulders_down) * sign))
                bone.matrix = Matrix.Translation(head) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
                bpy.context.view_layer.update()
        if "Chest" in bones:
            bone = bones["Chest"]
            head = bone.matrix.translation.copy()
            turn = Quaternion(right, math.radians(breath * 0.5 * (1.0 + wave)) * -0.5)
            bone.matrix = Matrix.Translation(head) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
            bpy.context.view_layer.update()
        hips = bones["Hips"]
        lowered = hips.matrix.copy()
        lowered.translation -= up * (sway * 0.5 * (1.0 - wave) / armature.matrix_world.to_scale().z)
        hips.matrix = lowered
        bpy.context.view_layer.update()
        for name in names + [n for n in ("Shoulder_L", "Shoulder_R") if n in bones]:
            bones[name].keyframe_insert("rotation_quaternion", frame=frame)
            bones[name].keyframe_insert("location", frame=frame)
    if slide and WEAPON_BONE in bones:
        bone = bones[WEAPON_BONE]
        scene.frame_set(first)
        slid = bone.location.copy()
        slid.y += slide / armature.matrix_world.to_scale().y
        for frame in range(first, last + 1):
            bone.location = slid
            bone.keyframe_insert("location", frame=frame)
    return {"frames": span + 1, "bones": len(names)}


# ========== Touches on top of a clip: an arm turned, a recovery standing on its feet ==========


def body_axes(armature):
    """The body's right, forward and up in the world, from the rest pose's thighs"""
    world = armature.matrix_world
    right = world @ armature.data.bones["Thigh_R"].head_local - world @ armature.data.bones["Thigh_L"].head_local
    right.z = 0.0
    right.normalize()
    up = Vector((0.0, 0.0, 1.0))
    return right, up.cross(right), up


def arm_turn(armature, action, bone="UpperArm_R", about="up", degrees=30.0, keys=((0.0, 1.0), (1.0, 1.0))):
    """A bone (the arm, from the shoulder) turned on top of the clip by 'degrees' about the body's 'about' axis (up: +
    swings it to the left, across the front; right: + raises what points forward), by 'keys' (progress, share): a cut
    whose sweep went out to the side brought round in front of him, a blade at the shins lifted to the waist"""
    right, forward, up = body_axes(armature)
    axis = {"up": up, "right": right, "forward": forward}[about]
    in_armature = tuple((armature.matrix_world.to_3x3().inverted() @ axis).normalized())
    amount = hand_pinning.curve(list(keys))
    hand_pinning.add_turn(armature, action, bone, in_armature, lambda progress: degrees * amount(progress))
    return {"bone": bone, "about": about, "degrees": degrees}


def stand_on_feet(armature, action, hips_most=0.06, keys=((0.0, 0.0), (0.3, 0.0), (0.42, 1.0), (1.0, 1.0)),
                  reference="Idle"):
    """A recovery that hopped (both feet in the air, the hips 0.27 m over the stance, the rear leg kicked up) kept on
    its feet: by 'keys' (progress, share) the feet planted where the stance ('reference', its first frame) has them and
    the hips no more than 'hips_most' m over the stance's - the knees bend, nothing leaves the ground"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    stance = {foot: (world @ bones[foot].matrix).copy() for _, foot in LEGS}
    top = (world @ bones["Hips"].head).z + hips_most
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    share = hand_pinning.curve(list(keys))
    highest = 0.0
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        z = (world @ bones["Hips"].head).z
        over = max(0.0, z - top) * share((frame - first) / span)
        highest = max(highest, z)
        if over > 1e-4:
            hips = bones["Hips"].matrix.copy()
            hips.translation += world.to_3x3().inverted() @ Vector((0.0, 0.0, -over))
            key_pose_bones(armature, {"Hips": hips}, frame)
    keep_feet(armature, action, lambda foot, progress: stance[foot], share)
    return {"hips_before": round(highest, 3), "hips_most": round(top, 3)}


def crouch_feet(armature, action, hips_to=None, reference="Idle", planted_below=0.22, swing_above=0.34):
    """A crouch made for another skeleton (Mixamo's unarmed crouch idle and sneaking walk on the king) stood on
    tiptoe - its ankles 0.15-0.2 m up, the balls of the feet off the ground - and so floated its hips over the
    stance: each foot near the ground ('planted_below'..'swing_above' m: its ball's height) laid flat as the
    stance ('reference', its first frame) holds it, turned the way it points, its ball kept where it is on the
    ground; a foot swinging higher left as it is. 'hips_to': the hips (their mean over the clip) brought to this
    height (m), the knees bending under them; None: kept"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    up = Vector((0.0, 0.0, 1.0))
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    stance = {}
    for side in ("_L", "_R"):
        foot = (world @ bones["Foot" + side].matrix).normalized()
        toe = world @ bones["Toe" + side].head
        heading = toe - foot.translation
        stance[side] = (foot.to_quaternion(), foot.to_quaternion().inverted() @ (toe - foot.translation),
                        toe.z, math.atan2(heading.y, heading.x))

    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    targets, heights = {}, []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        heights.append((world @ bones["Hips"].head).z)
        for side in ("_L", "_R"):
            foot = (world @ bones["Foot" + side].matrix).normalized()
            toe = world @ bones["Toe" + side].head
            rest_turn, toe_in_foot, toe_height, rest_heading = stance[side]
            heading = toe - foot.translation
            yaw = math.atan2(heading.y, heading.x) - rest_heading
            flat = Quaternion(up, yaw) @ rest_turn
            ball = Vector((toe.x, toe.y, toe_height))
            share = smooth(max(0.0, min(1.0, (swing_above - toe.z) / (swing_above - planted_below))))
            turn = foot.to_quaternion().slerp(flat, share)
            place = foot.translation.lerp(ball - flat @ toe_in_foot, share)
            targets[(frame, side)] = Matrix.Translation(place) @ turn.to_matrix().to_4x4()
    mean = sum(heights) / len(heights)
    if hips_to is not None:
        lower = world.to_3x3().inverted() @ Vector((0.0, 0.0, hips_to - mean))
        for frame in range(first, last + 1):
            scene.frame_set(frame)
            hips = bones["Hips"].matrix.copy()
            hips.translation += lower
            key_pose_bones(armature, {"Hips": hips}, frame)
    keep_feet(armature, action, lambda foot, progress: targets[(first + round(progress * span), foot[-2:])])
    return {"hips_mean_before": round(mean, 3), "hips_to": hips_to}


def low_guard(armature, action, grip=(0.30, 0.16, -0.04), pitch=-114.0, tilt=0.0, yaw=0.0, reference="Idle"):
    """A low guard for a crouch, kept through the clip: the weapon's grip 'grip' (m: right, forward, up) from the hips,
    the weapon turned 'pitch' degrees from how the reference ('Idle', its first frame) holds it (as the blows' pitch:
    - tips the blade forward and down; -95 holds it level), its swing axis tipped 'tilt' degrees about the forward
    axis, and the whole turned 'yaw' degrees about the up axis (+ points it out to the right, clear of the right knee
    as it steps) - the hilt at the
    right hip and the point forward and low, out of the face and the silhouette (a crouch carrying the blade upright
    before the face stood as tall as standing)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    right, forward = Vector((1, 0, 0)), Vector((0, 1, 0))
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    weapon0 = world @ bones[WEAPON_BONE].matrix
    hand_in_weapon = weapon0.inverted() @ (world @ bones["Hand_R"].matrix)
    blade0 = weapon0.to_quaternion() @ Vector((0, 1, 0))
    level = Vector((0.0, blade0.y, blade0.z)).normalized()
    upright = blade0.rotation_difference(level) @ weapon0.to_quaternion()
    turn = (Quaternion(Vector((0, 0, 1)), -math.radians(yaw)) @ Quaternion(forward, math.radians(tilt))
            @ Quaternion(right, math.radians(pitch)) @ upright).to_matrix().to_4x4()
    armature.animation_data.action = action

    def target(armature, progress):
        hips = (armature.matrix_world @ armature.pose.bones["Hips"].matrix).translation
        return Matrix.Translation(hips + Vector(grip)) @ turn @ hand_in_weapon
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", target)])
    return {"grip": grip, "pitch": pitch, "yaw": yaw}


def crouch(armature, action, hips_to=0.75, stride=None, guard=None, reference="Idle"):
    """A crouch made for another skeleton, for a two-handed weapon: a walk re-strided first ('stride': restride's,
    shorter careful steps), then stood flat on its feet with the hips at 'hips_to' (crouch_feet), and the weapon in
    a low guard ('guard': low_guard's settings)"""
    report = {}
    if stride is not None:
        report["restride"] = restride(armature, action, stride=stride, crouch=1.0)
    report["feet"] = crouch_feet(armature, action, hips_to=hips_to, reference=reference)
    if guard is not None:
        report["guard"] = low_guard(armature, action, reference=reference, **guard)
    return report


def slow_start(armature, action, until=0.12, seconds=0.18):
    """The clip's first 'until' (its wind-up) played slower, 'seconds' longer (every curve resampled, the root's
    too): a cut whose blade arrived 0.2 s after it began, with nothing to read before it, given its anticipation.
    Apply it last: the other passes' keys are in the clip's progress before it"""
    import clip_finish
    first, last = (int(f) for f in action.frame_range)
    span = last - first
    head = until * span
    extra = int(round(seconds * bpy.context.scene.render.fps))
    stretched = head + extra

    def old_time(frame):
        t = frame - first
        if t <= stretched:
            # (eased in and out of the slow part: the speed changes over its length, not in one frame)
            u = t / stretched
            return first + head * (u * u * (3.0 - 2.0 * u) * 0.5 + u * 0.5)
        return first + t - extra
    for curve in clip_finish.channel_curves(action):
        samples = [curve.evaluate(old_time(frame)) for frame in range(first, last + extra + 1)]
        curve.keyframe_points.clear()
        curve.keyframe_points.add(len(samples))
        for i, value in enumerate(samples):
            curve.keyframe_points[i].co = (first + i, value)
            curve.keyframe_points[i].interpolation = "LINEAR"
        curve.update()
    action.frame_range = (first, last + extra)
    return {"frames": span + extra + 1, "wind_up_frames": [round(head, 1), round(stretched, 1)]}


def free_arm(armature, action, side="_L", drop=20.0, bend=30.0, fingers=0.6,
             keys=((0.0, 0.0), (0.04, 0.0), (0.12, 1.0), (0.26, 1.0), (0.34, 0.0), (1.0, 0.0))):
    """The free arm of a one-handed blow eased out of a stiff pose (the knight's heavy wind-up held it straight out at
    the shoulder, the hand clawed - a T-pose for a quarter of a second): by 'keys' (progress, share) lowered 'drop'
    degrees at the shoulder, the elbow bent 'bend' degrees more, the fingers 'fingers' of the way back to the rest
    pose's open hand"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    share = hand_pinning.curve(list(keys))
    _, forward, _ = body_axes(armature)
    lowering = -1.0 if side == "_L" else 1.0
    digits = [b.name for b in bones if b.name.startswith(("Finger", "Thumb")) and b.name.endswith(side)]

    def turn(name, quaternion, frame):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        turned = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        key_pose_bones(armature, {name: to_armature @ turned}, frame)
    for frame in range(first, last + 1):
        amount = share((frame - first) / span)
        if amount <= 1e-4:
            continue
        scene.frame_set(frame)
        turn("UpperArm" + side, Quaternion(forward, math.radians(drop) * lowering * amount), frame)
        upper = (world @ bones["LowerArm" + side].head) - (world @ bones["UpperArm" + side].head)
        lower = (world @ bones["Hand" + side].head) - (world @ bones["LowerArm" + side].head)
        hinge = upper.cross(lower)
        if hinge.length > 1e-4:
            turn("LowerArm" + side, Quaternion(hinge.normalized(), math.radians(bend) * amount), frame)
        for name in digits:
            bone = bones[name]
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = bone.rotation_quaternion.slerp(Quaternion(), fingers * amount)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
    return {"side": side, "fingers": len(digits)}


def lunge_limit(armature, action, lowest=0.76, pitch_most=40.0, rear_most=0.45, reference="Idle"):
    """A lunge kept a man's (the backhand cut, put on the ground, sank to a crouching animal's: the hips 0.32 m under
    the stance, the trunk near flat, the rear foot 0.7 m back): the hips no lower than 'lowest' m, the trunk bent at
    most 'pitch_most' degrees forward from upright (~45 counting its lean aside), the foot behind the hips at most 'rear_most' m behind them - the feet
    on the floor where they were otherwise"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    right, forward, up = body_axes(armature)
    trunk = [name for name in ("Spine_Low", "Spine02") + TRUNK[1:] if name in bones]
    # (a foot near the floor put down on it, as the stance stands: grounded leaves them a few cm up)
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    soles = {foot: (world @ bones[foot].head).z for _, foot in LEGS}
    armature.animation_data.action = action

    def turn(name, quaternion, frame):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        turned = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        key_pose_bones(armature, {name: to_armature @ turned}, frame)
    feet = {}
    raised, unbent = 0.0, 0.0
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        # (the feet where the clip has them, before the hips go up)
        feet[frame] = {foot: (world @ bones[foot].matrix).copy() for _, foot in LEGS}
        z = (world @ bones["Hips"].head).z
        if z < lowest:
            hips = bones["Hips"].matrix.copy()
            hips.translation += to_armature.to_3x3() @ Vector((0.0, 0.0, lowest - z))
            key_pose_bones(armature, {"Hips": hips}, frame)
            raised = max(raised, lowest - z)
        along = world @ bones["Neck"].head - world @ bones[trunk[0]].head
        pitch = math.degrees(math.atan2(along.dot(forward), along.dot(up)))
        if pitch > pitch_most:
            back = math.radians(pitch - pitch_most) / len(trunk)
            for name in trunk:
                turn(name, Quaternion(right, back), frame)
            unbent = max(unbent, pitch - pitch_most)
        hips = world @ bones["Hips"].head
        for foot, matrix in feet[frame].items():
            behind = (hips - matrix.translation).dot(forward)
            if behind > rear_most:
                matrix.translation += forward * (behind - rear_most)
            above = matrix.translation.z - soles[foot]
            if 0.0 < above < 0.08:
                matrix.translation.z -= above * min(1.0, (0.08 - above) / 0.03)
    keep_feet(armature, action, lambda foot, progress: feet[first + int(round(progress * span))][foot])
    return {"hips_raised": round(raised, 3), "trunk_unbent": round(unbent, 1)}


# ========== A walk re-strided: longer, even steps, the standing foot on the ground ==========


def restride(armature, action, stride=1.3, bob=0.4, ground_below=0.06, reach=0.985, crouch=0.75):
    """A walking loop (its last frame its first) made longer in its stride and even in its beat (the king's great
    sword walk limped: one step 19 frames, the other 14, and the standing foot 2-4 cm up as the other landed - played
    1.4 times as fast to keep up with his walk speed, it read as a skip): the two steps retimed to take as long each,
    the feet's travel along the way he walks scaled by 'stride' (the standing foot slides back that much faster: the
    clip moves him that much faster at the same beat), the standing foot pulled down onto the ground (any lower than
    'ground_below' m above it), the hips' bob kept to 'bob' of the clip's and lowered wherever a leg would not reach
    its foot ('reach' of the leg's length): 'crouch' of the most it needs all through, the rest where it needs"""
    import clip_finish
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    period = last - first
    toes = {side: next((b.name for b in bones if b.name.startswith("Toe") and b.name.endswith(side)), None)
            for side in ("_L", "_R")}

    def lows():
        result = {}
        for side in ("_L", "_R"):
            heights = [(world @ bones["Foot" + side].head).z]
            if toes[side]:
                heights.append((world @ bones[toes[side]].head).z)
            result[side] = min(heights)
        return result

    # 1. the beat: the frames where each foot comes down, the two steps given as long each
    planted = []
    for frame in range(first, last):
        scene.frame_set(frame)
        low = lows()
        planted.append("_L" if low["_L"] <= low["_R"] else "_R")
    lands = [first + i for i in range(period) if planted[i] != planted[i - 1]]
    retimed = None
    if len(lands) == 2:
        one, two = lands
        steps = (two - one, period - (two - one))

        def old_time(frame):
            t = (frame - one) % period
            half = period / 2.0
            if t < half:
                return one + t / half * steps[0]
            return two + (t - half) / half * steps[1]
        curves = clip_finish.channel_curves(action)
        values = {curve: [curve.evaluate(first + (old_time(frame) - first) % period) for frame in range(first, last + 1)]
                  for curve in curves}
        for curve, samples in values.items():
            curve.keyframe_points.clear()
            curve.keyframe_points.add(len(samples))
            for i, value in enumerate(samples):
                curve.keyframe_points[i].co = (first + i, value)
                curve.keyframe_points[i].interpolation = "LINEAR"
            curve.update()
        retimed = steps

    # 2. the way he walks: against the standing foot's slide
    feet = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        feet[frame] = {side: (world @ bones["Foot" + side].matrix).copy() for side in ("_L", "_R")}
        feet[frame]["low"] = lows()
        feet[frame]["hips"] = (world @ bones["Hips"].head).copy()
    slide = Vector((0.0, 0.0, 0.0))
    for frame in range(first, last):
        side = "_L" if feet[frame]["low"]["_L"] <= feet[frame]["low"]["_R"] else "_R"
        slide += feet[frame + 1][side].translation - feet[frame][side].translation
    slide.z = 0.0
    way = -slide.normalized()
    ground = min(min(feet[f]["low"].values()) for f in feet)

    # 3. the hips: the bob kept to 'bob', lower where the longer stride needs it
    thigh = (armature.data.bones["Thigh_L"].head_local - armature.data.bones["Shin_L"].head_local).length
    shin = (armature.data.bones["Shin_L"].head_local - armature.data.bones["Foot_L"].head_local).length
    leg = (thigh + shin) * world.to_scale().z * reach
    mean = sum(feet[f]["hips"].z for f in feet) / len(feet)
    targets = {}
    wanted = []
    for frame in range(first, last + 1):
        hips = feet[frame]["hips"]
        drop = (mean + (hips.z - mean) * bob) - hips.z
        targets[frame] = {}
        lower = 0.0
        for side in ("_L", "_R"):
            matrix = feet[frame][side].copy()
            offset = matrix.translation - hips
            along = way * offset.dot(way)
            matrix.translation += along * (stride - 1.0)
            lift = feet[frame]["low"][side] - ground
            if lift < ground_below:
                share = min(1.0, max(0.0, (ground_below - lift) / 0.02))
                other = "_R" if side == "_L" else "_L"
                if feet[frame]["low"][side] <= feet[frame]["low"][other]:
                    matrix.translation.z -= lift * share
            targets[frame][side] = matrix
            scene.frame_set(frame)
            joint = world @ bones["Thigh" + side].head
            joint.z += drop
            flat = (matrix.translation - joint)
            level = Vector((flat.x, flat.y, 0.0)).length
            if level < leg:
                highest = matrix.translation.z + (leg * leg - level * level) ** 0.5
                lower = max(lower, joint.z - highest)
        wanted.append((drop, lower))
    # (most of the lowering the longest step needs kept all through - knees bent under the armour's weight - and
    # only the rest with the step: lowered only where it needs, the hips bobbed 14 cm)
    most = max(lower for _, lower in wanted)
    wanted = [drop - (crouch * most + (1.0 - crouch) * lower) for drop, lower in wanted]
    for frame, by in zip(range(first, last + 1), wanted):
        scene.frame_set(frame)
        hips = bones["Hips"].matrix.copy()
        hips.translation += world.inverted().to_3x3() @ Vector((0.0, 0.0, by))
        key_pose_bones(armature, {"Hips": hips}, frame)
    keep_feet(armature, action, lambda foot, progress: targets[first + int(round(progress * period))][foot[-2:]])
    return {"frames": period + 1, "steps": retimed, "way": [round(v, 2) for v in way],
            "hips_drop": [round(min(wanted), 3), round(max(wanted), 3)]}


# ========== Beaten: down on one knee on the planted sword, then over onto the floor ==========


def hold_last_pose(action, seconds):
    """The action's last pose held for 'seconds' more (every curve keyed on, flat)"""
    import clip_finish
    first, last = (int(f) for f in action.frame_range)
    extra = int(round(seconds * bpy.context.scene.render.fps))
    for curve in clip_finish.channel_curves(action):
        value = curve.evaluate(last)
        for frame in range(last + 1, last + extra + 1):
            curve.keyframe_points.insert(frame, value, options={"FAST"}).interpolation = "LINEAR"
        curve.update()
    action.frame_range = (first, last + extra)
    return extra


def defeat_kneel(armature, action, part="kneel", hold=0.55, bow=12.0, head_bow=34.0, front_ahead=0.55,
                 front_aside=0.24, grip_ahead=0.62, grip_aside=0.0, lean=14.0, reach=1.64, sunk=0.14, breath=1.6,
                 body_keys=((0.0, 0.0), (0.22, 0.0), (0.58, 1.0), (1.0, 1.0)),
                 sword_keys=((0.0, 0.0), (0.18, 0.0), (0.60, 1.0), (1.0, 1.0)),
                 fall_body_keys=((0.0, 1.0), (0.30, 0.0), (1.0, 0.0)),
                 fall_sword_keys=((0.0, 1.0), (0.26, 1.0), (0.46, 0.0), (1.0, 0.0))):
    """A beaten great-sword fighter (the chain warden's defeat), over motion capture of a two-handed sword death
    (Mixamo: down onto both knees, then over onto the face). part "kneel" (the death's first part, down to the knees):
    the last pose held 'hold' s with a slow heavy breath; on the way down the trunk comes upright ('bow' degrees
    forward), the head bowed ('head_bow'), the left foot set on the floor before him ('front_ahead' / '_aside' m: down
    on one knee, the right), the great sword turned point first down and planted before him, the tip 'sunk' m in the
    floor, 'lean' degrees off upright with the hilt toward him ('grip_ahead' m before the hips; 'reach': m from the
    weapon bone - the right fist - to the tip); the left fist joins on the grip afterwards (hold_with_both_hands).
    part "fall" (the rest of the same death, starting where the kneel ends): the same pose to start with, the front
    foot drawn back and the trunk let go as he tips over, the sword tipping over its point - the tip sliding forward,
    the hilt down toward him - until the motion capture's own hands take it down onto the floor with him"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    armature.animation_data.action = action
    held = hold_last_pose(action, hold) if part == "kneel" and hold else 0
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    hold_from = last - held
    up = Vector((0.0, 0.0, 1.0))
    right = world @ armature.data.bones["Thigh_R"].head_local - world @ armature.data.bones["Thigh_L"].head_local
    right.z = 0.0
    right.normalize()
    forward = up.cross(right)
    kneel = part == "kneel"
    body = hand_pinning.curve(list(body_keys if kneel else fall_body_keys))

    def rotate(name, quaternion, frame):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        turned = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        key_pose_bones(armature, {name: to_armature @ turned}, frame)

    # 1. the trunk upright over the knees, bowed a little, the head hung; a heavy breath while he kneels
    bowed = (up * math.cos(math.radians(bow)) + forward * math.sin(math.radians(bow))).normalized()
    # (the generated rigs name the lowest spine joint otherwise)
    trunk = [name for name in ("Spine_Low", "Spine02") + TRUNK[1:] if name in bones]
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        share = body(progress)
        scene.frame_set(frame)
        # (the hips turned back square to where he faces: the capture turns him a third round to his right as he sinks)
        across = world @ bones["Thigh_R"].head - world @ bones["Thigh_L"].head
        across.z = 0.0
        yaw = math.atan2(across.cross(right).z, across.dot(right))
        rotate("Hips", Quaternion(up, yaw * share), frame)
        base = world @ bones[trunk[0]].head
        along = (world @ bones["Neck"].head - base).normalized()
        straighten = Quaternion().slerp(along.rotation_difference(bowed), share)
        for name in trunk:
            rotate(name, Quaternion().slerp(straighten, 1.0 / len(trunk)), frame)
        if kneel and held and frame > hold_from:
            wave = math.sin(math.pi * (frame - hold_from) / held)
            rotate("Chest", Quaternion(right, math.radians(breath) * wave), frame)
        for name in ("Neck", "Head"):
            rotate(name, Quaternion(right, -math.radians(head_bow) * 0.5 * share), frame)

    # 2. the left foot planted before him (down on the right knee), the right leg as the motion capture kneels
    # (the foot as the rest pose stands it: the same in both parts, so the fall starts where the kneel ends)
    sole = world @ armature.data.bones["Foot_L"].matrix_local
    clip_feet = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        clip_feet[frame] = {foot: (world @ bones[foot].matrix).copy() for _, foot in LEGS}

    def foot_at(foot, progress):
        frame = first + int(round(progress * span))
        if foot != "Foot_L":
            return clip_feet[frame][foot]
        hips = world @ bones["Hips"].head
        place = Vector((hips.x, hips.y, sole.translation.z)) + forward * front_ahead - right * front_aside
        return Matrix.Translation(place) @ sole.to_quaternion().to_matrix().to_4x4()
    keep_feet(armature, action, foot_at, body)

    # 3. the sword: point first down, planted before him (where the kneel ends), the right fist on its grip
    scene.frame_set(last if kneel else first)
    weapon_end = world @ bones[WEAPON_BONE].matrix
    hand_in_weapon = weapon_end.inverted() @ (world @ bones["Hand_R"].matrix)
    hips = world @ bones["Hips"].head
    down = (-up * math.cos(math.radians(lean)) + forward * math.sin(math.radians(lean))).normalized()
    grip = Vector((hips.x, hips.y, 0.0)) + forward * grip_ahead + right * grip_aside
    grip.z = reach * math.cos(math.radians(lean)) - sunk
    tip = grip + down * reach

    def tipped_over(rotation, blade, toward):
        """The rotation turned so the blade goes from 'blade' to 'toward' by way of pointing ahead (never back
        through the body)"""
        axis = blade.cross(forward)
        axis = axis.normalized() if axis.length > 1e-4 else right.copy()
        turned = Quaternion(axis, blade.angle(forward) + forward.angle(toward)) @ rotation
        return (turned @ Vector((0, 1, 0))).rotation_difference(toward) @ turned
    blade_end = weapon_end.to_quaternion() @ Vector((0, 1, 0))
    planted = tipped_over(weapon_end.to_quaternion(), blade_end, down)

    if kneel:
        sword = hand_pinning.curve(list(sword_keys))

        def target(armature, progress):
            weapon = world @ bones[WEAPON_BONE].matrix
            rotation = weapon.to_quaternion()
            blade = rotation @ Vector((0, 1, 0))
            share = sword(progress)
            turned = tipped_over(rotation, blade, down)
            # (part of the way: the same turn, scaled - the blade swings forward and down, not round the back)
            rotation = Quaternion().slerp(turned @ rotation.inverted(), share) @ rotation
            place = weapon.translation.lerp(grip, share)
            return Matrix.Translation(place) @ rotation.to_matrix().to_4x4() @ hand_in_weapon
        weight = lambda progress: 1.0
    else:
        tilt = hand_pinning.curve([(0.0, lean), (0.30, 68.0), (1.0, 68.0)])
        slide = hand_pinning.curve([(0.0, 0.0), (0.30, 0.75), (1.0, 0.75)])
        axis = down.cross(forward).normalized()

        def target(armature, progress):
            angle = tilt(progress)
            rotation = Quaternion(axis, math.radians(angle - lean)) @ planted
            blade = rotation @ Vector((0, 1, 0))
            place = tip + forward * slide(progress) - blade * reach
            return Matrix.Translation(place) @ rotation.to_matrix().to_4x4() @ hand_in_weapon
        weight = hand_pinning.curve(list(fall_sword_keys))
    # (the fist free to turn round the grip, the arm reaching it with the straightest wrist: the sword turned point
    # down as the fist held it pointing up bent the wrist 150 degrees back)
    weapon_in_hand = hand_in_weapon.inverted()
    free_turn = ((weapon_in_hand.to_quaternion() @ Vector((0, 1, 0))).normalized(), weapon_in_hand.translation.copy())
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", target, weight, free_turn=free_turn)])
    scene.frame_set(last if kneel else first)
    weapon = world @ bones[WEAPON_BONE].matrix
    return {"frames": span + 1, "held": held, "grip": [round(v, 2) for v in weapon.translation],
            "tip": [round(v, 2) for v in weapon @ Vector((0.0, reach, 0.0))]}


# ========== Cuts from the saddle ==========

def spline(keys, progress):
    """A smooth curve through (progress, value, held) keys (Catmull-Rom tangents scaled to the keys' spacing; a held key
    and the ends stop the motion there): unlike sample(), the motion does not stop at every key - a strike keyed in
    three places passes through the middle one at full speed"""
    if progress <= keys[0][0]:
        return keys[0][1]
    if progress >= keys[-1][0]:
        return keys[-1][1]
    count = len(keys)

    def tangent(index):
        if index == 0 or index == count - 1 or keys[index][2]:
            return keys[index][1] * 0.0
        (t0, v0, _), (t2, v2, _) = keys[index - 1], keys[index + 1]
        return (v2 - v0) / max(t2 - t0, 1e-6)
    for index in range(count - 1):
        (t0, v0, _), (t1, v1, _) = keys[index], keys[index + 1]
        if progress <= t1:
            span = max(t1 - t0, 1e-6)
            s = (progress - t0) / span
            h00, h10 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
            h01, h11 = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
            return v0 * h00 + tangent(index) * (h10 * span) + v1 * h01 + tangent(index + 1) * (h11 * span)
    return keys[-1][1]


def saddle_keys(side="right"):
    """A wide downward sweep out over one flank of the horse, the sword in the right fist alone (the left hand keeps the
    reins), for a man standing beside the horse (0.9-1.6 m above the ground, 1-2.2 m out from its middle; the rider's
    ground is ~0.87 m below his origin). Keys (progress, channels, held):
        arm   - where the fist (the weapon bone) is from the right shoulder (meters: x right, y forward, z up); the
                rider's arm reaches ~0.5 m
        blade - which way the blade points: 40-60 degrees off the forearm's line, as a fist can bend (the fist turns
                round the grip for the straightest wrist)
        bank  - degrees the trunk leans out to the side (+ right), twist (+ the right shoulder forward: the chest
                turned to the left), lean (+ forward)
        reach - degrees the right shoulder comes forward round the chest, sink - degrees it drops
        look  - degrees the head turns (+ right)
    'right': a forehand cut, the sword raised over the right shoulder and cocked back, swept down and out past the
    right flank - the arm reaching down, the blade out level through the man - on ahead of the knee, back up.
    'left': a backhand across the body - the fist brought over the left shoulder, the trunk turned to the left, the
    back of the fist leading out over the left flank, the blade whipping after it through the man. Wind-up ~0.3 s,
    the strike ~0.2 s, follow-through, back to the riding pose by the end"""
    rest = dict(bank=0.0, twist=0.0, lean=0.0, look=0.0, reach=0.0, sink=0.0)
    # (the review of round 1: the elbows locked straight at 175 degrees through the strike - the fist ~0.45 m from
    # the shoulder, the elbow ~160; the follow-through's wrist bent 85 degrees - the blade further off the forearm;
    # the recovery carried the blade up past the crown - out to the right of it)
    # The riding pose carries the blade up behind the right shoulder from a fist at the belly: out of it the fist comes
    # forward and up before the chest and the blade stands up in front of the shoulder, and back the same way (the
    # review of round 2: the blade was turned straight through the back and the clip's blade-out pass spun it 70-80
    # degrees in a frame. Lying close behind the shoulder, it still clears it in one frame of ~22 degrees each way)
    lift = dict(arm=(-0.04, 0.34, -0.10), blade=(0.10, -0.20, 0.97))
    if side == "right":
        return [
            (0.0, dict(rest), True),
            (0.08, dict(lift, bank=-2.0, twist=-6.0, look=12.0), False),
            # the wind-up: the sword raised up the front of the right shoulder, over it, cocked back
            (0.17, dict(arm=(0.15, 0.25, 0.03), blade=(0.30, -0.30, 0.90), bank=-3.0, twist=-10.0, lean=-2.0,
                        reach=-2.0, sink=-4.0, look=25.0), False),
            (0.22, dict(arm=(0.08, -0.06, 0.40), blade=(0.25, -0.75, 0.62), bank=-6.0, twist=-22.0, lean=-4.0,
                        reach=-8.0, sink=-10.0, look=40.0), False),
            (0.29, dict(arm=(0.10, -0.08, 0.41), blade=(0.35, -0.85, 0.40), bank=-7.0, twist=-26.0, lean=-5.0,
                        reach=-10.0, sink=-12.0, look=45.0), True),
            # the strike: the fist out and down, the blade trailing, then out and down through the man
            (0.37, dict(arm=(0.40, 0.04, 0.10), blade=(0.80, -0.55, 0.12), bank=16.0, twist=-6.0, lean=2.0,
                        reach=4.0, sink=4.0, look=50.0), False),
            (0.44, dict(arm=(0.21, 0.11, -0.39), blade=(0.92, 0.25, -0.30), bank=30.0, twist=10.0, lean=6.0,
                        reach=10.0, sink=10.0, look=45.0), False),
            # the follow-through: on ahead past the knee, the point out low over the flank
            (0.53, dict(arm=(0.15, 0.27, -0.34), blade=(0.80, 0.50, -0.12), bank=30.0, twist=20.0, lean=9.0,
                        reach=14.0, sink=10.0, look=30.0), False),
            (0.60, dict(arm=(0.11, 0.27, -0.32), blade=(0.75, 0.60, -0.10), bank=26.0, twist=20.0, lean=8.0,
                        reach=12.0, sink=8.0, look=22.0), True),
            # back up into the seat, the blade upright out to the right of the crown, then back over the shoulder
            (0.76, dict(arm=(0.17, 0.28, -0.13), blade=(0.52, -0.05, 0.85), bank=8.0, twist=8.0, lean=2.0,
                        reach=4.0, sink=2.0, look=8.0), False),
            (0.83, dict(arm=(0.10, 0.25, -0.12), blade=(0.30, -0.25, 0.92), bank=2.0, twist=1.0, look=3.0), False),
            (0.92, dict(lift, bank=1.0, look=2.0), False),
            (1.0, dict(rest), True),
        ]
    # (the review of round 1: the backhand swept forward ~0.8 m over a wolf at the horse's flank - it now comes down
    # across the left flank, the trunk banked 40 degrees out over it and bent forward, the blade ~45 degrees down
    # through 0.9-1.3 m above the ground 1-1.5 m out; the wind-up chamber held further from the helmet)
    # (round 2: the fist crosses the body low before the chest with the blade upright in front of the face, never
    # behind the head, and comes back the same way)
    return [
        (0.0, dict(rest), True),
        (0.08, dict(lift, bank=-2.0, twist=-3.0, look=-10.0), False),
        (0.16, dict(arm=(0.0, 0.31, -0.11), blade=(0.0, -0.12, 0.99), bank=-3.0, twist=-4.0, lean=-1.0,
                    reach=4.0, look=-18.0), False),
        (0.20, dict(arm=(-0.30, 0.30, -0.06), blade=(-0.30, 0.02, 0.95), bank=-8.0, twist=-8.0, lean=-1.0,
                    reach=8.0, sink=-2.0, look=-30.0), False),
        # the wind-up: the fist up out at the left shoulder and over it, clear of the helmet, the blade cocked back
        (0.235, dict(arm=(-0.46, 0.12, 0.06), blade=(-0.42, -0.35, 0.84), bank=-12.0, twist=-14.0, lean=-2.0,
                     reach=10.0, sink=-4.0, look=-38.0), False),
        (0.26, dict(arm=(-0.42, -0.10, 0.18), blade=(-0.40, -0.72, 0.56), bank=-14.0, twist=-18.0, lean=-2.0,
                    reach=12.0, sink=-6.0, look=-42.0), False),
        (0.31, dict(arm=(-0.42, -0.12, 0.19), blade=(-0.50, -0.78, 0.36), bank=-16.0, twist=-20.0, lean=-3.0,
                    reach=14.0, sink=-8.0, look=-45.0), True),
        # the strike: the back of the fist leading out over the left flank, the blade whipping out, then down
        # across the flank
        (0.38, dict(arm=(-0.47, 0.10, -0.03), blade=(-0.94, -0.22, -0.26), bank=-32.0, twist=-8.0, lean=14.0,
                    reach=32.0, sink=14.0, look=-50.0), False),
        (0.46, dict(arm=(-0.40, 0.21, -0.11), blade=(-0.72, -0.02, -0.70), bank=-40.0, twist=24.0, lean=30.0,
                    reach=34.0, sink=22.0, look=-45.0), False),
        (0.53, dict(arm=(-0.34, 0.28, -0.13), blade=(-0.62, 0.22, -0.75), bank=-40.0, twist=20.0, lean=30.0,
                    reach=30.0, sink=22.0, look=-38.0), False),
        (0.58, dict(arm=(-0.27, 0.34, -0.15), blade=(-0.50, 0.42, -0.76), bank=-34.0, twist=16.0, lean=26.0,
                    reach=26.0, sink=18.0, look=-28.0), True),
        # back up into the seat: the blade lifted out over the left flank, upright before the chest, across to the
        # right and back over the right shoulder
        (0.64, dict(arm=(-0.32, 0.32, -0.12), blade=(-0.80, 0.42, -0.25), bank=-20.0, twist=8.0, lean=12.0,
                    reach=16.0, sink=8.0, look=-18.0), False),
        (0.73, dict(arm=(-0.32, 0.30, -0.06), blade=(-0.62, 0.20, 0.60), bank=-14.0, twist=6.0, lean=8.0,
                    reach=12.0, sink=5.0, look=-14.0), False),
        (0.81, dict(arm=(-0.28, 0.34, -0.12), blade=(-0.15, 0.18, 0.97), bank=-8.0, twist=2.0, lean=4.0,
                    reach=8.0, sink=2.0, look=-10.0), False),
        (0.87, dict(arm=(0.02, 0.29, -0.12), blade=(0.05, -0.12, 0.99), bank=-3.0, twist=0.0, lean=1.0,
                    reach=3.0, look=-4.0), False),
        (0.92, dict(lift, bank=-1.0, look=-2.0), False),
        (1.0, dict(rest), True),
    ]


def glaive_saddle_keys(side="right"):
    """saddle_keys for a glaive held near its middle in the right fist (the undead rider, 2026-12-14: 2.3 m, the fist at
    0.42 of it - ~1 m of shaft behind the fist): a sword's cuts drove that butt through the chest and the helm (cocked
    back over the shoulder, the butt came forward through the belly; swept level out over the flank, it went across
    through the neck). Here the butt passes outside the body all the way: out past the right knee as the riding pose
    carries it, over the rider's head in the wind-up, before his chest and face through the strike (the blade trails
    a little behind the fist), and down past the horse's shoulder on the way back.
    'right': the fist up over the right shoulder, the blade laid back over the head; then over and down and out past
    the right flank, the blade's low edge through a man 1.5-2 m out (0.9-1.6 m above the ground) at 0.38-0.55; the
    glaive swung back up along the flank into the carry.
    'left': a backhand - the fist up before the left shoulder, the blade cocked back over it, then out and down over
    the left flank, the trunk banked out and turned to reach (the right arm across the chest); back up the same way"""
    rest = dict(bank=0.0, twist=0.0, lean=0.0, look=0.0, reach=0.0, sink=0.0)
    if side == "right":
        return [
            (0.00, dict(rest), True),
            # out of the carry: the fist up before the right chest, the blade upright before the face
            (0.10, dict(arm=(0.15, 0.51, -0.11), blade=(-0.25, -0.30, 0.92), bank=-2, twist=-6, look=12), False),
            # the wind-up: the fist up over the right shoulder, the blade laid back over the helm
            (0.20, dict(arm=(0.35, 0.23, 0.26), blade=(-0.50, -0.55, 0.67),
                        bank=-4, twist=-16, lean=-3, reach=-6, sink=-8, look=28), False),
            (0.29, dict(arm=(0.39, 0.14, 0.30), blade=(-0.42, -0.72, 0.55),
                        bank=-5, twist=-22, lean=-4, reach=-8, sink=-10, look=35), True),
            # the strike: over and out past the right flank, the blade trailing a little behind the fist (the butt
            # passes before the face), down through the man
            (0.35, dict(arm=(0.40, 0.30, 0.29), blade=(0.30, -0.60, 0.74),
                        bank=8, twist=-10, reach=-2, sink=-4, look=45), False),
            (0.40, dict(arm=(0.43, 0.34, 0.13), blade=(0.86, -0.45, 0.22),
                        bank=18, lean=3, reach=4, sink=4, look=50), False),
            (0.46, dict(arm=(0.43, 0.32, -0.10), blade=(0.86, -0.22, -0.46),
                        bank=27, twist=8, lean=5, reach=8, sink=8, look=45), False),
            (0.53, dict(arm=(0.37, 0.31, -0.20), blade=(0.50, -0.25, -0.83),
                        bank=27, twist=10, lean=5, reach=8, sink=8, look=35), False),
            # the follow-through held low by the flank; back up the same way out over the flank, the blade upright out
            # to the right of the helm, then before the face into the carry
            (0.58, dict(arm=(0.35, 0.33, -0.21), blade=(0.40, -0.26, -0.88),
                        bank=22, twist=8, lean=4, reach=6, sink=6, look=25), True),
            (0.68, dict(arm=(0.44, 0.33, -0.08), blade=(0.86, -0.22, -0.46),
                        bank=18, twist=6, lean=3, reach=6, sink=6, look=18), False),
            (0.76, dict(arm=(0.43, 0.32, 0.12), blade=(0.86, -0.45, 0.22),
                        bank=12, twist=2, lean=2, reach=3, sink=3, look=12), False),
            (0.83, dict(arm=(0.36, 0.29, 0.24), blade=(0.30, -0.60, 0.74), bank=5, twist=-4, look=6), False),
            (0.89, dict(arm=(0.18, 0.54, 0.02), blade=(-0.20, -0.15, 0.97), bank=2, twist=-1, look=3), False),
            (0.945, dict(arm=(-0.07, 0.46, -0.26), blade=(-0.64, -0.13, 0.76), bank=1, look=1), False),
            (1.00, dict(rest), True),
        ]
    return [
        (0.00, dict(rest), True),
        # out of the carry: the fist up before the left shoulder, the blade cocked back over it
        (0.10, dict(arm=(-0.22, 0.42, -0.12), blade=(-0.55, -0.45, 0.70), bank=-2, twist=6, reach=4, look=-10), False),
        (0.20, dict(arm=(-0.34, 0.36, 0.18), blade=(-0.50, -0.74, 0.45),
                    bank=-7, twist=18, lean=-4, reach=12, sink=-4, look=-25), False),
        (0.29, dict(arm=(-0.38, 0.32, 0.25), blade=(-0.42, -0.84, 0.34),
                    bank=-10, twist=24, lean=-6, reach=16, sink=-8, look=-32), True),
        # the strike: the trunk banked out and turned to reach, the blade out over the left flank and down through the
        # man (the butt passes before the face)
        (0.36, dict(arm=(-0.46, 0.32, 0.04), blade=(-0.88, -0.42, 0.20),
                    bank=-18, twist=30, lean=2, reach=22, sink=6, look=-45), False),
        (0.42, dict(arm=(-0.52, 0.30, -0.12), blade=(-0.94, -0.25, -0.22),
                    bank=-34, twist=38, lean=5, reach=28, sink=12, look=-50), False),
        (0.48, dict(arm=(-0.50, 0.30, -0.20), blade=(-0.88, -0.15, -0.45),
                    bank=-36, twist=38, lean=6, reach=28, sink=14, look=-45), False),
        (0.55, dict(arm=(-0.46, 0.32, -0.26), blade=(-0.72, -0.15, -0.68),
                    bank=-33, twist=35, lean=6, reach=25, sink=12, look=-35), False),
        # the follow-through held; back up the same way into the carry
        (0.61, dict(arm=(-0.42, 0.33, -0.26), blade=(-0.62, -0.18, -0.76),
                    bank=-27, twist=31, lean=5, reach=21, sink=10, look=-28), True),
        (0.71, dict(arm=(-0.42, 0.36, -0.16), blade=(-0.93, -0.34, -0.15),
                    bank=-19, twist=24, lean=3, reach=14, sink=6, look=-20), False),
        (0.81, dict(arm=(-0.34, 0.40, -0.08), blade=(-0.75, -0.30, 0.59),
                    bank=-10, twist=12, lean=1, reach=8, sink=2, look=-12), False),
        (0.90, dict(arm=(-0.22, 0.37, -0.25), blade=(-0.77, -0.24, 0.59), bank=-3, twist=3, reach=2, look=-4), False),
        (1.00, dict(rest), True),
    ]


# How the trunk's bend is shared down the spine (the lowest bone takes the most: the rider bends from the waist)
SADDLE_TRUNK_SHARES = (0.45, 0.33, 0.22)


def saddle_cut(armature, action, side="right", level=0.5, reins=0.7, carry=None, trunk=None, blade_reach=1.44,
               arm_scale=1.0, weapon_type="sword"):
    """A cut from the saddle keyed over the riding pose (saddle_keys): the legs and the hips stay exactly as the riding
    clip seats them (the engine pins the rider to the saddle), the trunk bends out over the flank, the sword hand is
    pinned on its path with the fist free to turn round the grip, the left hand kept on the reins. 'level': the share
    of the trunk's bank the neck takes back (the eyes kept nearer level); 'reins': how much of the left hand stays
    on the reins (the rest goes with the trunk: held whole, its wrist bent 86 degrees as the trunk banked away);
    'carry': which way the blade points (x right, y forward, z up) in the riding pose as the game plays it, if the
    finishing turns it there - the cut starts and ends on it (the review of round 2: the riding clip's own blade lies
    across the back and the finishing turns it out by 50 degrees; started and ended on the clip's own, the cut's
    first and last frames were turned out in one frame - the blade snapped 80 degrees).
    Other rigs (the undead rider's Meshy rig, 2026-12-14): 'trunk' - the three spine bones that share the bend, lowest
    first (by default the rig's own: Spine_Low, or a Meshy rig's Spine02, then Spine and Chest); 'blade_reach' -
    meters from the fist to the blade's point, only for the measures; 'arm_scale' - the keyed fist offsets from the
    shoulder scaled to a longer or shorter arm; 'weapon_type' - "sword" (saddle_keys) or "glaive"
    (glaive_saddle_keys: the long shaft behind the fist kept out of the body)"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    bones = armature.pose.bones
    world = armature.matrix_world
    right, forward, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    keys = glaive_saddle_keys(side) if weapon_type == "glaive" else saddle_keys(side)
    if trunk is None:
        trunk = tuple(name for name in ("Spine_Low", "Spine02") if name in bones)[:1] + TRUNK[1:]
    if arm_scale != 1.0:
        keys = [(progress, dict(values, arm=tuple(v * arm_scale for v in values["arm"])) if "arm" in values else values,
                 held) for progress, values, held in keys]

    # the riding pose: the fist and blade, the left hand on the reins (every frame)
    scene.frame_set(first)
    weapon0 = world @ bones[WEAPON_BONE].matrix
    hand_in_weapon = weapon0.inverted() @ (world @ bones["Hand_R"].matrix)
    arm0 = weapon0.translation - (world @ bones["UpperArm_R"].matrix).translation
    blade0 = (weapon0.to_quaternion() @ Vector((0, 1, 0))).normalized()
    held0 = weapon0.to_quaternion()
    if carry is not None:
        held0 = blade0.rotation_difference(Vector(carry).normalized()) @ held0
        blade0 = Vector(carry).normalized()
    reins_at = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        reins_at[frame] = (world @ bones["Hand_L"].matrix).copy()

    def curve(name, default):
        found = []
        for progress, values, held in keys:
            value = values.get(name, default)
            found.append((progress, Vector(value) if isinstance(default, Vector) else float(value), held))
        return found
    arms = curve("arm", arm0)
    blades = curve("blade", blade0)
    scalars = {name: curve(name, 0.0) for name in ("bank", "twist", "lean", "look", "reach", "sink")}

    def turned(name, quaternion, frame):
        bone = bones[name]
        head = bone.matrix.translation.copy()
        matrix = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
        key_pose_bones(armature, {name: matrix}, frame)

    # 1. the trunk over the seated hips, the right shoulder, the head turned to the cut and kept nearer level
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        bank, twist, lean, look, reach, sink = (math.radians(spline(scalars[name], progress))
                                                for name in ("bank", "twist", "lean", "look", "reach", "sink"))
        for name, share in zip(trunk, SADDLE_TRUNK_SHARES):
            turned(name, Quaternion(up, twist * share) @ Quaternion(forward, bank * share)
                   @ Quaternion(right, -lean * share), frame)
        turned("Shoulder_R", Quaternion(up, reach) @ Quaternion(forward, sink), frame)
        for name in ("Neck", "Head"):
            turned(name, Quaternion(up, -look * 0.5) @ Quaternion(forward, -bank * level * 0.5), frame)

    # 2. the sword hand on its path from the shoulder (the blade's turn the least from the riding pose's, the fist
    # free round the grip)
    def target(armature, progress):
        shoulder = (world @ bones["UpperArm_R"].matrix).translation
        grip = shoulder + spline(arms, progress)
        blade = spline(blades, progress).normalized()
        turn = blade0.rotation_difference(blade) @ held0
        return Matrix.Translation(grip) @ turn.to_matrix().to_4x4() @ hand_in_weapon
    weapon_in_hand = hand_in_weapon.inverted()
    free_turn = ((weapon_in_hand.to_quaternion() @ Vector((0, 1, 0))).normalized(), weapon_in_hand.translation.copy())
    turning = hand_pinning.HandPin("_R", target, free_turn=free_turn)
    turns = {"previous": None}

    def fade(progress):
        # (the review of round 2: the pin's weight eased out over the last 12% while the fist's turn round the grip
        # stayed whole - the clip's own grip came back at once and the blade spun 80 degrees in the last frame. The pin
        # stays whole now (its target is the riding pose's fist at both ends) and the turn round the grip eases in and
        # out instead: a roll round the blade, which never swings it)
        return smooth(min(1.0, progress / 0.15)) * smooth(min(1.0, (1.0 - progress) / 0.3))

    def rolled(armature, progress):
        wanted = target(armature, progress)
        _, degrees = hand_pinning.turn_for_straight_wrist(armature, turning, wanted, turns["previous"])
        turns["previous"] = degrees
        axis = (wanted.to_quaternion() @ free_turn[0]).normalized()
        point = wanted @ free_turn[1]
        turn = Matrix.Rotation(math.radians(degrees * fade(progress)), 4, axis)
        return Matrix.Translation(point) @ turn @ Matrix.Translation(-point) @ wanted

    def on_reins(armature, progress):
        return reins_at[first + int(round(progress * span))]
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", rolled),
                                              hand_pinning.HandPin("_L", on_reins, weight=lambda progress: reins)])

    # the measures: where the blade is through the cut
    path = []
    for frame in range(first, last + 1, 2):
        scene.frame_set(frame)
        weapon = world @ bones[WEAPON_BONE].matrix
        # (along the bone's own axis, unscaled: the Meshy rig's weapon bone carries a scale)
        tip = weapon.translation + (weapon.to_quaternion() @ Vector((0.0, blade_reach, 0.0)))
        path.append((round((frame - first) / span, 2), [round(v, 2) for v in weapon.translation], [round(v, 2) for v in tip]))
    return {"side": side, "frames": span + 1, "blade": path}


def mirror_blade(armature, action, source, bone=WEAPON_BONE):
    """A two-handed cut mirrored from another (clip_finish.mirror) holds the blade as the mirrored left fist turns it -
    pointing down and back (the warden's mirrored sweep, 2026-12-13): the weapon hand pinned each frame so the blade
    is where the source's blade is, mirrored across the body's middle (its edge flipped; the blade is symmetric)"""
    scene = bpy.context.scene
    world = armature.matrix_world
    flip = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
    reference = bpy.data.actions[source]
    first, last = (int(f) for f in reference.frame_range)
    armature.animation_data.action = reference
    scene.frame_set(first)
    bones = armature.pose.bones
    hand_in_weapon = (world @ bones[bone].matrix).inverted() @ (world @ bones["Hand_R"].matrix)
    blades = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        local = world.inverted() @ (world @ bones[bone].matrix)
        blades.append(world @ flip @ local @ flip)
    span = max(len(blades) - 1, 1)

    def target(armature, progress):
        at = progress * span
        low = min(int(at), span)
        high = min(low + 1, span)
        share = at - low
        a, b = blades[low], blades[high]
        turn = a.to_quaternion().slerp(b.to_quaternion(), share)
        matrix = Matrix.Translation(a.translation.lerp(b.translation, share)) @ turn.to_matrix().to_4x4()
        return matrix @ hand_in_weapon
    # (the fist free to turn round the grip: held as the source's right fist holds it, the mirrored arm bent the wrist
    # 159 degrees)
    weapon_in_hand = hand_in_weapon.inverted()
    free_turn = ((weapon_in_hand.to_quaternion() @ Vector((0, 1, 0))).normalized(), weapon_in_hand.translation.copy())
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", target, free_turn=free_turn)])
    return {"source": source, "frames": len(blades)}


# ========== Thrown from the saddle: the mount falls dead under its rider ==========

def _seat_drop_at(seat_drop, seconds):
    """Meters the seat has sunk 'seconds' into the mount's death (linear between the measured (seconds, meters) keys,
    held after the last)"""
    if seconds <= seat_drop[0][0]:
        return seat_drop[0][1]
    for (t0, v0), (t1, v1) in zip(seat_drop, seat_drop[1:]):
        if seconds <= t1:
            return v0 + (v1 - v0) * (seconds - t0) / max(t1 - t0, 1e-6)
    return seat_drop[-1][1]


def saddle_fall(armature, action, seat_drop, seat_height=0.87, source="Death", side="left", aside=1.95, ahead=0.15, heading=-30.0,
                release=0.42, land=0.72, rest=1.3, release_height=1.03, release_fall_speed=1.6, gravity=9.81,
                blade_reach=1.33, butt_reach=0.97, grip_floor=0.07, arm_turn_most=16.0, release_aside=0.5,
                haft_floor=0.0):
    """A rider thrown from the saddle as the mount falls dead under him, keyed over the riding pose (the action is the
    riding clip over the fall's length) into the lying pose that ends the on-foot 'source' death.

    The engine keeps the rider's origin pinned at the seat while the mount dies under him; the seat sinks with the
    mount's back ('seat_drop': (seconds, meters) keys, measured from the mount's own death clip), and at the clip's end
    the rider stays where the clip put him. So the clip carries the whole body in the hips: they ride the seat for a
    moment as the mount buckles, are pitched off over its 'side' flank as it goes down (the trunk whipped forward, then
    rolling over that side), fall free from 'release' s (at 'release_height' m over the ground, already falling at
    'release_fall_speed' m/s; then 'gravity'), strike the ground at 'land' s - hips at the height the source death lays
    them - and settle by 'rest' s, lying on the back 'aside' m out to that side of the seat and 'ahead' m forward of it,
    the head 'heading' degrees round from where the source death lays it (- turns it away from the mount). Every
    height is keyed against the seat's own at that moment, so he meets the ground wherever the mount's back is.
    The weapon stays in the right fist and is laid flat beside him ('blade_reach' / 'butt_reach': m from the fist to
    the point and to the butt; the fist at least 'grip_floor' m over the ground, the haft's ends 'haft_floor' m, the haft
    turned round the fist out of his trunk and legs); the left hand lets go of the reins. 'release_aside': m out to the
    side by the release (more off the right flank, where the falling mount's belly and legs roll toward him)."""
    scene = bpy.context.scene
    fps = scene.render.fps
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    up = Vector((0.0, 0.0, 1.0))
    right = world @ armature.data.bones["Thigh_R"].head_local - world @ armature.data.bones["Thigh_L"].head_local
    right.z = 0.0
    right.normalize()
    forward = up.cross(right)
    out = -right if side == "left" else right
    roll_sign = -1.0 if side == "left" else 1.0
    names = [b.name for b in bones]
    for bone in bones:
        bone.rotation_mode = "QUATERNION"

    # 1. the riding pose (every frame of the riding clip) and the lying pose (the source death's last frame)
    riding = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        riding[frame] = {name: (bones[name].rotation_quaternion.copy(), bones[name].location.copy()) for name in names}
    scene.frame_set(first)
    hips_start = (world @ bones["Hips"].matrix).copy()
    reference = bpy.data.actions[source]
    armature.animation_data.action = reference
    scene.frame_set(int(reference.frame_range[1]))
    lying = {name: (bones[name].rotation_quaternion.copy(), bones[name].location.copy()) for name in names}
    hips_lying = (world @ bones["Hips"].matrix).copy()
    head_lying = (world @ bones["Head"].head) - hips_lying.translation
    armature.animation_data.action = action
    scene.frame_set(first)

    # the hips' turn: riding -> rolled over the side -> lying (the lying turned round so the head points 'heading'
    # degrees from where the source death has it)
    q_start = hips_start.to_quaternion()
    q_rolled = Quaternion(forward, roll_sign * math.radians(70.0)) @ q_start
    q_end = Quaternion(up, math.radians(heading) * (1.0 if side == "left" else -1.0)) @ hips_lying.to_quaternion()
    # heights over the ground: the rider's origin is 'seat_height' m over the mount's feet, and sinks with the seat
    ground_hips = hips_lying.translation.z  # (the source death lays its hips this high over its feet)
    rise0 = seat_height + hips_start.translation.z  # the riding hips over the ground
    seconds_of = lambda frame: (frame - first) / fps
    ground_at = lambda t: _seat_drop_at(seat_drop, t) - seat_height  # the ground in the clip's own space

    def hips_over_ground(t):
        if t <= release:
            # riding the buckling back for a moment, then lifted off it as it rolls away under him
            # (a key past the release, on the free fall's line, so the fall goes on at the speed it leaves with)
            past = release + 0.1
            return spline([(0.0, rise0, True), (0.12, rise0 - 0.09, False), (0.25, rise0 - 0.25, False),
                           (release, release_height, False),
                           (past, release_height - release_fall_speed * 0.1 - 0.5 * gravity * 0.01, False)], t)
        if t <= land:
            dt = t - release
            return max(ground_hips, release_height - release_fall_speed * dt - 0.5 * gravity * dt * dt)
        # the strike: the body squashed a few centimeters, a small rebound of the trunk, settled
        bounce = [(land, 0.0, True), (land + 0.06, -0.03, False), (land + 0.16, 0.035, False), (rest, 0.0, True)]
        return ground_hips + spline(bounce, t)

    # the hips' way out over the side (meters out from the seat) and forward
    # (he goes down with the mount's back for a moment, slides off it, and skids and rolls out after the strike)
    # ('release_aside': m out by the release - off the right flank, the side the mount's belly and legs roll toward,
    # he must be pushed out sooner to clear them)
    early = release_aside / 0.5
    aside_keys = [(0.0, 0.0, True), (0.12, 0.05 * early, False), (0.25, 0.2 * early, False), (release, release_aside, False),
                  (land, aside - 0.55, False), (land + 0.18, aside - 0.2, False), (rest, aside, True)]
    ahead_keys = [(0.0, 0.0, True), (release, ahead * 0.4, False), (land, ahead * 0.9, False), (rest, ahead, True)]
    # the turn: seated, tipped over the side by the release, turning to lie on the back as he falls, landed
    turn_keys = [(0.0, 0.0, True), (0.12, 0.05, False), (release, 0.6, False), (land, 1.4, False), (rest, 2.0, True)]

    # the limbs from the riding pose into the lying one (each part at its own pace: the trunk first, the head last)
    group_keys = {
        "trunk": [(0.0, 0.0, True), (0.12, 0.0, False), (release, 0.3, False), (land, 0.8, False), (rest, 1.0, True)],
        # (the legs keep the saddle's straddle until he is off the mount's back: drawn together sooner, the right foot
        # went into the rolling horse's flank)
        "legs":  [(0.0, 0.0, True), (release, 0.0, True), (land, 0.7, False), (rest, 1.0, True)],
        "arms":  [(0.0, 0.0, True), (0.15, 0.0, False), (release, 0.3, False), (land, 0.75, False), (rest + 0.1, 1.0, True)],
        "head":  [(0.0, 0.0, True), (0.15, 0.0, False), (release, 0.25, False), (land, 0.7, False), (rest + 0.15, 1.0, True)],
    }

    def group_of(name):
        if name.startswith(("Thigh", "Shin", "Foot", "LeftToe", "RightToe")):
            return "legs"
        if name.startswith(("Shoulder", "UpperArm", "LowerArm", "Hand", "Weapon", "Shield")):
            return "arms"
        if name.startswith(("Neck", "Head", "head")):
            return "head"
        return "trunk"

    # the overlays (degrees, over the seconds): the trunk whipped forward as the mount buckles, the free arm thrown
    # out to the falling side, the weapon arm out of the body's way, the knees drawn up in the air, the head tucked and
    # knocked back on the strike
    whip = [(0.0, 0.0, True), (0.08, 0.0, False), (0.25, 22.0, False), (release, 8.0, False), (land, 0.0, False), (rest, 0.0, True)]
    fling = [(0.0, 0.0, True), (0.2, 0.0, False), (release, 55.0, False), (land - 0.1, 70.0, False), (land + 0.1, 20.0, False),
             (rest + 0.1, 0.0, True)]
    guard = [(0.0, 0.0, True), (0.2, 0.0, False), (release, 30.0, False), (land, 20.0, False), (rest, 0.0, True)]
    tuck = [(0.0, 0.0, True), (release, 0.0, True), (release + 0.12, 30.0, False), (land - 0.05, 25.0, False), (rest, 0.0, True)]
    nod = [(0.0, 0.0, True), (0.25, 0.0, False), (release, 18.0, False), (land - 0.02, 15.0, False), (land + 0.05, -12.0, False),
           (land + 0.25, 4.0, False), (rest + 0.15, 0.0, True)]
    # (the far leg swung up and over the saddle as the mount's flank rises under it: hanging on, it went into the
    # rolling horse's flank at 0.17-0.33 s)
    over = [(0.0, 0.0, True), (0.06, 0.0, False), (0.22, 55.0, False), (release, 70.0, False), (land, 20.0, False), (rest, 0.0, True)]
    trunk_bones = [name for name in ("Spine_Low", "Spine02", "Spine", "Chest") if name in bones]

    def turn_bone(name, quaternion):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        turned = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        bones[name].matrix = to_armature @ turned
        bpy.context.view_layer.update()

    body_turns = {}
    for frame in range(first, last + 1):
        t = seconds_of(frame)
        scene.frame_set(frame)
        # the limbs: slerped from the riding pose (this frame of it) to the lying one
        for name in names:
            if name == "Hips":
                continue
            share = min(1.0, max(0.0, spline(group_keys[group_of(name)], t)))
            q0, l0 = riding[frame][name]
            q1, l1 = lying[name]
            bones[name].rotation_quaternion = q0.slerp(q1, share)
            bones[name].location = l0.lerp(l1, share)
        # the hips: on their way, turned along riding -> rolled -> lying
        u = spline(turn_keys, t)
        if u <= 1.0:
            turn = q_start.slerp(q_rolled, max(0.0, u))
        else:
            turn = q_rolled.slerp(q_end, min(1.0, u - 1.0))
        start_ground = Vector((hips_start.translation.x, hips_start.translation.y, 0.0))
        place = (start_ground + out * spline(aside_keys, t) + forward * spline(ahead_keys, t)
                 + up * (ground_at(t) + hips_over_ground(t)))
        bones["Hips"].matrix = to_armature @ (Matrix.Translation(place) @ turn.to_matrix().to_4x4())
        bpy.context.view_layer.update()
        # the overlays, about the body's own axes as the hips have turned it
        body = turn @ q_start.inverted()
        body_turns[frame] = body
        b_right, b_forward, b_up = body @ right, body @ forward, body @ up
        lean = math.radians(spline(whip, t))
        for name in trunk_bones:
            turn_bone(name, Quaternion(b_right, -lean / len(trunk_bones)))
        free, held = ("UpperArm_L", "UpperArm_R")
        out_axis = b_forward * (1.0 if side == "left" else -1.0)
        if free in bones:
            turn_bone(free, Quaternion(out_axis, -math.radians(spline(fling, t))))
        if held in bones:
            turn_bone(held, Quaternion(out_axis, -math.radians(spline(guard, t))))
        far = "Thigh_R" if side == "left" else "Thigh_L"
        if far in bones:
            turn_bone(far, Quaternion(b_forward, roll_sign * math.radians(spline(over, t))))
        for thigh, shin in (("Thigh_L", "Shin_L"), ("Thigh_R", "Shin_R")):
            bend = math.radians(spline(tuck, t))
            if thigh in bones:
                turn_bone(thigh, Quaternion(b_right, bend * 0.6))
            if shin in bones:
                turn_bone(shin, Quaternion(b_right, -bend))
        for name in ("Neck", "Head"):
            if name in bones:
                turn_bone(name, Quaternion(b_right, -math.radians(spline(nod, t)) * 0.5))
        for name in names:
            bones[name].keyframe_insert("rotation_quaternion", frame=frame)
            bones[name].keyframe_insert("location", frame=frame)

    # 2. nothing under the ground: where the turning body would dip a shoulder or a knee in (the strike, mid-roll),
    # the hips are lifted so its lowest bone rests on it (no lower than the source death's own lying pose sinks)
    body_bones = [name for name in names if name != WEAPON_BONE]

    def lowest_over_ground(frame):
        scene.frame_set(frame)
        return min((world @ bones[name].head).z for name in body_bones) - ground_at(seconds_of(frame))
    allowed = lowest_over_ground(last)
    lifts = [max(0.0, allowed - lowest_over_ground(frame)) for frame in range(first, last + 1)]
    # (held over the frames around a dip and smoothed: the body eases onto the ground, never pops up)
    held_lifts = [max(lifts[max(0, i - 2):i + 3]) for i in range(len(lifts))]
    smoothed = [sum(held_lifts[min(max(i + k, 0), len(lifts) - 1)] * w for k, w in ((-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1))) / 9.0
                for i in range(len(lifts))]
    for frame, lift in zip(range(first, last + 1), smoothed):
        if lift > 1e-4:
            scene.frame_set(frame)
            hips = world @ bones["Hips"].matrix
            bones["Hips"].matrix = to_armature @ (Matrix.Translation(up * lift) @ hips)
            bpy.context.view_layer.update()
            bones["Hips"].keyframe_insert("location", frame=frame)
            bones["Hips"].keyframe_insert("rotation_quaternion", frame=frame)

    # 3. the weapon in the right fist: carried as the riding pose carries it (turning with the body as it goes over),
    # its long haft eased down level from the release to the strike and laid flat on the ground beside him (the slerped arm alone drove the glaive's point 0.38 m into the
    # ground, and stood it across the mount's flank as he went over), the fist free to turn round the grip
    scene.frame_set(first)
    weapon0 = world @ bones[WEAPON_BONE].matrix
    hand_in_weapon = weapon0.inverted() @ (world @ bones["Hand_R"].matrix)
    blade0 = (weapon0.to_quaternion() @ Vector((0, 1, 0))).normalized()
    held0 = weapon0.to_quaternion()
    # (laid along the line the lying pose's own arm holds it, made level: laid toward his head, the outstretched arm
    # bent the wrist 112 degrees)
    scene.frame_set(last)
    flat = (world @ bones[WEAPON_BONE].matrix).to_quaternion() @ Vector((0.0, 1.0, 0.0))
    flat.z = 0.0
    flat.normalize()
    scene.frame_set(first)

    def laid(t):
        return smooth(min(1.0, max(0.0, (t - (release - 0.1)) / (land + 0.2 - (release - 0.1)))))

    # (until the release the fist keeps the riding pose's hold in the chest's own space: the wrist as the riding clip
    # bends it, whatever the trunk does - carried in the hips' space the whipped trunk bent it 106-112 degrees)
    chest = "Chest" if "Chest" in bones else trunk_bones[-1]
    weapon_in_chest = (world @ bones[chest].matrix).inverted() @ weapon0

    def carried_weapon(t):
        carried = (world @ bones[chest].matrix) @ weapon_in_chest
        grip = (world @ bones[WEAPON_BONE].matrix).translation.copy()
        grip.z = max(grip.z, ground_at(t) + grip_floor)
        share = laid(t)
        place = carried.translation.lerp(grip, share)
        place.z = max(place.z, ground_at(t) + grip_floor)
        # (only the haft's line is eased - the fist turns round the grip freely: a slerp of the whole turn rolled the
        # fist over and popped the forearm 57 degrees)
        held = carried.to_quaternion()
        line = (held @ Vector((0.0, 1.0, 0.0))).normalized()
        turn = Quaternion().slerp(line.rotation_difference(flat), share) @ held
        return place, turn

    # (the haft kept out of his own body: off the right flank the butt hanging by his right leg went through the thigh
    # and shin as he tipped over (0.17-0.42 s), and the laid glaive's point lay across his right shin (left fall,
    # 0.9-1.0 s) - per frame the smallest turn of the haft round the fist, about one of the body's axes, that clears the
    # trunk and the legs; held over the frames around it and smoothed, so it eases in and out)
    body_parts = [(name, radius) for name, radius in (("Hips", 0.14), ("Spine02", 0.15), ("Spine", 0.15), ("Chest", 0.15),
                  ("Thigh_L", 0.1), ("Thigh_R", 0.1), ("Shin_L", 0.08), ("Shin_R", 0.08)) if name in bones]
    haft = [k * 0.05 for k in range(int(-butt_reach / 0.05), int(blade_reach / 0.05) + 1) if abs(k * 0.05) >= 0.3]

    def segment_gap(p, a, b):
        ab = b - a
        share = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        return (a + ab * share - p).length

    def haft_hits(place, turn):
        line = turn @ Vector((0.0, 1.0, 0.0))
        parts = [(world @ bones[name].head, world @ bones[name].tail, radius) for name, radius in body_parts]
        return sum(1 for d in haft for a, b, radius in parts if segment_gap(place + line * d, a, b) < radius)
    # (one axis of the body for the whole fall - the one that clears every frame with the least turning - so the
    # haft never swaps the way it leans; the angle held two frames either side and blurred)
    local_axes = (right, -right, forward, -forward)
    needs = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        place, turn = carried_weapon(seconds_of(frame))
        if haft_hits(place, turn) == 0:
            continue
        angles = []
        for local in local_axes:
            axis = body_turns[frame] @ local
            angles.append(next((math.radians(d) for d in range(5, 95, 5)
                                if haft_hits(place, Quaternion(axis, math.radians(d)) @ turn) == 0), math.radians(120.0)))
        needs[frame] = angles
    tilt_axis = right
    tilts = [0.0] * (span + 1)
    if needs:
        best = min(range(len(local_axes)), key=lambda k: (max(a[k] for a in needs.values()), sum(a[k] for a in needs.values())))
        tilt_axis = local_axes[best]
        raw = [needs[frame][best] if frame in needs else 0.0 for frame in range(first, last + 1)]
        held_tilts = [max(raw[max(0, i - 2):i + 3]) for i in range(len(raw))]
        tilts = [sum(held_tilts[min(max(i + k, 0), len(raw) - 1)] * w for k, w in ((-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1))) / 9.0
                 for i in range(len(raw))]
    scene.frame_set(first)

    def weapon_target(armature, progress):
        t = progress * span / fps
        place, turn = carried_weapon(t)
        index = min(max(int(round(progress * span)), 0), span)
        if tilts[index] > 1e-4:
            axis = (body_turns[first + index] @ tilt_axis).normalized()
            turn = Quaternion(axis, tilts[index]) @ turn
        # (neither end of the haft under the ground: thrown off the right flank he rolls onto his weapon side, and the
        # carried glaive's point went 0.25 m into the ground at 0.5-0.75 s - its line tipped up round the fist just
        # enough to keep both ends on it; 'haft_floor' m over it where the arm, turned no faster than 'arm_turn_most',
        # lags its target as he rolls - off the right flank it lagged 0.11 m into the ground at 0.6-0.7 s)
        line = (turn @ Vector((0.0, 1.0, 0.0))).normalized()
        floor = ground_at(t) + haft_floor
        lowest_z = (floor - place.z) / blade_reach  # the point's end on the ground
        highest_z = (place.z - floor) / butt_reach  # the butt's end on the ground
        if lowest_z <= highest_z and not lowest_z <= line.z <= highest_z:
            level = Vector((line.x, line.y, 0.0))
            if level.length < 1e-6:
                level = flat.copy()
            level.normalize()
            z = min(max(line.z, lowest_z), highest_z)
            z = min(max(z, -1.0), 1.0)
            kept = (level * math.sqrt(max(0.0, 1.0 - z * z)) + Vector((0.0, 0.0, z))).normalized()
            turn = line.rotation_difference(kept) @ turn
        return Matrix.Translation(place) @ turn.to_matrix().to_4x4() @ hand_in_weapon
    weapon_in_hand = hand_in_weapon.inverted()
    free_turn = ((weapon_in_hand.to_quaternion() @ Vector((0, 1, 0))).normalized(), weapon_in_hand.translation.copy())
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_R", weapon_target, free_turn=free_turn)])
    # (the arms flung about in the fall: no arm bone turned more than a fast swing does in a frame - the weapon arm
    # swung 29 degrees in one as the haft was laid down)
    hand_pinning.smooth_jerks(armature, [action], arm_turn_most)

    lowest = [round(lowest_over_ground(frame), 3) for frame in range(first, last + 1)]
    weapon_low = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        weapon = world @ bones[WEAPON_BONE].matrix
        axis = weapon.to_quaternion() @ Vector((0.0, 1.0, 0.0))
        ends = (weapon.translation + axis * blade_reach, weapon.translation - axis * butt_reach)
        weapon_low.append(round(min(end.z for end in ends) - ground_at(seconds_of(frame)), 3))
    scene.frame_set(last)
    hips_end = world @ bones["Hips"].head
    end = seconds_of(last)
    return {"frames": span + 1, "seconds": round(span / fps, 3),
            "end_hips_aside": round((hips_end - hips_start.translation).dot(out), 3),
            "end_hips_ahead": round((hips_end - hips_start.translation).dot(forward), 3),
            "end_hips_below_seat_in_clip": round(hips_start.translation.z - hips_end.z, 3),
            "end_hips_below_riding_hips_world": round(rise0 - (hips_end.z - ground_at(end)), 3),
            "end_hips_over_ground": round(hips_end.z - ground_at(end), 3),
            "lowest_bone_over_ground": lowest[::4], "lowest_at_end": lowest[-1], "lifted_most": round(max(lifts), 3),
            "weapon_ends_over_ground": weapon_low[::4],
            "haft_tilt_most_deg": round(math.degrees(max(tilts)), 1), "haft_tilt_frames": sum(1 for v in tilts if v > 1e-4)}


# ========== The wrist chain (the tether): cast with the left hand, the sword kept in the right ==========

def tether_keys(part="throw"):
    """The keys of the chain's two clips, over the clip's progress:
    body    - keyed_blow's keys (the trunk, the hips, the feet, the sword fist on its path)
    hips    - degrees the whole body pitches forward from the hips (the trunk's lean comes on top of it)
    arm     - meters the left wrist is from the left shoulder (x right, y forward, z up); the hand is in line with the
              arm (the fingers along the shoulder-to-wrist line: a straight wrist)
    elbow   - which way the elbow points from the shoulder-to-wrist line (turned from key to key, never through the
              line; on the haft it points back): the hand turns as the forearm carries it, no twist at the wrist
    roll    - degrees the free forearm turns over (the hand whole with it, the upper arm a little): the palm's way
    haft    - how much the left fist is on the haft as the Idle holds it (1: in guard, 0: on the 'arm' path)
    reach   - degrees the left shoulder comes forward (protracted: the arm's reach)
    open    - how far the left fingers open from the fist (0..1): the chain let go
    toes    - degrees the feet point (toes down) while they are off the ground
    look    - the share of the body's forward pitch the neck and the head take back (the eyes kept on the foe)"""
    if part == "throw":
        # ~0.67 s on the upper body: the left fist leaves the haft, drawn back by the left hip (the trunk coiled, the left
        # shoulder back), lashes forward and up to chest height (the chain leaves the open hand ~0.2-0.27 s in), follows through
        # and comes back onto the haft; the sword stays up in the right fist, drawn a little back out of the arm's way
        body = [
            (0.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, lean=0.0, drop=0.0)),
            (0.18, dict(grip=(0.19, 0.40, 1.12), pitch=4.0, twist=16.0, lean=-2.0, drop=0.03)),
            (0.40, dict(grip=(0.22, 0.40, 1.10), pitch=0.0, twist=-20.0, lean=9.0, drop=0.04)),
            (0.55, dict(grip=(0.22, 0.40, 1.10), pitch=0.0, twist=-18.0, lean=8.0, drop=0.04)),
            (1.0, dict(grip=IDLE_GRIP, pitch=0.0, tilt=0.0, twist=0.0, lean=0.0, drop=0.0)),
        ]
        # (a lash from the hip, not over the head: up by the ear the upper arm swung ~150 degrees in three frames
        # and, straight from the haft, the wrist passed by the shoulder - the arm folded flat and the elbow flipped)
        left = [
            (0.0, dict(haft=1.0, arm=(0.30, 0.05, -0.30), elbow=(0.0, -1.0, 0.0), reach=0.0, open=0.0, roll=0.0)),
            (0.18, dict(haft=0.0, arm=(-0.18, -0.20, -0.34), elbow=(-0.22, -0.89, 0.4), reach=-6.0, open=0.0)),
            (0.30, dict(open=0.0)),
            (0.40, dict(arm=(0.10, 0.42, 0.08), elbow=(-0.6, -0.1, -0.8), reach=22.0, open=0.9, roll=90.0)),
            (0.55, dict(arm=(0.09, 0.42, -0.02), reach=18.0)),
            (0.62, dict(haft=0.0, open=0.4, roll=90.0)),
            (0.75, dict(elbow=(0.0, -1.0, -0.2))),
            (0.94, dict(haft=1.0, reach=0.0, open=0.0, roll=0.0)),
            (1.0, dict(haft=1.0, reach=0.0, open=0.0)),
        ]
        return dict(body=body, left=left, hips=[(0.0, 0.0), (1.0, 0.0)], toes=[(0.0, 0.0), (1.0, 0.0)], look=0.6)
    # "zip": ~1.1 s on the whole body, played as the chain hooks a foe too heavy to drag: yanked off his feet along
    # the chain - the body pitched hard forward, the left arm out along the chain, the feet trailing off the ground,
    # the sword cocked back over the right shoulder in its fist (where its wrist bends the least) - then the feet come
    # down, the knees take the landing deep and he rises a little into a crouched guard, both fists on the grip (no
    # root travel: the engine carries him)
    body = [
        (0.0, dict(grip=(0.22, 0.40, 1.10), pitch=0.0, tilt=0.0, twist=-15.0, lean=6.0, drop=0.03, ahead=0.0,
                   front=0.0, back=0.0, lift_front=0.0, lift_back=0.0)),
        (0.08, dict(grip=(0.27, 0.52, 1.10), pitch=18.0, tilt=-4.0, twist=-14.0, lean=14.0, drop=-0.02, ahead=0.14,
                    front=-0.06, back=-0.18, lift_front=0.10, lift_back=0.14)),
        (0.20, dict(grip=(0.34, 0.76, 1.05), pitch=70.0, tilt=-12.0, twist=-12.0, lean=18.0, drop=-0.06, ahead=0.22,
                    front=-0.18, back=-0.48, lift_front=0.26, lift_back=0.36)),
        (0.48, dict(grip=(0.34, 0.75, 1.04), pitch=70.0, tilt=-12.0, twist=-12.0, lean=18.0, drop=-0.05, ahead=0.22,
                    front=-0.16, back=-0.46, lift_front=0.24, lift_back=0.34)),
        (0.62, dict(grip=(0.28, 0.40, 1.00), pitch=10.0, tilt=5.0, twist=-4.0, lean=12.0, drop=0.22, ahead=0.10,
                    front=0.06, back=-0.22, lift_front=0.0, lift_back=0.0)),
        (0.72, dict(grip=(0.20, 0.46, 0.94), pitch=-4.0, tilt=0.0, twist=0.0, lean=14.0, drop=0.30, ahead=0.08)),
        (1.0, dict(grip=(0.16, 0.44, 1.00), pitch=0.0, tilt=0.0, twist=0.0, lean=8.0, drop=0.14, ahead=0.04,
                   front=0.06, back=-0.12, lift_front=0.0, lift_back=0.0)),
    ]
    left = [
        (0.0, dict(haft=0.0, arm=(0.10, 0.42, 0.06), elbow=(-0.6, -0.1, -0.8), reach=20.0, open=0.0, roll=90.0)),
        (0.08, dict(arm=(0.06, 0.38, 0.20), reach=24.0)),
        (0.36, dict(roll=90.0)),
        (0.48, dict(haft=0.0, arm=(0.06, 0.38, 0.20), elbow=(-0.6, -0.1, -0.8), reach=24.0, roll=0.0)),
        (0.66, dict(haft=0.5, arm=(0.22, 0.28, -0.28), elbow=(-0.5, -0.5, -0.7), reach=8.0)),
        (0.84, dict(haft=1.0, reach=0.0)),
        (1.0, dict(haft=1.0, reach=0.0, open=0.0)),
    ]
    hips = [(0.0, 0.0), (0.08, 22.0), (0.20, 30.0), (0.48, 30.0), (0.62, 12.0), (0.72, 14.0), (1.0, 6.0)]
    toes = [(0.0, 0.0), (0.12, 30.0), (0.48, 30.0), (0.60, 0.0), (1.0, 0.0)]
    return dict(body=body, left=left, hips=hips, toes=toes, look=0.6)


def tether_cast(armature, action, part="throw", spacing=0.10, reference="Idle"):
    """The wrist chain's clips (tether_keys) keyed over the Idle: the whole body pitched from the hips, then keyed_blow
    (the trunk, the feet, the sword fist), the neck and the head kept looking ahead, the feet pointed off the ground,
    and the left arm keyed on its path - from the haft, out along the chain, back onto the haft (the clip is one-
    handed for the finishing: nothing puts the left fist back on the haft but these keys). On the haft it is where the
    finishing puts it in every two-handed clip (clip_finish.hold_left_on_haft: 'spacing' m from the right fist, turned
    as the 'reference' clip holds it), not where the retargeted Idle had it"""
    import clip_finish
    keys = tether_keys(part)
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    right, up = Vector((1, 0, 0)), Vector((0, 0, 1))
    hips_curve = hand_pinning.curve(keys["hips"])
    toes_curve = hand_pinning.curve(keys["toes"])

    # how the finished clips hold the haft with the left fist (relative to the weapon bone), and the arm's lengths
    grip, haft, right_center = clip_finish.left_grip_by_mirror(armature)
    left_on_weapon = hand_pinning.left_fist_on_haft(armature, WEAPON_BONE, grip, haft, right_center, spacing,
                                                    bpy.data.actions[reference])
    armature.animation_data.action = action
    scene.frame_set(first)
    rest_bones = armature.data.bones
    upper_length = (rest_bones["LowerArm_L"].head_local - rest_bones["UpperArm_L"].head_local).length
    lower_length = (rest_bones["Hand_L"].head_local - rest_bones["LowerArm_L"].head_local).length

    def turned(name, quaternion, frame):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        rotated = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        key_pose_bones(armature, {name: to_armature @ rotated}, frame)

    # 1. the whole body pitched forward from the hips (keyed_blow then adds its own on top)
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        pitch = math.radians(hips_curve(progress))
        if abs(pitch) > 1e-5:
            turned("Hips", Quaternion(right, -pitch), frame)
    blown = keyed_blow(armature, action, keys["body"])

    # 2. the head kept on the foe, the feet pointed while off the ground, the left shoulder brought forward
    body_lean = channel(keys["body"], "lean", 0.0)
    left = keys["left"]

    def left_channel(name, default):
        return hand_pinning.curve([(p, values[name]) for p, values in left if name in values] or [(0.0, default), (1.0, default)])
    reach_curve, open_curve, haft_curve = left_channel("reach", 0.0), left_channel("open", 0.0), left_channel("haft", 1.0)
    roll_curve = left_channel("roll", 0.0)
    arm_points = [(p, Vector(values["arm"])) for p, values in left if "arm" in values]
    digits = [b.name for b in bones if b.name.startswith(("Finger", "Thumb")) and b.name.endswith("_L")]
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        pitch = hips_curve(progress) + sample(body_lean, progress)
        for name in ("Neck", "Head"):
            turned(name, Quaternion(right, math.radians(pitch * keys["look"] * 0.5)), frame)
        toes = math.radians(toes_curve(progress))
        if abs(toes) > 1e-5:
            for _, foot in LEGS:
                turned(foot, Quaternion(right, -toes), frame)
        reach = math.radians(reach_curve(progress))
        if abs(reach) > 1e-5:
            turned("Shoulder_L", Quaternion(up, -reach), frame)
        opened = open_curve(progress)
        for name in digits:
            bone = bones[name]
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = bone.rotation_quaternion.slerp(Quaternion(), opened)
            bone.keyframe_insert("rotation_quaternion", frame=frame)

    # 3. the left arm: on the haft as the finished clips hold it (solve_arm), or out from the shoulder along the
    # chain - put there whole: the elbow where 'elbow' points, the upper arm rolled so the elbow hinges in the arm's
    # plane as at rest, the forearm only bent from it, the hand in line with the forearm (no twist anywhere: left to
    # solve_arm, which turns the upper arm the least from the Idle's, it rolled over by ~150 degrees on the way up from
    # the haft and the forearm popped). Between the two the wrist and the elbow's way go over smoothly, the bones'
    # turns eased from one to the other
    upper_name, lower_name, hand_name = hand_pinning.arm_bones("_L")
    rest_q = {name: hand_pinning.rest_world_matrix(armature, name).to_quaternion() for name in (upper_name, lower_name, hand_name)}
    rest_s, rest_e, rest_w = (rest_bones[name].head_local.copy() for name in (upper_name, lower_name, hand_name))
    rest_u, rest_f = (rest_e - rest_s).normalized(), (rest_w - rest_e).normalized()
    rest_n = rest_u.cross(rest_f).normalized()

    def frame_of(first_axis, normal):
        return Matrix((first_axis, normal, first_axis.cross(normal))).transposed()

    def whole_arm(shoulder, wrist, pole):
        reach_line = wrist - shoulder
        along = reach_line.normalized()
        pole = pole - along * pole.dot(along)
        pole = pole.normalized() if pole.length > 1e-4 else Vector((0.0, 0.0, -1.0))
        reach = max(min(reach_line.length, (upper_length + lower_length) * 0.999), abs(upper_length - lower_length) * 1.001)
        to_middle = (upper_length ** 2 - lower_length ** 2 + reach ** 2) / (2.0 * reach)
        height = math.sqrt(max(upper_length ** 2 - to_middle ** 2, 0.0))
        elbow = shoulder + along * to_middle + pole * height
        u = (elbow - shoulder).normalized()
        f = (shoulder + along * reach - elbow).normalized()
        normal = u.cross(f)
        normal = normal.normalized() if normal.length > 1e-4 else u.cross(pole).normalized()
        upper_turn = (frame_of(u, normal) @ frame_of(rest_u, rest_n).transposed()).to_quaternion()
        lower_turn = (frame_of(f, normal) @ frame_of(rest_f, rest_n).transposed()).to_quaternion()
        return {upper_name: upper_turn @ rest_q[upper_name], lower_name: lower_turn @ rest_q[lower_name],
                hand_name: lower_turn @ rest_q[hand_name]}

    elbow_points = [(p, Vector(values["elbow"]).normalized()) for p, values in left if "elbow" in values]

    def turned_between(points, progress):
        """A direction turned from key to key (eased): never through zero, as a straight blend of opposite ways was"""
        if progress <= points[0][0]:
            return points[0][1]
        for (start, a), (end, b) in zip(points, points[1:]):
            if progress <= end:
                t = smooth((progress - start) / max(end - start, 1e-6))
                return a.slerp(b, t, a) if a.angle(b, 0.0) > 1e-4 else a
        return points[-1][1]
    upper_from_rest = rest_e - rest_s
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        shoulder = (world @ bones[upper_name].matrix).translation.copy()
        share = haft_curve(progress)
        wrist = shoulder + sample(arm_points, progress)
        pole = turned_between(elbow_points, progress)
        held = None
        if share > 1e-4:
            on_haft = (world @ bones[WEAPON_BONE].matrix) @ left_on_weapon
            held = hand_pinning.solve_arm(armature, "_L", on_haft)
            held[hand_name] = on_haft.to_quaternion()
            haft_elbow = shoulder + (held[upper_name] @ rest_q[upper_name].inverted()) @ upper_from_rest
            line = (on_haft.translation - shoulder).normalized()
            haft_pole = haft_elbow - shoulder
            haft_pole = (haft_pole - line * haft_pole.dot(line)).normalized()
            wrist = wrist.lerp(on_haft.translation, share)
            pole = pole.slerp(haft_pole, share, pole) if pole.angle(haft_pole, 0.0) > 1e-4 else pole
        rotations = whole_arm(shoulder, wrist, pole)
        # the forearm turned over (pronated: the palm down as it lashes out), the hand with it, the upper arm a little
        roll = math.radians(roll_curve(progress))
        if abs(roll) > 1e-5:
            forearm_axis = (rotations[lower_name] @ rest_q[lower_name].inverted()) @ rest_f
            upper_axis = (rotations[upper_name] @ rest_q[upper_name].inverted()) @ rest_u
            rotations[hand_name] = Quaternion(forearm_axis, roll) @ rotations[hand_name]
            rotations[lower_name] = Quaternion(forearm_axis, roll * 0.7) @ rotations[lower_name]
            rotations[upper_name] = Quaternion(upper_axis, roll * 0.3) @ rotations[upper_name]
        if held is not None:
            rotations = {name: rotations[name].slerp(held[name], share) for name in rotations}
        hand_pinning.key_rotations(armature, rotations, frame)

    # the measures: the left wrist and the hips over the clip
    path = []
    for frame in range(first, last + 1, 3):
        scene.frame_set(frame)
        path.append((round((frame - first) / span, 2), [round(v, 2) for v in (world @ bones["Hand_L"].matrix).translation],
                     round((world @ bones["Hips"].matrix).translation.z, 3)))
    return {"part": part, "frames": blown["frames"], "left_wrist_hips": path}


# ========== Climbing (plan item 28): keyed by hand on a wall, a ledge and a rope ==========
# The climbing clips are keyed whole over any clip of the character (its retargeted source only gives the length): the
# hips and the trunk are keyed, the hands put on their holds by arm IK (hand_pinning) and the feet on theirs by leg IK
# (keep_feet). Everything is in the root's space - x right, y forward, z up from the root, the wall's face at
# CLIMB_WALL ahead (a rope's line at CLIMB_ROPE) - and IN PLACE: the engine moves the root along the surface at the
# clip's speed, so a hand or foot on its hold slides back against the root at exactly that speed (it stays put on the
# wall) while the hips and the trunk bob over them. A pose is a dict:
#   hips (Vector), lean (deg, the trunk's top toward the wall), roll (deg, the top to the right), yaw (deg, the chest
#   turned to the right), look (deg, the head up), look_side (deg, the head to the right), hand_L / hand_R (Vector,
#   the wrist), grip_L / grip_R (0..1: 1 a hand on the hold, 0 free - its turn blended to 'free_L/R', a world
#   rotation), foot_L / foot_R (Vector, the foot's head), splay (deg, the knees and feet turned out), toes (deg, the
#   feet pitched toes-up), shrug_L / shrug_R (deg, the collar bones raised)
CLIMB_WALL = 0.42           # the wall's face ahead of the root (m)
CLIMB_HOLD = 1.74           # the hold the hands hang from, above the root (m; the root at the hang's soles)
CLIMB_HANDS_APART = 0.27    # each wrist this far from the middle on a hold
CLIMB_FIST = 0.105          # the wrist this far back from the wall's face (the fist between: its knuckles on the face)
CLIMB_ROPE = 0.30           # a rope's line ahead of the root (m)
CLIMB_ROPE_SIDE = 0.13      # ... and to the right of it: the head beside the rope, not through it
CLIMB_ROPE_HOLD = 1.46      # the upper fist's place on the rope above the root (the root at the clamping feet's soles)
CLIMB_OVER = (0.0, 0.92, 1.74)   # where Climb_Over ends: the root carried up the hold's height and in over the top, 0.5 m
                                  # past the edge (the engine's carry: climb_over_carry)
CLIMB_FOOT_TOE = 0.17       # the foot's head this far back from the wall when its toes touch it


def climb_axes():
    return Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))


def climb_wave(progress, start, end):
    """0 before 'start', eased to 1 at 'end' (smoothstep)"""
    return smooth(min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0))


def climb_arc(progress, start, end):
    """0..1..0 over [start, end] (a limb's lift off its hold while it moves)"""
    t = min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0)
    return math.sin(math.pi * t)


def climb_frame(y_axis, z_axis):
    """A rotation whose +Y is 'y_axis' and +Z as near 'z_axis' as it can be"""
    y = y_axis.normalized()
    x = y.cross(z_axis).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_quaternion()


def climb_wall_hand(side, tilt=45.0, out=8.0):
    right, forward, up = climb_axes()
    sign = 1.0 if side == "_R" else -1.0
    turn = Quaternion(forward, -sign * math.radians(out)) @ Quaternion(right, -math.radians(tilt))
    return climb_frame(turn @ up, turn @ forward)


def climb_rope_hand(side):
    """A fist round a rope before the chest: the fingers across toward the rope, the palm on it, the thumb up"""
    right, forward, up = climb_axes()
    sign = 1.0 if side == "_R" else -1.0
    fingers = (forward * 0.9 - right * sign * 0.45).normalized()
    palm = (-right * sign * 0.9 - forward * 0.3).normalized()
    return climb_frame(fingers, palm)


def climb_hand_at(side, hold, turn, rope=False):
    """The wrist's place for a fist whose fingers are on 'hold' (a point on the wall's face), or round it ('rope': a
    point on the rope's line, through the fist's hole)"""
    palm = turn @ Vector((0.0, 0.0, 1.0))
    fingers = turn @ Vector((0.0, 1.0, 0.0))
    if rope:
        return hold - palm * 0.03 - fingers * 0.055
    return hold - palm * CLIMB_FIST - fingers * 0.035


def climb_feet(armature, action, foot_at, knee_at):
    """keep_feet with the knees aimed (an IK pole at knee_at(foot, progress)): a foot drawn up level with the hips
    leaves the plain IK free to swing the knee round any way (0.8 m in one frame)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    first, last = (int(f) for f in action.frame_range)
    names = [b.name for b in bones if b.name.startswith(("Thigh", "Shin", "Foot"))]
    targets, poles, iks = [], [], []
    for shin, foot in LEGS:
        target = bpy.data.objects.new("foot_target_" + foot, None)
        pole = bpy.data.objects.new("knee_pole_" + foot, None)
        scene.collection.objects.link(target)
        scene.collection.objects.link(pole)
        ik = bones[shin].constraints.new("IK")
        ik.target = target
        ik.pole_target = pole
        ik.chain_count = 2
        ik.use_tail = True
        turn = bones[foot].constraints.new("COPY_ROTATION")
        turn.target = target
        targets.append(target)
        poles.append(pole)
        iks.append(ik)

    def place(frame):
        progress = (frame - first) / max(last - first, 1)
        for (shin, foot), target, pole in zip(LEGS, targets, poles):
            target.matrix_world = foot_at(foot, progress)
            pole.location = knee_at(foot, progress)
        bpy.context.view_layer.update()

    # the pole angle (it depends on the shin's roll) that puts each knee nearest its pole, from the first frame
    scene.frame_set(first)
    for (shin, foot), ik, pole in zip(LEGS, iks, poles):
        best = None
        for degrees in (0.0, 90.0, -90.0, 180.0):
            ik.pole_angle = math.radians(degrees)
            place(first)
            knee = (world @ bones[shin].matrix).translation
            hip = (world @ bones[shin].parent.matrix).translation
            miss = (knee - hip).normalized().dot((pole.location - hip).normalized())
            if best is None or miss > best[0]:
                best = (miss, degrees)
        ik.pole_angle = math.radians(best[1])
    solved = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        place(frame)
        solved[frame] = {name: bones[name].matrix.copy() for name in names}
    for shin, foot in LEGS:
        for name in (shin, foot):
            for constraint in list(bones[name].constraints):
                bones[name].constraints.remove(constraint)
    for item in targets + poles:
        bpy.data.objects.remove(item)
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        key_pose_bones(armature, solved[frame], frame)


def close_loop(armature, action, tail):
    """A looping clip's last frame made its first again: what each bone (but the fingers) misses at the seam is spread
    over the last 'tail' frames - the arm IK keeps the elbow from turning fast, so by the loop's end it lags where it was
    at its start and the hand jumped back at every seam"""
    bones = armature.pose.bones
    first, last = (int(f) for f in action.frame_range)
    tail = max(1, min(tail, last - first))
    scene = bpy.context.scene
    names = [b.name for b in bones if not b.name.startswith(("Finger", "Weapon"))]
    scene.frame_set(first)
    start = {n: (bones[n].location.copy(), bones[n].rotation_quaternion.copy()) for n in names}
    scene.frame_set(last)
    end = {n: (bones[n].location.copy(), bones[n].rotation_quaternion.copy()) for n in names}
    keyed = {}
    for frame in range(last - tail, last + 1):
        weight = (frame - (last - tail)) / tail
        weight = weight * weight * (3.0 - 2.0 * weight)
        scene.frame_set(frame)
        keyed[frame] = {}
        for n in names:
            location, rotation = start[n]
            location_end, rotation_end = end[n]
            if rotation.dot(rotation_end) < 0.0:
                rotation = -rotation
            offset = rotation @ rotation_end.inverted()
            now = bones[n].rotation_quaternion.copy()
            keyed[frame][n] = (bones[n].location + (location - location_end) * weight,
                               Quaternion().slerp(offset, weight) @ now)
    for frame, values in keyed.items():
        for n, (location, rotation) in values.items():
            bones[n].location = location
            bones[n].rotation_quaternion = rotation
            bones[n].keyframe_insert("location", frame=frame)
            bones[n].keyframe_insert("rotation_quaternion", frame=frame)
    continuous_quaternions(action)


def key_climb(armature, action, pose_at, frames, reference="Idle"):
    """Keys 'frames'+1 frames of the action (0..frames) from pose_at(progress) - see the section's note. Returns the
    pose's measures"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    right, forward, up = climb_axes()
    armature.animation_data.action = action
    action.frame_range = (0, frames)
    # the rest pose's world turns (the pose is built over the rest: an upright body facing ahead)
    rest = {name: (world @ armature.data.bones[name].matrix_local) for name in
            ("Hips", "Foot_L", "Foot_R", "Hand_L", "Hand_R")}
    body = [b.name for b in armature.data.bones if not b.name.startswith(("Finger", "Weapon", "Cape", "Loin"))]
    # (a scale another clip left on a bone that this clip never keys stays on it while the arms are solved here - and is
    # gone in the export: every bone's scale back to one first)
    for bone in bones:
        bone.scale = Vector((1.0, 1.0, 1.0))

    def turned(name, quaternion, frame):
        bone = bones[name]
        head = bone.matrix.translation.copy()
        matrix = Matrix.Translation(head) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ bone.matrix
        key_pose_bones(armature, {name: matrix}, frame)

    poses = {frame: pose_at(frame / frames) for frame in range(frames + 1)}
    for pose in poses.values():
        if pose.get("wall_feet"):
            # (the boots measured against the wall's face, in the hang: the left boot's tip 3 cm into it, the right one -
            # turned out by its bones - 3-6 cm short of it: both put with the tip on the face, 0.41-0.42 ahead)
            pose["foot_L"] = pose["foot_L"] + Vector((0.0, -0.03, 0.0))
            pose["foot_R"] = pose["foot_R"] + Vector((0.0, 0.04, 0.0))
    # 1. the hips and the trunk over the rest pose
    for frame in range(frames + 1):
        pose = poses[frame]
        scene.frame_set(frame)
        for name in body:
            bones[name].rotation_mode = "QUATERNION"
            bones[name].rotation_quaternion = Quaternion()
            bones[name].location = Vector()
        bpy.context.view_layer.update()
        lean, roll, yaw = (math.radians(pose.get(k, 0.0)) for k in ("lean", "roll", "yaw"))
        hips_turn = Quaternion(up, -yaw * 0.3) @ Quaternion(forward, roll * 0.3) @ Quaternion(right, -lean * 0.45)
        hips = rest["Hips"].to_quaternion()
        key_pose_bones(armature, {"Hips": world.inverted() @ (Matrix.Translation(pose["hips"]) @ (hips_turn @ hips).to_matrix().to_4x4())}, frame)
        for name, share in (("Spine_Low", 0.2), ("Spine", 0.25), ("Chest", 0.25)):
            turned(name, Quaternion(up, -yaw * share * 1.0) @ Quaternion(forward, roll * share)
                   @ Quaternion(right, -lean * share * (0.55 / 0.7)), frame)
        look, side = math.radians(pose.get("look", 0.0)), math.radians(pose.get("look_side", 0.0))
        for name in ("Neck", "Head"):
            turned(name, Quaternion(up, -side * 0.5) @ Quaternion(right, look * 0.5), frame)
        splay = math.radians(pose.get("splay", 0.0))
        for suffix, sign in (("_L", -1.0), ("_R", 1.0)):
            # (the thigh lifted forward as far as the foot is raised toward the hips: the leg IK starts from a leg bent
            # the right way - from a straight one a foot drawn up to the hips swung the knee round behind, 0.8 m a frame)
            raised = (pose["foot" + suffix].z - pose["hips"].z + 0.85) / 0.85
            flex = math.radians(100.0) * min(max(raised, 0.0), 1.0)
            turned("Thigh" + suffix, Quaternion(up, -splay * sign) @ Quaternion(right, flex), frame)
        for suffix, sign in (("_L", 1.0), ("_R", -1.0)):
            shrug = math.radians(pose.get("shrug" + suffix, 0.0))
            if abs(shrug) > 1e-4:
                turned("Shoulder" + suffix, Quaternion(forward, sign * shrug), frame)
        for name in ("Toe_L", "Toe_R"):
            bones[name].keyframe_insert("rotation_quaternion", frame=frame)

    # 2. the feet on their holds (leg IK; the knees turned out by turning the foot's target)
    def foot_at(foot, progress):
        pose = poses[int(round(progress * frames))]
        side = foot[-2:]
        sign = 1.0 if side == "_R" else -1.0
        splay = math.radians(pose.get("splay", 0.0)) * sign
        toes = math.radians(pose.get("toes", 0.0))
        turn = Quaternion(up, -splay) @ Quaternion(right, toes) @ rest[foot].to_quaternion()
        return Matrix.Translation(pose["foot" + side]) @ turn.to_matrix().to_4x4()
    def knee_at(foot, progress):
        """where the knee points: ahead and out by the splay, from the middle between the hip and the foot"""
        pose = poses[int(round(progress * frames))]
        side = foot[-2:]
        sign = 1.0 if side == "_R" else -1.0
        splay = math.radians(pose.get("splay", 0.0) + 10.0)
        hip = (world @ bones["Thigh" + side].matrix).translation
        middle = (hip + pose["foot" + side]) / 2.0
        # ('knee_L'/'knee_R': the knee ahead (1), out to the side (0) or back (-1) - a leg hanging under a ledge)
        ahead = pose.get("knee" + side, 1.0)
        return middle + (forward * math.cos(splay) * ahead + right * sign * math.sin(splay)) * 0.6
    climb_feet(armature, action, foot_at, knee_at)

    # 3. the hands on theirs (arm IK)
    def hand_target(side):
        def target(armature, progress):
            pose = poses[int(round(progress * frames))]
            grip = min(max(pose.get("grip" + side, 1.0), 0.0), 1.0)
            held = pose.get("turn" + side) or climb_wall_hand(side)
            free = pose.get("free" + side)
            turn = held if free is None or grip >= 1.0 else free.slerp(held, grip)
            return Matrix.Translation(pose["hand" + side]) @ turn.to_matrix().to_4x4()
        return target
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_L", hand_target("_L")),
                                              hand_pinning.HandPin("_R", hand_target("_R"))])
    continuous_quaternions(action)

    # the measures: how far each wrist and foot is from where the pose wanted it, worst frame
    worst = {"hand": (0.0, 0, ""), "foot": (0.0, 0, "")}
    for frame in range(0, frames + 1):
        scene.frame_set(frame)
        pose = poses[frame]
        for side in ("_L", "_R"):
            for limb in ("hand", "foot"):
                bone = ("Hand" if limb == "hand" else "Foot") + side
                missed = ((world @ bones[bone].matrix).translation - pose[limb + side]).length
                if missed > worst[limb][0]:
                    worst[limb] = (missed, frame, side)
    return {"frames": frames, "missed_hand_cm": (round(worst["hand"][0] * 100, 1), worst["hand"][1], worst["hand"][2]),
            "missed_foot_cm": (round(worst["foot"][0] * 100, 1), worst["foot"][1], worst["foot"][2])}


def hang_pose(breath=0.0, sway=0.0):
    """The braced hang under a hold: both fists on it, the arms nearly straight, the collar bones raised, the trunk's top
    tipped toward the wall, the feet braced on the wall below with the knees bent and turned out, the head up"""
    W, H, A = CLIMB_WALL, CLIMB_HOLD, CLIMB_HANDS_APART
    pose = {"hips": Vector((sway * 0.03, W - 0.40 - breath * 0.006, H - 0.77 + breath * 0.008)),
            "lean": 6.0 + breath * 1.0, "roll": -sway * 1.5, "yaw": 0.0, "look": 8.0, "look_side": sway * 6.0,
            "splay": 30.0, "toes": 12.0, "shrug_L": 35.0, "shrug_R": 35.0, "grip_L": 1.0, "grip_R": 1.0,
            "foot_L": Vector((-0.21, W - CLIMB_FOOT_TOE, 0.10)), "foot_R": Vector((0.21, W - CLIMB_FOOT_TOE, 0.10)),
            "wall_feet": True}
    for side, sign in (("_L", -1.0), ("_R", 1.0)):
        turn = climb_wall_hand(side)
        pose["turn" + side] = turn
        pose["hand" + side] = climb_hand_at(side, Vector((sign * A, W, H)), turn)
    return pose


def climb_hang(progress, ctx):
    """Hang idle (a loop): the breath and a slow sway from hip to hip under the hold"""
    return hang_pose(breath=math.sin(2 * math.pi * progress), sway=math.sin(2 * math.pi * progress + 1.0) * 0.6)


def climb_keys(base, keys, progress):
    """The base pose with each channel the keys set taken along a smooth curve through them: 'keys' a list of
    (progress, {channel: value}, held); a channel a key leaves out keeps the base's value there"""
    pose = dict(base)
    names = {name for _, values, _ in keys for name in values}
    for name in names:
        default = base.get(name, 0.0)
        points = []
        for at, values, held in keys:
            value = values.get(name, default)
            if isinstance(value, Quaternion):
                points = None
                break
            points.append((at, Vector(value) if isinstance(value, Vector) else float(value), held))
        if points is None:
            # rotations: eased from key to key
            turns = [(at, values.get(name, default)) for at, values, _ in keys]
            for (start, first), (end, second) in zip(turns, turns[1:]):
                if progress <= end or end == turns[-1][0]:
                    t = smooth(min(max((progress - start) / max(end - start, 1e-6), 0.0), 1.0))
                    pose[name] = first.slerp(second, t)
                    break
            continue
        pose[name] = spline(points, progress)
    return pose


def climb_limb(progress, start, end, step, centred=True):
    """A hand's or foot's offset along the climb, against the root, for a limb that moves 'step' meters once per loop
    during [start, end] and holds on otherwise while the root moves on evenly: it slides back on its hold at the
    loop's speed. Centred on its mean over the loop"""
    offset = step * (climb_wave(progress, start, end) - progress)
    if centred:
        offset -= step * (0.5 - (start + end) / 2.0)
    return offset


def climb_up(progress, ctx, step=0.52):
    """Climbing up the wall hand over hand (a loop): the right hand reaches up as the left foot steps up after it,
    then the left hand and the right foot; the hips shift under the holding hand and bob as the legs push"""
    base = hang_pose()
    W = CLIMB_WALL
    pose = dict(base)
    windows = {"hand_R": (0.0, 0.28), "foot_L": (0.14, 0.44), "hand_L": (0.5, 0.78), "foot_R": (0.64, 0.94)}
    for limb, (start, end) in windows.items():
        lift = climb_arc(progress, start, end)
        place = base[limb].copy()
        place.z += climb_limb(progress, start, end, step)
        if limb.startswith("hand"):
            place.y -= 0.08 * lift
            place.z += 0.03 * lift
        else:
            place.y -= 0.12 * lift
            place.z += 0.12
            # (a foot drawn up turns its knee out, not into the wall)
            pose["knee" + limb[-2:]] = 0.6 - 0.6 * climb_arc(progress, start - 0.04, end + 0.04)
        pose[limb] = place
    reach = math.cos(2 * math.pi * (progress - 0.14))
    pose["hips"] = base["hips"] + Vector((-0.045 * reach, 0.04 + 0.015 * math.cos(4 * math.pi * (progress - 0.3)),
                                          0.12 + 0.02 * math.cos(4 * math.pi * (progress - 0.28))))
    pose["lean"] = 10.0
    pose["splay"] = 46.0
    pose["roll"] = 5.0 * reach
    pose["look"] = 14.0
    pose["look_side"] = 10.0 * reach
    pose["shrug_R"] = base["shrug_R"] + 8.0 * climb_arc(progress, 0.0, 0.4)
    pose["shrug_L"] = base["shrug_L"] + 8.0 * climb_arc(progress, 0.5, 0.9)
    return pose


def climb_shimmy(progress, ctx, direction=1.0, step=0.352):
    """Shimmying along a ledge (a loop): the leading hand reaches out along it, the trailing hand closes up, the feet
    shuffle after them on the wall; the hips hang toward the holding hand and the trunk tips after the reach"""
    base = hang_pose()
    lead, trail = ("_R", "_L") if direction > 0 else ("_L", "_R")
    windows = {"hand" + lead: (0.0, 0.30), "foot" + lead: (0.14, 0.38), "hand" + trail: (0.45, 0.75),
               "foot" + trail: (0.60, 0.84)}
    pose = dict(base)
    for limb, (start, end) in windows.items():
        lift = climb_arc(progress, start, end)
        place = base[limb].copy()
        place.x += direction * climb_limb(progress, start, end, step)
        if limb.startswith("hand"):
            place.y -= 0.06 * lift
            place.z += 0.04 * lift
        else:
            place.y -= 0.08 * lift
            place.z += 0.05 * lift
        pose[limb] = place
    reach = math.cos(2 * math.pi * (progress - 0.15))
    pose["hips"] = base["hips"] + Vector((-direction * 0.04 * reach, 0.0, 0.03 - 0.02 * climb_arc(progress, 0.0, 0.35)))
    pose["roll"] = direction * 4.0 * reach
    pose["look_side"] = direction * 14.0
    return pose


def climb_hop(progress, ctx):
    """A short jump from hold to hold (one-shot; the engine carries the root from the first hold to the next between
    ~0.40 and ~0.72 of the clip): a sink on straight arms, a pull and a push off the feet, both hands let go and fly up,
    catch the next hold, the body swinging in under it and the feet finding the wall again"""
    base = hang_pose()
    W, H, A = CLIMB_WALL, CLIMB_HOLD, CLIMB_HANDS_APART
    hips, feet_L, feet_R = base["hips"], base["foot_L"], base["foot_R"]
    up = Vector((0.0, 0.0, 1.0))
    reach_L = base["hand_L"] + Vector((-0.04, -0.10, 0.12))
    reach_R = base["hand_R"] + Vector((0.04, -0.10, 0.12))
    keys = [(0.0, {}, True),
            (0.24, {"hips": hips + Vector((0, 0.03, -0.015)), "lean": 2.0, "look": 26.0, "splay": 36.0,
                    "foot_L": feet_L + Vector((0, 0, 0.10)), "foot_R": feet_R + Vector((0, 0, 0.10))}, False),
            (0.40, {"hips": hips + Vector((0, 0.05, 0.16)), "lean": 14.0, "look": 22.0,
                    "foot_L": feet_L + Vector((0, -0.02, 0.02)), "foot_R": feet_R + Vector((0, -0.02, 0.02))}, False),
            (0.54, {"hips": hips + Vector((0, 0.0, 0.14)), "lean": 8.0, "hand_L": reach_L, "hand_R": reach_R,
                    "grip_L": 0.0, "grip_R": 0.0, "shrug_L": 40.0, "shrug_R": 40.0,
                    "foot_L": feet_L + Vector((0.03, -0.22, 0.14)), "foot_R": feet_R + Vector((-0.03, -0.26, 0.08)),
                    "splay": 20.0}, False),
            (0.70, {"hips": hips + Vector((0, -0.02, 0.04)), "lean": 6.0, "grip_L": 1.0, "grip_R": 1.0,
                    "foot_L": feet_L + Vector((0.02, -0.30, -0.06)), "foot_R": feet_R + Vector((-0.02, -0.28, -0.10)),
                    "splay": 18.0}, True),
            (0.84, {"hips": hips + Vector((0, -0.02, -0.005)), "lean": 3.0, "look": 4.0,
                    "foot_L": feet_L + Vector((0, -0.10, -0.03)), "foot_R": feet_R + Vector((0, -0.06, -0.02))}, False),
            (1.0, {}, True)]
    pose = climb_keys(base, keys, progress)
    # (the hands' turn: let go, turned up toward the next hold, and closing on it)
    return pose


def climb_free_hand(side, fingers, palm):
    sign = 1.0 if side == "_R" else -1.0
    return climb_frame(Vector((fingers[0] * sign, fingers[1], fingers[2])), Vector((palm[0] * sign, palm[1], palm[2])))


def climb_drop(progress, ctx):
    """Letting go (one-shot, ending in a held falling pose): the feet push off the wall, both hands open off the hold
    and fly up and out, the body tips back away from the wall with the knees bent under it"""
    base = hang_pose()
    W, H = CLIMB_WALL, CLIMB_HOLD
    hips = base["hips"]
    free = {side: climb_free_hand(side, (0.5, -0.2, 0.84), (0.0, -0.3, -0.95)) for side in ("_L", "_R")}
    base = dict(base, free_L=free["_L"], free_R=free["_R"])
    fall = {"hips": hips + Vector((0, -0.26, 0.02)), "lean": -16.0, "look": -12.0, "splay": 16.0, "toes": 0.0,
            "hand_L": Vector((-0.46, W - 0.56, H - 0.46)), "hand_R": Vector((0.46, W - 0.54, H - 0.42)),
            "grip_L": 0.0, "grip_R": 0.0, "shrug_L": 18.0, "shrug_R": 18.0,
            "foot_L": Vector((-0.24, W - 0.42, 0.22)), "foot_R": Vector((0.22, W - 0.30, 0.12))}
    keys = [(0.0, {}, True),
            (0.14, {"hips": hips + Vector((0, -0.02, 0.0)), "lean": -2.0}, False),
            (0.22, {"hips": hips + Vector((0, -0.06, 0.0)), "lean": -4.0, "grip_L": 0.6, "grip_R": 0.6,
                    "hand_L": base["hand_L"] + Vector((-0.03, -0.06, 0.01)),
                    "hand_R": base["hand_R"] + Vector((0.03, -0.05, 0.01))}, False),
            (0.34, {"hips": hips + Vector((0, -0.12, 0.0)), "lean": -8.0, "grip_L": 0.0, "grip_R": 0.0,
                    "hand_L": base["hand_L"] + Vector((-0.12, -0.22, -0.02)),
                    "hand_R": base["hand_R"] + Vector((0.12, -0.20, 0.0)),
                    "foot_L": base["foot_L"] + Vector((0, -0.12, 0.08)), "foot_R": base["foot_R"] + Vector((0, -0.08, 0.04))},
             False),
            (0.75, fall, False),
            (1.0, fall, True)]
    return climb_keys(base, keys, progress)


def climb_over_carry(progress):
    """Where the engine has carried the root by 'progress' of Climb_Over (from the hang's place): up the hold's height
    first (smoothstep over the first 60%), in over the top last (smoothstep over the last 60%)"""
    def ease(start, end):
        t = min(max((progress - start) / (end - start), 0.0), 1.0)
        return t * t * (3.0 - 2.0 * t)
    return Vector((0.0, CLIMB_OVER[1] * ease(0.4, 1.0), CLIMB_OVER[2] * ease(0.0, 0.6)))


def climb_over(progress, ctx):
    """From the hang up over the top onto his feet (one-shot): a pull-up with the feet walking up the wall (the knees
    out, off the face), the chest over the edge and the hands planted flat on the top, a press as the right foot comes
    up out from the wall and over the edge onto the top, the hands off as he rises over it, the left foot stepping
    through into the Idle's stance 0.5 m in from the edge. Keyed in the hang's place (the top's face at CLIMB_WALL, its
    surface at CLIMB_HOLD), minus the engine's carry (climb_over_carry)"""
    base = hang_pose()
    W, H, A = CLIMB_WALL, CLIMB_HOLD, CLIMB_HANDS_APART
    end = Vector(CLIMB_OVER)
    idle = ctx["idle"]
    ankle = idle["Foot_R"].z                      # the ankle's height over the ground he stands on
    flat = {side: climb_free_hand(side, (0.12, 0.99, 0.0), (0.0, 0.0, -1.0)) for side in ("_L", "_R")}
    planted = {"turn_L": flat["_L"], "turn_R": flat["_R"],
               "hand_L": Vector((-A + 0.03, W + 0.28, H + 0.11)), "hand_R": Vector((A - 0.03, W + 0.28, H + 0.11))}
    stand = {"hips": idle["Hips"] + end, "lean": 0.0, "look": 0.0, "splay": 0.0, "toes": 0.0, "shrug_L": 0.0,
             "shrug_R": 0.0, "foot_L": idle["Foot_L"] + end, "foot_R": idle["Foot_R"] + end,
             "hand_L": idle["Hand_L"] + end, "hand_R": idle["Hand_R"] + end, "grip_L": 0.0, "grip_R": 0.0}
    right_foot = Vector((idle["Foot_R"].x, idle["Foot_R"].y + end.y, H + ankle))
    hold = {"hand_L": base["hand_L"], "turn_L": base["turn_L"], "hand_R": base["hand_R"], "turn_R": base["turn_R"]}
    lifted = {side: Vector((sign * (A - 0.03), W + 0.10, H + 0.18)) for side, sign in (("_L", -1.0), ("_R", 1.0))}
    on_wall = W - CLIMB_FOOT_TOE
    keys = [(0.0, {}, True),
            (0.18, dict(hold, **{"hips": Vector((0.0, W - 0.37, H - 0.50)), "lean": 12.0, "look": 6.0,
                    "shrug_L": 24.0, "shrug_R": 24.0, "splay": 55.0,
                    "foot_L": Vector((-0.26, on_wall - 0.02, 0.40)), "foot_R": Vector((0.26, on_wall - 0.02, 0.52))}), False),
            (0.28, dict(hold, **{"hips": Vector((0.0, W - 0.32, H - 0.30)), "lean": 22.0, "look": 0.0,
                    "shrug_L": 14.0, "shrug_R": 4.0, "splay": 58.0, "hand_R": lifted["_R"], "turn_R": flat["_R"],
                    "foot_L": Vector((-0.28, on_wall - 0.03, 0.62)), "foot_R": Vector((0.28, on_wall - 0.03, 0.72))}), False),
            (0.34, dict(hold, **{"hips": Vector((0.0, W - 0.28, H - 0.18)), "lean": 30.0, "look": -4.0,
                    "shrug_L": 8.0, "shrug_R": 0.0, "splay": 60.0, "hand_R": planted["hand_R"], "turn_R": flat["_R"],
                    "foot_L": Vector((-0.30, on_wall - 0.03, H - 0.92)), "foot_R": Vector((0.30, on_wall - 0.03, H - 0.84))}), False),
            (0.40, dict(planted, **{"hips": Vector((0.0, W - 0.24, H - 0.08)), "lean": 36.0, "look": -8.0,
                    "shrug_L": 0.0, "shrug_R": 0.0, "splay": 60.0, "hand_L": lifted["_L"],
                    "foot_L": Vector((-0.30, on_wall - 0.04, H - 0.84)), "foot_R": Vector((0.30, on_wall - 0.04, H - 0.76))}), False),
            (0.46, dict(planted, **{"hips": Vector((0.0, W - 0.18, H + 0.02)), "lean": 48.0, "look": -12.0,
                    "splay": 60.0, "knee_R": 0.3,
                    "foot_L": Vector((-0.30, on_wall - 0.04, H - 0.74)), "foot_R": Vector((0.32, on_wall - 0.10, H - 0.62))}), False),
            (0.54, dict(planted, **{"hips": Vector((0.0, W - 0.11, H + 0.08)), "lean": 64.0, "look": -18.0,
                    "splay": 55.0, "foot_L": Vector((-0.28, W - 0.34, H - 0.70)), "knee_L": -0.3, "knee_R": 0.0,
                    "foot_R": Vector((0.30, W - 0.42, H - 0.06))}), False),
            (0.62, dict(planted, **{"hips": Vector((0.02, W - 0.05, H + 0.12)), "lean": 68.0, "look": -18.0,
                    "splay": 40.0, "toes": 0.0, "foot_L": Vector((-0.26, W - 0.42, H - 0.66)), "knee_L": -1.0,
                    "knee_R": 0.6, "foot_R": Vector((0.26, W + 0.04, H + 0.32))}), False),
            (0.70, dict(planted, **{"hips": Vector((0.03, W + 0.00, H + 0.18)), "lean": 66.0, "look": -16.0,
                    "splay": 30.0, "toes": 0.0, "foot_L": Vector((-0.26, W - 0.50, H - 0.58)), "knee_L": -1.0,
                    "foot_R": right_foot}), False),
            (0.75, dict(planted, **{"hips": Vector((0.03, W + 0.07, H + 0.26)), "lean": 58.0, "look": -12.0,
                    "splay": 25.0, "toes": 0.0, "foot_L": Vector((-0.28, W - 0.42, H - 0.42)), "knee_L": -0.4,
                    "foot_R": right_foot}), False),
            (0.80, {"hips": Vector((0.03, W + 0.16, H + 0.42)), "lean": 42.0, "look": -8.0, "grip_L": 0.4, "grip_R": 0.4,
                    "hand_L": Vector((-A - 0.04, W + 0.34, H + 0.36)), "hand_R": Vector((A + 0.04, W + 0.34, H + 0.36)),
                    "turn_L": flat["_L"], "turn_R": flat["_R"],
                    "foot_R": right_foot, "foot_L": Vector((-0.28, W - 0.28, H - 0.08)), "knee_L": 0.3, "splay": 22.0,
                    "toes": 0.0}, False),
            (0.86, {"hips": Vector((0.03, W + 0.28, H + 0.70)), "lean": 24.0, "look": -4.0, "grip_L": 0.0, "grip_R": 0.0,
                    "hand_L": idle["Hand_L"] + end + Vector((-0.10, -0.24, -0.16)),
                    "hand_R": idle["Hand_R"] + end + Vector((0.08, -0.24, -0.16)),
                    "foot_R": right_foot, "foot_L": Vector((-0.27, W - 0.04, H + 0.30)), "splay": 14.0, "toes": 0.0},
             False),
            (0.92, {"hips": Vector((0.02, W + 0.44, H + 0.94)), "lean": 10.0, "look": -2.0, "grip_L": 0.0, "grip_R": 0.0,
                    "hand_L": idle["Hand_L"] + end + Vector((-0.06, -0.10, 0.0)),
                    "hand_R": idle["Hand_R"] + end + Vector((0.04, -0.10, 0.0)),
                    "foot_R": right_foot, "foot_L": Vector((-0.25, W + 0.44, H + ankle + 0.14)), "splay": 6.0,
                    "toes": 0.0}, False),
            (1.0, stand, True)]
    pose = climb_keys(dict(base, free_L=idle["turn_L"], free_R=idle["turn_R"], knee_L=1.0, knee_R=1.0, wall_feet=False),
                      keys, progress)
    shift = climb_over_carry(progress)
    for name in ("hips", "hand_L", "hand_R", "foot_L", "foot_R"):
        pose[name] = pose[name] - shift
    return pose


def climb_stab(progress, ctx):
    """Hanging by the left hand, the great sword in the right fist stabbed down into the surface ahead (one-shot,
    1.1 s): the right hand reaches back over the shoulder and draws the sword from his back (in the fist by 0.12),
    swings it out and up over the right shoulder, the point raised just off the wall, then driven down and in (the
    point in at ~0.41, the hit 0.45), held there to 0.62, pulled out and put back over the shoulder (0.88), the hand
    back on the hold"""
    base = hang_pose()
    W, H, A = CLIMB_WALL, CLIMB_HOLD, CLIMB_HANDS_APART
    hips = base["hips"]

    def weapon(grip, blade):
        """the right hand's place and turn for the weapon bone at 'grip' with the blade along 'blade'"""
        turn = ctx["blade0"].rotation_difference(Vector(blade).normalized()) @ ctx["held0"]
        matrix = Matrix.Translation(Vector(grip)) @ turn.to_matrix().to_4x4() @ ctx["hand_in_weapon"]
        return matrix.translation, matrix.to_quaternion()
    # (a 1.44 m blade from a fist 0.46 m from the shoulder, hanging 0.4 m off the wall: the point can't reach the wall
    # higher than ~0.6 m without the blade through his own shoulder - the stab is an overhead plunge, the fist high over
    # the right shoulder, the point driven down and in, into the face low in front of him)
    behind = weapon((0.22, W - 0.62, H - 0.08), (-0.30, -0.25, -0.92))       # drawn from his back (the engine's stowed sword)
    drawn = weapon((0.40, W - 0.60, H + 0.12), (0.70, -0.40, 0.59))         # out over the right shoulder, the point up and out
    aside = weapon((0.45, W - 0.58, H + 0.20), (0.85, -0.05, -0.52))       # the point swung down out at his right side
    stowing = weapon((0.38, W - 0.62, H + 0.04), (0.45, -0.55, -0.70))     # ... and round behind him, back to its place
    swing = weapon((0.46, W - 0.58, H + 0.22), (0.40, 0.12, -0.91))        # ... coming round in front, still off the wall
    cocked = weapon((0.46, W - 0.58, H + 0.22), (-0.18, 0.37, -0.91))       # raised, the point just off the wall
    struck = weapon((0.44, W - 0.48, H + 0.06), (-0.23, 0.45, -0.86))       # driven down and in: the point in the face
    pressed = weapon((0.43, W - 0.46, H + 0.02), (-0.23, 0.46, -0.86))
    pulled = weapon((0.46, W - 0.58, H + 0.20), (-0.17, 0.35, -0.92))
    back = {"roll": -4.0, "yaw": 10.0, "lean": -4.0, "look": 4.0, "look_side": 12.0}
    keys = [(0.0, {}, True),
            (0.07, dict(back, hand_R=behind[0] + Vector((0.03, 0.30, 0.06)), free_R=behind[1], grip_R=0.0,
                        hips=hips + Vector((-0.04, -0.03, 0.0))), False),
            (0.15, dict(back, hand_R=behind[0], free_R=behind[1], grip_R=0.0, hips=hips + Vector((-0.05, -0.04, 0.0))),
             False),
            (0.22, {"hand_R": drawn[0], "free_R": drawn[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.01)),
                    "roll": -6.0, "yaw": 12.0, "lean": -6.0, "look": 6.0, "look_side": 8.0}, False),
            (0.27, {"hand_R": aside[0], "free_R": aside[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.01)),
                    "roll": -6.0, "yaw": 10.0, "lean": -6.0, "look": 4.0, "look_side": 6.0}, False),
            (0.30, {"hand_R": swing[0], "free_R": swing[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.02)),
                    "roll": -6.0, "yaw": 9.0, "lean": -7.0, "look": 3.0, "look_side": 5.0}, False),
            (0.34, {"hand_R": cocked[0], "free_R": cocked[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.02)),
                    "roll": -6.0, "yaw": 8.0, "lean": -8.0, "look": 2.0, "look_side": 4.0}, False),
            (0.45, {"hand_R": struck[0], "free_R": struck[1], "grip_R": 0.0, "hips": hips + Vector((-0.05, -0.04, 0.0)),
                    "roll": -3.0, "yaw": -4.0, "lean": 8.0, "look": -16.0, "look_side": 2.0}, False),
            (0.60, {"hand_R": pressed[0], "free_R": pressed[1], "grip_R": 0.0, "hips": hips + Vector((-0.05, -0.04, -0.01)),
                    "roll": -3.0, "yaw": -4.0, "lean": 8.0, "look": -14.0, "look_side": 2.0}, True),
            (0.68, {"hand_R": pulled[0], "free_R": pulled[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.01)),
                    "roll": -5.0, "yaw": 8.0, "lean": -4.0, "look": 2.0}, False),
            (0.72, {"hand_R": swing[0], "free_R": swing[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.01)),
                    "roll": -5.0, "yaw": 9.0, "lean": -4.0, "look": 2.0}, False),
            (0.76, {"hand_R": aside[0], "free_R": aside[1], "grip_R": 0.0, "hips": hips + Vector((-0.06, -0.05, 0.01)),
                    "roll": -5.0, "yaw": 10.0, "lean": -4.0, "look": 2.0}, False),
            (0.795, {"hand_R": stowing[0], "free_R": stowing[1], "grip_R": 0.0, "hips": hips + Vector((-0.05, -0.05, 0.0)),
                     "roll": -5.0, "yaw": 10.0, "lean": -4.0, "look": 4.0}, False),
            (0.83, dict(back, hand_R=behind[0], free_R=behind[1], grip_R=0.0, hips=hips + Vector((-0.04, -0.04, 0.0))),
             False),
            (0.92, dict(back, hand_R=behind[0] + Vector((0.03, 0.30, 0.06)), free_R=behind[1], grip_R=0.0,
                        hips=hips + Vector((-0.03, -0.02, 0.0))), False),
            (1.0, {}, True)]
    pose = climb_keys(dict(base, free_R=behind[1]), keys, progress)
    return pose


def rope_pose(progress=0.0, breath=0.0, sway=0.0):
    """Hanging on a rope or a chain: the right fist above the left on it before the face, the knees drawn up and the
    feet clamping it below (the frog's clamp)"""
    R, H, X = CLIMB_ROPE, CLIMB_ROPE_HOLD, CLIMB_ROPE_SIDE
    pose = {"hips": Vector((sway * 0.04, R - 0.30 - breath * 0.005, H - 0.76 + breath * 0.008)),
            "lean": 8.0, "roll": -4.0 - sway * 2.0, "look": 12.0, "look_side": sway * 4.0, "splay": 38.0, "toes": -8.0,
            "shrug_L": 10.0, "shrug_R": 32.0, "grip_L": 1.0, "grip_R": 1.0,
            "foot_L": Vector((X - 0.08, R - 0.10, H - 1.38)), "foot_R": Vector((X + 0.04, R - 0.06, H - 1.32))}
    for side, height in (("_R", H), ("_L", H - 0.30)):
        turn = climb_rope_hand(side)
        pose["turn" + side] = turn
        pose["hand" + side] = climb_hand_at(side, Vector((X, R, height)), turn, rope=True)
    return pose


def rope_hang(progress, ctx):
    """Rope idle (a loop): the breath and a slow swing on the rope"""
    return rope_pose(breath=math.sin(2 * math.pi * progress), sway=math.sin(2 * math.pi * progress + 0.8))


def rope_climb(progress, ctx, step=0.434):
    """Climbing a rope or a chain (a loop): hanging on the hands, the knees are drawn up and the feet clamp the rope
    higher; standing up on the clamp lifts the body as the left hand passes the right one up the rope, then the right
    goes over it - each hand once, the feet once, the body 'step' up the rope"""
    base = rope_pose()
    pose = dict(base)
    for limb, (start, end) in {"hand_L": (0.42, 0.66), "hand_R": (0.70, 0.94)}.items():
        lift = climb_arc(progress, start, end)
        place = base[limb].copy()
        place.z += climb_limb(progress, start, end, step, centred=False)
        place.y -= 0.10 * lift
        place.x += (0.07 if limb == "hand_R" else -0.07) * lift
        pose[limb] = place
    # (the left hand is passed over the right: it starts the loop 0.30 under it and ends 0.16 over it, then the right
    # goes over it again - the order kept by the right hand starting the loop over it)
    rise = 0.18 * climb_wave(progress, 0.0, 0.36) + 0.82 * climb_wave(progress, 0.36, 0.86)
    hips_offset = step * (rise - progress) + step * 0.12
    for limb in ("foot_L", "foot_R"):
        place = base[limb].copy()
        place.z = base["hips"].z - 0.95 + climb_limb(progress, 0.02, 0.38, step, centred=False) + step * 0.30
        place.y -= 0.06 * climb_arc(progress, 0.02, 0.38)
        pose[limb] = place
    pose["hips"] = base["hips"] + Vector((0.0, -0.03 * climb_arc(progress, 0.0, 0.4), hips_offset))
    pose["lean"] = base["lean"] + 6.0 * climb_arc(progress, 0.0, 0.45)
    pose["look"] = base["look"] + 8.0 * climb_arc(progress, 0.4, 1.0)
    return pose


CLIMB_LOOPS = ("hang", "up", "shimmy", "rope_hang", "rope_climb")
CLIMB_MOVES = {"hang": climb_hang, "up": climb_up, "shimmy": climb_shimmy, "hop": climb_hop, "drop": climb_drop,
               "over": climb_over, "stab": climb_stab, "rope_hang": rope_hang, "rope_climb": rope_climb}


def climb_context(armature, reference="Idle"):
    """What the moves take from the reference's first frame: the stance (hips, feet, hands and the hands' turns) and how
    the right fist holds the weapon"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    before = armature.animation_data.action
    source = bpy.data.actions[reference]
    armature.animation_data.action = source
    scene.frame_set(int(source.frame_range[0]))
    idle = {name: (world @ bones[name].matrix).translation.copy() for name in ("Hips", "Foot_L", "Foot_R", "Hand_L", "Hand_R")}
    idle["turn_L"] = (world @ bones["Hand_L"].matrix).to_quaternion()
    idle["turn_R"] = (world @ bones["Hand_R"].matrix).to_quaternion()
    weapon0 = world @ bones[WEAPON_BONE].matrix
    context = {"idle": idle, "hand_in_weapon": weapon0.inverted() @ (world @ bones["Hand_R"].matrix),
               "blade0": (weapon0.to_quaternion() @ Vector((0, 1, 0))).normalized(), "held0": weapon0.to_quaternion()}
    armature.animation_data.action = before
    return context


def climb(armature, action, move="hang", seconds=2.0, reverse=False, **settings):
    """A climbing clip keyed whole (see the section's note): 'move' one of CLIMB_MOVES, 'seconds' long; 'reverse'
    plays it backwards (a climb down is the climb up reversed); 'settings' go to the move"""
    fps = bpy.context.scene.render.fps
    frames = max(int(round(seconds * fps)), 2)
    context = climb_context(armature)
    armature.animation_data.action = action
    make = CLIMB_MOVES[move]

    def pose_at(progress):
        return make(1.0 - progress if reverse else progress, context, **settings)
    report = key_climb(armature, action, pose_at, frames)
    if move in CLIMB_LOOPS:
        close_loop(armature, action, min(10, frames // 4))
    report["move"] = move
    return report


PASSES = {"grounded": grounded, "keyed_roll": keyed_roll, "stand_upright": stand_upright, "defeat_kneel": defeat_kneel,
          "restride": restride, "arm_turn": arm_turn, "stand_on_feet": stand_on_feet,
          "slow_start": slow_start, "crouch_feet": crouch_feet, "low_guard": low_guard, "crouch": crouch,
          "free_arm": free_arm, "lunge_limit": lunge_limit,
          "mirror_blade": mirror_blade, "saddle_cut": saddle_cut, "saddle_fall": saddle_fall,
          "tether_cast": tether_cast, "climb": climb}


def apply(armature, action, blow, **settings):
    if blow in PASSES:
        return PASSES[blow](armature, action, **settings)
    return keyed_blow(armature, action, BLOWS[blow](**settings), flowing=blow in FLOWING)
