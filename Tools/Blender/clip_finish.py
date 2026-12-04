"""
Finishes the clips of a character holding a two-handed weapon, and measures them, so no clip goes into a game while
the weapon leaves a hand or cuts through the body:

    1. the blade kept out of the body: every frame where the blade sinks into a capsule of the body (each bone's own
       part of the mesh, as thick as its vertices lie from it on the median), the weapon hand turns at the wrist by the
       smallest angle that frees it; the turns are smoothed in time so the weapon never jerks
    2. the other hand on the hilt: the left fist pinned to the haft (hand_pinning: a two bone IK, the hand turned around
       the haft to where its wrist bends least), one fist from the right one
    3. the twist of the hands spread up the arms (hand_pinning.spread_twist)

measure() gives, per clip: frames with the blade in the body and how deep, how far the left fist strays from the haft,
the wrists' worst bends. Used by moveset_lab.py (candidates, renders, review pages) and the game's generators.

Conventions (Blender axes): X = the character's right, Y = forward, Z = up
"""

import math
from types import SimpleNamespace

import bpy
import numpy
from mathutils import Matrix, Quaternion, Vector

import hand_pinning

WEAPON_BONE = "Weapon_R"
# Bones whose part of the body the blade must not enter (the fists hold the hilt and touch the guard: not these)
SKIPPED = ("Finger", "Weapon", "Cape", "Loin", "Hand_", "Toe_End", "Head_End")
# A capsule is this share of the median distance of its bone's vertices (armor plates stand off the body: a blade
# grazing them is not inside)
CAPSULE_SHARE = 0.85
# ...but the head's: a helmet with horns and a crown stands far off the skull, the blade must not pass through it
CAPSULE_SHARE_OF = {"Head": 1.25}
# Blade deeper than this inside a capsule is a fault (m)
DEPTH_LIMIT = 0.015
# Turns tried at the wrist to free the blade (degrees)
FREE_ANGLES = range(4, 49, 4)
FREE_AXES = 16
# Smoothing of the wrist turns over time (frames, a Gaussian's sigma) and how many passes
SMOOTH_SIGMA = 2.0
PASSES = 3


# ========== The weapon ==========


def weapon_geometry(weapon, armature, bone=WEAPON_BONE):
    """The blade's extent along the weapon bone's +Y, in the bone's frame: (from the guard, to the tip), and the haft
    (from the pommel to the guard). The guard is where the weapon is widest"""
    bpy.context.view_layer.update()
    to_bone = (armature.matrix_world @ armature.pose.bones[bone].matrix).inverted() @ weapon.matrix_world
    points = numpy.array([tuple(to_bone @ v.co) for v in weapon.data.vertices])
    y = points[:, 1]
    width = numpy.hypot(points[:, 0], points[:, 2])
    low, high = float(y.min()), float(y.max())
    slices = numpy.linspace(low, high, 80)
    widest = max(range(len(slices) - 1), key=lambda k: width[(y >= slices[k]) & (y < slices[k + 1])].max(initial=0.0))
    guard = float(slices[widest + 1])
    # where the grip starts: above the pommel's knob (a hand on the knob holds the sword by its end, not its grip) -
    # the top of the highest slice in the haft's lower half wider than the grip's own width (its median between the
    # pommel and the guard)
    haft = [k for k in range(len(slices) - 1) if slices[k + 1] <= guard]
    widths = [width[(y >= slices[k]) & (y < slices[k + 1])].max(initial=0.0) for k in haft]
    grip_from = low
    if widths:
        grip_width = float(numpy.median([w for w in widths if w > 0.0] or [0.0]))
        middle = (low + guard) * 0.5
        for k, w in zip(haft, widths):
            if slices[k + 1] <= middle and w > grip_width * 1.35:
                grip_from = float(slices[k + 1])
    return SimpleNamespace(pommel=low, grip_from=grip_from, guard=guard, tip=high, blade_from=guard + 0.04)


def blade_points(armature, geometry, bone=WEAPON_BONE, step=0.03):
    matrix = armature.matrix_world @ armature.pose.bones[bone].matrix
    count = int((geometry.tip - geometry.blade_from) / step) + 1
    return [matrix @ Vector((0.0, geometry.blade_from + k * step, 0.0)) for k in range(count)]


# ========== The body's capsules ==========


def body_capsules(armature, mesh, zones=None):
    """Per bone of the body: (bone name, head and tail at rest in armature space, radius). From the rest pose: the
    vertices whose main weight is the bone's, their median distance from its segment"""
    names = {g.index: g.name for g in mesh.vertex_groups}
    if zones is not None and len(zones) != len(mesh.data.vertices):
        # (zones of the welded mesh: an imported glTF splits it along its UV seams again)
        zones = None
    to_armature = armature.matrix_world.inverted() @ mesh.matrix_world
    owned = {}
    for vertex in mesh.data.vertices:
        if zones is not None and zones[vertex.index] != 0:
            continue
        if not vertex.groups:
            continue
        main = max(vertex.groups, key=lambda s: s.weight)
        name = names[main.group]
        if main.weight < 0.6 or name.startswith(SKIPPED) or name not in armature.data.bones:
            continue
        owned.setdefault(name, []).append(tuple(to_armature @ vertex.co))
    capsules = []
    for name, points in owned.items():
        if len(points) < 12:
            continue
        bone = armature.data.bones[name]
        head, tail = numpy.array(bone.head_local), numpy.array(bone.tail_local)
        distances = segment_distance(numpy.array(points), head, tail)
        capsules.append((name, Vector(head), Vector(tail), float(numpy.median(distances)) * CAPSULE_SHARE_OF.get(name, CAPSULE_SHARE)))
    return capsules


def segment_distance(points, head, tail):
    axis = tail - head
    t = numpy.clip(((points - head) @ axis) / max(float(axis @ axis), 1e-9), 0.0, 1.0)
    return numpy.linalg.norm(points - (head + t[:, None] * axis), axis=1)


def posed_capsules(armature, capsules):
    posed = []
    for name, head, tail, radius in capsules:
        pose = armature.pose.bones[name]
        matrix = armature.matrix_world @ pose.matrix @ armature.data.bones[name].matrix_local.inverted()
        posed.append((name, numpy.array(matrix @ head), numpy.array(matrix @ tail), radius))
    return posed


def blade_depth(armature, capsules, geometry):
    """How deep the blade is inside the body now (m, 0 when out) and in which bone's part"""
    points = numpy.array([tuple(p) for p in blade_points(armature, geometry)])
    deepest, where = 0.0, None
    for name, head, tail, radius in posed_capsules(armature, capsules):
        depth = float(radius - segment_distance(points, head, tail).min())
        if depth > deepest:
            deepest, where = depth, name
    return deepest, where


# ========== 0. No pirouettes ==========

# The body turns at most about this far from where it faced at the start (degrees, a soft limit; 75 still turned
# the king's back to the camera at the end of the light blows)
MOST_BODY_TURN = 55.0
SETTLE_SHARE = 0.3         # the clip's last share in which the body turns back to facing ahead


def body_heading(armature, left="Thigh_L", right="Thigh_R"):
    """Where the body faces (degrees around the up axis): across two joints (the thighs: the hips, the upper arms:
    the shoulders)"""
    left = armature.matrix_world @ armature.pose.bones[left].head
    right = armature.matrix_world @ armature.pose.bones[right].head
    across = right - left
    return math.degrees(math.atan2(across.y, across.x))


SPINE = ("Spine_Low", "Spine", "Chest")


def unspin(armature, action, most=MOST_BODY_TURN, root="Hips"):
    """The hips' spin taken out (unspin_part), then the shoulders' (the trunk twists round on the hips in a spinning
    blow too): spread over the spine's bones"""
    hips = unspin_part(armature, action, most, (root,), ("Thigh_L", "Thigh_R"))
    shoulders = unspin_part(armature, action, most, tuple(b for b in SPINE if b in armature.pose.bones),
                            ("UpperArm_L", "UpperArm_R"))
    return hips, shoulders


def unspin_part(armature, action, most, bones, across):
    """A spinning blow (motion capture of a great sword whirls round once or twice) turned into one that keeps facing
    the enemy (one part: 'bones' turned, the heading measured 'across' two joints): the whole turns are taken out as
    the clip goes through them, what is left of the turn is softly held within 'most' degrees (the arms' swing against
    the body stays). Returns the clip's largest turn before and after (degrees)"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    turns, previous, total = [], None, 0.0
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        heading = body_heading(armature, *across)
        if previous is not None:
            total += (heading - previous + 180.0) % 360.0 - 180.0
        previous = heading
        turns.append(total)
    whole = round(turns[-1] / 360.0)
    wanted, progress = [], 0.0
    for turn in turns:
        if whole:
            progress = max(progress, turn * math.copysign(1.0, whole))
            share = min(max(progress / (360.0 * abs(whole)), 0.0), 1.0)
            left = turn - whole * 360.0 * share
        else:
            left = turn
        # most=None: only the whole turns are taken out, a blow's own swing of the body (a sweep turning it 100+
        # degrees) stays - held back, the arms had to swing through the body instead
        wanted.append(left if most is None else most * math.tanh(left / most))
    # the recovery comes back to facing ahead: the blow ends in front of him, not trailing behind (the last share of
    # the clip eases what is left of the turn out)
    count = len(wanted)
    settle_from = int(count * (1.0 - SETTLE_SHARE))
    for k in range(settle_from, count):
        t = (k - settle_from + 1) / max(count - settle_from, 1)
        wanted[k] *= 1.0 - t * t * (3.0 - 2.0 * t)
    before = max(abs(t) for t in turns)
    if not whole and (most is None or before <= most * 0.3):
        return round(before), round(before)
    for k, frame in enumerate(range(first, last + 1)):
        change = wanted[k] - turns[k]
        if abs(change) < 0.05:
            continue
        scene.frame_set(frame)
        # each bone takes its share, as the bones above it are carried along: the world rotations are set from the
        # lowest up, each turned by its share more than the one below
        rotations = {}
        for k_bone, name in enumerate(bones):
            share = math.radians(change) * (k_bone + 1) / len(bones)
            rotations[name] = Quaternion((0.0, 0.0, 1.0), share) @ hand_pinning.world_matrix(armature, name).to_quaternion()
        hand_pinning.key_rotations(armature, rotations, frame)
    return round(before), round(max(abs(w) for w in wanted))


def face_ahead(armature, action, reference="Idle", ease_in=0.25, ease_out=SETTLE_SHARE, root="Hips"):
    """A cut taken out of a longer combo starts and ends with the body turned the way the combo had it (a sweep turns
    a swordsman 100-200 degrees): the engine then turned him back in a blend of a few frames. The body is eased from
    facing ahead (as in the reference clip's first frame) into the clip's own turn over its first 'ease_in' share,
    and back to facing ahead over its last 'ease_out' share; the swing in the middle stays as it was taken. The hips
    first, then the shoulders (spread over the spine). Returns the largest turn from ahead at the start and the end
    before (degrees)"""
    scene = bpy.context.scene
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(0)
    ahead_hips = body_heading(armature, "Thigh_L", "Thigh_R")
    ahead_shoulders = body_heading(armature, "UpperArm_L", "UpperArm_R")
    hips = ease_part(armature, action, (root,), ("Thigh_L", "Thigh_R"), ahead_hips, ease_in, ease_out)
    shoulders = ease_part(armature, action, tuple(b for b in SPINE if b in armature.pose.bones),
                          ("UpperArm_L", "UpperArm_R"), ahead_shoulders, ease_in, ease_out)
    return hips, shoulders


def turn_ahead(armature, action, least=25.0, root="Hips", travels=False):
    """A clip whose whole body stands turned from ahead (Mixamo's fighting stances stand side-on: in the game the
    character faced its foe with a shoulder, and turned on the spot into every blow) turned back by that constant
    turn - the mean of the hips' and the shoulders' heading over the clip against the rest pose's - so its own motion
    stays as it is. Only when it is more than 'least' degrees. A clip that travels (a walk, a strafe) keeps its legs as
    they step (turned, they would step across the way the engine moves it): only the shoulders are turned onto the
    hips, over the spine. Returns the turn taken out (degrees)"""
    scene = bpy.context.scene
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    scene.frame_set(0)
    bpy.context.view_layer.update()
    ahead = body_heading(armature, "Thigh_L", "Thigh_R")
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    sines, cosines = 0.0, 0.0
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        shoulders = body_heading(armature, "UpperArm_L", "UpperArm_R")
        hips = body_heading(armature, "Thigh_L", "Thigh_R")
        for off in ((shoulders - hips,) if travels else (hips - ahead, shoulders - ahead)):
            sines += math.sin(math.radians(off))
            cosines += math.cos(math.radians(off))
    mean = math.degrees(math.atan2(sines, cosines))
    if abs(mean) <= least:
        return 0.0
    up = tuple(armature.matrix_world.to_3x3().inverted() @ Vector((0.0, 0.0, 1.0)))
    if travels:
        spine = [b for b in SPINE if b in armature.pose.bones]
        for name in spine:
            hand_pinning.add_turn(armature, action, name, up, lambda progress, n=len(spine): -mean / n)
    else:
        hand_pinning.add_turn(armature, action, root, up, lambda progress: -mean)
    return round(mean)


def ease_part(armature, action, bones, across, ahead, ease_in, ease_out):
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    turns, previous, total = [], None, None
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        heading = body_heading(armature, *across)
        if total is None:
            total = (heading - ahead + 180.0) % 360.0 - 180.0
        else:
            total += (heading - previous + 180.0) % 360.0 - 180.0
        previous = heading
        turns.append(total)
    count = len(turns)
    into = max(int(count * ease_in), 1)
    out_from = int(count * (1.0 - ease_out))
    for k, frame in enumerate(range(first, last + 1)):
        weight = 1.0
        if k < into:
            t = k / into
            weight = t * t * (3.0 - 2.0 * t)
        if k >= out_from:
            t = (k - out_from + 1) / max(count - out_from, 1)
            weight = min(weight, 1.0 - t * t * (3.0 - 2.0 * t))
        change = turns[k] * weight - turns[k]
        if abs(change) < 0.05:
            continue
        scene.frame_set(frame)
        rotations = {}
        for k_bone, name in enumerate(bones):
            share = math.radians(change) * (k_bone + 1) / len(bones)
            rotations[name] = Quaternion((0.0, 0.0, 1.0), share) @ hand_pinning.world_matrix(armature, name).to_quaternion()
        hand_pinning.key_rotations(armature, rotations, frame)
    return round(turns[0]), round(turns[-1])


# ========== 1. The blade out of the body ==========


def perpendiculars(axis, count):
    axis = axis.normalized()
    first = axis.orthogonal().normalized()
    second = axis.cross(first)
    return [(first * math.cos(2 * math.pi * k / count) + second * math.sin(2 * math.pi * k / count)) for k in range(count)]


def freeing_turn(armature, capsules, geometry, hand="Hand_R"):
    """The smallest world turn of the hand (a rotation vector, radians) that takes the blade out of the body now"""
    depth, _ = blade_depth(armature, capsules, geometry)
    if depth <= DEPTH_LIMIT:
        return Vector()
    pose = armature.pose.bones[hand]
    saved = pose.rotation_quaternion.copy()
    hand_world = (armature.matrix_world @ pose.matrix).to_quaternion()
    blade = (armature.matrix_world @ armature.pose.bones[WEAPON_BONE].matrix).to_quaternion() @ Vector((0.0, 1.0, 0.0))
    best = None
    for degrees in FREE_ANGLES:
        for direction in perpendiculars(blade, FREE_AXES):
            turn = Quaternion(direction, math.radians(degrees))
            set_world_rotation(armature, hand, turn @ hand_world)
            bpy.context.view_layer.update()
            now, _ = blade_depth(armature, capsules, geometry)
            if now <= DEPTH_LIMIT * 0.5 and (best is None or now < best[0]):
                best = (now, direction * math.radians(degrees))
        if best is not None:
            break
    pose.rotation_quaternion = saved
    bpy.context.view_layer.update()
    if best is None:
        return None
    return best[1]


def set_world_rotation(armature, bone_name, rotation):
    """The bone's local rotation set (not keyed) so it has this world rotation"""
    from motion_retarget import local_rotation
    world = {b.name: (armature.matrix_world @ armature.pose.bones[b.name].matrix).to_quaternion() for b in armature.data.bones}
    world[bone_name] = rotation
    armature.pose.bones[bone_name].rotation_quaternion = local_rotation(armature, armature.data.bones[bone_name], world)


def gaussian_smooth(vectors, sigma):
    if sigma <= 0 or len(vectors) < 3:
        return vectors
    data = numpy.array([tuple(v) for v in vectors])
    radius = int(math.ceil(3 * sigma))
    kernel = numpy.exp(-0.5 * (numpy.arange(-radius, radius + 1) / sigma) ** 2)
    out = numpy.zeros_like(data)
    for k in range(len(data)):
        lo, hi = max(0, k - radius), min(len(data), k + radius + 1)
        w = kernel[lo - k + radius:hi - k + radius]
        out[k] = (data[lo:hi] * w[:, None]).sum(axis=0) / w.sum()
    # a turn is never smoothed below what its own frame needs (the envelope): the larger of the two, by length
    for k in range(len(data)):
        if numpy.linalg.norm(data[k]) > numpy.linalg.norm(out[k]):
            out[k] = data[k] * 0.5 + out[k] * 0.5 if numpy.dot(data[k], out[k]) > 0 else data[k]
    return [Vector(tuple(v)) for v in out]


def keep_blade_out(armature, action, capsules, geometry, hand="Hand_R"):
    """Turns the weapon hand wherever the blade is inside the body (see the module's docstring). Returns the frames
    that could not be freed"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    stuck = set()
    for _ in range(PASSES):
        turns = []
        for frame in range(first, last + 1):
            scene.frame_set(frame)
            turn = freeing_turn(armature, capsules, geometry, hand)
            if turn is None:
                stuck.add(frame)
                turn = Vector()
            turns.append(turn)
        if all(t.length == 0 for t in turns):
            break
        turns = gaussian_smooth(turns, SMOOTH_SIGMA)
        for k, frame in enumerate(range(first, last + 1)):
            if turns[k].length < 1e-4:
                continue
            scene.frame_set(frame)
            world = (armature.matrix_world @ armature.pose.bones[hand].matrix).to_quaternion()
            hand_pinning.key_rotations(armature, {hand: Quaternion(turns[k].normalized(), turns[k].length) @ world}, frame)
    return sorted(stuck)


# The weapon hand bends at most this far from its forearm (degrees): motion capture of a great sword bends the wrist
# past 100 degrees in the big swings, which an armored wrist shows as a break (72 turned the blade so far that an
# independent review found the sword lost from view in two blows: 90 only cuts the extremes) (solving the arm again for the same hand
# did not help: the shoulder can't put the forearm there). The weapon turns a little with the hand instead
WEAPON_WRIST_MOST_BEND = 90.0


def straighten_weapon_wrist(armature, action, side="_R", most=WEAPON_WRIST_MOST_BEND):
    hand_pinning.straighten_wrist(armature, [action], side, most)


def carry_in_guard(armature, action, reference="Idle", anchor="Chest", side="_R"):
    """The weapon hand kept where the reference pose holds it against the chest (the weapon carried in guard): for
    clips made without a weapon (a roll, a dodge), whose arms swing wide - the other hand could never stay on the haft"""
    scene = bpy.context.scene
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(0)
    held = hand_pinning.world_matrix(armature, anchor).inverted() @ hand_pinning.world_matrix(armature, "Hand" + side)

    def in_guard(armature, progress):
        return hand_pinning.world_matrix(armature, anchor) @ held
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin(side, in_guard)])


def body_frame(armature):
    """The body's right, forward and up (world): right across the thighs, level; up the world's up"""
    right = hand_pinning.world_matrix(armature, "Thigh_R").translation - hand_pinning.world_matrix(armature, "Thigh_L").translation
    right.z = 0.0
    right.normalize()
    up = Vector((0.0, 0.0, 1.0))
    return right, up.cross(right), up


def guard_across(armature, action, reference="Idle", anchor="Chest", ahead=0.36, aside=0.06, rise=-0.05,
                 blade=(-0.7, 0.3, 0.75), side="_R", bone=WEAPON_BONE, keys=None):
    """A block held across the front of the chest: the grip in front of the chest (a little to the right), the blade
    across the body towards the left shoulder and up ('blade': right, forward, up). The weapon hand is turned from
    how the reference pose holds the weapon by the smallest turn onto that direction, so the fist keeps the grip; it is
    then held against the chest as the clip moves (the left fist is pinned to the haft afterwards). 'keys':
    (progress, share) of the clip that is held across (a parry: the blade snapped across and back), all of it if None"""
    scene = bpy.context.scene
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(0)
    hand = hand_pinning.world_matrix(armature, "Hand" + side)
    item = hand_pinning.world_matrix(armature, bone)
    right, forward, up = body_frame(armature)
    wanted = (right * blade[0] + forward * blade[1] + up * blade[2]).normalized()
    turn = item.to_quaternion().to_matrix().col[1].rotation_difference(wanted)
    chest = hand_pinning.world_matrix(armature, anchor)
    grip = chest.translation + forward * ahead + right * aside + up * rise
    rotation = turn @ hand.to_quaternion()
    offset = turn @ (item.translation - hand.translation)
    target = Matrix.Translation(grip - offset) @ rotation.to_matrix().to_4x4()
    held = chest.inverted() @ target

    def across(armature, progress):
        return hand_pinning.world_matrix(armature, anchor) @ held
    weight = hand_pinning.curve(keys) if keys else (lambda progress: 1.0)
    hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin(side, across, weight)])


def recoil(armature, action, degrees=-10.0, drop=0.05, keys=((0.0, 0.0), (0.2, 1.0), (1.0, 0.0)),
           bones=("Spine_Low", "Chest")):
    """A blow taken on the guard: the trunk is knocked back ('degrees' < 0 bends it backwards) and the knees give
    ('drop' m), by 'keys' (progress, share) over the clip. Pin the hands afterwards"""
    amount = hand_pinning.curve(list(keys))
    scene = bpy.context.scene
    armature.animation_data.action = action
    scene.frame_set(int(action.frame_range[0]))
    right, forward, up = body_frame(armature)
    axis = tuple(armature.matrix_world.to_3x3().inverted() @ up.cross(forward))
    bones = [b for b in bones if b in armature.pose.bones] or [b for b in SPINE if b in armature.pose.bones]
    for k, bone in enumerate(bones):
        share = 1.0 / len(bones)
        hand_pinning.add_turn(armature, action, bone, axis, lambda p, share=share: degrees * share * amount(p))
    hand_pinning.add_hips_drop(armature, action, lambda p: drop * amount(p))


def lean_into_strike(armature, action, degrees=22.0, drop=0.07, bones=("Spine_Low", "Chest")):
    """A heavy blow that chops: the trunk bends forward and the hips sink as the strike lands (the blade driven down
    in front of him instead of a swing held at mid-height), eased in over the strike, held through the hit-stop and
    eased out over the recovery. The strike is found from the weapon tip's speed (anim_polish.phases)"""
    import anim_polish
    fps = bpy.context.scene.render.fps
    _, _, tips = anim_polish.sample(armature, action)
    start, end, _ = anim_polish.phases(tips, fps)
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)
    begin = max(start - 3, 0) / span
    landed = min(end + 1, last) / span
    keys = [(0.0, 0.0), (max(begin, 0.001), 0.0), (landed, 1.0), (min(landed + 4 / span, 0.98), 1.0), (1.0, 0.0)]
    amount = hand_pinning.curve(keys)
    scene = bpy.context.scene
    armature.animation_data.action = action
    scene.frame_set(first)
    right, forward, up = body_frame(armature)
    axis = tuple(armature.matrix_world.to_3x3().inverted() @ up.cross(forward))
    for k, bone in enumerate(bones):
        share = (k + 1) / len(bones) - k / len(bones)
        hand_pinning.add_turn(armature, action, bone, axis, lambda p, share=share: degrees * share * amount(p))
    hand_pinning.add_hips_drop(armature, action, lambda p: drop * amount(p))
    return start, end


# ========== 2. The left fist on the haft ==========


def mirrored(vector):
    return Vector((-vector.x, vector.y, vector.z))


def left_grip_by_mirror(armature, bone=WEAPON_BONE):
    """The left fist's hole and the haft's direction through it at rest (world): the right fist's, mirrored (the
    weapon bone's head lies in the right fist's hole, see rig_parts.fit_grip; the thumb side towards the blade)"""
    rest = armature.matrix_world @ armature.data.bones[bone].matrix_local
    center = rest.translation
    along = (rest.to_quaternion() @ Vector((0.0, 1.0, 0.0))).normalized()
    return SimpleNamespace(center=mirrored(center), along=mirrored(along)), along, center


# The left fist slides along the haft at most this far between two frames (m), and keeps this far from the pommel's
# and the guard's ends (half a fist)
MOST_SLIDE_PER_FRAME = 0.02
FIST_HALF = 0.045
SLIDE_STEP = 0.01


def slide_positions(armature, action, relative, geometry, spacing, center_in_hand, bone=WEAPON_BONE):
    """Per frame, how far along the haft (m, from where 'relative' holds it) the left fist goes: where the arm reaches
    it (an arm too short for the clip's reach - a model's own proportions - would leave the hilt), sliding slowly
    (dynamic programming over positions: the gap the arm cannot reach costs most, a slide a little)"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    upper, lower = armature.data.bones["UpperArm_L"], armature.data.bones["LowerArm_L"]
    reach = (upper.length + lower.length) * 0.97
    held = relative @ center_in_hand
    rest_y = held.y
    lowest, highest = geometry.grip_from + FIST_HALF, geometry.guard - FIST_HALF
    # the right fist (the bone's head, y = 0) keeps a fist's width from the left one
    # and stays on its own side of it (passing over it, the hands swapped places on the grip in the middle of a swing)
    options = [y for y in numpy.arange(lowest, highest + 1e-6, SLIDE_STEP) if abs(y) >= spacing * 0.85 and y * rest_y > 0.0]
    if not options:
        return {frame: 0.0 for frame in range(first, last + 1)}
    gaps = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        item = armature.matrix_world @ armature.pose.bones[bone].matrix
        shoulder = (armature.matrix_world @ armature.pose.bones["UpperArm_L"].matrix).translation
        gaps.append([max(0.0, (item @ Vector((held.x, y, held.z)) - shoulder).length - reach) for y in options])
    count = len(options)
    cost = [gaps[0][j] * 100.0 + abs(options[j] - rest_y) * 0.5 for j in range(count)]
    back = []
    for k in range(1, len(gaps)):
        new, links = [], []
        for j in range(count):
            near = [i for i in range(count) if abs(options[i] - options[j]) <= MOST_SLIDE_PER_FRAME + 1e-6]
            best = min(near, key=lambda i: cost[i] + abs(options[i] - options[j]) * 2.0)
            new.append(cost[best] + abs(options[best] - options[j]) * 2.0 + gaps[k][j] * 100.0 + abs(options[j] - rest_y) * 0.05)
            links.append(best)
        cost = new
        back.append(links)
    j = min(range(count), key=lambda i: cost[i])
    path = [j]
    for links in reversed(back):
        j = links[j]
        path.append(j)
    path.reverse()
    return {first + k: options[j] - rest_y for k, j in enumerate(path)}


# The left collarbone turns at most this far forward to bring the shoulder towards a haft the arm can't reach (degrees)
MOST_COLLAR_TURN = 35.0


def reach_with_collarbone(armature, action, relative, slides, center_in_hand, bone=WEAPON_BONE):
    """Where the fist's place on the haft is still out of the arm's reach, the collarbone turns the shoulder towards it
    (as a swordsman's shoulder comes forward), smoothed in time"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    upper, lower = armature.data.bones["UpperArm_L"], armature.data.bones["LowerArm_L"]
    reach = (upper.length + lower.length) * 0.97
    frames = sorted(slides)
    turns = []
    for frame in frames:
        scene.frame_set(frame)
        item = hand_pinning.world_matrix(armature, bone)
        wrist = (item @ Matrix.Translation((0.0, slides[frame], 0.0)) @ relative).translation
        collar = hand_pinning.world_matrix(armature, "Shoulder_L").translation
        shoulder = hand_pinning.world_matrix(armature, "UpperArm_L").translation
        gap = (wrist - shoulder).length - reach
        if gap <= 0.0:
            turns.append(Vector())
            continue
        arm_now = shoulder - collar
        wanted = wrist - collar
        full = arm_now.rotation_difference(wanted)
        # the turn that brings the shoulder 'gap' closer: try growing shares of the full turn
        chosen = None
        for degrees in range(3, int(MOST_COLLAR_TURN) + 1, 3):
            share = min(1.0, math.radians(degrees) / max(full.angle, 1e-6))
            turn = Quaternion().slerp(full, share)
            moved = collar + turn @ arm_now
            chosen = turn
            if (wrist - moved).length <= reach or share >= 1.0:
                break
        turns.append(Vector(chosen.axis) * chosen.angle)
    turns = gaussian_smooth(turns, SMOOTH_SIGMA)
    for frame, turn in zip(frames, turns):
        if turn.length < 1e-4:
            continue
        scene.frame_set(frame)
        world = hand_pinning.world_matrix(armature, "Shoulder_L").to_quaternion()
        hand_pinning.key_rotations(armature, {"Shoulder_L": Quaternion(turn.normalized(), turn.length) @ world}, frame)


def hold_left_on_haft(armature, actions, spacing, geometry, reference="Idle", bone=WEAPON_BONE):
    """Every action keeps the left fist on the haft: as it holds it in the reference pose (hand_pinning:
    left_fist_on_haft), slid along the haft to where the arm reaches it (slide_positions), turned around the haft
    to where its wrist bends least"""
    left, haft, right_center = left_grip_by_mirror(armature, bone)
    relative = hand_pinning.left_fist_on_haft(armature, bone, left, haft, right_center, spacing, bpy.data.actions[reference])
    center_in_hand = hand_pinning.rest_world_matrix(armature, "Hand_L").inverted() @ left.center
    along_in_hand = hand_pinning.rest_world_matrix(armature, "Hand_L").to_quaternion().inverted() @ left.along
    for action in actions:
        slides = slide_positions(armature, action, relative, geometry, spacing, center_in_hand, bone)
        first, last = (int(f) for f in action.frame_range)

        reach_with_collarbone(armature, action, relative, slides, center_in_hand, bone)

        def target(armature, progress, slides=slides, first=first, last=last):
            frame = first + int(round(progress * (last - first)))
            item = hand_pinning.world_matrix(armature, bone)
            return item @ Matrix.Translation((0.0, slides[frame], 0.0)) @ relative
        hand_pinning.pin_hands(armature, action, [hand_pinning.HandPin("_L", target, free_turn=(along_in_hand, center_in_hand))])
    return left


# ========== Measures ==========


def wrist_bend_now(armature, side):
    hand = armature.matrix_world @ armature.pose.bones["Hand" + side].matrix
    straight = hand.to_quaternion() @ hand_pinning.forearm_in_hand(armature, side)
    actual = (armature.matrix_world @ armature.pose.bones["LowerArm" + side].matrix).translation - hand.translation
    return math.degrees(straight.angle(actual.normalized(), 0.0))


def measure(armature, action, capsules, geometry, left_grip=None, bone=WEAPON_BONE):
    """Per clip: blade in the body (frames, deepest cm, where), the left fist's distance from the haft (cm, worst),
    the wrists' worst bends (degrees)"""
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    inside, deepest, where = [], 0.0, {}
    grip_error, bends = 0.0, {"_L": 0.0, "_R": 0.0}
    center_in_hand = None
    if left_grip is not None:
        center_in_hand = hand_pinning.rest_world_matrix(armature, "Hand_L").inverted() @ left_grip.center
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        depth, name = blade_depth(armature, capsules, geometry)
        if depth > DEPTH_LIMIT:
            inside.append(frame)
            where[name] = where.get(name, 0) + 1
        deepest = max(deepest, depth)
        for side in bends:
            bends[side] = max(bends[side], wrist_bend_now(armature, side))
        if center_in_hand is not None:
            fist = (armature.matrix_world @ armature.pose.bones["Hand_L"].matrix) @ center_in_hand
            item = armature.matrix_world @ armature.pose.bones[bone].matrix
            local = item.inverted() @ fist
            along = min(max(local.y, geometry.pommel), geometry.guard)
            grip_error = max(grip_error, (local - Vector((0.0, along, 0.0))).length)
    frames = last - first + 1
    return {
        "frames": frames,
        "blade_in_body_frames": len(inside),
        "blade_in_body_share": round(len(inside) / frames, 3),
        "blade_deepest_cm": round(deepest * 100, 1),
        "blade_in": dict(sorted(where.items(), key=lambda item: -item[1])),
        "left_fist_off_haft_cm": round(grip_error * 100, 1),
        "wrist_bend_left_deg": round(bends["_L"]),
        "wrist_bend_right_deg": round(bends["_R"]),
    }


def channel_curves(action):
    """Every F-curve of an action (Blender 5 keeps them in the layers' channel bags)"""
    curves = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    return curves


def reverse(action):
    """The clip played backwards (a walk forward becomes a walk back facing ahead: the casters' own walks backed
    away side-on, like fencers)"""
    first, last = action.frame_range
    for curve in channel_curves(action):
        for key in curve.keyframe_points:
            key.co.x = first + last - key.co.x
            left, right = key.handle_left.copy(), key.handle_right.copy()
            key.handle_left = (first + last - right.x, right.y)
            key.handle_right = (first + last - left.x, left.y)
        curve.keyframe_points.sort()
        curve.update()


def mirror_name(name):
    for a, b in (("_L", "_R"), ("_R", "_L"), (".L", ".R"), (".R", ".L")):
        if name.endswith(a):
            return name[:-len(a)] + b
    for a, b in (("Left", "Right"), ("Right", "Left")):
        if name.startswith(a):
            return b + name[len(a):]
    return name


def mirror(armature, source, target):
    """'target' becomes 'source' mirrored left to right (a side step to the right from one to the left: the casters'
    step right walked side-on, facing the way it went). Each bone takes its counterpart's pose mirrored across the
    body's middle (X = the character's right); the rig is symmetric. Returns the worst rest mismatch of a pair (m, degrees)"""
    scene = bpy.context.scene
    flip = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
    bones = armature.pose.bones
    mismatch, turned = 0.0, 0.0
    for bone in armature.data.bones:
        other = armature.data.bones.get(mirror_name(bone.name))
        if other is not None and other is not bone:
            mismatch = max(mismatch, (flip @ other.head_local - bone.head_local).length)
            rest = (flip @ other.matrix_local @ flip).to_quaternion()
            angle = math.degrees(rest.rotation_difference(bone.matrix_local.to_quaternion()).angle)
            turned = max(turned, min(angle, 360.0 - angle))
    depth = {}
    for bone in armature.data.bones:
        depth[bone.name] = len(bone.parent_recursive)
    levels = sorted(set(depth.values()))
    first, last = (int(f) for f in source.frame_range)
    # A bone held on one side only (the staff in the left fist) stays in its own hand as it was held there
    lone = {b.name for b in bones if mirror_name(b.name) != b.name and mirror_name(b.name) not in bones}
    poses, bases = [], []
    armature.animation_data.action = source
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        poses.append({b.name: b.matrix.copy() for b in bones})
        bases.append({name: bones[name].matrix_basis.copy() for name in lone})
    for curve in channel_curves(target):
        curve.keyframe_points.clear()
    armature.animation_data.action = target
    for bone in bones:
        bone.rotation_mode = "QUATERNION"
    for index, frame in enumerate(range(first, last + 1)):
        pose = poses[index]
        for level in levels:
            for bone in bones:
                if depth[bone.name] != level:
                    continue
                if bone.name in lone:
                    bone.matrix_basis = bases[index][bone.name]
                else:
                    bone.matrix = flip @ pose.get(mirror_name(bone.name), pose[bone.name]) @ flip
            bpy.context.view_layer.update()
        for bone in bones:
            bone.keyframe_insert("rotation_quaternion", frame=frame)
            bone.keyframe_insert("location", frame=frame)
    return round(mismatch, 3), round(turned, 1)


def settle_into(armature, action, reference="Idle", share=0.3, root="Hips", at_start=False):
    """The clip's last 'share' eased into the reference's first pose, every bone (and the root's place): a clip that
    ends elsewhere (rising from a bonfire with the sword in one fist across the hips) no longer snaps into the stance
    the game blends to next. Smoothstep weights, the motion before untouched. 'at_start': the first 'share' eased out
    of that pose instead (a blow that starts from another stance)"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    armature.animation_data.action = bpy.data.actions[reference]
    scene.frame_set(int(bpy.data.actions[reference].frame_range[0]))
    target = {b.name: (b.rotation_quaternion.copy(), b.location.copy()) for b in bones}
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(1, int(round((last - first) * share)))
    start, end = (first, first + span) if at_start else (last - span, last)
    frames = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        frames.append((frame, {b.name: (b.rotation_quaternion.copy(), b.location.copy()) for b in bones}))
    for frame, pose in frames:
        t = (frame - start) / max(1, end - start)
        if at_start:
            t = 1.0 - t
        weight = t * t * (3.0 - 2.0 * t)
        for bone in bones:
            rotation, location = pose[bone.name]
            goal_rotation, goal_location = target[bone.name]
            if rotation.dot(goal_rotation) < 0.0:
                goal_rotation = -goal_rotation
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = rotation.slerp(goal_rotation, weight)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
            if bone.name == root or location.length > 1e-6 or goal_location.length > 1e-6:
                bone.location = location.lerp(goal_location, weight)
                bone.keyframe_insert("location", frame=frame)


def smooth_join(armature, action, join, look_back=3, root="Hips"):
    """The seam where a clip was played on after another (append_clip: 'join' is its first frame) eased (the hollow
    knight's cut popped up to standing where its recovery began: the reviews of the moves in a fight, 2026-12-04).
    Mesh2Motion's cuts end with a snap of their own - a frame or two before the join the hips leap 0.3-0.45 m and the
    recovery starts back near where they were: the frames from 'look_back' before the join to just after it where the
    hips move far more than the cut otherwise does are bridged, every bone eased from the pose before them to the one
    after them (smoothstep). Returns the first and last frame bridged and the largest step of the hips found"""
    scene = bpy.context.scene
    bones = armature.pose.bones
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)

    def hips_at(frame):
        scene.frame_set(frame)
        return bones[root].head.copy()

    start = max(first + 2, join - look_back)
    places = {frame: hips_at(frame) for frame in range(start - 3, min(join + 2, last) + 1)}
    steps = {frame: (places[frame] - places[frame - 1]).length for frame in range(start - 2, min(join + 2, last) + 1)}
    usual = sorted(steps.values())[len(steps) // 2]
    biggest = max(steps.values())
    jumping = [frame for frame, step in steps.items() if frame >= start and step > max(usual * 2.0, biggest * 0.3)]
    if not jumping:
        return join, join, round(biggest, 3)
    # (the bridge runs from the last good frame before the jump to the first after it, a frame more on each side)
    bridge_from, bridge_to = min(jumping) - 2, min(max(jumping) + 1, last)

    def pose_at(frame):
        scene.frame_set(frame)
        return {b.name: (b.rotation_quaternion.copy(), b.location.copy()) for b in bones}

    before, after = pose_at(bridge_from), pose_at(bridge_to)
    for frame in range(bridge_from + 1, bridge_to):
        t = (frame - bridge_from) / (bridge_to - bridge_from)
        weight = t * t * (3.0 - 2.0 * t)
        for bone in bones:
            (rotation_before, location_before), (rotation_after, location_after) = before[bone.name], after[bone.name]
            if rotation_before.dot(rotation_after) < 0.0:
                rotation_after = -rotation_after
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = rotation_before.slerp(rotation_after, weight)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
            if location_before.length > 1e-6 or location_after.length > 1e-6:
                bone.location = location_before.lerp(location_after, weight)
                bone.keyframe_insert("location", frame=frame)
    return bridge_from + 1, bridge_to - 1, round(biggest, 3)


def append_clip(action, extra):
    """'extra' played on after 'action' (Mesh2Motion's cuts end with the blade raised: their recovery is a clip of its
    own), its keys moved to start a frame after the action's last"""
    first, last = action.frame_range
    offset = last + 1 - extra.frame_range[0]
    curves = {(c.data_path, c.array_index): c for c in channel_curves(action)}
    bag = action.layers[0].strips[0].channelbags[0]
    first_put = None
    for curve in channel_curves(extra):
        # (the root curves go on from where the action's end: root_motion.append, called before)
        if curve.data_path.startswith('["root_'):
            continue
        target = curves.get((curve.data_path, curve.array_index))
        if target is None:
            target = bag.fcurves.new(curve.data_path, index=curve.array_index)
        for key in curve.keyframe_points:
            target.keyframe_points.insert(key.co.x + offset, key.co.y, options={"FAST"})
            first_put = key.co.x + offset if first_put is None else min(first_put, key.co.x + offset)
        target.update()
    action.frame_range = (first, last + 1 + extra.frame_range[1] - extra.frame_range[0])
    # The frame the extra begins on: its keys can start before its range (Mesh2Motion's recoveries have a key a frame
    # early, which landed on the action's last frame - the seam smooth_join must ease, a frame before last + 1)
    return int(round(first_put)) if first_put is not None else int(last) + 1
