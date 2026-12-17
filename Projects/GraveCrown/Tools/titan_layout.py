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
# Where the king is set down when the titan collapses (titan_fight.lua, in the cut of the collapse scene): at the south
# end of the valley, 10 m before its soles, between the two far fires, looking north up its fallen body - it falls on
# its back to the north, its head by the gap, its arms across the valley at z ~-143. (The review's I10: by its left arm
# on the west side the last shot showed a wall of red stone, a fire's sprites over the lens; lying, its body is a rock
# wall from anywhere within ~20 m of its flank - only from its feet do its legs, its body and the sky read as a fallen
# giant: the lab's views, 2026-12-16)
COLLAPSE_RETURN = (43.0, -186.0)
# up its body, where the end of the collapse looks (between it and the king): level, over its soles
COLLAPSE_GAZE = (43.0, 2.0, -165.0)
# The collapse's wide: far off the south-west, 68 m from the titan, high on the mountains' foot - the whole titan in the
# picture, rearing and falling back away from it (the lab, 2026-12-16: from the west its left arm hid its body and from
# within 50 m it never fits); it looks at a point on the line to the titan 20 m before the camera (a point on the titan
# put its shrine and plates between them and the camera came in front of them)
COLLAPSE_WIDE = ((-8.0, 23.5, -211.0), (-11.0, 25.0, -215.5))
COLLAPSE_WIDE_GAZE = (5.5, 21.5, -199.0)
# the arena of the fog (the valley, up to 30 m: the kneeling titan's back in it, the shrine braced on its shoulders above
# it - the God of Chains has his own fog and arena there, so the valley's fog never takes him for its boss)
VALLEY_CENTER, VALLEY_HALF = (43.0, 8.0, -164.5), (21.0, 22.0, 27.5)
# The God of Chains waits far over the valley (dormant, unseen, on a floor of his own) until the king reaches the
# shrine's door: titan_shrine_door.lua brings him into the shrine
GOD_WAITS = (43.0, 80.0, -176.0)
# The grave on the shrine's slab (a bonfire): kept under the valley until the titan braces, then set there by
# titan_fight.lua (a bonfire's place is a world point, and the slab is only level braced) - a death in the duel starts
# again before the door, not at the gate (QA B1). In the titan's frame: on the slab's front, before the door wall's east
# half, out of the way from the climb to the door; the king rises 1.5 m west of it
SHRINE_GRAVE = (6.0, 0.65)
GRAVE_HIDDEN_Y = -40.0
# The plateau's cultists wait (dormant) high over the valley, as the god does (a body under the ground is lifted onto
# it: TerrainSystem::KeepBodiesOnGround), until titan_fight.lua brings them onto the plateau
CULTISTS_WAIT = (36.0, 80.0, -186.0)
# Where the reveal's wide shows the king (titan_valley_reveal.lua sets him there, facing the titan, at its cut to the
# heel): just before the gate's arch, the titan beyond it - in the gap he stood on the line of the belt chain and the
# zip stake, the chain running into his head (the review's I4), and the arch hid him from the wide's camera
# (the game comes back with him before the arch: the reveal is not played again, the trigger is behind the arch)
REVEAL_MARK = (38.0, 0.0, -131.2)
REVEAL_GAZE = (31.83, 6.45, -129.0)
# Where the king throws his chain at the belt chain's high length (the zip): behind the kneeling titan, on the line of
# its spine, nothing between him and the chain (its kneeling right foot 8 m to the side; under its body, where the first
# test threw it, the camera went into its thigh). Titan frame (x, z); a broken chain staked beside it marks the place
ZIP_SPOT = (0.5, 19.0)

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


# The handholds (handholds_generator.py): a vertical face is climbed on rungs, a jutting stone lip on each - stopped,
# the king settles with his hands on one, and his climbing loop (a 0.52 m stride, hand over hand) grips one every 0.26 m
# (the user, 2026-12-17: "you can't climb a completely flat wall with nothing to hold")
HOLD_SPACING = 0.26


def climbable(half_width, half_height, enabled, rope=False, links=None, over=None, reach=1.6, hang=None, rungs=False):
    # (the numbers of the king's climbing clips: on a wall his hands 1.74 m over his feet and 0.42 m off it; on a rope
    # it beside his head, 0.13 m to his right; he stands 0.5 m in from the edge after the climb-over)
    data = {"is_enabled": enabled, "is_rope": rope, "half_width": half_width, "half_height": half_height,
            "hold_spacing": HOLD_SPACING if rungs else 0.0, "hold_offset": 0.0,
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
# the hold's plane before them (meters out from the plate's back): the face of the plate's recessed panel is 0.70 out and
# its iron band 0.77-0.80 - at 0.94 (its rivets' tops) the fists closed on air 0.24 m before the stone; the stones of
# its handholds stand out to just past this plane (handholds_generator.py)
PLATE_HOLD_FACE = 0.78
PLATE_HOLD_HALF = 2.15
PLATEAU = (0.0, 26.0, 7.4)               # the ledge's back and walking top (titan_ledge_b: 6 x 3 m) under the rim
PLATEAU_DEPTH = 3.0
# the shrine braced: level on the top of the back, its door to the north over the plateau (its slab 0.9 m thick at
# scale 1, here x1.35: the God of Chains' room inside its walls ~9.5 x 11 m)
# (z -6.3: with the hand-keyed Kneel the slab, at -4, hung 1.2 m over the plateau while it kneels and stopped the king
# short of the neck seal - Chest's turn from Kneel_Hold to Brace is the clips'; scratchpad check: no part of the slab
# over the plateau kneeling, the plateau ~1.3 m before the slab's front braced)
# (x2.3, 2026-12-16 - the user: the duel was too cramped, 8 x 9.5 m: the room inside its walls is 14.3 x 16.1 m now.
# Its slab's front edge and its underside stay where the climb was tested - 1.8 m from the titan's origin, 36.6 m up: the
# slab grows back over the titan's head and out over its shoulders, its floor 0.85 m higher (with its floor's top kept
# instead, the thicker slab's front came down over the neck seal while it kneels: geo check, its underside 27.2 m)
SHRINE_SIZE = 2.3
SHRINE_FLOOR = 0.9
SHRINE_FRONT = 1.8
SHRINE = (0.0, 36.6, SHRINE_FRONT - 6.0 * SHRINE_SIZE)
SHRINE_FLOOR_TOP = SHRINE[1] + SHRINE_FLOOR * SHRINE_SIZE
# The shrine's own frame (titan_shrine.gltf, x1; its mesh cut at walking height, 2026-12-16): the door wall from z -4.5
# to -3.25, its doorway x -1.25..1.25 - the fog in the doorway's middle; the walls' inner faces at x +-3.1, the back
# wall's at z 3.0, the slab's edge at +-6
SHRINE_DOOR_Z, SHRINE_DOOR_HALF, SHRINE_ROOM_HALF_X, SHRINE_ROOM_BACK_Z = -3.875, 1.25, 3.1, 3.0
# where the braced plateau lies below the slab's front (titan frame x; geo check: x -1.85 +- 3.0): the slab's front edge
# is open only there - everywhere else an unseen wall at the slab's edges keeps the king off the titan's body (QA B2: off
# a corner he fell into it and stuck there for 30 s)
PLATEAU_BRACED_X = (-4.85, 1.15)
SEALS = (
    # (name, model, bone, center of its back, yaw: its face out, pose)
    ("TitanSealAnkle", "titan_seal_a", "Foot_L", (-8.2, 1.9, 2.95), 180.0, STAND),
    # (at the plate's right end, tucked 0.55 m under it: the hold ends 0.35 m short of the plate's mesh, his hands on
    # stone - QA, 2026-12-16: at x 5.2 the hold ran 0.7 m past the plate and his hands gripped the air)
    ("TitanSealFlank", "titan_seal_c", "Spine", (4.6, 20.8, 7.4), 180.0, KNEEL),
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
        hold = climbable(0.0, half, False, rope=True, links=links)
        # (the high length is a tether anchor: thrown at from the ground behind the kneeling titan - ZIP_SPOT - the
        # king is pulled up onto it, past the low length)
        hold["is_tether_anchor"] = name == "TitanBeltChainHigh"
        on_bone(builder, titan, "Hips", name, (CHAIN_TOP[0], center, CHAIN_TOP[2] + 0.15), pose=KNEEL, climbable=hold)

    # ---- the plates of the lower back: stone and iron to climb, one over the other up the spine ----
    for name, bone, back, links in (
            ("TitanBackPlateLow", "Spine02", PLATE_LOW, {"up": "TitanBackPlateHigh", "down": "TitanBeltChainHigh"}),
            # (the skin beside it is climbed too, out to the flank seal at its right end)
            ("TitanBackPlateHigh", "Spine", PLATE_HIGH, {"up": "TitanPlateauEdge", "down": "TitanBackPlateLow"})):
        on_bone(builder, titan, bone, name + " Armour", back, 180.0, pose=KNEEL,
                model={"is_visible": True, "model_name": "titan_plate_a", "emissive_strength": 1.2})
        # (half 2.15: the plate's mesh is 5 m wide, x -2.5..2.5 - at 3.2 his hands at either end gripped 0.7 m of air)
        on_bone(builder, titan, bone, name, (back[0], back[1], back[2] + PLATE_HOLD_FACE), pose=KNEEL,
                climbable=climbable(PLATE_HOLD_HALF, 1.6, False, links=links, rungs=True))
        # (its handholds, a row of stones on each rung, in the hold's own frame)
        on_bone(builder, titan, bone, name + " Holds", (back[0], back[1], back[2] + PLATE_HOLD_FACE), pose=KNEEL,
                model={"is_visible": True, "model_name": "titan_holds_plate"})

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
    # and its sides, unseen walls: braced, off its ends the king fell into the titan's chest (QA B2); its front, the lip,
    # stays open - the way up from the plates
    for side in (-1.0, 1.0):
        on_bone(builder, titan, "Chest", "Titan Rib Plateau Side", (PLATEAU[0] + side * 3.15, PLATEAU[1] + 1.0,
                                                                   PLATEAU[2] + PLATEAU_DEPTH * 0.5), 180.0,
                pose=KNEEL, box_collider=solid((0.15, 1.0, PLATEAU_DEPTH * 0.5 + 0.2)))    # its lip: hopped to from the top of the high plate, climbed over onto the ledge
    on_bone(builder, titan, "Chest", "TitanPlateauEdge",
            (PLATEAU[0], PLATEAU[1] - 0.45, PLATEAU[2] + PLATEAU_DEPTH), pose=KNEEL,
            # (half 2.5: the ledge's rounded ends - at 2.8 his hands hung past them)
            climbable=climbable(2.5, 0.45, False, links={"down": "TitanBackPlateHigh"}, over=(0.0, 0.0, -0.5)),
            # (lit when the flank seal opens it - the QA: the step was unreadable)
            # (smaller and dimmer, and off once he stands on the plateau - the QA: hanging on the lip, the camera close,
            # it washed out half the picture)
            glow_sprite={"is_visible": False, "color": [1.0, 0.75, 0.35], "size": 2.2, "intensity": 0.7,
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
            climbable=climbable(2.5, 1.2, False, over=(0.0, 0.0, -0.5), rungs=True))
    on_bone(builder, titan, "Chest", "TitanShrineClimb Holds", (-1.5, floor_top - 1.2, slab_front + 0.05), pose=BRACE,
            model={"is_visible": True, "model_name": "titan_holds_shrine"})

    # its walls (the shrine's own frame: the door wall at z -4.5, the door 2.4 m wide; low ruined side walls, the back
    # wall; titan_shrine.gltf's heights)
    # (the door wall as thick as its mesh, 1.25: at 1.0 thick round -4.5 the camera sat 1.8 m inside its stone in the duel
    # - the QA's I5 "inside the door jamb" - and showed only the wall)
    for name, center, half in (("Titan Shrine Wall Door L", (-3.1, 4.4, SHRINE_DOOR_Z), (1.85, 3.5, 0.625)),
                               ("Titan Shrine Wall Door R", (3.1, 4.4, SHRINE_DOOR_Z), (1.85, 3.5, 0.625)),
                               ("Titan Shrine Wall Side W", (-3.6, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Side E", (3.5, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Back", (0.0, 3.0, 3.5), (5.0, 2.1, 0.5))):
        # (they stop the camera: in the duel it slid into the door wall and showed the inside of the stone)
        builder.add({"tag": {"name": name}, "transform": scene.transform(center),
                     "box_collider": dict(solid(half), blocks_camera=True)}, parent=shrine)
    # the slab's edges, unseen (its own frame, x1): round the back and the sides, and along the front but where the
    # plateau lies below it (the way up and down)
    edge, top = 6.1, SHRINE_FLOOR + 2.0
    gap = sorted(-x / SHRINE_SIZE for x in PLATEAU_BRACED_X)
    for name, center, half in (("Titan Shrine Edge Back", (0.0, top, edge), (6.25, 2.0, 0.15)),
                               ("Titan Shrine Edge W", (-edge, top, 0.0), (0.15, 2.0, 6.25)),
                               ("Titan Shrine Edge E", (edge, top, 0.0), (0.15, 2.0, 6.25)),
                               ("Titan Shrine Edge Front W", ((-6.25 + gap[0]) * 0.5, top, -edge),
                                ((gap[0] + 6.25) * 0.5, 2.0, 0.15)),
                               ("Titan Shrine Edge Front E", ((6.25 + gap[1]) * 0.5, top, -edge),
                                ((6.25 - gap[1]) * 0.5, 2.0, 0.15))):
        builder.add({"tag": {"name": name}, "transform": scene.transform(center), "box_collider": solid(half)},
                    parent=shrine)
    # the door: the God of Chains waits inside (his duel comes later: the trigger only tells it)
    builder.add({"tag": {"name": "TitanShrineDoor"}, "transform": scene.transform((0.0, SHRINE_FLOOR + 1.0, SHRINE_DOOR_Z)),
                 "box_collider": {"half_extents": [1.1, 1.0, 0.7], "is_trigger": True, "layer": 1,
                                  "local_offset": [0.0, 0.0, 0.0], "show_gizmos": False, "blocks_camera": False},
                 "script": [{"script_path": "@game/Scripts/titan_shrine_door.lua"}]}, parent=shrine)
    # its light: a cold violet-gold glow in the door, seen from the valley floor - where the climb ends
    # (2.8 m over the floor, 1.35 m in from the room's middle towards the door, as at the shrine's first size)
    builder.add({"tag": {"name": "Titan Shrine Glow"},
                 "transform": scene.transform((0.0, SHRINE_FLOOR + 2.8 / SHRINE_SIZE, -1.35 / SHRINE_SIZE)),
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


def add_shrine_grave(builder, scene):
    """The grave on the shrine's slab (see SHRINE_GRAVE): the gate's grave copied, its place a marker"""
    x = TITAN_POSITION[0] + SHRINE_GRAVE[0]
    z = TITAN_POSITION[1] + SHRINE_GRAVE[1]
    # (stand_on_terrain lifts both by the ground's height under them: the marker is set that much lower)
    builder.add(scene.named("Titan Shrine Grave Spot", (x, SHRINE_FLOOR_TOP - terrain_map.height(x, z), z), -90.0))
    grave = builder.copy_named("Gate Bonfire")
    builder.get(grave)["tag"]["name"] = "Titan Shrine Grave"
    scene.grave_shrine(builder, grave)
    builder.get(grave)["transform"] = scene.transform((x, GRAVE_HIDDEN_Y, z), -90.0)
    builder.get(grave)["bonfire"]["respawn_offset"] = [0.0, 0.0, 1.5]


def add_plateau_cultists(builder, scene):
    """Two of the gods' cultists keep the rib plateau (the design's step 6): they wait under the valley, dormant, and
    titan_fight.lua brings them onto the plateau's west end as the king climbs to its lip (the lip, the neck seal at its
    east end and the way to the slab stay clear)"""
    x, y, z = CULTISTS_WAIT
    for i, name in enumerate(("Titan Plateau Cultist", "Titan Plateau Cultist 2")):
        index = scene.gods_cultist(builder, (x + i * 2.0, y, z), 0.0)
        entity = builder.get(index)
        entity["tag"]["name"] = name
        entity["enemy"]["starts_dormant"] = True
        # (it never walks home - its waiting place - off the titan's back)
        entity["script"] = entity.get("script", []) + [{"script_path": "@game/Scripts/titan_plateau_cultist.lua"}]
        # (no volleys and far pillars on a 6 x 3 m ledge: the first test, two volleys at once took 120 of the king's
        # 140 in a second as he climbed over its lip - its close spells and its palm only)
        staffs = [i for i, e in enumerate(builder.entities) if e.get("parent", {}).get("index") == index]
        for e in builder.entities:
            if e.get("parent", {}).get("index") in staffs and e["tag"]["name"] in ("Fire Volley Spell", "Fire Pillar Spell"):
                e["spell_caster"]["min_distance"] = 8.0
    builder.add(scene.named("Floor Titan Cultists Wait", (x + 1.0, y - 0.5, z),
                            box_collider={"half_extents": [3.0, 0.5, 3.0], "is_trigger": False, "layer": 1,
                                          "local_offset": [0.0, 0.0, 0.0], "show_gizmos": False}))


def add_zip_spot(builder, scene):
    x, z = TITAN_POSITION[0] + ZIP_SPOT[0], TITAN_POSITION[1] + ZIP_SPOT[1]
    builder.add(scene.named("Titan Zip Spot", (x, 0.0, z)))
    # the gods' chain that bound it, broken, staked 2 m west of the place: it pulls towards the belt chain
    sx = x - 2.0
    yaw = math.degrees(math.atan2(TITAN_POSITION[0] + CHAIN_TOP[0] - sx, TITAN_POSITION[1] + CHAIN_TOP[2] - z)) + 90.0
    scene.piece(builder, "Titan Zip Stake", "gc_chain_anchor", (sx, 0.0, z), yaw, (0.6, 1.0, 0.6), (0.0, 1.0, 0.0),
                scale=1.8, blocks_camera=False)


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
    # (phase two's three-blow string: the first blow here, the second and third in GOD_MORE_HIT_FRAMES)
    "Attack_Heavy_2": (22, 34),
}
# A move's later blows, each hurting once (the engine's more_hits; QA I3, 2026-12-16: only the first of the three hurt)
GOD_MORE_HIT_FRAMES = {
    "Attack_Heavy_2": ((45, 53), (74, 81)),
}
GOD_MOVE_EXTRAS = {
    "Attack_Light_1": {"damage_multiplier": 1.0},
    "Attack_Light_2": {"damage_multiplier": 0.9},
    # (it carries him 5.75 m: only from afar - the shrine's room is ~9 x 10 m - and armoured in the air)
    "Attack_Light_3": {"damage_multiplier": 1.2, "min_distance": 4.5, "armor_from": 0.2},
    "Attack_Heavy": {"damage_multiplier": 1.3, "is_perilous": True, "armor_from": 0.1},
    # (its three blows play out, each hurting now: 0.8 - at 1.2 the string took 168 of the king's 140 in phase two)
    "Attack_Heavy_2": {"damage_multiplier": 0.8, "cancel_from": 0.85},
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
        if clip in GOD_MORE_HIT_FRAMES:
            move["more_hits"] = [[round(a / 30.0 / seconds[clip], 3), round(b / 30.0 / seconds[clip], 3)]
                                 for a, b in GOD_MORE_HIT_FRAMES[clip]]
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
    # (the shrine's frame is turned 180 degrees: its -z, the door, is the world's +z)
    door = (TITAN_POSITION[0] + SHRINE[0], SHRINE_FLOOR_TOP, TITAN_POSITION[1] + SHRINE[2] - SHRINE_DOOR_Z * SHRINE_SIZE)
    fog = builder.copy_named("Arena Fog")
    builder.get(fog)["tag"]["name"] = "Arena Shrine of Chains Fog"
    builder.get(fog)["transform"] = scene.transform(door)
    # (across the whole doorway, 5.5 m wide now, from jamb to jamb)
    door_half = SHRINE_DOOR_HALF * SHRINE_SIZE + 0.05
    builder.get(fog)["box_collider"]["half_extents"][0] = door_half
    for child in builder.entities:
        if child.get("parent", {}).get("index") == fog and "particle_emitter" in child:
            # (dim: at 0.5 the mist filled 25-40% of the picture in the duel - the QA's I5)
            child["particle_emitter"].update({"start_color": [0.85, 0.7, 0.42], "intensity": 0.15})
            child["particle_emitter"]["spawn_half_extents"][0] = door_half - 0.15
    # Its arena: the room inside the walls, from the back wall's inner face to the fog's own plane - as the Chain Warden's
    # court (its fog on its edge): the king is in it the moment he is through the fog's middle, so the fog never opens
    # behind him in the doorway (QA B2: the box ended 0.56 m short of the fog's inner face, and a fight in the doorway
    # opened and closed it every 4-7 s)
    back = TITAN_POSITION[1] + SHRINE[2] - SHRINE_ROOM_BACK_Z * SHRINE_SIZE
    half_z = (door[2] - back) * 0.5
    room_center = (door[0], SHRINE_FLOOR_TOP + 3.5, back + half_z)
    room_half = [SHRINE_ROOM_HALF_X * SHRINE_SIZE + 0.2, 4.0, half_z]
    # (the build's check: the box reaches the fog's plane, and the room is the duel's 14 x 14 m at least)
    assert abs(room_center[2] + half_z - door[2]) < 0.01, "the shrine's arena must reach its fog"
    assert room_half[0] * 2.0 >= 14.0 and half_z * 2.0 >= 14.0, "the shrine's arena is too small for the duel"
    builder.get(fog)["fog_gate"].update({"arena_center": [round(c, 3) for c in room_center],
                                         "arena_half_extents": [round(c, 3) for c in room_half],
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
    # (the review, 2026-12-16: the titan was never seen whole - R1 and R3 framed it from the thighs down, its head and the
    # shrine on it, the goal of the climb, above the picture; R2 sat on the line of the hanging belt chain, a link
    # filling a third of the picture, and its shake came with nothing seen)
    scene.add_cut_shots(builder, (
        # (R1) 3.0 s, low and close behind his right shoulder as he stops in the gap, flown in from the game's camera,
        # pushing in under his shoulder: his helmet and shoulder at the bottom left, the titan's back towering over him
        # beyond the valley's fires up to its head (looking 14 m up it, its head and shrine were above the picture)
        ("Titan Valley Reveal", 3.0, dict(king_to_titan, look_at_entity=titan, look_at_height=22.0, blend_in_seconds=0.8),
         ((0.8, 0.8, -2.2), (0.6, 0.7, -1.6))),
        # (R2) 3.6 s, its scale: low behind its right heel, 7 m to the side of the belt chain's line, following the foot
        # (its Foot_R bone) as it rises and stamps down - the ground shakes as it lands; its name over it
        ("Titan Valley Reveal Heel", 3.6, {"look_at_entity": titan, "look_at_bone": "Foot_R", "look_at_height": 2.2,
                                            "animation_entity": titan, "animation_name": "Stomp",
                                            "animation_at_seconds": 0.2, "beat_at_seconds": 2.95, "beat_shake": 0.7,
                                            "title": "The Earth Titan", "title_seconds": 2.8},
         (on_ground(48.6, -151.0, 0.6), on_ground(49.4, -153.4, 1.2))),
        # (R3) 3.6 s, the hero wide: far back on the way in, west of it, low: the ruined arch, the king small before it
        # (set on his mark at the cut to R2: titan_valley_reveal.lua), the titan towering over the arch and the cliffs of
        # the gap with the shrine on its back, a slow push in; into the black and back to the game behind him. (The
        # review's I1/I4: from 8 m behind the arch the titan was seen from the thighs down and the king stood on the line
        # of the belt chain and the zip stake; from straight up the way the arch filled the picture and hid the king, and
        # from its east a boulder and the grass did - the lab's views, 2026-12-16)
        ("Titan Valley Reveal Wide", 3.6, {"look_at_entity": "Titan Reveal Gaze", "look_at_height": 0.0,
                                            "fade_seconds": 0.8},
         ((28.0, 3.0, -116.0), (28.6, 2.95, -117.2))),
    ))
    # (where the wide looks: 14 m before the camera, on the way to the titan's shrine - a point behind the arch put the
    # arch between them and the camera came in front of it; a root entity rises by the ground's height under it)
    gx, gy, gz = REVEAL_GAZE
    builder.add(scene.named("Titan Reveal Gaze", (gx, gy - terrain_map.height(gx, gz), gz)))
    # where the king stands in the wide (in the gap, the belt chain and the zip stake 3-6 m to his right in the picture)
    builder.add(scene.named("Titan Reveal Mark", REVEAL_MARK))
    # the trigger across the gap, just inside it (the king comes in from the north)
    builder.add(scene.named("TitanValleyReveal", (VALLEY_FOG[0], 0.0, VALLEY_FOG[1] - 1.5),
                            box_collider={"half_extents": [3.2, 2.5, 0.8], "is_trigger": True, "layer": 1,
                                          "local_offset": [0.0, 2.5, 0.0], "show_gizmos": False, "blocks_camera": False},
                            script=[{"script_path": "@game/Scripts/titan_valley_reveal.lua"}]))

    # ---- 2. The God of Chains: when the shrine's fog closes behind the king (its fog gate's cutscene) ----
    king_to_god = {"points_around_entity": "Player", "points_toward_entity": "God of Chains"}
    god_to_king = {"points_around_entity": "God of Chains", "points_toward_entity": "Player"}
    # (the room is 14 x 16 m, the king brought in 5.5 m before the god - god_of_chains.lua: every camera within 3.5 m of
    # the one it is placed around)
    scene.add_cut_shots(builder, (
        # (G1) 4.6 s, the god (the king is still in the fog of the door: a shot of him there showed only the fog): low
        # before him on his left, craning up to the line as he throws his arms wide and his head back and roars
        # (Taunt: 0.6-1.7 s his head thrown back) - the crane done by the roar's height, the camera above his face
        # looking down into it, near the line; at its height (1.15 s into Taunt) a shake, a flash and a few embers - 140 hid his face - then his name (the review's I5: from low
        # before him his upturned face was never seen, the beat played on his chin and shoulder; P5: 2.6 s of idle
        # after it - a second shorter)
        ("God of Chains Intro", 4.6, dict(god_to_king, look_at_entity="God of Chains", look_at_bone="Head",
                                           look_at_height=0.0, animation_entity="God of Chains",
                                           animation_name="Taunt", animation_at_seconds=1.0, beat_at_seconds=2.15,
                                           beat_shake=0.6, beat_flash=0.25, beat_effect="Hit Embers",
                                           beat_effect_count=80, title="The God of Chains", title_seconds=2.2),
         ((-2.4, 1.1, 3.6), (-0.55, 2.85, 2.5), (-0.35, 3.0, 2.35))),
        # (G2) 1.5 s, over the king's right shoulder, the god across the room: his helmet and shoulder at the left edge,
        # the god clear of him on the right; the game's camera takes over. The same both times: the king is set on his
        # place facing the god as the fog closes (god_of_chains.lua; on a retry he kept wherever he stood within 5.5 m,
        # and the shot framed his back with the god hidden behind him - the review's I6)
        ("God of Chains Intro End", 1.5, dict(king_to_god, look_at_entity="God of Chains", look_at_height=1.6),
         ((1.6, 2.0, -2.3), (1.45, 1.95, -2.0))),
    ))

    # ---- 3. The god slain, the titan collapses (the god's BossComponent.defeatCutscene; titan_fight.lua acts in it:
    # at the cut to the valley it sets the king down at the Titan Collapse Return, the chains snap, it falls) ----
    builder.add(scene.named("Titan Collapse Return", (COLLAPSE_RETURN[0], 0.0, COLLAPSE_RETURN[1])))
    builder.add(scene.named("Titan Collapse Gaze", COLLAPSE_GAZE))
    # (a root entity rises by the ground's height under it: set that much lower)
    gx, gy, gz = COLLAPSE_WIDE_GAZE
    builder.add(scene.named("Titan Collapse Wide Gaze", (gx, gy - terrain_map.height(gx, gz), gz)))
    rx, rz = COLLAPSE_RETURN
    scene.add_cut_shots(builder, (
        # (D1) 1.1 s in the killing blow's slow motion: from the side, 4 m off the line, both of them head to foot (at
        # 3 m the god was cut at the neck; after 1.1 s the king turns his back to the lens - the review's I7)
        ("God of Chains Defeat", 1.1, dict(god_to_king, look_at_entity="God of Chains", look_also_at_entity="Player",
                                           look_at_height=1.6),
         ((-4.0, 1.8, 1.4), (-3.7, 1.7, 1.3))),
        # (D2) 3.0 s, beside him, his whole body: his Death clip, begun at the blow and slowed with it, still stands him
        # for a second here, then he falls back onto the floor of his shrine; once he lies still the chains he holds
        # the titan with break: a flash, a shake, embers over him (the review's I8: framed at his shins, his fall went
        # under the flash)
        ("God of Chains Defeat Fall", 3.0, dict(god_to_king, look_at_entity="God of Chains", look_at_height=1.1,
                                                beat_at_seconds=2.2, beat_shake=0.5, beat_flash=0.35,
                                                beat_effect="Hit Embers", beat_effect_count=160),
         ((-5.0, 1.6, 0.4), (-4.5, 1.25, 0.2))),
        # (D3) 5.0 s, the wide: far off the south-west, high (COLLAPSE_WIDE), the whole titan in the picture: braced, it
        # rears up against the sky before the camera, the shrine on its shoulders, its fire going out, and falls back
        # away from it along the valley, its head towards the gap; the ground shakes as it lands and titan_fight.lua
        # throws the dust along its body; a second later the cut. The king, set down on the valley floor at this cut,
        # kneels behind it (Stand_Up's first frame held). (The review's B1/B2: from over the gap it fell onto the camera
        # - the shrine swept through the lens - and its round back hid its head and arms)
        ("Titan Collapse", 5.0, {"look_at_entity": "Titan Collapse Wide Gaze", "look_at_height": 0.0,
                                 "animation_entity": "Player", "animation_name": "Stand_Up",
                                 "hold_animation_first_frame": True, "animation_at_seconds": 99.0,
                                 "beat_at_seconds": 4.0, "beat_shake": 0.9},
         COLLAPSE_WIDE),
        # (D4) 4.2 s, 3.5 m behind the king's left shoulder, low, rising a little with him as he gets up between the two far
        # fires: his head and shoulders at the bottom left, the titan's fallen legs and body running away from him up
        # the valley under the sky; into the black and back to the game behind him, the banner after it
        ("Titan Collapse End", 4.2, {"look_at_entity": "Player", "look_also_at_entity": "Titan Collapse Gaze",
                                     "look_at_height": 1.0, "animation_entity": "Player", "animation_name": "Stand_Up",
                                     "hold_animation_first_frame": True, "animation_at_seconds": 0.5,
                                     "fade_seconds": 1.2},
         # (the ground rises behind him to the south: the points are set over his ground, 2.2-2.5 m - over their own
         # the camera stood 3.8 m over him and he knelt under the picture)
         ((rx + 0.9, 2.2, rz - 3.6), (rx + 0.75, 2.5, rz - 3.0))),
    ))


def add_titan_valley(builder, scene):
    """'scene': build_scene's module (its pieces: named, transform, piece, brazier, grave_shrine...)"""
    add_valley(builder, scene)
    add_titan(builder, scene)
    add_god_of_chains(builder, scene)
    add_shrine_grave(builder, scene)
    add_plateau_cultists(builder, scene)
    add_zip_spot(builder, scene)
    add_titan_scenes(builder, scene)
    add_climber(builder)
