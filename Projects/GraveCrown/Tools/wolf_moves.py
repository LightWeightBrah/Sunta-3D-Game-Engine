"""
The ash wolf's fighting moves made over Mesh2Motion's fox clips (CC0) - called by beasts_generator.py on the fitted
skeleton, before the export. The fox pack has a bite, a jump straight up and a shake of the head; a wolf fighting a
knight needs a bite it winds up for, a pounce forward and a flinch (the independent review of the enemies, 2026-12-13:
the bite came 0.27 s after it started, unreadable; the jump reared up on the hind legs to 1.8 m, hung 0.6 s and came
down on top of the king; the 3.7 s shake of the head was its hit).

Each move is baked frame by frame: the source clip sampled at a remapped time, then the whole body moved, turned
(about the armature's X axis: nose up / down) or the neck turned, by keyed weights. The bones' poses are worked out
here (forward kinematics over their rests), so nothing is evaluated while the new action is keyed.
"""

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

def fps():
    """The scene's frames a second (the clips' keys are in its frames; glTF times are kept on export)"""
    render = bpy.context.scene.render
    return render.fps / render.fps_base


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def keyed(keys, t):
    """A weight from (time, value) keys, eased between them"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * smooth((t - t0) / max(t1 - t0, 1e-6))
    return keys[-1][1]


def remapped(segments, t):
    """The source time for a new time: segments of (new start, new end, source start, source end), eased in each"""
    for n0, n1, s0, s1 in segments:
        if t <= n1:
            u = (t - n0) / max(n1 - n0, 1e-6)
            return s0 + (s1 - s0) * u
    return segments[-1][3]


def sample(armature, action, seconds):
    """Every bone's matrix_basis at a time of a clip"""
    animation = armature.animation_data
    animation.action = action
    if hasattr(animation, "action_slot") and action.slots:
        animation.action_slot = action.slots[0]
    frame = action.frame_range[0] + seconds * fps()
    frame = min(max(frame, action.frame_range[0]), action.frame_range[1])
    bpy.context.scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
    return {pose.name: pose.matrix_basis.copy() for pose in armature.pose.bones}


def order(armature):
    """The bones, parents before children"""
    bones, seen = [], set()

    def visit(bone):
        bones.append(bone)
        seen.add(bone.name)
        for child in bone.children:
            visit(child)
    for bone in armature.data.bones:
        if bone.parent is None:
            visit(bone)
    return bones


def posed(armature, basis):
    """Armature-space matrices of every bone from their matrix_basis"""
    matrices = {}
    for bone in order(armature):
        if bone.parent is None:
            matrices[bone.name] = bone.matrix_local @ basis[bone.name]
        else:
            matrices[bone.name] = (matrices[bone.parent.name] @ bone.parent.matrix_local.inverted() @ bone.matrix_local
                                   @ basis[bone.name])
    return matrices


def set_posed(armature, basis, matrices, name, matrix):
    """The matrix_basis that puts one bone at an armature-space matrix (its children follow it)"""
    bone = armature.data.bones[name]
    if bone.parent is None:
        basis[name] = bone.matrix_local.inverted() @ matrix
    else:
        parent = matrices[bone.parent.name] @ bone.parent.matrix_local.inverted() @ bone.matrix_local
        basis[name] = parent.inverted() @ matrix


def turned_about(matrix, pivot, rotation):
    return Matrix.Translation(pivot) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-pivot) @ matrix


# How far each move carries the wolf along the ground (meters forward per frame, from its first frame): the engine moves
# the capsule by it and the body stays on the capsule (root_motion.py's <model>_root.json, written by beasts_generator)
# (the review of the enemies' round 1, 2026-12-13: the pounce's body flew on 0.35 m ahead of its capsule, which stopped
# 1.52 m from the king - the head and neck sank into his waist as it landed)
ROOT_FORWARD = {}

# The legs, each a chain bent by plant_feet (the thigh and the shin: bent too, the pastern folded under the ground) and
# the bone whose head is the foot
LEGS = [(("back_leg_upper_" + side, "back_leg_lower_" + side), "back_leg_foot_" + side) for side in ("l", "r")] + \
       [(("front_leg_upper_" + side, "front_leg_lower_" + side), "front_leg_foot_" + side) for side in ("l", "r")]


def feet_of(matrices, floor=None, flat=False):
    """Where the feet are (armature space, with their turn), none lower than 'floor' (the rest pose's feet: the fox's
    own bite already pushed the paws 10 cm into the ground); 'flat': turned as the floor's (the paws flat on the ground
    - the bite's front toes dug 13 cm into it)"""
    feet = {}
    for _, foot in LEGS:
        if foot in matrices:
            matrix = matrices[foot].copy()
            if floor and foot in floor:
                if flat:
                    location = matrix.translation.copy()
                    matrix = floor[foot].copy()
                    matrix.translation = location
                if matrix.translation.z < floor[foot].translation.z:
                    matrix.translation.z = floor[foot].translation.z
            feet[foot] = matrix
    return feet


def plant_feet(armature, basis, targets, weight=1.0, rounds=8, most_turn=math.radians(25.0)):
    """Each foot brought back to where it stood ('targets': armature-space points, feet_of before the body moved) by
    bending its leg in the body's own plane (turns about the armature's X axis, from the ankle up to the thigh - cyclic
    coordinate descent): the body crouches, draws back or lands over planted paws instead of pushing them through the
    ground or sliding them"""
    if weight <= 0.0:
        return
    for chain, foot in LEGS:
        if foot not in targets or any(name not in armature.data.bones for name in chain):
            continue
        target = targets[foot].translation
        for _ in range(rounds):
            for name in reversed(chain):
                matrices = posed(armature, basis)
                now = matrices[foot].translation
                goal = now.lerp(target, weight)
                pivot = matrices[name].translation.copy()
                a, b = now - pivot, goal - pivot
                angle = math.atan2(a.y * b.z - a.z * b.y, a.y * b.y + a.z * b.z)
                angle = max(-most_turn, min(most_turn, angle))
                if abs(angle) < 1e-4:
                    continue
                set_posed(armature, basis, matrices, name,
                          turned_about(matrices[name], pivot, Quaternion((1.0, 0.0, 0.0), angle)))
        # the paw keeps the turn it had (flat on the ground), wherever the leg brought it
        matrices = posed(armature, basis)
        now = matrices[foot]
        kept = targets[foot].to_quaternion().slerp(now.to_quaternion(), 1.0 - weight)
        set_posed(armature, basis, matrices, foot, Matrix.Translation(now.translation) @ kept.to_matrix().to_4x4())


def bake(armature, name, seconds, pose_at, smooth_root=None, settle=None):
    """A new action 'seconds' long: pose_at(t) gives every bone's matrix_basis at time t. 'smooth_root': (from, to,
    most) - between those seconds the hips rise or fall at most 'most' meters a frame (a take-off that rose 0.25 m in
    one, a touch-down that dropped 0.21 m: an in-between)"""
    action = bpy.data.actions.new(name)
    animation = armature.animation_data
    count = int(round(seconds * fps())) + 1
    poses = [pose_at(k / fps()) for k in range(count)]
    if smooth_root:
        # (the hips' height in the armature's space, the whole body moved by the root: going up it rises at most
        # 'most' a frame - 0.1 m at 30 fps, 3 m/s, a strong spring - so it lags behind the fox's rise and catches up near the top;
        # a smoothing both ways lifted the crouch off the ground before the push)
        start, end, most = smooth_root
        heights = [posed(armature, pose)["hips"].translation.z for pose in poses]
        kept = list(heights)
        for k in range(1, count):
            if start <= k / fps() <= end:
                kept[k] = min(max(heights[k], kept[k - 1] - most), kept[k - 1] + most)
        for pose, height, was in zip(poses, kept, heights):
            if abs(height - was) < 1e-5:
                continue
            matrices = posed(armature, pose)
            set_posed(armature, pose, matrices, "root", Matrix.Translation((0.0, 0.0, height - was)) @ matrices["root"])
            # (held lower than it was posed, a leg can reach under the ground: 'settle' mends the pose)
            if settle:
                settle(pose)
    animation.action = action
    for pose in armature.pose.bones:
        pose.rotation_mode = "QUATERNION"
    for k, basis in enumerate(poses):
        for pose in armature.pose.bones:
            location, rotation, scale = basis[pose.name].decompose()
            pose.location, pose.rotation_quaternion, pose.scale = location, rotation, scale
            pose.keyframe_insert("location", frame=k)
            pose.keyframe_insert("rotation_quaternion", frame=k)
            pose.keyframe_insert("scale", frame=k)
    return action


def body_points(matrices):
    return matrices["hips"].translation.copy(), matrices["head"].translation.copy()


def pitch_of(hips, head):
    along = head - hips
    return math.atan2(along.z, along.y)


def light_bite(armature, source):
    """The fox's bite with a wind-up the player can read: its first 0.17 s (the head lifting, the weight going back)
    drawn out to 0.42 s and pushed much further - the weight drawn back 15 cm and down 17 cm onto bent legs, the
    front low, the head low and forward-cocked - held 0.1 s (2-3 frames), then the snap as it was taken. The paws
    stay planted (plant_feet). 0.83 s -> 1.2 s; the jaws close at about 0.62-0.85 s
    (the review of the enemies' round 1, 2026-12-13: the wind-up dropped 8 cm and drew back 6 - unreadable; the snout
    ended in the king's thigh - the engine stops the bite 1.62 m from him now, build_scene's attack_reach)"""
    segments = [(0.0, 0.42, 0.0, 0.17), (0.42, 0.52, 0.17, 0.17), (0.52, 1.2, 0.17, 0.83)]
    rest = posed(armature, sample(armature, source, 0.0))
    hips0, head0 = body_points(rest)
    floor = feet_of(rest)

    def pose_at(t):
        basis = sample(armature, source, remapped(segments, t))
        matrices = posed(armature, basis)
        feet = feet_of(matrices, floor, flat=True)
        crouch = keyed(((0.0, 0.0), (0.40, 1.0), (0.52, 1.0), (0.62, 0.0), (1.2, 0.0)), t)
        root = matrices["root"]
        # weight back and down onto the hind legs, the front lowered: the body turned nose-down about the hips
        moved = Matrix.Translation((0.0, -0.15 * crouch, -0.17 * crouch)) @ turned_about(
            root, hips0, Quaternion((1.0, 0.0, 0.0), math.radians(-6.0) * crouch))
        set_posed(armature, basis, matrices, "root", moved)
        # the head low and drawn in, the lips over the teeth: then it snaps forward
        matrices = posed(armature, basis)
        pivot = matrices["spine_4"].translation.copy()
        set_posed(armature, basis, matrices, "spine_4", turned_about(
            matrices["spine_4"], pivot, Quaternion((1.0, 0.0, 0.0), math.radians(-10.0) * crouch)))
        plant_feet(armature, basis, feet)
        return basis
    return bake(armature, "Attack_Light_1", segments[-1][1], pose_at)


# How deep the pounce's crouch sinks below the standing hips (meters)
CROUCH = 0.23


def lowest_crouch(armature, source, start, end):
    """The time (seconds) of a clip between 'start' and 'end' when the hips are lowest"""
    times = [start + (end - start) * k / 40.0 for k in range(41)]
    return min(times, key=lambda time: body_points(posed(armature, sample(armature, source, time)))[0].z)


def pounce(armature, source, rise_most=0.5, level=0.85):
    """A pounce forward out of the fox's jump: its crouch kept, its flight (straight up, rearing to 3 m in the fox's
    own scale) turned back towards level ('level' of the rearing taken out while in the air), its rise held to
    'rise_most' meters and its drift along the ground taken out, the flight and the landing quicker. 2.1 s -> 1.4 s:
    the take-off at ~0.3, the jaws at chest height ~0.42-0.8, down by ~0.82, then a hop back.
    The body stays over its capsule; the flight forward (0.36 m) and the hop back (0.66 m) are root motion
    (ROOT_FORWARD), so the engine stops the flight at the king and the landing never sinks into him"""
    # (the fox's own way down is a nose-dive with the hind legs kicked up - levelled, they went through the ground: it
    # comes down the way it went up, the take-off played backwards - the legs reach for the ground and fold into the
    # crouch it rises out of)
    # (the review: the hips rose 0.22 m in one frame at the take-off - the flight's start eased in: 'ease' below)
    # (the review of round 2: it read as a rear-up - it springs up fast and slows into the top, hangs there two frames,
    # then falls)
    # (the review of round 3: the crouch before the take-off had gone shallow, 0.15 m for a frame - it sinks to its
    # lowest (the fox's deepest crouch, deepened to 'CROUCH' below the standing hips) by 0.22 s and holds it to 0.33)
    bottom = lowest_crouch(armature, source, 0.15, 0.5)
    segments = [(0.0, 0.22, 0.0, bottom), (0.22, 0.33, bottom, bottom), (0.33, 0.54, bottom, 0.70), (0.54, 0.61, 0.70, 0.70),
                (0.61, 0.82, 0.70, 0.333), (0.82, 1.0, 0.333, 0.25), (1.0, 1.4, 0.25, 0.0)]
    # (the first tries in the game: landed, the head stayed 0.2-0.3 s at the king's hips as he flinched - it pushes
    # off his chest after the bite and comes down already going back; the review of round 2: the hop back was a skate,
    # the root going back 0.66 m with the paws down - the capsule now goes back only while the paws are off the ground:
    # on the way down from the bite, then in a real hop)
    forward_keys = ((0.0, 0.0), (0.33, 0.0), (0.54, 0.36), (0.61, 0.36), (0.79, 0.12), (0.94, 0.12), (1.14, -0.30),
                    (1.4, -0.30))

    def hop_height(t):
        """A dip on planted paws, a spring 0.17 m up and back off the ground (0.94-1.14 s), a dip as it lands"""
        if 0.94 <= t <= 1.14:
            return 0.17 * math.sin(math.pi * (t - 0.94) / 0.20)
        return (-0.05 * keyed(((0.86, 0.0), (0.91, 1.0), (0.94, 0.0)), t) if t < 0.94
                else -0.04 * keyed(((1.14, 0.0), (1.19, 1.0), (1.28, 0.0)), t))

    def source_time(t):
        if 0.33 < t < 0.54:
            u = (t - 0.33) / 0.21
            return bottom + (0.70 - bottom) * (1.0 - (1.0 - u) ** 2)
        return remapped(segments, t)

    rest = posed(armature, sample(armature, source, 0.0))
    floor = feet_of(rest)
    hips0, head0 = body_points(rest)
    pitch0 = pitch_of(hips0, head0)
    middle0 = (hips0 + head0) * 0.5
    # the highest the middle of the body gets once levelled (for the scale of the rise)
    peak = 0.0
    for k in range(int(segments[-1][1] * fps()) + 1):
        hips, head = body_points(posed(armature, sample(armature, source, source_time(k / fps()))))
        peak = max(peak, (hips + head).z * 0.5 - middle0.z)
    shrink = min(1.0, rise_most / max(peak, 1e-3))
    print("POUNCE peak rise {:.2f} m, kept {:.2f}".format(peak, shrink))
    # how much deeper than the fox's own crouch it sinks (its paws stay planted: the legs bend)
    crouched, _ = body_points(posed(armature, sample(armature, source, bottom)))
    deepen = max(0.0, CROUCH - (hips0.z - crouched.z))
    print("POUNCE crouch at {:.2f} s of the fox's jump, {:.2f} m deep, deepened by {:.2f}".format(
        bottom, hips0.z - crouched.z, deepen))

    def pose_at(t):
        basis = sample(armature, source, source_time(t))
        matrices = posed(armature, basis)
        hips, head = body_points(matrices)
        middle = (hips + head) * 0.5
        # in the air only: from the take-off to the touch-down the rearing is taken out
        air = keyed(((0.0, 0.0), (0.30, 0.0), (0.40, 1.0), (0.76, 1.0), (0.86, 0.0), (1.4, 0.0)), t)
        rotation = Quaternion((1.0, 0.0, 0.0), -(pitch_of(hips, head) - pitch0) * level * air)
        root = turned_about(matrices["root"], middle, rotation)
        rise = middle.z - middle0.z
        drop = rise - rise * shrink if rise > 0.0 else 0.0
        # (the fox goes back as it rears and lands ahead: that drift is taken out - the root motion carries it)
        drift = (middle.y - middle0.y) * air
        # the hop back off the king: a short spring up while the capsule goes back
        hop = hop_height(t) - deepen * keyed(((0.0, 0.0), (0.08, 0.0), (0.22, 1.0), (0.33, 1.0), (0.40, 0.0)), t)
        root = Matrix.Translation((0.0, -drift, hop - drop)) @ root
        set_posed(armature, basis, matrices, "root", root)
        # a pounce reaches: the forelegs thrown forward at the foe, the hind legs stretched back from the push
        # (from 0.36, off the ground: thrown back from 0.32 the hind paws pushed 14 cm into it at the take-off)
        reach = keyed(((0.0, 0.0), (0.36, 0.0), (0.48, 1.0), (0.62, 1.0), (0.78, 0.0), (1.4, 0.0)), t)
        if reach > 0.0:
            matrices = posed(armature, basis)
            for name, degrees in (("front_leg_upper_l", 45.0), ("front_leg_upper_r", 45.0),
                                  ("back_leg_upper_l", -25.0), ("back_leg_upper_r", -25.0)):
                if name in matrices:
                    pivot = matrices[name].translation.copy()
                    rotation = Quaternion((1.0, 0.0, 0.0), math.radians(degrees) * reach)
                    set_posed(armature, basis, matrices, name, turned_about(matrices[name], pivot, rotation))
        # landing, the head is held up off the ground (it dived nose-first into the king's legs) and lifts into the hop
        lift = keyed(((0.0, 0.0), (0.70, 0.0), (0.82, 1.0), (1.1, 1.0), (1.3, 0.0), (1.4, 0.0)), t)
        # (and in the deepened crouch, so the chin stays off the ground)
        lift += 0.7 * keyed(((0.0, 0.0), (0.08, 0.0), (0.22, 1.0), (0.33, 1.0), (0.40, 0.0)), t)
        if lift > 0.0:
            matrices = posed(armature, basis)
            pivot = matrices["spine_4"].translation.copy()
            set_posed(armature, basis, matrices, "spine_4", turned_about(
                matrices["spine_4"], pivot, Quaternion((1.0, 0.0, 0.0), math.radians(22.0) * lift)))
        # no paw below the ground (the landing and the crouch: the legs bend instead)
        matrices = posed(armature, basis)
        if any(matrices[foot].translation.z < floor[foot].translation.z - 0.01 for foot in floor):
            plant_feet(armature, basis, feet_of(matrices, floor))
        return basis
    ROOT_FORWARD["Attack_Heavy"] = [round(keyed(forward_keys, k / fps()), 4)
                                    for k in range(int(round(segments[-1][1] * fps())) + 1)]
    def settle(basis):
        matrices = posed(armature, basis)
        if any(matrices[foot].translation.z < floor[foot].translation.z - 0.01 for foot in floor):
            plant_feet(armature, basis, feet_of(matrices, floor))

    return bake(armature, "Attack_Heavy", segments[-1][1], pose_at, smooth_root=(0.33, 0.85, 0.1), settle=settle)


def flinch(armature, idle, seconds=0.55):
    """A short flinch over the Idle: knocked back 12 cm and down, the front thrown up and the head turned away from
    the blow, back on its feet by 0.55 s (the fox's shake of the head lasted 3.7 s)"""
    rest = posed(armature, sample(armature, idle, 0.0))
    hips0, head0 = body_points(rest)

    def pose_at(t):
        basis = sample(armature, idle, t)
        matrices = posed(armature, basis)
        w = keyed(((0.0, 0.0), (0.09, 1.0), (0.16, 1.0), (seconds, 0.0)), t)
        root = Matrix.Translation((0.0, -0.12 * w, -0.04 * w)) @ turned_about(
            matrices["root"], hips0, Quaternion((1.0, 0.0, 0.0), math.radians(7.0) * w))
        set_posed(armature, basis, matrices, "root", root)
        matrices = posed(armature, basis)
        for name, degrees in (("spine_4", 10.0), ("head", 12.0)):
            if name not in matrices:
                continue
            pivot = matrices[name].translation.copy()
            turn = Quaternion((0.0, 0.0, 1.0), math.radians(degrees) * w) @ Quaternion((1.0, 0.0, 0.0), math.radians(8.0) * w)
            set_posed(armature, basis, matrices, name, turned_about(matrices[name], pivot, turn))
            matrices = posed(armature, basis)
        return basis
    return bake(armature, "Hit", seconds, pose_at)


def yanked(armature, idle, seconds=0.87):
    """Tether_Pulled - hooked by the neck by the king's chain and dragged to him (the engine moves the body ~0.5 s;
    no root travel here), over the Idle: the neck jerked forward and stretched, the front pitched down onto splayed,
    braced forelegs sliding on the ground, the hind legs dug in behind; as the pull ends it scrabbles up (a small hop
    of the front) and shakes its head, back in its stance by the end (its flinch skated it in upright before)"""
    rest = posed(armature, sample(armature, idle, 0.0))
    hips0, _ = body_points(rest)
    floor = feet_of(rest)
    idle_seconds = (idle.frame_range[1] - idle.frame_range[0]) / fps()

    def pose_at(t):
        basis = sample(armature, idle, min(t, idle_seconds))
        matrices = posed(armature, basis)
        # the jerk at the neck, the drag (braced and sliding), the scrabble back up and the shake
        jerk = keyed(((0.0, 0.0), (0.06, 1.0), (0.16, 0.5), (0.45, 0.5), (0.58, 0.0)), t)
        drag = keyed(((0.0, 0.0), (0.08, 0.4), (0.18, 1.0), (0.48, 1.0), (0.60, 0.0)), t)
        hop = keyed(((0.0, 0.0), (0.52, 0.0), (0.60, 1.0), (0.68, 0.0)), t)
        shake = keyed(((0.0, 0.0), (0.60, 0.0), (0.66, 1.0), (0.78, 1.0), (seconds, 0.0)), t) * math.sin(
            2.0 * math.pi * (t - 0.60) / 0.13)
        # the front pulled down and forward (nose-down about the hips), the chest low; up in a hop as it scrabbles
        root = Matrix.Translation((0.0, 0.07 * jerk, -0.10 * drag + 0.06 * hop)) @ turned_about(
            matrices["root"], hips0, Quaternion((1.0, 0.0, 0.0), math.radians(-8.0 * drag - 4.0 * jerk + 6.0 * hop)))
        set_posed(armature, basis, matrices, "root", root)
        # the neck stretched forward along the chain (raised back from the body's pitch: level, the nose ahead) and
        # the head shaken side to side after
        matrices = posed(armature, basis)
        for name, pitch, yaw in (("spine_4", 14.0 * drag + 10.0 * jerk, 9.0 * shake), ("head", 6.0 * drag, 14.0 * shake)):
            if name not in matrices:
                continue
            pivot = matrices[name].translation.copy()
            turn = Quaternion((0.0, 0.0, 1.0), math.radians(yaw)) @ Quaternion((1.0, 0.0, 0.0), math.radians(pitch))
            set_posed(armature, basis, matrices, name, turned_about(matrices[name], pivot, turn))
            matrices = posed(armature, basis)
        # the forelegs braced ahead and splayed out to the sides, the hind legs dug in behind (scrabbling as it
        # comes up: a step of the forelegs back under it)
        for name, swing, splay in (("front_leg_upper_l", 16.0 * drag - 18.0 * hop, 22.0 * drag),
                                   ("front_leg_upper_r", 16.0 * drag - 10.0 * hop, 22.0 * drag),
                                   ("back_leg_upper_l", -14.0 * drag, 8.0 * drag),
                                   ("back_leg_upper_r", -14.0 * drag, 8.0 * drag)):
            if name not in matrices:
                continue
            pivot = matrices[name].translation.copy()
            # (out from the body: away from the middle of the hips)
            out = -1.0 if pivot.x > hips0.x else 1.0
            turn = Quaternion((0.0, 1.0, 0.0), math.radians(out * splay)) @ Quaternion((1.0, 0.0, 0.0), math.radians(swing))
            set_posed(armature, basis, matrices, name, turned_about(matrices[name], pivot, turn))
            matrices = posed(armature, basis)
        # no paw under the ground (the legs bend instead)
        if any(matrices[foot].translation.z < floor[foot].translation.z - 0.01 for foot in floor):
            plant_feet(armature, basis, feet_of(matrices, floor))
        return basis
    return bake(armature, "Tether_Pulled", seconds, pose_at)


def write_root_file(path):
    """The moves' travel along the ground for the engine (RootMotion: '<model>_root.json' beside the model)"""
    import json
    clips = {name: {"forward": values, "right": [0.0] * len(values)} for name, values in ROOT_FORWARD.items()}
    with open(path, "w", encoding="utf-8") as file:
        json.dump({"fps": fps(), "clips": clips}, file, indent=1)
    print("WOLF_ROOT", path, {name: (min(v), v[-1]) for name, v in ROOT_FORWARD.items()})


def make(armature):
    """Replaces the wolf's bite, jump and hit with its own moves (the sources are kept under other names, dropped)"""
    actions = bpy.data.actions
    made = []
    for name, build, source in (("Attack_Light_1", light_bite, "Attack_Light_1"), ("Attack_Heavy", pounce, "Attack_Heavy"),
                                ("Hit", flinch, "Idle")):
        original = actions.get(name)
        if original is None or actions.get(source) is None:
            print("WOLF_MOVES missing", name, source)
            continue
        original.name = name + "_Source"
        source_action = actions.get(source) or original
        if source == name:
            source_action = original
        made.append(build(armature, source_action))
    for action in list(actions):
        if action.name.endswith("_Source"):
            actions.remove(action)
    # (a new move: dragged in by the king's chain)
    if actions.get("Idle") is not None:
        made.append(yanked(armature, actions["Idle"]))
    armature.animation_data.action = None
    print("WOLF_MOVES", [(a.name, round((a.frame_range[1] - a.frame_range[0]) / fps(), 2)) for a in made])
