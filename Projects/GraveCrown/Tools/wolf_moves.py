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


def bake(armature, name, seconds, pose_at):
    """A new action 'seconds' long: pose_at(t) gives every bone's matrix_basis at time t"""
    action = bpy.data.actions.new(name)
    animation = armature.animation_data
    count = int(round(seconds * fps())) + 1
    poses = [pose_at(k / fps()) for k in range(count)]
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
    drawn out to 0.45 s and pushed further - the body drawn back 8 cm, the chest lowered, the head cocked - then the
    snap as it was taken. 0.83 s -> 1.12 s; the jaws close at about 0.55-0.75 s"""
    segments = [(0.0, 0.45, 0.0, 0.17), (0.45, 1.12, 0.17, 0.83)]
    rest = posed(armature, sample(armature, source, 0.0))
    hips0, head0 = body_points(rest)

    def pose_at(t):
        basis = sample(armature, source, remapped(segments, t))
        matrices = posed(armature, basis)
        crouch = keyed(((0.0, 0.0), (0.42, 1.0), (0.55, 0.0), (1.12, 0.0)), t)
        root = matrices["root"]
        # weight back and down onto the hind legs, the front lowered: the body turned nose-down about the hips
        moved = Matrix.Translation((0.0, -0.08 * crouch, -0.03 * crouch)) @ turned_about(
            root, hips0, Quaternion((1.0, 0.0, 0.0), math.radians(-5.0) * crouch))
        set_posed(armature, basis, matrices, "root", moved)
        # the head drawn up and back, the lips over the teeth: then it snaps down and forward
        matrices = posed(armature, basis)
        pivot = matrices["spine_4"].translation.copy()
        set_posed(armature, basis, matrices, "spine_4", turned_about(
            matrices["spine_4"], pivot, Quaternion((1.0, 0.0, 0.0), math.radians(14.0) * crouch)))
        return basis
    return bake(armature, "Attack_Light_1", segments[-1][1], pose_at)


def pounce(armature, source, rise_most=0.5, level=0.85, reach_ahead=0.35):
    """A pounce forward out of the fox's jump: its crouch kept, its flight (straight up, rearing to 3 m in the fox's
    own scale) turned back towards level ('level' of the rearing taken out while in the air), its rise held to
    'rise_most' meters and its drift along the ground taken out (the engine's lunge carries it forward), the flight and
    the landing quicker. 2.1 s -> 1.4 s: the take-off at ~0.22, the jaws at chest height ~0.35-0.6, down by ~0.6"""
    # (the fox's own way down is a nose-dive with the hind legs kicked up - levelled, they went through the ground: it
    # comes down the way it went up, the take-off played backwards - the legs reach for the ground and fold into the
    # crouch it rises out of)
    segments = [(0.0, 0.30, 0.0, 0.333), (0.30, 0.56, 0.333, 0.70), (0.56, 0.82, 0.70, 0.333), (0.82, 1.0, 0.333, 0.25),
                (1.0, 1.4, 0.25, 0.0)]
    rest = posed(armature, sample(armature, source, 0.0))
    hips0, head0 = body_points(rest)
    pitch0 = pitch_of(hips0, head0)
    middle0 = (hips0 + head0) * 0.5
    # the highest the middle of the body gets once levelled (for the scale of the rise)
    peak = 0.0
    for k in range(int(segments[-1][1] * fps()) + 1):
        hips, head = body_points(posed(armature, sample(armature, source, remapped(segments, k / fps()))))
        peak = max(peak, (hips + head).z * 0.5 - middle0.z)
    shrink = min(1.0, rise_most / max(peak, 1e-3))
    print("POUNCE peak rise {:.2f} m, kept {:.2f}".format(peak, shrink))

    def pose_at(t):
        basis = sample(armature, source, remapped(segments, t))
        matrices = posed(armature, basis)
        hips, head = body_points(matrices)
        middle = (hips + head) * 0.5
        # in the air only: from the take-off to the touch-down the rearing is taken out
        air = keyed(((0.0, 0.0), (0.26, 0.0), (0.36, 1.0), (0.76, 1.0), (0.86, 0.0), (1.4, 0.0)), t)
        rotation = Quaternion((1.0, 0.0, 0.0), -(pitch_of(hips, head) - pitch0) * level * air)
        root = turned_about(matrices["root"], middle, rotation)
        rise = middle.z - middle0.z
        drop = rise - rise * shrink if rise > 0.0 else 0.0
        # (the fox goes back as it rears and lands ahead: the drift along the ground is left to the engine's lunge)
        drift = (middle.y - middle0.y) * air
        # (in the game its lunge stops 1.5 m from the foe, as the bite's: the jaws came 0.37 m short - the body flies on
        # 'reach_ahead' meters ahead of its place and is drawn back to it as it gets up)
        ahead = reach_ahead * keyed(((0.0, 0.0), (0.3, 0.0), (0.56, 1.0), (0.82, 1.0), (1.3, 0.0), (1.4, 0.0)), t)
        root = Matrix.Translation((0.0, ahead - drift, -drop)) @ root
        set_posed(armature, basis, matrices, "root", root)
        # a pounce reaches: the forelegs thrown forward at the foe, the hind legs stretched back from the push
        reach = keyed(((0.0, 0.0), (0.32, 0.0), (0.46, 1.0), (0.62, 1.0), (0.8, 0.0), (1.4, 0.0)), t)
        if reach > 0.0:
            matrices = posed(armature, basis)
            for name, degrees in (("front_leg_upper_l", 45.0), ("front_leg_upper_r", 45.0),
                                  ("back_leg_upper_l", -25.0), ("back_leg_upper_r", -25.0)):
                if name in matrices:
                    pivot = matrices[name].translation.copy()
                    rotation = Quaternion((1.0, 0.0, 0.0), math.radians(degrees) * reach)
                    set_posed(armature, basis, matrices, name, turned_about(matrices[name], pivot, rotation))
        return basis
    return bake(armature, "Attack_Heavy", segments[-1][1], pose_at)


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
    armature.animation_data.action = None
    print("WOLF_MOVES", [(a.name, round((a.frame_range[1] - a.frame_range[0]) / fps(), 2)) for a in made])
