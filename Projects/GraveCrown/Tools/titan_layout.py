"""The Earth Titan's burning valley (plan item 28, AIContext/autonomy/DESIGN_TITAN_CLIMB.md), called from build_scene.py
after the world is laid out and before stand_on_terrain lifts it.

Where: the empty south-east corner of the map, between the Chain Warden's court (its east wall x 22.5) and the eastern
mountains (x 64), z -137..-192. The way in leaves the old road by the last cairn (z ~-112), runs east-south-east past
two fires to a gap in a wall of cliffs (x 38-42, z -137): the titan's bonfire before it, the fog in it. Beyond the fog
the valley burns: fires and lava glow on its floor, smoke behind the titan, embers rising - and the titan kneels (stands,
while its clips are missing) in the middle of it, its back to the fog: from the gap the first view is its back, the
belt chain, the plates, the shrine on its shoulders against the southern mountains, the gold of a seal on its left heel.

The titan (Models/Titan/earth_titan, 3 m tall, x15 here; its clips by Tools/titan_clips.py) is no enemy:
Scripts/titan_fight.lua drives it. Everything on it is a child entity on one of its bones, set in the pose it is used
in (read_pose: the glTF's keys) - the ankle seal standing (Idle), the climb kneeling (Kneel_Hold), the shrine braced
(Brace) - and carried by its bone in every other pose. The bone carries the titan's x15, so every child has a scale of
1/15 (a bone drops its own import scale, EntityHierarchy::TryGetBoneWorldTransform).

The climb (gated by the seals, each a Health on a box the king's blade can reach, broken -> titan_fight.lua opens the
next part):
  ankle seal (left heel, from the ground) -> stagger, kneel -> TitanBeltChain, TitanBeltChainHigh (a rope from the
  Hips' belt, two lengths) -> TitanBackPlateLow (Spine02) -> TitanBackPlateHigh (Spine; the flank seal at its right
  end) -> the flank seal opens TitanPlateauEdge -> the rib plateau (a ledge on the Chest, a Moving Surface) -> the neck
  seal (from the plateau) -> the titan braces (the plateau rises under the shrine's slab), TitanShrineClimb (the slab's
  front) -> the shrine (a Moving Surface on the Chest) -> its door (TitanShrineDoor brings the God of Chains in) ->
  its own fog -> the duel -> the god slain: the titan collapses, the king is set down on the valley floor."""
import json
import math
import os
import struct

import terrain_map

TITAN_SCALE = 15.0
TITAN_POSITION = (43.0, -172.0)          # x, z (its origin, between its feet, on the ground)
TITAN_YAW = 0.0                          # it faces south (-Z), its back to the fog
# (its left foot stands on the flat of the court's ground (0 m), its right on a 1.5 m rise: it stands on the lower one,
# the right foot sunk into the rise)
TITAN_GROUND = 0.0

VALLEY_FOG = (40.0, -137.0)
VALLEY_BONFIRE = (34.5, -131.5)   # (off the line from the way in to the arch: E by the fog crosses it)
FALL_RETURN = (40.5, -145.0)            # where a king thrown off the titan is put down (inside the fog)
# Where the king is set down when the titan collapses (titan_fight.lua, in the cut of the collapse scene): by a fire on
# the valley's west side, ~5 m from its fallen body, looking east at its flank - it falls on its back to the north, its
# head by the gap, its arms across the valley at z ~-142 (the fall return lies under its chest). Nothing stands between
# him and the body (by the left leg a broken chain's anchor filled the last shot)
COLLAPSE_RETURN = (29.5, -149.5)
# its flank before him, low: the end of the collapse looks between them, at his head's height (looking up at the flank
# the king fell out of the bottom of the picture)
COLLAPSE_GAZE = (37.0, 2.0, -148.5)
# the arena of the fog (the valley, up to 30 m: the kneeling titan's back in it, the shrine braced on its shoulders above
# it - the God of Chains has his own fog and arena there, so the valley's fog never takes him for its boss)
VALLEY_CENTER, VALLEY_HALF = (43.0, 8.0, -164.5), (21.0, 22.0, 27.5)
# The God of Chains waits far over the valley (dormant, unseen, on a floor of his own) until the king reaches the
# shrine's door: titan_shrine_door.lua brings him into the shrine
GOD_WAITS = (43.0, 80.0, -176.0)

TITAN_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "res", "Models", "Titan", "earth_titan",
                           "earth_titan.gltf")
EMBER = [1.0, 0.45, 0.12]


# ========== Small 3D math (quaternions w, x, y, z; 3x3 matrices as rows) ==========

def q_axis(axis, degrees):
    half = math.radians(degrees) * 0.5
    s = math.sin(half)
    return (math.cos(half), axis[0] * s, axis[1] * s, axis[2] * s)


def q_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


def q_conj(q):
    return (q[0], -q[1], -q[2], -q[3])


def q_matrix(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def q_from_matrix(m):
    trace = m[0][0] + m[1][1] + m[2][2]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2
        q = (0.25 * s, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = ((m[2][1] - m[1][2]) / s, 0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s)
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = ((m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s)
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = ((m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s)
    length = math.sqrt(sum(c * c for c in q))
    return tuple(c / length for c in q)


def q_euler_degrees(q):
    """glm::eulerAngles (pitch x, yaw y, roll z) - only what the Inspector shows; the quaternion is what is used"""
    w, x, y, z = q
    pitch = math.atan2(2 * (y * z + w * x), w * w - x * x - y * y + z * z)
    yaw = math.asin(max(-1.0, min(1.0, -2 * (x * z - w * y))))
    roll = math.atan2(2 * (x * y + w * z), w * w + x * x - y * y - z * z)
    return [round(math.degrees(a), 4) for a in (pitch, yaw, roll)]


def m_vec(m, v):
    return [sum(m[r][c] * v[c] for c in range(3)) for r in range(3)]


def m_transpose(m):
    return [[m[c][r] for c in range(3)] for r in range(3)]


# ========== The titan's bind pose (its glTF) ==========

def read_bones():
    """Every node of the titan's glTF: name -> (position in the model, rotation without scale) in its bind pose"""
    with open(TITAN_MODEL, encoding="utf-8") as file:
        gltf = json.load(file)
    nodes = gltf["nodes"]
    bones = {}

    def walk(index, parent_q, parent_p):
        node = nodes[index]
        local_q = tuple(node.get("rotation", (0.0, 0.0, 0.0, 1.0)))
        local_q = (local_q[3], local_q[0], local_q[1], local_q[2])
        local_t = node.get("translation", (0.0, 0.0, 0.0))
        # (the rig's scales are 1: a bone's model transform without scale, as the engine reads it)
        p = [a + b for a, b in zip(parent_p, m_vec(q_matrix(parent_q), local_t))]
        q = q_mul(parent_q, local_q)
        if node.get("name"):
            bones[node["name"]] = (p, q)
        for child in node.get("children", []):
            walk(child, q, p)

    for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
        walk(root, (1.0, 0.0, 0.0, 0.0), [0.0, 0.0, 0.0])
    return bones


BONES = None
POSES = {}


def read_pose(clip, seconds):
    """Every node of the titan in a pose of one of its clips (its glTF's keys at 'seconds', between two keys linearly,
    the turns spherically): name -> (position in the model, rotation), as read_bones"""
    key = (clip, seconds)
    if key in POSES:
        return POSES[key]
    with open(TITAN_MODEL, encoding="utf-8") as file:
        gltf = json.load(file)
    with open(os.path.join(os.path.dirname(TITAN_MODEL), gltf["buffers"][0]["uri"]), "rb") as file:
        blob = file.read()

    def floats(index):
        accessor = gltf["accessors"][index]
        view = gltf["bufferViews"][accessor["bufferView"]]
        width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[accessor["type"]]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        values = struct.unpack_from("<%df" % (accessor["count"] * width), blob, start)
        return [values[i:i + width] for i in range(0, len(values), width)]

    animation = next(a for a in gltf["animations"] if a.get("name") == clip)
    local = {}
    for channel in animation["channels"]:
        sampler = animation["samplers"][channel["sampler"]]
        times = [t[0] for t in floats(sampler["input"])]
        values = floats(sampler["output"])
        t = min(max(seconds, times[0]), times[-1])
        k = next((i for i, time in enumerate(times) if time >= t), len(times) - 1)
        if k == 0:
            value = values[0]
        else:
            f = (t - times[k - 1]) / max(times[k] - times[k - 1], 1e-6)
            a, b = values[k - 1], values[k]
            if channel["target"]["path"] == "rotation":
                if sum(x * y for x, y in zip(a, b)) < 0.0:
                    b = [-x for x in b]
                value = [x + (y - x) * f for x, y in zip(a, b)]
                length = math.sqrt(sum(x * x for x in value))
                value = [x / length for x in value]
            else:
                value = [x + (y - x) * f for x, y in zip(a, b)]
        local.setdefault(channel["target"]["node"], {})[channel["target"]["path"]] = value

    nodes = gltf["nodes"]
    bones = {}

    def walk(index, parent_q, parent_p):
        node = nodes[index]
        keys = local.get(index, {})
        r = keys.get("rotation", node.get("rotation", (0.0, 0.0, 0.0, 1.0)))
        t = keys.get("translation", node.get("translation", (0.0, 0.0, 0.0)))
        p = [a + b for a, b in zip(parent_p, m_vec(q_matrix(parent_q), list(t)))]
        q = q_mul(parent_q, (r[3], r[0], r[1], r[2]))
        if node.get("name"):
            bones[node["name"]] = (p, q)
        for child in node.get("children", []):
            walk(child, q, p)

    for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
        walk(root, (1.0, 0.0, 0.0, 0.0), [0.0, 0.0, 0.0])
    POSES[key] = bones
    return bones


def titan_clips():
    with open(TITAN_MODEL, encoding="utf-8") as file:
        return [a.get("name", "") for a in json.load(file).get("animations", [])]


def on_bone(builder, titan, bone, name, offset, yaw=0.0, pitch=0.0, pose=None, **components):
    """A child of the titan on 'bone', at 'offset' meters from the titan's origin in its own frame (x right, y up, z back
    - the titan faces -Z), turned yaw (about up) then pitch (about its own x), at the scene's own size - so in the
    'pose' (clip, seconds) it is used in (None: the bind pose): there it stands where it is set and level, in the
    others it goes with its bone (the titan's clips hunch its back 50-70 degrees: a ledge set level in the bind pose
    leant like a roof in all of them)"""
    global BONES
    if BONES is None:
        BONES = read_bones()
    bone_p, bone_q = (read_pose(*pose) if pose else BONES)[bone]
    wanted_q = q_mul(q_axis((0.0, 1.0, 0.0), yaw), q_axis((1.0, 0.0, 0.0), pitch))
    model_p = [c / TITAN_SCALE for c in offset]
    local_p = m_vec(m_transpose(q_matrix(bone_q)), [a - b for a, b in zip(model_p, bone_p)])
    local_q = q_from_matrix(m_mul(m_transpose(q_matrix(bone_q)), q_matrix(wanted_q)))
    size = 1.0 / TITAN_SCALE
    entity = {"tag": {"name": name}, "transform": {
        "position": [round(c, 5) for c in local_p], "rotation": q_euler_degrees(local_q),
        "rotation_quaternion": [round(c, 7) for c in local_q], "scale": [size, size, size]}}
    entity.update(components)
    return builder.add(entity, parent=titan, bone=bone)


def m_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def solid(half, offset=(0.0, 0.0, 0.0), layer=1):
    """A box the camera passes through (a giant's limbs and plates sweep past the lens all the time)"""
    return {"half_extents": list(half), "is_trigger": False, "layer": layer, "local_offset": list(offset),
            "show_gizmos": False, "blocks_camera": False}


def climbable(half_width, half_height, enabled, rope=False, links=None, over=None, reach=1.6, hang=None):
    # (the numbers of the king's climbing clips: on a wall his hands 1.74 m over his feet and 0.42 m off it; on a rope
    # it beside his head, 0.13 m to his right; he stands 0.5 m in from the edge after the climb-over)
    data = {"is_enabled": enabled, "is_rope": rope, "half_width": half_width, "half_height": half_height,
            "hang_offset": list(hang or ((-0.13, -1.45, 0.30) if rope else (0.0, -1.74, 0.42))), "grab_reach": reach,
            "climb_speed": 0.31 if rope else 0.40, "shimmy_speed": 0.32, "can_climb_over": over is not None,
            "over_stand_offset": list(over or (0.0, 0.0, -0.5)), "grab_prompt": "Grab [E]"}
    for way, target in (links or {}).items():
        data["link_" + way] = target
    return data


# ========== The titan ==========

# Its body (meters from its origin, bind pose; from its mesh's cross-sections): (bone, name, center, half, tilt) - the
# limbs as boxes along their bones. Nothing on it hurts; they keep the king out of it and stand him on it
BODY = (
    ("Foot_L", "Titan Body Foot L", (-8.3, 1.9, -1.6), (4.5, 1.9, 6.6)),
    ("Foot_R", "Titan Body Foot R", (8.0, 1.9, -1.6), (4.5, 1.9, 6.6)),
    ("Shin_L", "Titan Body Shin L", (-7.2, 8.6, -0.3), (4.0, 5.6, 4.8)),
    ("Shin_R", "Titan Body Shin R", (6.6, 8.6, -0.3), (4.0, 5.6, 4.8)),
    ("Thigh_L", "Titan Body Thigh L", (-6.0, 18.0, -0.3), (3.8, 4.4, 5.5)),
    ("Thigh_R", "Titan Body Thigh R", (5.6, 18.0, -0.3), (3.8, 4.4, 5.5)),
    ("Hips", "Titan Body Hips", (-0.5, 22.5, -1.0), (8.6, 3.0, 6.6)),
    ("Spine02", "Titan Body Belly", (-0.3, 27.8, -0.6), (8.6, 2.6, 6.6)),
    ("Spine", "Titan Body Ribs", (0.0, 31.5, -0.3), (9.6, 2.2, 7.4)),
    # (no chest or hump box: fitted to the bind pose they stood out of its hunched back in every clip - the king let go
    # of the shrine climb onto a corner in the air; the plateau, its back wall and the shrine are what he stands on up
    # there)
)
# The arms hang along their bones: (bone, name, from bone, to (a point: meters), half width)
ARMS = (
    ("LowerArm_L", "Titan Body Forearm L", "LowerArm_L", "Hand_L", 3.8),
    ("LowerArm_R", "Titan Body Forearm R", "LowerArm_R", "Hand_R", 3.8),
)

# The climb, each part set in the pose it is used in (meters from the titan's origin, its own frame; read off its
# skinned mesh in those poses): kneeling (Kneel_Hold) its back is a wall from the belt (12.6 m) up to a rim at ~28 m
# (z ~8, the skin), then a dome to 32 m; braced (Brace, on its fists) the top of its back is a broad dome at 34-36 m
STAND = ("Idle", 0.0)
KNEEL = ("Kneel_Hold", 0.0)
BRACE = ("Brace", 0.0)
CHAIN_TOP = (1.8, 12.6, 8.1)             # the belt chain hangs from the back of the belt (Hips; titan_chain, 14.4 m:
CHAIN_LENGTH = 14.4                      # kneeling, its last links lie on the burning ground)
# the rope's two lengths (the king's hands: from the ground to the belt), 2 m apart
CHAIN_HOLDS = (("TitanBeltChain", 3.1, 1.6), ("TitanBeltChainHigh", 9.0, 2.3))
# the backs of the plates (the skin): titan_plate_a, 0.94 m thick; the low one over the chain's top, the high one
# between it and the plateau, the flank seal at its right end
PLATE_LOW = (1.6, 15.0, 6.8)
PLATE_HIGH = (1.4, 20.2, 7.9)
PLATE_THICK = 0.94
PLATEAU = (0.0, 26.0, 7.4)               # the ledge's back and walking top (titan_ledge_b: 6 x 3 m) under the rim
PLATEAU_DEPTH = 3.0
# the shrine braced: level on the top of the back, its door to the north over the plateau (its slab 0.9 m thick at
# scale 1, here x1.35: the God of Chains' room inside its walls ~9.5 x 11 m)
# (z -6.3: with the hand-keyed Kneel the slab, at -4, hung 1.2 m over the plateau while it kneels and stopped the king
# short of the neck seal - Chest's turn from Kneel_Hold to Brace is the clips'; scratchpad check: no part of the slab
# over the plateau kneeling, the plateau ~1.3 m before the slab's front braced)
SHRINE = (0.0, 36.6, -6.3)
SHRINE_SIZE = 1.35
SHRINE_FLOOR = 0.9
SEALS = (
    # (name, model, bone, center of its back, yaw: its face out, pose)
    ("TitanSealAnkle", "titan_seal_a", "Foot_L", (-8.2, 1.9, 2.95), 180.0, STAND),
    ("TitanSealFlank", "titan_seal_c", "Spine", (5.2, 20.8, 7.4), 180.0, KNEEL),   # (by his feet at the plate's end)
    ("TitanSealNeck", "titan_seal_b", "Chest", (2.0, 27.6, 6.4), 180.0, KNEEL),
)
SEAL_HEALTH = {"TitanSealAnkle": 300.0}   # (the QA: 3 blows in 2 s broke it - the ground phase was nothing)
SEAL_HEALTH_FROM_HOLD = 100.0              # (struck from a hold, a stab at a time)


def body_box(builder, titan, bone, name, center, half, yaw=0.0, pitch=0.0):
    on_bone(builder, titan, bone, name, center, yaw, pitch, box_collider=solid(half))


def arm_box(builder, titan, bone, name, start, end, half_width):
    a = [c * TITAN_SCALE for c in BONES[start][0]]
    b = [c * TITAN_SCALE for c in BONES[end][0]]
    # (the forearm runs on past the wrist into the fist)
    if end.startswith("Hand"):
        b = [b[i] + (b[i] - a[i]) * 0.45 for i in range(3)]
    middle = [(a[i] + b[i]) * 0.5 for i in range(3)]
    along = [b[i] - a[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in along))
    # (the box's y along the bone: the turn taking up onto it)
    d = [c / length for c in along]
    axis = [d[2], 0.0, -d[0]]  # up x d
    axis_length = math.sqrt(sum(c * c for c in axis))
    angle = math.degrees(math.acos(max(-1.0, min(1.0, d[1]))))
    q = q_axis([c / axis_length for c in axis], angle) if axis_length > 1e-6 else (1.0, 0.0, 0.0, 0.0)
    bone_p, bone_q = BONES[bone]
    local_p = m_vec(m_transpose(q_matrix(bone_q)), [middle[i] / TITAN_SCALE - bone_p[i] for i in range(3)])
    local_q = q_from_matrix(m_mul(m_transpose(q_matrix(bone_q)), q_matrix(q)))
    size = 1.0 / TITAN_SCALE
    builder.add({"tag": {"name": name}, "transform": {
        "position": [round(c, 5) for c in local_p], "rotation": q_euler_degrees(local_q),
        "rotation_quaternion": [round(c, 7) for c in local_q], "scale": [size] * 3},
        "box_collider": solid((half_width, length * 0.5 + half_width * 0.4, half_width))}, parent=titan, bone=bone)


def add_titan(builder, scene):
    x, z = TITAN_POSITION
    # (stand_on_terrain adds the ground's height at its origin: it stands on TITAN_GROUND)
    y = TITAN_GROUND - terrain_map.height(x, z)
    titan = builder.add(scene.named("Earth Titan", (x, y, z), TITAN_YAW, TITAN_SCALE,
                                    model={"is_visible": True, "model_name": "earth_titan", "emissive_strength": 1.6,
                                           "fog_amount": 0.72},
                                    script=[{"script_path": "@game/Scripts/titan_fight.lua"}]))
    # An Animator only once the titan has clips: with none, an Animator keeps every bone at the model's origin (its
    # node transforms are never filled) and everything hung on the bones falls to its feet; without one the bones
    # stand in the bind pose (tested 2026-12-16)
    clips = titan_clips()
    if clips:
        builder.get(titan)["animator"] = {"current_animation_name": next((c for c in ("Idle", "Stand_Idle") if c in clips), clips[0])}
    global BONES
    if BONES is None:
        BONES = read_bones()
    for bone, name, center, half in BODY:
        body_box(builder, titan, bone, name, center, half)
    for bone, name, start, end, half_width in ARMS:
        arm_box(builder, titan, bone, name, start, end, half_width)

    # ---- the belt chain: its links hang from the belt; the rope's holds along it ----
    on_bone(builder, titan, "Hips", "Titan Belt Chain", CHAIN_TOP, pose=KNEEL,
            model={"is_visible": True, "model_name": "titan_chain"})
    # (two lengths, linked: at the king's rope pace, 0.31 m/s, 12 m in one hold took ~40 s; he climbs a little, lunges
    # up the chain (W + Space) and climbs on)
    for name, center, half in CHAIN_HOLDS:
        links = {"up": "TitanBeltChainHigh"} if name == "TitanBeltChain" else {"up": "TitanBackPlateLow", "down": "TitanBeltChain"}
        on_bone(builder, titan, "Hips", name, (CHAIN_TOP[0], center, CHAIN_TOP[2] + 0.15), pose=KNEEL,
                climbable=climbable(0.0, half, False, rope=True, links=links))

    # ---- the plates of the lower back: stone and iron to climb, one over the other up the spine ----
    for name, bone, back, links in (
            ("TitanBackPlateLow", "Spine02", PLATE_LOW, {"up": "TitanBackPlateHigh", "down": "TitanBeltChainHigh"}),
            # (the skin beside it is climbed too, out to the flank seal at its right end)
            ("TitanBackPlateHigh", "Spine", PLATE_HIGH, {"up": "TitanPlateauEdge", "down": "TitanBackPlateLow"})):
        on_bone(builder, titan, bone, name + " Armour", back, 180.0, pose=KNEEL,
                model={"is_visible": True, "model_name": "titan_plate_a", "emissive_strength": 1.2})
        on_bone(builder, titan, bone, name, (back[0], back[1], back[2] + PLATE_THICK), pose=KNEEL,
                climbable=climbable(3.2, 1.6, False, links=links))

    # ---- the rib plateau: a stone ledge out from under the rim of the back, walked on as the titan moves ----
    plateau_box = solid((3.0, 0.48, PLATEAU_DEPTH * 0.5), (0.0, -0.48, -PLATEAU_DEPTH * 0.5))
    on_bone(builder, titan, "Chest", "Titan Rib Plateau", PLATEAU, 180.0, pose=KNEEL,
            model={"is_visible": True, "model_name": "titan_ledge_b", "emissive_strength": 1.2},
            box_collider=plateau_box, moving_surface={"carries_turn": True, "walkable_slope": 50.0, "stick_meters": 0.35})
    # the skin behind it, unseen: the body's boxes are fitted to the bind pose, and kneeling the king walked off the
    # ledge's back into the titan (the neck seal's box stands out through it, for the blade)
    # (waist high: 3.2 m tall, braced it stood up past the slab's front and the king was carried up onto it)
    on_bone(builder, titan, "Chest", "Titan Rib Plateau Back", (PLATEAU[0], PLATEAU[1] + 0.6, PLATEAU[2] - 0.2), 180.0,
            pose=KNEEL, box_collider=solid((3.2, 0.6, 0.25)))
    # its lip: hopped to from the top of the high plate, climbed over onto the ledge
    on_bone(builder, titan, "Chest", "TitanPlateauEdge",
            (PLATEAU[0], PLATEAU[1] - 0.45, PLATEAU[2] + PLATEAU_DEPTH), pose=KNEEL,
            climbable=climbable(2.8, 0.45, False, links={"down": "TitanBackPlateHigh"}, over=(0.0, 0.0, -0.5)),
            # (lit when the flank seal opens it - the QA: the step was unreadable)
            glow_sprite={"is_visible": False, "color": [1.0, 0.75, 0.35], "size": 3.2, "intensity": 1.1,
                         "fog_amount": 0.3})

    # ---- the shrine on its shoulders, level when it braces: its door to the back, over the plateau ----
    shrine = on_bone(builder, titan, "Chest", "Titan Shrine", SHRINE, 180.0, pose=BRACE,
                     model={"is_visible": True, "model_name": "titan_shrine"},
                     box_collider=solid((6.0, SHRINE_FLOOR * 0.5, 6.0), (0.0, SHRINE_FLOOR * 0.5, 0.0)),
                     moving_surface={"carries_turn": True, "walkable_slope": 50.0, "stick_meters": 0.35})
    builder.get(shrine)["transform"]["scale"] = [SHRINE_SIZE / TITAN_SCALE] * 3
    # the front of its slab, climbed from the plateau once it braces (the plateau, on the same bone, then lies 2.5-3.5 m
    # under the slab's edge): over it onto the slab before the door
    floor_top = SHRINE[1] + SHRINE_FLOOR * SHRINE_SIZE
    slab_front = SHRINE[2] + 6.0 * SHRINE_SIZE
    on_bone(builder, titan, "Chest", "TitanShrineClimb", (-1.5, floor_top - 1.2, slab_front + 0.05), pose=BRACE,
            climbable=climbable(2.5, 1.2, False, over=(0.0, 0.0, -0.5)))

    # its walls (the shrine's own frame: the door wall at z -4.5, the door 2.4 m wide; low ruined side walls, the back
    # wall; titan_shrine.gltf's heights)
    for name, center, half in (("Titan Shrine Wall Door L", (-3.1, 4.4, -4.5), (1.9, 3.5, 0.5)),
                               ("Titan Shrine Wall Door R", (3.1, 4.4, -4.5), (1.9, 3.5, 0.5)),
                               ("Titan Shrine Wall Side W", (-3.6, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Side E", (3.5, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Back", (0.0, 3.0, 3.5), (5.0, 2.1, 0.5))):
        # (they stop the camera: in the duel it slid into the door wall and showed the inside of the stone)
        builder.add({"tag": {"name": name}, "transform": scene.transform(center),
                     "box_collider": dict(solid(half), blocks_camera=True)}, parent=shrine)
    # the door: the God of Chains waits inside (his duel comes later: the trigger only tells it)
    builder.add({"tag": {"name": "TitanShrineDoor"}, "transform": scene.transform((0.0, SHRINE_FLOOR + 1.0, -4.5)),
                 "box_collider": {"half_extents": [1.1, 1.0, 0.7], "is_trigger": True, "layer": 1,
                                  "local_offset": [0.0, 0.0, 0.0], "show_gizmos": False, "blocks_camera": False},
                 "script": [{"script_path": "@game/Scripts/titan_shrine_door.lua"}]}, parent=shrine)
    # its light: a cold violet-gold glow in the door, seen from the valley floor - where the climb ends
    builder.add({"tag": {"name": "Titan Shrine Glow"}, "transform": scene.transform((0.0, 3.0, -1.0)),
                 "point_light": {"attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.07,
                                                 "attenuation_quadratic": 0.02},
                                 "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": [0.95, 0.7, 0.4],
                                           "specular": [0.4, 0.3, 0.2]}},
                 "glow_sprite": {"is_visible": True, "color": [1.0, 0.75, 0.45], "size": 3.0, "intensity": 0.9,
                                 "fog_amount": 0.3}}, parent=shrine)

    # ---- the seals: the titan's weak spots, gold runes a blade breaks ----
    for name, model, bone, back, yaw, pose in SEALS:
        on_bone(builder, titan, bone, name, back, yaw, pose=pose,
                model={"is_visible": True, "model_name": model, "emissive_strength": 2.2},
                # (the box stands out of the rune 1 m: the blade meets it before the titan's skin)
                box_collider={"half_extents": [1.25, 1.25, 0.65], "is_trigger": False, "layer": 4,
                              "local_offset": [0.0, 0.0, -0.45], "show_gizmos": False, "blocks_camera": False},
                health={"max_health": SEAL_HEALTH.get(name, SEAL_HEALTH_FROM_HOLD), "hit_effect": "Hit Sparks"},
                glow_sprite={"is_visible": True, "color": [1.0, 0.8, 0.4], "size": 2.2, "intensity": 0.8,
                             "fog_amount": 0.35})
    return titan


# ========== The valley ==========

def fire(builder, scene, name, position, size=1.0, light=True, sound=True, glow=True):
    """A fire burning out of the cracked ground (the Arena Fire's flame, bigger and lower; an orange light)"""
    entity = scene.named(name, (position[0], position[1] + 0.2, position[2]), particle_emitter={
        "is_emitting": True, "particles_per_second": 55.0 * size, "lifetime_seconds": 0.9,
        "spawn_half_extents": [0.6 * size, 0.1, 0.6 * size], "velocity": [0.0, 1.8 * size, 0.0],
        "velocity_randomness": 0.35, "gravity": [0.0, 1.0, 0.0], "start_size": 0.55 * size, "end_size": 0.06,
        "start_color": [1.0, 0.55, 0.18], "end_color": [0.45, 0.05, 0.0], "intensity": 1.5,
        "max_particles": int(140 * size), "wind_response": 0.55})
    if sound:
        entity["audio_source"] = {"sound": "@game/Sounds/Ambience/fire.ogg", "volume": 0.7, "is_looping": True,
                                  "play_on_start": True, "is_spatial": True, "min_distance": 1.5, "max_distance": 14.0}
    builder.add(entity)
    if light:
        builder.add(scene.named(name + " Light", (position[0], position[1] + 1.6, position[2]), point_light={
            "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.07, "attenuation_quadratic": 0.018},
            "color": {"ambient": [0.02, 0.008, 0.0], "diffuse": [1.0 * size, 0.45 * size, 0.14 * size],
                      "specular": [0.4, 0.18, 0.05]}}))
    # (a low ember haze over it, not fogged away, that reads from the plains: dim - on the grass by the way in a
    # strong one read as a white disc)
    if glow:
        builder.add(scene.named(name + " Glow", (position[0], position[1] + 1.0, position[2]), glow_sprite={
            "is_visible": True, "color": EMBER, "size": 2.2 * size, "intensity": 0.3, "fog_amount": 0.5}))


def smoke(builder, scene, name, position, width=3.0):
    builder.add(scene.named(name, position, particle_emitter={
        "is_emitting": True, "particles_per_second": 10.0, "lifetime_seconds": 12.0,
        "spawn_half_extents": [width, 0.5, width], "velocity": [0.3, 1.8, 0.0], "velocity_randomness": 0.25,
        "gravity": [0.0, 0.08, 0.0], "start_size": 2.0, "end_size": 7.0, "start_color": [0.32, 0.18, 0.14],
        "end_color": [0.08, 0.06, 0.08], "intensity": 0.5, "max_particles": 130, "style": 2, "wind_response": 0.8}))


def add_valley(builder, scene):
    piece = scene.piece
    # ---- the way in: off the old road by its last cairn, east-south-east to the gap in the cliffs ----
    for name, position, size in (("Titan Way Fire", (19.0, 0.0, -117.5), 0.6),
                                 ("Titan Way Fire 2", (29.5, 0.0, -122.5), 0.7)):
        fire(builder, scene, name, position, size, sound=False, glow=False)
    # (a cairn beside the turn-off, north of the way: on it, at (24, -118), it stopped the king)
    scene.upgrade_piece(builder, "Road Cairn", "rd_cairn", (22.5, 0.0, -114.8), 60.0)
    # the gap: a ruined arch over the way, the bonfire under the cliffs
    piece(builder, "Titan Gate Arch", "gc_arch_ruin", (40.0, 0.0, -133.6), 0.0, scale=1.25)
    bonfire = builder.copy_named("Gate Bonfire")
    builder.get(bonfire)["tag"]["name"] = "Titan Bonfire"
    scene.grave_shrine(builder, bonfire)
    # (facing the fog: the king rises from it 1.5 m before it, looking through the arch at the titan's back; on the
    # line from the way in to the arch it stood in the way, and E there knelt at it instead of crossing the fog)
    builder.get(bonfire)["transform"] = scene.transform((VALLEY_BONFIRE[0], 0.0, VALLEY_BONFIRE[1]), -45.0)
    builder.get(bonfire)["bonfire"]["respawn_offset"] = [0.0, 0.0, -1.5]
    # (no fog in the gap: the QA found the valley's fog - no boss behind it - locked the king in for good, his bonfire
    # outside it; the God of Chains has his fog at the shrine's door. Two braziers mark the way in)
    for side in (-1.0, 1.0):
        scene.brazier(builder, (VALLEY_FOG[0] + side * 2.9, 0.0, VALLEY_FOG[1] + 0.8))
    # the cliffs either side of the gap (the court's wall to the west, the mountains to the east): rock to the eye,
    # an unseen wall to the feet
    # (namaqualand_cliff_01 is 8.3 m wide, x -3.9..4.4, turned 180: each one's x from its middle -4.4 s .. +3.9 s; the
    # gap x 37.2..42.8 stays open - the first pass closed it, a cliff filling the view through the arch)
    for x, z, yaw, scale in ((24.6, -139.0, 175.0, 1.6), (30.4, -138.6, 180.0, 1.7), (50.9, -138.6, 180.0, 1.75),
                             (60.0, -139.2, 170.0, 1.6)):
        piece(builder, "Titan Gate Cliff", "namaqualand_cliff_01", (x, -0.6, z), yaw, scale=scale)
    scene.invisible_wall(builder, (30.0, 5.0, VALLEY_FOG[1]), (8.25, 12.0, 0.6))
    scene.invisible_wall(builder, (53.4, 5.0, VALLEY_FOG[1]), (11.6, 12.0, 0.6))
    # the valley's other sides: the mountains east and south, the court's wall west (the plains' borders end at -130)
    scene.invisible_wall(builder, (64.0, 5.0, -164.0), (0.5, 14.0, 34.0))
    scene.invisible_wall(builder, (43.0, 5.0, -193.0), (21.5, 14.0, 0.5))
    scene.invisible_wall(builder, (22.5, 5.0, -181.0), (0.5, 14.0, 12.5))
    for x, z, yaw, scale in ((63.0, -150.0, 270.0, 2.4), (63.5, -168.0, 265.0, 2.6), (62.0, -184.0, 290.0, 2.2),
                             (50.0, -192.0, 0.0, 2.3), (33.0, -191.5, 10.0, 2.0), (24.0, -184.0, 80.0, 1.8)):
        piece(builder, "Titan Valley Cliff", "namaqualand_cliff_01", (x, -0.8, z), yaw, scale=scale)

    # ---- the valley's floor: burning cracks, the gods' broken chains that held the titan, the dead ----
    titan_x, titan_z = TITAN_POSITION
    for x, z, yaw in ((31.0, -158.0, 0.0), (57.0, -160.0, 0.0), (32.0, -184.0, 0.0), (55.0, -186.0, 0.0)):
        # (each staked anchor's chain pulls towards the titan: broken, the titan rose)
        yaw = math.degrees(math.atan2(titan_x - x, titan_z - z)) + 90.0
        piece(builder, "Titan Broken Chain", "gc_chain_anchor", (x, 0.0, z), yaw, (0.6, 1.0, 0.6), (0.0, 1.0, 0.0),
              scale=2.2)
    # (the QA's frame times: the far fires burn without a light of their own - the valley's light from below lights
    # the titan; the near ones and the two at its heels keep theirs)
    for name, position, size, light in (("Titan Valley Fire", (30.0, 0.0, -147.0), 1.1, True),
                                        ("Titan Valley Fire 2", (55.5, 0.0, -149.0), 1.2, True),
                                        ("Titan Valley Fire 3", (27.0, 0.0, -172.0), 1.0, False),
                                        ("Titan Valley Fire 4", (59.0, 0.0, -176.0), 1.3, False),
                                        ("Titan Valley Fire 5", (36.5, 0.0, -186.0), 1.2, False),
                                        ("Titan Valley Fire 6", (50.0, 0.0, -187.0), 1.0, False),
                                        # (two low fires before its heels light the ankle seal's side and its back)
                                        ("Titan Heel Fire", (31.0, 0.0, -163.0), 0.8, True),
                                        ("Titan Heel Fire 2", (53.5, 0.0, -163.5), 0.8, True)):
        fire(builder, scene, name, position, size, light=light)
    for name, position, width in (("Titan Valley Smoke", (34.0, 1.0, -188.0), 3.5),
                                  ("Titan Valley Smoke 2", (54.0, 1.0, -189.0), 4.0),
                                  ("Titan Valley Smoke 3", (60.0, 1.0, -158.0), 3.0)):
        smoke(builder, scene, name, position, width)
    # embers rising through the whole valley, past the titan's back (the plains' ash falls; here it rises)
    builder.add(scene.named("Titan Valley Embers", (43.0, 4.0, -168.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 22.0, "lifetime_seconds": 9.0,
        "spawn_half_extents": [19.0, 3.0, 24.0], "velocity": [0.3, 1.6, 0.0], "velocity_randomness": 0.5,
        "gravity": [0.0, 0.15, 0.0], "start_size": 0.08, "end_size": 0.02, "start_color": [1.0, 0.6, 0.25],
        "end_color": [0.5, 0.08, 0.02], "intensity": 1.8, "max_particles": 220, "style": 1, "wind_response": 0.35}))
    # the valley's own warm light from below: the titan's legs and belly lit by the burning ground (the moon above)
    for name, position in (("Titan Valley Fire Under", (43.0, 3.0, -170.0)),):
        builder.add(scene.named(name, position, point_light={
            "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.035, "attenuation_quadratic": 0.004},
            "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": [0.9, 0.38, 0.1], "specular": [0.3, 0.12, 0.04]}}))
    # the burnt ground's debris: boulders kept to the valley's edges (the ground phase round the titan's feet is open)
    for model, x, z, yaw, scale, half in (("namaqualand_boulder_04", 28.0, -152.0, 40.0, 1.6, (1.1, 0.9, 1.1)),
                                          ("namaqualand_boulder_02", 58.5, -154.0, 120.0, 2.0, (1.1, 0.7, 0.6)),
                                          ("namaqualand_boulder_04", 26.5, -178.0, 200.0, 1.9, (1.1, 0.9, 1.1)),
                                          ("namaqualand_boulder_02", 60.0, -171.0, 300.0, 2.2, (1.1, 0.7, 0.6)),
                                          ("dead_tree_trunk_02", 47.5, -145.0, 70.0, 1.2, None),
                                          ("dead_tree_trunk_02", 33.0, -146.5, 160.0, 1.0, None)):
        piece(builder, "Titan Valley " + model.replace("_", " ").title(), model, (x, 0.0, z), yaw, half,
              (0.0, half[1], 0.0) if half else None, scale=scale)
    for x, z, yaw in ((36.0, -150.0, 30.0), (49.0, -152.0, 200.0), (44.0, -158.5, 95.0)):
        piece(builder, "Titan Valley Bones", "gc_bones", (x, 0.05, z), yaw)
    # where a king thrown off the titan is set down (titan_fight.lua)
    builder.add(scene.named("Titan Fall Return", (FALL_RETURN[0], 0.0, FALL_RETURN[1]), 180.0))


def add_climber(builder):
    """The king climbs (ClimbSystem): his sword rides on his back while his hands hold"""
    player = next(e for e in builder.entities if e["tag"]["name"] == "Player" and "character_controller" in e)
    player["climber"] = {"stow_from_bone": "Weapon_R", "stow_bone": "Chest", "stamina_per_meter": 3.0,
                         "hop_stamina": 12.0, "shake_drain_per_second": 24.0, "hop_reach": 4.0,
                         "over_seconds": 1.6, "hop_seconds": 0.8}


# ========== The God of Chains: the duel in the shrine ==========

# His blows: the frames (30 fps) where the sickle strikes, by the animation review - in one table, as the animator
# re-times them; turned into parts of each clip from the clip's length in his glTF
GOD_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "res", "Models", "Characters", "GodOfChains",
                         "god_of_chains.gltf")
GOD_HIT_FRAMES = {
    "Attack_Light_1": (23, 32),   # the reaping sweep
    "Attack_Light_2": (24, 40),   # the backhand
    "Attack_Light_3": (58, 68),   # the run and leap into a reap (after a 10-frame lead-in from Idle)
    "Attack_Heavy": (43, 50),     # the overhead chain slam (perilous): held overhead, then down to the ground
    # (phase two's three-blow string: f22-34, f45-53, f74-81 - a move has one window, the first blow's)
    "Attack_Heavy_2": (22, 34),
}
GOD_MOVE_EXTRAS = {
    "Attack_Light_1": {"damage_multiplier": 1.0},
    "Attack_Light_2": {"damage_multiplier": 0.9},
    # (it carries him 5.75 m: only from afar - the shrine's room is ~9 x 10 m - and armoured in the air)
    "Attack_Light_3": {"damage_multiplier": 1.2, "min_distance": 4.5, "armor_from": 0.2},
    "Attack_Heavy": {"damage_multiplier": 1.3, "is_perilous": True, "armor_from": 0.1},
    "Attack_Heavy_2": {"damage_multiplier": 1.2, "cancel_from": 0.85},   # (its three blows play out)
}
# His ground speeds from his in-place clips (the animation review): walk 1.38 m/s, run ~2.9
GOD_WALK, GOD_RUN = 1.38, 2.9


def god_moves():
    with open(GOD_MODEL, encoding="utf-8") as file:
        gltf = json.load(file)
    seconds = {a["name"]: max(gltf["accessors"][sampler["input"]]["max"][0] for sampler in a["samplers"])
               for a in gltf["animations"]}
    moves = []
    for clip, (first, last) in GOD_HIT_FRAMES.items():
        hit_from = round(first / 30.0 / seconds[clip], 3)
        hit_to = round(last / 30.0 / seconds[clip], 3)
        move = {"animation": clip, "hit_from": hit_from, "hit_to": hit_to,
                "cancel_from": round(min(hit_to + 0.25, 0.9), 3)}
        move.update(GOD_MOVE_EXTRAS.get(clip, {}))
        if "armor_from" in move:
            move["armor_to"] = hit_to
        moves.append(move)
    return moves


GOD_SICKLE_HITBOX = {"local_offset": [0.0, 0.608, 0.0], "half_extents": [0.356, 0.608, 0.089]}


def add_god_of_chains(builder, scene):
    """The God of Chains (Models/Characters/GodOfChains, 2.6 m): a boss like the Chain Warden and the Drowned Abbot (a
    bar with his name, a posture to break, a second phase), copied from their template; he waits unseen until the king
    reaches the shrine's door, and fights inside its walls on the braced titan, behind a fog of his own"""
    moves = god_moves()
    god = builder.copy_named("Boss", skip={"Great Axe", "Armor Embers", "Axe Sparks", "Warden Defeat"})
    entity = builder.get(god)
    entity["tag"]["name"] = "God of Chains"
    entity["model"]["model_name"] = "god_of_chains"
    entity["model"]["emissive_strength"] = 1.6
    entity["transform"] = scene.transform(GOD_WAITS, 180.0)
    entity["box_collider"].update({"half_extents": [0.45, 1.3, 0.45], "local_offset": [0.0, 1.3, 0.0]})
    entity["enemy_health_bar"].update({"display_name": "The God of Chains", "height_above_feet": 2.9})
    # (the first duel: the bot's mashing felled him at 1600 in 45 s, struck 9 times for 320 - the king has 140)
    entity["health"].update({"max_health": 2000.0, "hit_effect": "Hit Sparks"})
    entity["currency_reward"]["amount"] = 9000
    # (the Warden's book and readiness are his own: the god leaves no book, and no idols feed him)
    entity.pop("loot_drop", None)
    entity.pop("preparation", None)
    entity["enemy"].update({"starts_dormant": True, "eye_height": 2.4, "sight_distance": 30.0})
    entity["character_actions"].update({
        "attack_moves": moves, "light_attack_1_animation": "Attack_Light_1",
        "light_attack_2_animation": "Attack_Light_2", "light_attack_3_animation": "Attack_Light_3",
        "heavy_attack_animation": "Attack_Heavy", "heavy_attack_2_animation": "Attack_Heavy_2",
        "light_hit_from": moves[0]["hit_from"], "light_hit_to": moves[0]["hit_to"],
        "heavy_hit_from": moves[3]["hit_from"], "heavy_hit_to": moves[3]["hit_to"],
        "block_animation": "Block", "block_impact_animation": "Block_Impact", "parried_animation": "Parried",
        "hit_reaction_animation": "Hit", "death_animation": "Death",
        # (his clips: no roll, back step, leap or stand up)
        "parry_animation": "", "roll_animation": "", "backstep_animation": "", "leap_attack_animation": "",
        "stand_up_animation": "", "rest_animation": "",
        "heavy_attacks_are_perilous": True, "perilous_warning_effect": "Perilous Glint",
        # (the sickle on its chain reaches ~2.3 m from his middle)
        "attack_reach": 2.3, "attack_lunge_speed": 2.4})
    entity["melee_enemy"].update({"leap_attack_distance": 0.0, "attack_distance": 2.6, "min_attack_distance": 1.5,
                                  "guard_chance": 0.25, "guard_seconds": 0.8, "dodge_chance": 0.0, "run_distance": 6.0,
                                  "heavy_attack_chance": 0.3, "finisher_chance": 0.15, "max_light_combo": 3,
                                  "recover_seconds": 0.0, "attack_cooldown_seconds": 0.8,
                                  "attack_cooldown_max_seconds": 1.6, "give_up_distance": 30.0})
    entity["character_animation"].update({"walk_animation_speed": GOD_WALK, "run_animation_speed": GOD_RUN,
                                          "blend_seconds": 0.25})
    entity["character_controller"].update({"walk_speed": GOD_WALK, "run_speed": GOD_RUN})
    entity["lock_on_target"]["aim_height"] = 1.8
    entity["physics_body"]["mass"] = 260.0
    entity["boss"].update({"phase_two_health_fraction": 0.5, "phase_two_animation": "Taunt", "phase_two_glow": 3.6,
                           "phase_two_growth": 1.04, "phase_two_light_attack_1_animation": "Attack_Light_1",
                           "phase_two_light_attack_2_animation": "Attack_Light_2",
                           "phase_two_light_attack_3_animation": "Attack_Heavy_2",
                           "phase_two_heavy_attack_animation": "Attack_Heavy_2",
                           "phase_two_light_hit_from": moves[0]["hit_from"], "phase_two_light_hit_to": moves[0]["hit_to"],
                           "phase_two_heavy_hit_from": moves[4]["hit_from"], "phase_two_heavy_hit_to": moves[4]["hit_to"],
                           "phase_two_shockwave_radius": 0.0, "phase_two_max_light_combo": 3,
                           # (his fall, then the titan's: add_titan_scenes)
                           "defeat_cutscene": "God of Chains Defeat", "defeat_cutscene_delay": 0.5})
    entity["poise"] = dict(entity.get("poise", {}), max_poise=120.0, recover_after_seconds=2.0, stagger_immunity_seconds=3.0)
    entity["posture"] = {"max_posture": 420.0, "from_hits": 0.35, "from_blocks": 0.5, "from_being_parried": 60.0,
                         "recover_per_second": 14.0, "recover_delay_seconds": 1.8, "low_health_recover_factor": 0.35,
                         "broken_seconds": 3.0, "finisher_damage": 0.34, "finisher_slow_motion": 0.25,
                         "finisher_slow_seconds": 0.7, "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    # (he sees the king only once the fog has closed behind him: titan_shrine_door.lua blinds him while he waits)
    entity["script"] = [{"script_path": "@game/Scripts/god_of_chains.lua"}]
    sickle = scene.named("God Chain Sickle", model={"is_visible": True, "model_name": "god_chain_sickle",
                                                     "emissive_strength": 1.6})
    sickle["hitbox"] = dict(GOD_SICKLE_HITBOX, damage=36.0, poise_damage=42.0, layer=scene.ENEMY_HITBOX_LAYER,
                            show_gizmos=False, hit_stop_seconds=0.1, camera_shake=0.45)
    builder.add(sickle, parent=god, bone="Weapon_R")
    scene.unseen_guard(builder, god, "God of Chains")
    # his floor while he waits (unseen: no model)
    builder.add(scene.named("Floor God of Chains Waits", (GOD_WAITS[0], GOD_WAITS[1] - 0.5, GOD_WAITS[2]),
                            box_collider={"half_extents": [3.0, 0.5, 3.0], "is_trigger": False, "layer": 1,
                                          "local_offset": [0.0, 0.0, 0.0], "show_gizmos": False}))

    # The shrine's fog, in its door as the titan braces (a root entity: the fog's wall and arena are fixed in the world,
    # the braced titan barely sways). Its arena: the room inside the shrine's walls
    door = (TITAN_POSITION[0] + SHRINE[0], SHRINE[1] + SHRINE_FLOOR * SHRINE_SIZE,
            TITAN_POSITION[1] + SHRINE[2] + 4.5 * SHRINE_SIZE)
    fog = builder.copy_named("Arena Fog")
    builder.get(fog)["tag"]["name"] = "Arena Shrine of Chains Fog"
    builder.get(fog)["transform"] = scene.transform(door)
    for child in builder.entities:
        if child.get("parent", {}).get("index") == fog and "particle_emitter" in child:
            child["particle_emitter"].update({"start_color": [0.85, 0.7, 0.42], "intensity": 0.5})
    room_center = (door[0], door[1] + 2.5, TITAN_POSITION[1] + SHRINE[2] + 0.5 * SHRINE_SIZE)
    builder.get(fog)["fog_gate"].update({"arena_center": list(room_center),
                                         "arena_half_extents": [4.4, 3.0, 4.6],
                                         "cutscene": "God of Chains Intro", "victory_message": "GOD SLAIN",
                                         # (walked through, not crossed with E: its E prompt reaches 2.5 m across
                                         # whatever the height, and showed on the plateau under the slab - where E
                                         # grabs the slab's front)
                                         "is_crossed_with_key": False})


# ========== The cutscenes: the valley's reveal, the God of Chains' intro, the titan's collapse ==========

def on_ground(x, z, eye):
    """A camera point 'eye' meters over the valley's ground (the cutscenes' roots stay at the world's origin: their
    points are not lifted by stand_on_terrain)"""
    return (x, round(terrain_map.height(x, z) + eye, 2), z)


def add_titan_scenes(builder, scene):
    """Three scenes of the titan's valley, each held E skips (CutsceneComponent). Shots of one scene cut one after the
    other (build_scene.add_cut_shots); the 180-degree rule as in the Chain Warden's: around the king +x, around the god
    -x (both on the king's right of the line between them)"""
    titan = "Earth Titan"
    king_to_titan = {"points_around_entity": "Player", "points_toward_entity": titan}

    # ---- 1. The reveal: the first time the king passes the gap (TitanValleyReveal, titan_valley_reveal.lua) ----
    scene.add_cut_shots(builder, (
        # (R1) 3.0 s, low and close behind his right shoulder as he stops in the gap, flown in from the game's camera:
        # his helmet and shoulder at the bottom left, the titan's back towering over him beyond the valley's fires
        ("Titan Valley Reveal", 3.0, dict(king_to_titan, look_at_entity=titan, look_at_height=14.0, blend_in_seconds=0.8),
         ((0.75, 0.75, -1.9), (0.6, 0.8, -1.5))),
        # (R2) 3.6 s, its scale: low on the ground behind its heels, looking up its back to the shrine, a slow crane up;
        # it stomps and the ground shakes as its foot lands; its name over it (over the wide it hid the king)
        ("Titan Valley Reveal Heel", 3.6, {"look_at_entity": titan, "look_at_height": 26.0,
                                            "animation_entity": titan, "animation_name": "Stomp",
                                            "animation_at_seconds": 0.2, "beat_at_seconds": 2.95, "beat_shake": 0.7,
                                            "title": "The Earth Titan", "title_seconds": 2.8},
         (on_ground(41.6, -145.5, 0.5), on_ground(42.4, -148.5, 1.6))),
        # (R3) 3.6 s, far behind him outside the gap, low: the king a small figure in the arch, the titan's whole height
        # beyond it over the burning valley, a slow push in; into the black and back to the game behind him
        ("Titan Valley Reveal Wide", 3.6, {"look_at_entity": "Titan Reveal Gaze", "look_at_height": 0.0,
                                            "fade_seconds": 0.8},
         (on_ground(39.2, -125.5, 1.3), on_ground(39.5, -127.5, 1.2))),
    ))
    # (where the wide looks: over the valley's floor before the titan, the arch's opening on the way to it)
    builder.add(scene.named("Titan Reveal Gaze", (41.0, 7.0, -150.0)))
    # the trigger across the gap, just inside it (the king comes in from the north)
    builder.add(scene.named("TitanValleyReveal", (VALLEY_FOG[0], 0.0, VALLEY_FOG[1] - 1.5),
                            box_collider={"half_extents": [3.2, 2.5, 0.8], "is_trigger": True, "layer": 1,
                                          "local_offset": [0.0, 2.5, 0.0], "show_gizmos": False, "blocks_camera": False},
                            script=[{"script_path": "@game/Scripts/titan_valley_reveal.lua"}]))

    # ---- 2. The God of Chains: when the shrine's fog closes behind the king (its fog gate's cutscene) ----
    king_to_god = {"points_around_entity": "Player", "points_toward_entity": "God of Chains"}
    god_to_king = {"points_around_entity": "God of Chains", "points_toward_entity": "Player"}
    # (the room is ~9 x 10 m, the god 6-7 m before the king: every camera within 3.5 m of the one it is placed around)
    scene.add_cut_shots(builder, (
        # (G1) 5.6 s, the god (the king is still in the fog of the door: a shot of him there showed only the fog): low
        # before him, drifting across to the line as he throws his arms wide and roars (Taunt); at its height a shake,
        # a flash and embers, his name over it
        ("God of Chains Intro", 5.6, dict(god_to_king, look_at_entity="God of Chains", look_at_height=1.9,
                                           animation_entity="God of Chains", animation_name="Taunt",
                                           animation_at_seconds=1.0, beat_at_seconds=2.4, beat_shake=0.6,
                                           beat_flash=0.25, beat_effect="Hit Embers", beat_effect_count=140,
                                           title="The God of Chains", title_seconds=3.2),
         ((-2.4, 1.0, 3.6), (-1.4, 1.0, 3.3), (-0.3, 1.0, 3.1))),
        # (G2) 1.5 s, over the king's right shoulder, the god across the room: the game's camera takes over (the king
        # just in from the door: 1.9 m behind him the door's wall pulled the camera in front of him)
        ("God of Chains Intro End", 1.5, dict(king_to_god, look_at_entity="God of Chains", look_at_height=1.6),
         ((1.0, 1.95, -1.1), (0.9, 1.9, -0.9))),
    ))

    # ---- 3. The god slain, the titan collapses (the god's BossComponent.defeatCutscene; titan_fight.lua acts in it:
    # at the cut to the valley it sets the king down at the Titan Collapse Return, the chains snap, it falls) ----
    builder.add(scene.named("Titan Collapse Return", (COLLAPSE_RETURN[0], 0.0, COLLAPSE_RETURN[1])))
    builder.add(scene.named("Titan Collapse Gaze", COLLAPSE_GAZE))
    rx, rz = COLLAPSE_RETURN
    scene.add_cut_shots(builder, (
        # (D1) 1.6 s in the killing blow's slow motion: from the side, the two of them in the picture
        ("God of Chains Defeat", 1.6, dict(god_to_king, look_at_entity="God of Chains", look_also_at_entity="Player",
                                           look_at_height=1.3),
         ((-3.0, 1.5, 1.2), (-2.7, 1.4, 1.1))),
        # (D2) 2.6 s, low, his whole body on the floor of his shrine (his Death clip, begun at the blow, is over by
        # now); the chains he holds the titan with break: a flash, a shake, embers over him
        ("God of Chains Defeat Fall", 2.6, dict(god_to_king, look_at_entity="God of Chains", look_at_height=0.4,
                                                beat_at_seconds=1.0, beat_shake=0.5, beat_flash=0.4,
                                                beat_effect="Hit Embers", beat_effect_count=160),
         ((-2.8, 0.9, 2.2), (-2.4, 0.8, 1.9))),
        # (D3) 5.6 s, high over the gap behind its back, the shrine on it: braced, it rears up, its fire going out, and
        # topples back towards the camera, crashing down along the valley, its head at the gap below; the camera cranes
        # up and back as it comes (sinking with it, its chest filled the picture); the ground shakes as it lands
        # (titan_fight.lua throws the dust along its body). The king, set down on the valley floor at this cut, kneels
        # far below where he landed (Stand_Up's first frame held). (Inside the valley, 20 m from it, its 36 m body
        # filled the picture - only from the gap is it seen whole; it cuts soon after the landing: lying, it fills it)
        ("Titan Collapse", 5.6, {"look_at_entity": titan, "look_at_bone": "Spine", "look_at_height": 0.0,
                                 "animation_entity": "Player", "animation_name": "Stand_Up",
                                 "hold_animation_first_frame": True, "animation_at_seconds": 99.0,
                                 "beat_at_seconds": 4.3, "beat_shake": 0.9},
         ((40.0, 27.0, -129.0), (39.5, 32.0, -123.5))),
        # (D4) 4.2 s, low behind the king's left shoulder, rising a little with him as he gets up: his head and shoulders
        # at the bottom left, the fallen flank towering before him, a fire beside him; into the black and back to the
        # game, the banner after it (from behind his right shoulder a boulder filled half the picture; craned up over
        # him, he dropped out of it)
        ("Titan Collapse End", 4.2, {"look_at_entity": "Player", "look_also_at_entity": "Titan Collapse Gaze",
                                     "look_at_height": 0.5, "animation_entity": "Player", "animation_name": "Stand_Up",
                                     "hold_animation_first_frame": True, "animation_at_seconds": 0.5,
                                     "fade_seconds": 1.2},
         (on_ground(rx - 3.0, rz + 1.3, 1.3), on_ground(rx - 2.4, rz + 1.0, 1.7))),
    ))


def add_titan_valley(builder, scene):
    """'scene': build_scene's module (its pieces: named, transform, piece, brazier, grave_shrine...)"""
    add_valley(builder, scene)
    add_titan(builder, scene)
    add_god_of_chains(builder, scene)
    add_titan_scenes(builder, scene)
    add_climber(builder)
