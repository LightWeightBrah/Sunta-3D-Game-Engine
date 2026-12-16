"""
Rigs a character generated in separate parts (Meshy Smart Topology: the body with its armor, the cape, the tabard and
small plates each a loose piece) on an existing skeleton with its clips.

    blender --background --factory-startup --python Tools/Blender/rig_parts.py -- \
        --skeleton Projects/GraveCrown/res/Models/Characters/GraveKing/grave_king.gltf \
        --parts Tools/Blender/Generated/GraveCrown/grave_king_smart.glb --out out/rig_parts/GraveKing

Steps:
    1. the parts model is scaled to the skeleton's character (height), stood on the ground, centred on the hips
    2. its pieces are told apart: the biggest is the body; a big piece hanging behind it is the cape; a piece hanging
       in front of the hips between the legs is the tabard; every other piece is a rigid plate
    3. the skeleton's joints are moved into the middle of the body's limbs and trunk (only across the bone, so the
       bones keep their direction and the clips their look)
    4. weights: the body - bone heat on a closed copy of the body piece alone; the cape - a grid of chains (rerig);
       the tabard - a chain from the hips; a rigid plate - all of it on the one bone nearest to its middle
The result (one mesh, the clips kept) is written as glTF for weight_check and rig_compare
"""

import argparse
import os
import sys

import bmesh
import bpy
import numpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rerig  # noqa: E402
from skin_zones import BODY, CAPE, LOIN  # noqa: E402

RIGID = 3


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skeleton", required=True, help="a rigged model whose armature and clips are used")
    parser.add_argument("--parts", required=True, help="the model in parts (GLB)")
    parser.add_argument("--out", required=True)
    parser.add_argument("--smooth", type=int, default=0, help="rounds of smoothing of the body's weights")
    parser.add_argument("--neighbours", type=int, default=1, help="1: body weights only from the main bone's neighbours")
    parser.add_argument("--voxel", type=float, default=0.02, help="size of the closed copy's voxels (m)")
    parser.add_argument("--collar", type=float, default=0.0, help="0: none; share of the collarbone's turn for the trunk")
    parser.add_argument("--armpit", type=float, default=0.0, help="0: no helpers; share of the arm's turn they take")
    parser.add_argument("--armpit-band", type=float, default=0.1)
    parser.add_argument("--spine-band", type=float, default=0.12, help="0: off; blend width between spine bones (m)")
    parser.add_argument("--limb-band", type=float, default=0.0, help="0: off; scale of the joint blend widths")
    parser.add_argument("--near-ratio", type=float, default=0.0, help="0: off; weights only from bones this close")
    parser.add_argument("--near-margin", type=float, default=0.03)
    parser.add_argument("--recenter", type=float, default=1.0, help="how far the joints move to the limbs' middle (0..1)")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def world_points(mesh):
    co = numpy.empty(len(mesh.data.vertices) * 3)
    mesh.data.vertices.foreach_get("co", co)
    matrix = numpy.array(mesh.matrix_world)
    return co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def apply_transform(obj):
    rerig.select_only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def pieces_of(mesh):
    """Index of the loose piece (after welding the UV seams) of every vertex, and the pieces' sizes"""
    rerig.select_only([mesh])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005)
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.verts.ensure_lookup_table()
    piece = numpy.full(len(bm.verts), -1)
    count = 0
    for v in bm.verts:
        if piece[v.index] >= 0:
            continue
        stack = [v]
        piece[v.index] = count
        while stack:
            a = stack.pop()
            for e in a.link_edges:
                b = e.other_vert(a)
                if piece[b.index] < 0:
                    piece[b.index] = count
                    stack.append(b)
        count += 1
    bm.free()
    return piece


def classify(points, piece, armature):
    """Zone per vertex: BODY (the biggest piece), CAPE, LOIN or RIGID"""
    sizes = numpy.bincount(piece)
    body = int(numpy.argmax(sizes))
    bones = armature.data.bones
    matrix = armature.matrix_world
    hips = numpy.array(tuple(matrix @ bones["Hips"].head_local))
    chest = numpy.array(tuple(matrix @ bones["Chest"].head_local))
    knees = numpy.array(tuple(matrix @ bones["Shin_L"].head_local))
    body_points = points[piece == body]
    body_y = float(numpy.median(body_points[:, 1]))
    zones = numpy.full(len(points), RIGID)
    zones[piece == body] = BODY
    named = {}
    for p in range(len(sizes)):
        if p == body:
            continue
        own = points[piece == p]
        low, high = own.min(axis=0), own.max(axis=0)
        middle = own.mean(axis=0)
        tall = high[2] - low[2]
        # a cape: big, tall (from the shoulders far down) and wide
        wide = high[0] - low[0]
        # (it may wrap round the shoulders and hang at the sides, so its middle is not always behind the body)
        if sizes[p] > 0.1 * sizes[body] and tall > 0.4 * chest[2] and wide > 0.3:
            zones[piece == p] = CAPE
            named[p] = "cape"
        # a tabard: in the middle, in front, hanging from the belt towards the knees
        elif (abs(middle[0] - hips[0]) < 0.08 and middle[1] > body_y and high[2] > knees[2] and low[2] < hips[2]
              and tall > 0.25 * (hips[2] - knees[2])):
            zones[piece == p] = LOIN
            named[p] = "tabard"
    print("[rig_parts] pieces", len(sizes), "body", int(sizes[body]), {k: int(sizes[k]) for k in named}, named, flush=True)
    return zones


def face_of(points, zones):
    """Which way the body faces along Y (+1 or -1): its cape hangs behind"""
    cape = points[zones == CAPE]
    body = points[zones == BODY]
    if len(cape) == 0:
        return 1.0
    return 1.0 if cape[:, 1].mean() < body[:, 1].mean() else -1.0


def place(parts, armature, height_of_skeleton_model):
    """Scale to the height, stand on the ground, centre on x"""
    points = world_points(parts)
    scale = height_of_skeleton_model / float(points[:, 2].max() - points[:, 2].min())
    parts.scale = parts.scale * scale
    apply_transform(parts)
    points = world_points(parts)
    parts.location = Vector((-(points[:, 0].max() + points[:, 0].min()) / 2, 0.0, -points[:, 2].min()))
    apply_transform(parts)


def align_depth(parts, armature, zones):
    """Moves the model along Y so the body's middle at the hips and the chest is where those bones are"""
    points = world_points(parts)
    body = points[zones == BODY]
    shifts = []
    for name in ("Hips", "Spine", "Chest"):
        joint = armature.matrix_world @ armature.data.bones[name].head_local
        slab = body[numpy.abs(body[:, 2] - joint.z) < 0.04]
        slab = slab[numpy.abs(slab[:, 0] - joint.x) < 0.2]
        if len(slab):
            shifts.append(joint.y - 0.5 * (slab[:, 1].min() + slab[:, 1].max()))
    parts.location.y += float(numpy.median(shifts))
    apply_transform(parts)


def recenter_joints(armature, body_points, amount):
    """Each joint of the limbs and trunk moves (across its bone only) to the middle of the body around it"""
    chains = ["Hips", "Spine_Low", "Spine", "Chest", "Neck", "Head",
              "Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L", "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R",
              "Thigh_L", "Shin_L", "Foot_L", "Thigh_R", "Shin_R", "Foot_R"]
    rerig.select_only([armature])
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    inverse = armature.matrix_world.inverted()
    moved = {}
    # the hands carry their fingers and held items (the weapon bone): those keep their place in the hand
    hands_before = {name: bones[name].matrix.copy() for name in ("Hand_L", "Hand_R") if name in bones}
    carried_before = {child.name: child.matrix.copy()
                      for name in hands_before for child in bones[name].children_recursive}
    for name in chains:
        if name not in bones:
            continue
        bone = bones[name]
        head = armature.matrix_world @ bone.head
        tail = armature.matrix_world @ bone.tail
        axis = (tail - head).normalized()
        offsets = body_points - numpy.array(tuple(head))
        along = offsets @ numpy.array(tuple(axis))
        across = offsets - numpy.outer(along, numpy.array(tuple(axis)))
        distance = numpy.linalg.norm(across, axis=1)
        radius = 0.12 if name.startswith(("Hips", "Spine", "Chest", "Neck", "Head")) else 0.09
        near = (numpy.abs(along) < 0.025) & (distance < radius)
        if near.sum() < 12:
            continue
        ring = body_points[near]
        middle = 0.5 * (ring.min(axis=0) + ring.max(axis=0))
        shift = Vector(middle.tolist()) - head
        shift -= axis * shift.dot(axis)
        # the trunk only moves forward/back (y): its x is the body's middle line
        if name.startswith(("Hips", "Spine", "Chest", "Neck", "Head")):
            shift.x = 0.0
        shift *= amount
        if shift.length > 0.08:
            continue
        new_head = inverse @ (head + shift)
        bone.head = new_head
        if bone.parent and bone.use_connect:
            bone.parent.tail = new_head
        moved[name] = round(shift.length * 100, 1)
    # (a moved hand would leave its weapon hanging beside it, off the fist)
    for hand, before in hands_before.items():
        change = bones[hand].matrix @ before.inverted()
        for child in bones[hand].children_recursive:
            child.matrix = change @ carried_before[child.name]
    bpy.ops.object.mode_set(mode="OBJECT")
    print("[rig_parts] joints moved (cm)", moved, flush=True)


def rigid_weights(mesh, armature, zones, piece):
    """Every rigid piece on the bone nearest to its middle"""
    names = [b.name for b in armature.data.bones if not b.name.startswith(rerig.CLOTH_PREFIXES + rerig.NOT_SKINNED)]
    matrix = armature.matrix_world
    heads = numpy.array([tuple(matrix @ armature.data.bones[n].head_local) for n in names])
    tails = numpy.array([tuple(matrix @ armature.data.bones[n].tail_local) for n in names])
    points = world_points(mesh)
    result = {}
    for p in numpy.unique(piece[zones == RIGID]).tolist():
        members = numpy.nonzero((piece == p) & (zones == RIGID))[0]
        middle = points[members].mean(axis=0)
        along = tails - heads
        t = numpy.clip(((middle - heads) * along).sum(axis=1) / numpy.maximum((along * along).sum(axis=1), 1e-12), 0, 1)
        nearest = names[int(numpy.argmin(numpy.linalg.norm(middle - (heads + along * t[:, None]), axis=1)))]
        group = mesh.vertex_groups.get(nearest) or mesh.vertex_groups.new(name=nearest)
        for index in members.tolist():
            for slot in list(mesh.data.vertices[index].groups):
                mesh.vertex_groups[slot.group].remove([index])
            group.add([index], 1.0, "REPLACE")
        result[p] = nearest
    print("[rig_parts] rigid pieces:", result, flush=True)


LIMB_CHAINS = [
    # (bones from the body outwards, blend width at each joint in meters: between chain[k-1] and chain[k])
    (("Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L"), (0.10, 0.10, 0.06)),
    (("Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R"), (0.10, 0.10, 0.06)),
    (("Hips", "Thigh_L", "Shin_L", "Foot_L", "Toe_L"), (0.12, 0.10, 0.07, 0.04)),
    (("Hips", "Thigh_R", "Shin_R", "Foot_R", "Toe_R"), (0.12, 0.10, 0.07, 0.04)),
]


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


def limb_weights(mesh, armature, zones, scale_width=1.0):
    """Arms and legs weighted like a tube: each vertex of a limb (its main bone one of the chain's, past the first)
    belongs to its bone, and two bones blend only in an even band around their joint (smoothstep over 'width' along
    the limb). Bone heat spreads unevenly over lumpy armor and wrinkles it in the bends; a band keeps the plates whole
    and bends the joint evenly. Fingers keep their heat weights"""
    matrix = armature.matrix_world
    names = {g.index: g.name for g in mesh.vertex_groups}
    points = world_points(mesh)
    changed = 0
    for chain, widths in LIMB_CHAINS:
        if any(b not in armature.data.bones for b in chain):
            continue
        heads = [numpy.array(tuple(matrix @ armature.data.bones[b].head_local)) for b in chain]
        tails = [numpy.array(tuple(matrix @ armature.data.bones[b].tail_local)) for b in chain]
        members = set(chain[1:])
        for vertex in mesh.data.vertices:
            if zones[vertex.index] != BODY or not vertex.groups:
                continue
            main = names[max(vertex.groups, key=lambda slot: slot.weight).group]
            if main not in members:
                continue
            k = chain.index(main)
            p = points[vertex.index]
            # where along its bone: t < 0 before the head (towards the parent), > length past the tail
            axis = tails[k] - heads[k]
            length = float(numpy.linalg.norm(axis))
            t = float((p - heads[k]) @ axis) / max(length, 1e-6)
            weights = {}
            w_in = widths[k - 1] * scale_width
            # blend with the parent around the head
            share_parent = 1.0 - smoothstep((t + w_in / 2) / max(w_in, 1e-6))
            # blend with the child around the tail
            share_child = 0.0
            if k + 1 < len(chain):
                w_out = widths[k] * scale_width
                share_child = smoothstep((t - length + w_out / 2) / max(w_out, 1e-6))
            weights[chain[k - 1]] = share_parent
            if k + 1 < len(chain):
                weights[chain[k + 1]] = share_child
            weights[main] = max(0.0, 1.0 - share_parent - share_child)
            # fingers of a hand keep theirs: only the hand's own skin is reshaped
            for slot in list(vertex.groups):
                if names[slot.group].startswith("Finger"):
                    weights = None
                    break
            if weights is None:
                continue
            for slot in list(vertex.groups):
                mesh.vertex_groups[slot.group].remove([vertex.index])
            for name, weight in weights.items():
                if weight > 0.001:
                    group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
                    group.add([vertex.index], weight, "REPLACE")
            changed += 1
    print(f"[rig_parts] limb band weights on {changed} vertices", flush=True)


SPINE = ("Hips", "Spine_Low", "Spine", "Chest")


def spine_weights(mesh, armature, zones, width=0.15):
    """The trunk weighted in even horizontal bands: a vertex whose main bone is one of the spine's takes it and the
    next one up or down blended by height (smoothstep over 'width' around each joint). The torso then twists evenly
    from the hips to the chest instead of in the lumps bone heat leaves on the armor"""
    matrix = armature.matrix_world
    if any(b not in armature.data.bones for b in SPINE):
        return
    joints = [float((matrix @ armature.data.bones[b].head_local).z) for b in SPINE[1:]]
    names = {g.index: g.name for g in mesh.vertex_groups}
    points = world_points(mesh)
    changed = 0
    for vertex in mesh.data.vertices:
        if zones[vertex.index] != BODY or not vertex.groups:
            continue
        main = names[max(vertex.groups, key=lambda slot: slot.weight).group]
        if main not in SPINE:
            continue
        z = points[vertex.index, 2]
        # how far up the spine: 0 = Hips ... 3 = Chest, blended over 'width' at each joint
        weights = {SPINE[0]: 1.0}
        for k, joint in enumerate(joints):
            share = smoothstep((z - joint + width / 2) / width)
            if share <= 0.0:
                break
            below = SPINE[k]
            above = SPINE[k + 1]
            carried = weights.pop(below)
            weights[below] = carried * (1.0 - share)
            weights[above] = carried * share
        others = [(names[slot.group], slot.weight) for slot in vertex.groups if names[slot.group] not in SPINE]
        kept = sum(w for _, w in others)
        for slot in list(vertex.groups):
            mesh.vertex_groups[slot.group].remove([vertex.index])
        for name, weight in list(weights.items()) + others:
            scale = 1.0 if name not in SPINE else (1.0 - kept)
            if weight * scale > 0.001:
                group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
                group.add([vertex.index], weight * scale, "REPLACE")
        changed += 1
    print(f"[rig_parts] spine band weights on {changed} vertices", flush=True)


def add_armpit_helpers(mesh, armature, zones, share=0.5, band=0.1, bone_prefix="UpperArm", helper_prefix="Armpit"):
    """Armpit helper bones (as game rigs have them): 'Armpit_L/R' sits on the upper arm's joint, child of the
    collarbone, and in every clip turns 'share' of the upper arm's turn (baked as keys, so the engine just plays
    them). The flank and armpit - body vertices pulled by the upper arm but belonging to the trunk, and the top
    'band' meters of the arm - hand their upper-arm weight (all of it on the trunk, fading out down the arm) to the
    helper: a swing across the chest then drags the side of the chest half as far, without a fold"""
    names = {}
    rerig.select_only([armature])
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    for side in ("L", "R"):
        arm = bones.get(f"{bone_prefix}_{side}")
        if arm is None or arm.parent is None:
            continue
        helper = bones.new(f"{helper_prefix}_{side}")
        helper.head = arm.head.copy()
        helper.tail = arm.head + (arm.tail - arm.head) * 0.5
        helper.roll = arm.roll
        helper.parent = arm.parent
        helper.use_connect = False
        names[side] = (arm.name, helper.name)
    bpy.ops.object.mode_set(mode="OBJECT")
    if not names:
        return

    # the keys: in every clip, half the upper arm's turn
    from mathutils import Quaternion
    poses = armature.pose.bones
    for side, (arm_name, helper_name) in names.items():
        poses[helper_name].rotation_mode = "QUATERNION"
    keyed = 0
    for action in bpy.data.actions:
        armature.animation_data.action = action
        start, end = (int(round(v)) for v in action.frame_range)
        for frame in range(start, end + 1):
            bpy.context.scene.frame_set(frame)
            for side, (arm_name, helper_name) in names.items():
                arm_pose = poses[arm_name]
                turn = arm_pose.rotation_quaternion.copy() if arm_pose.rotation_mode == "QUATERNION"                     else arm_pose.rotation_euler.to_quaternion()
                poses[helper_name].rotation_quaternion = Quaternion().slerp(turn, share)
                poses[helper_name].keyframe_insert("rotation_quaternion", frame=frame)
                keyed += 1
    armature.animation_data.action = None
    for pose in poses:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)

    # the weights
    groups = {g.index: g.name for g in mesh.vertex_groups}
    matrix = armature.matrix_world
    points = world_points(mesh)
    moved = 0
    for side, (arm_name, helper_name) in names.items():
        helper_group = mesh.vertex_groups.get(helper_name) or mesh.vertex_groups.new(name=helper_name)
        arm_group = mesh.vertex_groups.get(arm_name)
        if arm_group is None:
            continue
        head = numpy.array(tuple(matrix @ armature.data.bones[arm_name].head_local))
        tail = numpy.array(tuple(matrix @ armature.data.bones[arm_name].tail_local))
        axis = (tail - head) / max(float(numpy.linalg.norm(tail - head)), 1e-6)
        arm_chain = {arm_name, f"UpperArm_{side}", f"LowerArm_{side}", f"Hand_{side}", f"Armpit_{side}"}
        for vertex in mesh.data.vertices:
            if zones[vertex.index] != BODY:
                continue
            slot = next((g for g in vertex.groups if g.group == arm_group.index), None)
            if slot is None or slot.weight <= 0.0:
                continue
            main = groups[max(vertex.groups, key=lambda g: g.weight).group]
            if main in arm_chain:
                along = float((points[vertex.index] - head) @ axis)
                part = 1.0 - smoothstep(along / band) if band > 0 else 0.0
            else:
                part = 1.0
            if part <= 0.0:
                continue
            taken = slot.weight * part
            arm_group.add([vertex.index], slot.weight - taken, "REPLACE")
            helper_group.add([vertex.index], taken, "ADD")
            moved += 1
    print(f"[rig_parts] {helper_prefix} helpers {list(names)}: {keyed} keys, {moved} vertices", flush=True)


def finger_weights(mesh, armature, zones, reach=0.16, thumb_reach=0.035, blend=0.025):
    """Fingers that close round a hilt. The skeleton's hand is a mitten: an index chain (Finger_Index_1..4) for all
    four fingers and a thumb chain. Bone heat on the closed copy melts the fingers into the palm, so they would stay
    open and a held sword would float beside the hand. Here every vertex of the hand past the knuckles goes to the
    index chain by how far along the hand it is (all four fingers bend together), the thumb's vertices (close to the
    thumb chain) to the thumb chain by the nearest of its bones; joints blend over 'blend' meters"""
    matrix = armature.matrix_world
    names = {g.index: g.name for g in mesh.vertex_groups}
    points = world_points(mesh)
    changed = 0
    for side in ("L", "R"):
        hand = f"Hand_{side}"
        index = [f"Finger_Index_{k}_{side}" for k in range(1, 5)]
        thumb = [f"Finger_Thumb_{k}_{side}" for k in range(1, 5)]
        if any(b not in armature.data.bones for b in [hand] + index):
            continue
        def head(b):
            return numpy.array(tuple(matrix @ armature.data.bones[b].head_local))
        def tail(b):
            return numpy.array(tuple(matrix @ armature.data.bones[b].tail_local))
        knuckle = head(index[0])
        wrist = head(hand)
        axis = (knuckle - wrist) / max(float(numpy.linalg.norm(knuckle - wrist)), 1e-6)
        # the index chain's joints, measured along the hand from the knuckle
        joints = [float((head(b) - knuckle) @ axis) for b in index] + [float((tail(index[-1]) - knuckle) @ axis)]
        thumb_heads = [head(b) for b in thumb if b in armature.data.bones]
        thumb_tails = [tail(b) for b in thumb if b in armature.data.bones]
        hand_family = {hand} | set(index) | set(thumb)
        for vertex in mesh.data.vertices:
            if zones[vertex.index] != BODY or not vertex.groups:
                continue
            main = names[max(vertex.groups, key=lambda g: g.weight).group]
            if main not in hand_family:
                continue
            p = points[vertex.index]
            if float(numpy.linalg.norm(p - wrist)) > reach:
                continue
            weights = {}
            # thumb: near its chain
            if thumb_heads:
                distances = []
                for h, t in zip(thumb_heads, thumb_tails):
                    a = t - h
                    u = min(max(float((p - h) @ a) / max(float(a @ a), 1e-12), 0.0), 1.0)
                    distances.append(float(numpy.linalg.norm(p - (h + a * u))))
                k = int(numpy.argmin(distances))
                if distances[k] < thumb_reach:
                    weights[thumb[k]] = 1.0
            if not weights:
                along = float((p - knuckle) @ axis)
                if along < -blend:
                    continue
                # which index bone by how far along; blended at each joint
                weights = {}
                for k, bone in enumerate(index):
                    start, end = joints[k], joints[k + 1]
                    inside = min(max((along - (start - blend)) / (2 * blend), 0.0), 1.0) *                         (1.0 - min(max((along - (end - blend)) / (2 * blend), 0.0), 1.0) if k < 3 else 1.0)
                    if inside > 0.0:
                        weights[bone] = inside
                behind = 1.0 - min(max((along + blend) / (2 * blend), 0.0), 1.0)
                if behind > 0.0:
                    weights[hand] = behind
            total = sum(weights.values())
            if total <= 0.0:
                continue
            for slot in list(vertex.groups):
                mesh.vertex_groups[slot.group].remove([vertex.index])
            for name, weight in weights.items():
                group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
                group.add([vertex.index], weight / total, "REPLACE")
            changed += 1
    print(f"[rig_parts] finger weights on {changed} vertices", flush=True)


def fit_grip(mesh, armature, side="R", clip="Idle", frame=0, weapon_prefix="Weapon"):
    """The held item's bone moved so the hilt runs through the fist: in a frame where the hand is closed (the clip's),
    the middle of the curled fingers (the hole of the fist) is found and the weapon bone shifted across the blade's
    axis onto it (along the axis it stays). A weapon bone fitted to another model's hand would hold the hilt beside
    the fist"""
    hand = f"Hand_{side}"
    weapons = [b.name for b in armature.data.bones if b.name.startswith(weapon_prefix) and b.parent and b.parent.name == hand]
    action = bpy.data.actions.get(clip)
    if not weapons or action is None:
        return
    names = {g.index: g.name for g in mesh.vertex_groups}
    fingers = [v.index for v in mesh.data.vertices
               if any(names[s.group].startswith("Finger_Index_") and names[s.group].endswith(side) and s.weight > 0.5
                      for s in v.groups)]
    if len(fingers) < 20:
        return
    armature.animation_data.action = action
    bpy.context.scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = mesh.evaluated_get(depsgraph)
    hole = Vector(numpy.array([tuple(mesh.matrix_world @ evaluated.data.vertices[i].co) for i in fingers]).mean(axis=0))
    pose_hand = armature.matrix_world @ armature.pose.bones[hand].matrix
    for weapon in weapons:
        pose_weapon = armature.matrix_world @ armature.pose.bones[weapon].matrix
        # the blade's axis: the item's up (glTF +Y) is the bone's -Z... measured directly: the item frame is the bone
        # frame times Blender->glTF, whose third column (the item's +Z, the blade in Blender) is the bone's +Y
        origin = pose_weapon.translation
        axis = (pose_weapon.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        offset = hole - origin
        across = offset - axis * offset.dot(axis)
        # in the hand's own frame, so it can be applied to the rest pose
        across_in_hand = pose_hand.to_3x3().inverted() @ across
        armature.animation_data.action = None
        for pose in armature.pose.bones:
            pose.matrix_basis.identity()
        bpy.context.scene.frame_set(0)
        rerig.select_only([armature])
        bpy.ops.object.mode_set(mode="EDIT")
        bone = armature.data.edit_bones[weapon]
        hand_rest = armature.data.edit_bones[hand].matrix.to_3x3()
        shift = armature.matrix_world.inverted().to_3x3() @ (armature.matrix_world.to_3x3() @ (hand_rest @ across_in_hand))
        bone.head += shift
        bone.tail += shift
        bpy.ops.object.mode_set(mode="OBJECT")
        print(f"[rig_parts] {weapon} moved {across.length * 100:.1f} cm across the hilt into the fist", flush=True)
        armature.animation_data.action = action
        bpy.context.scene.frame_set(frame)
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)


def keep_to_near_bones(mesh, armature, zones, ratio=1.5, margin=0.03):
    """Body vertices drop the weights of bones much farther from them than their nearest bone (farther than
    'ratio' times its distance plus 'margin' meters): bone heat lets a collarbone pull the side of the chest below the
    armpit, which then stretches with every swing of the arm. The rest is normalised again"""
    names = [g.name for g in mesh.vertex_groups]
    matrix = armature.matrix_world
    segments = {}
    for name in names:
        if name in armature.data.bones:
            bone = armature.data.bones[name]
            segments[name] = (numpy.array(tuple(matrix @ bone.head_local)), numpy.array(tuple(matrix @ bone.tail_local)))
    points = world_points(mesh)
    dropped = 0
    for vertex in mesh.data.vertices:
        if zones[vertex.index] != BODY or len(vertex.groups) < 2:
            continue
        p = points[vertex.index]
        distances = {}
        for slot in vertex.groups:
            name = names[slot.group]
            if name not in segments:
                continue
            head, tail = segments[name]
            along = tail - head
            t = min(max(float((p - head) @ along) / max(float(along @ along), 1e-12), 0.0), 1.0)
            distances[slot.group] = float(numpy.linalg.norm(p - (head + along * t)))
        if not distances:
            continue
        nearest = min(distances.values())
        for slot in list(vertex.groups):
            if slot.group in distances and distances[slot.group] > nearest * ratio + margin:
                mesh.vertex_groups[slot.group].remove([vertex.index])
                dropped += 1
    print(f"[rig_parts] dropped {dropped} weights of far bones", flush=True)


def keep_to_neighbours(mesh, armature, zones, smooth_rounds=2, restrict=True):
    """Body vertices keep only the weights of their main bone, its parent and its children: bone heat leaks across
    the armpits and the neck (an arm's plate on the spine, a collarbone on the neck), and those pairs tear when the
    bones move apart. Then a light smoothing of the body's weights"""
    bones = armature.data.bones
    allowed = {}
    for bone in bones:
        near = {bone.name}
        if bone.parent:
            near.add(bone.parent.name)
        near.update(child.name for child in bone.children)
        allowed[bone.name] = near
    names = {g.index: g.name for g in mesh.vertex_groups}
    cut = 0
    for vertex in (mesh.data.vertices if restrict else []):
        if zones[vertex.index] != BODY or not vertex.groups:
            continue
        main = max(vertex.groups, key=lambda slot: slot.weight)
        keep = allowed.get(names[main.group], {names[main.group]})
        for slot in list(vertex.groups):
            if names[slot.group] not in keep:
                mesh.vertex_groups[slot.group].remove([vertex.index])
                cut += 1
    if smooth_rounds:
        rerig.select_only([mesh])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        for vertex in mesh.data.vertices:
            vertex.select = bool(zones[vertex.index] == BODY)
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        mesh.data.use_paint_mask_vertex = True
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=smooth_rounds)
        mesh.data.use_paint_mask_vertex = False
        bpy.ops.object.mode_set(mode="OBJECT")
    print(f"[rig_parts] removed {cut} weights to bones not next to the main one", flush=True)


def main():
    options = arguments()
    os.makedirs(options.out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(options.skeleton))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    old = [o for o in bpy.data.objects if o.type == "MESH"]
    height = float(max(world_points(m)[:, 2].max() for m in old))
    for m in old:
        bpy.data.objects.remove(m)
    if armature.animation_data:
        armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(options.parts))
    new = [o for o in bpy.data.objects if o not in before]
    parts = [o for o in new if o.type == "MESH"]
    for obj in new:
        if obj.type == "MESH":
            world = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = world
    if len(parts) > 1:
        rerig.select_only(parts)
        bpy.ops.object.join()
    parts = parts[0]
    for obj in new:
        if obj.name in bpy.data.objects and obj != parts:
            bpy.data.objects.remove(obj)
    apply_transform(parts)
    place(parts, armature, height)
    piece = pieces_of(parts)
    # the skeleton faces +Y: turn the model round if its toes point to -Y (the feet reach further forward than the
    # shins; the cape is no guide - it wraps round to the front at the sides)
    sizes = numpy.bincount(piece)
    points = world_points(parts)
    body = points[piece == int(numpy.argmax(sizes))]
    feet = body[body[:, 2] < 0.06 * height]
    shins = body[(body[:, 2] > 0.15 * height) & (body[:, 2] < 0.25 * height)]
    print("[rig_parts] facing check: feet y", round(float(feet[:, 1].mean()), 3), "shins y", round(float(shins[:, 1].mean()), 3), flush=True)
    if feet[:, 1].mean() < shins[:, 1].mean():
        # (glTF objects turn by quaternions: the euler angles would be ignored)
        parts.matrix_world = Matrix.Rotation(3.14159265, 4, "Z") @ parts.matrix_world
        apply_transform(parts)
        print("[rig_parts] turned round to face +Y", flush=True)
    zones = classify(world_points(parts), piece, armature)
    align_depth(parts, armature, zones)
    points = world_points(parts)
    recenter_joints(armature, points[zones == BODY], options.recenter)

    # bind and weight
    parts.parent = armature
    modifier = parts.modifiers.new("Armature", "ARMATURE")
    modifier.object = armature
    scale = 2.0 * float((armature.matrix_world @ armature.data.bones["Chest"].head_local).z
                        - (armature.matrix_world @ armature.data.bones["Hips"].head_local).z)
    proxy = rerig.body_proxy(parts, zones, options.voxel)
    rig = rerig.body_rig_copy(armature)
    covered = rerig.heat_on_proxy(proxy, rig)
    bpy.data.objects.remove(rig)
    print(f"[rig_parts] body heat covers {covered:.1%}", flush=True)
    parts.vertex_groups.clear()
    rerig.transfer_weights(parts, proxy)
    bpy.data.objects.remove(proxy)
    rerig.remove_cloth_bones(armature)
    cape = rerig.rig_cape(armature, parts, points, zones, scale)
    loin = rerig.rig_loin(armature, parts, points, zones, scale)
    keep_to_neighbours(parts, armature, zones, options.smooth, options.neighbours)
    if options.spine_band > 0:
        spine_weights(parts, armature, zones, options.spine_band)
    if options.limb_band > 0:
        limb_weights(parts, armature, zones, options.limb_band)
    if options.near_ratio > 0:
        keep_to_near_bones(parts, armature, zones, options.near_ratio, options.near_margin)
    finger_weights(parts, armature, zones)
    rigid_weights(parts, armature, zones, piece)
    fit_grip(parts, armature, "R")
    if options.armpit > 0:
        add_armpit_helpers(parts, armature, zones, options.armpit, options.armpit_band)
    if options.collar > 0:
        # the trunk's share of the collarbone: the side of the chest follows half its swing
        add_armpit_helpers(parts, armature, zones, options.collar, 0.0, "Shoulder", "Collar")
    rerig.finish(parts)
    unweighted = sum(1 for v in parts.data.vertices if not any(s.weight > 0 for s in v.groups))
    print("[rig_parts]", {"cape": len(cape), "loin": len(loin), "unweighted": unweighted}, flush=True)
    numpy.save(os.path.join(options.out, "zones.npy"), zones)
    rerig.export(armature, [parts], os.path.join(os.path.abspath(options.out), "model.gltf"))
    print("[rig_parts] done", flush=True)


main()
