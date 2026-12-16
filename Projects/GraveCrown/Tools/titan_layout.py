"""The Earth Titan's burning valley (plan item 28, AIContext/autonomy/DESIGN_TITAN_CLIMB.md), called from build_scene.py
after the world is laid out and before stand_on_terrain lifts it.

Where: the empty south-east corner of the map, between the Chain Warden's court (its east wall x 22.5) and the eastern
mountains (x 64), z -137..-192. The way in leaves the old road by the last cairn (z ~-112), runs east-south-east past
two fires to a gap in a wall of cliffs (x 38-42, z -137): the titan's bonfire before it, the fog in it. Beyond the fog
the valley burns: fires and lava glow on its floor, smoke behind the titan, embers rising - and the titan kneels (stands,
while its clips are missing) in the middle of it, its back to the fog: from the gap the first view is its back, the
belt chain, the plates, the shrine on its shoulders against the southern mountains, the gold of a seal on its left heel.

The titan (Models/Titan/earth_titan, 3 m tall, x15 here) is no enemy: Scripts/titan_fight.lua drives it. Everything on
it is a child entity on one of its bones, placed from its bind pose (read from its glTF) so that it sits where the
artist fitted it whatever the pose - the bone carries the titan's x15, so every child has a scale of 1/15 (a bone drops
its own import scale, EntityHierarchy::TryGetBoneWorldTransform; the entity's scale stays in the bone's space).

The climb (gated by the seals, each a Health on a box the king's blade can reach, broken -> titan_fight.lua opens the
next part):
  ankle seal (left heel, from the ground) -> stagger, kneel -> TitanBeltChain (a rope from the Hips' belt) ->
  TitanBackPlateLow (Spine02) -> TitanBackPlateHigh (Spine; the flank seal at its right end) -> the flank seal opens
  TitanPlateauEdge -> the rib plateau (a ledge on the Chest, a Moving Surface) -> the neck seal (from the plateau) ->
  the titan braces, TitanShrineClimb (the upper back) -> the shrine's slab (a Moving Surface on the Chest) -> its door
  (TitanShrineDoor: a trigger, the God of Chains' duel later)."""
import json
import math
import os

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
# the arena of the fog (the valley; tall enough for the shrine on the titan's shoulders, for the God of Chains later)
VALLEY_CENTER, VALLEY_HALF = (43.0, 20.0, -164.5), (21.0, 40.0, 27.5)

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


def titan_clips():
    with open(TITAN_MODEL, encoding="utf-8") as file:
        return [a.get("name", "") for a in json.load(file).get("animations", [])]


def on_bone(builder, titan, bone, name, offset, yaw=0.0, pitch=0.0, **components):
    """A child of the titan on 'bone', at 'offset' meters from the titan's origin in its own frame (bind pose; x right,
    y up, z back - the titan faces -Z), turned yaw (about up) then pitch (about its own x), at the scene's own size"""
    global BONES
    if BONES is None:
        BONES = read_bones()
    bone_p, bone_q = BONES[bone]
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
    ("Chest", "Titan Body Chest", (0.0, 35.8, 0.4), (11.0, 2.4, 7.5)),
    ("Chest", "Titan Body Hump", (0.0, 40.6, 0.0), (9.0, 2.6, 7.0)),
)
# The arms hang along their bones: (bone, name, from bone, to (a point: meters), half width)
ARMS = (
    ("UpperArm_L", "Titan Body Arm L", "UpperArm_L", "LowerArm_L", 3.6),
    ("LowerArm_L", "Titan Body Forearm L", "LowerArm_L", "Hand_L", 3.8),
    ("UpperArm_R", "Titan Body Arm R", "UpperArm_R", "LowerArm_R", 3.6),
    ("LowerArm_R", "Titan Body Forearm R", "LowerArm_R", "Hand_R", 3.8),
)

# The climb, bind pose (meters from the titan's origin; its back at z ~7-8 m)
CHAIN_TOP = (1.8, 24.6, 7.4)             # the belt chain hangs from the back of the belt (Hips)
CHAIN_LENGTH = 14.4
# the backs of the plates (the skin): titan_plate_a, 0.94 m thick; the low one over the chain's top, the high one between
# it and the flank seal
PLATE_LOW = (1.6, 28.4, 6.9)
PLATE_HIGH = (0.6, 32.0, 7.8)
PLATE_THICK = 0.94
PLATEAU = (0.0, 36.0, 7.95)              # the ledge's back and walking top (titan_ledge_b: 6 x 3 m)
PLATEAU_DEPTH = 3.0
SHRINE = (0.0, 43.95, 0.0)               # the shrine's floor pivot on the hump (its slab's top 0.9 m above)
SHRINE_FLOOR = 0.9
SEALS = (
    # (name, model, bone, center of its back, yaw: its face out)
    ("TitanSealAnkle", "titan_seal_a", "Foot_L", (-8.25, 1.9, 5.0), 180.0),
    ("TitanSealFlank", "titan_seal_c", "Spine", (3.4, 32.0, 7.95), 180.0),
    ("TitanSealNeck", "titan_seal_b", "Neck", (2.6, 38.3, 7.9), 180.0),
)
SEAL_HEALTH = 100.0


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
    on_bone(builder, titan, "Hips", "Titan Belt Chain", CHAIN_TOP,
            model={"is_visible": True, "model_name": "titan_chain"})
    # (in three lengths with 2.4 m between them, each linked to the next: at the king's rope pace, 0.31 m/s, 13 m in
    # one hold took ~45 s; now he climbs a little, lunges up the chain (W + Space) and climbs on: ~20 s to the plates)
    rope_center = CHAIN_TOP[1] - CHAIN_LENGTH * 0.5 - 0.1
    for name, rise, links in (("TitanBeltChain", -5.2, {"up": "TitanBeltChainMid"}),
                              ("TitanBeltChainMid", 0.0, {"up": "TitanBeltChainHigh", "down": "TitanBeltChain"}),
                              ("TitanBeltChainHigh", 5.2, {"up": "TitanBackPlateLow", "down": "TitanBeltChainMid"})):
        on_bone(builder, titan, "Hips", name, (CHAIN_TOP[0], rope_center + rise, CHAIN_TOP[2] + 0.15),
                climbable=climbable(0.0, 1.4, False, rope=True, links=links))

    # ---- the plates of the lower back: stone and iron to climb, side by side up the spine ----
    for name, bone, back, links, half_width in (
            ("TitanBackPlateLow", "Spine02", PLATE_LOW, {"up": "TitanBackPlateHigh", "down": "TitanBeltChainHigh"}, 3.2),
            # (wider than the plate itself: the skin beside it is climbed too, out to the flank seal at its right end)
            ("TitanBackPlateHigh", "Spine", PLATE_HIGH, {"up": "TitanPlateauEdge", "down": "TitanBackPlateLow"}, 3.6)):
        on_bone(builder, titan, bone, name + " Armour", back, 180.0,
                model={"is_visible": True, "model_name": "titan_plate_a", "emissive_strength": 1.2})
        on_bone(builder, titan, bone, name, (back[0], back[1], back[2] + PLATE_THICK),
                climbable=climbable(half_width, 1.6, False, links=links))

    # ---- the rib plateau: a stone ledge out from the back of the ribs, walked on as the titan moves ----
    plateau_box = solid((3.0, 0.48, PLATEAU_DEPTH * 0.5), (0.0, -0.48, -PLATEAU_DEPTH * 0.5))
    on_bone(builder, titan, "Chest", "Titan Rib Plateau", PLATEAU, 180.0,
            model={"is_visible": True, "model_name": "titan_ledge_b", "emissive_strength": 1.2},
            box_collider=plateau_box, moving_surface={"carries_turn": True, "walkable_slope": 50.0, "stick_meters": 0.35})
    # its lip: hopped to from the top of the high plate, climbed over onto the ledge
    on_bone(builder, titan, "Chest", "TitanPlateauEdge",
            (PLATEAU[0], PLATEAU[1] - 0.45, PLATEAU[2] + PLATEAU_DEPTH),
            climbable=climbable(2.8, 0.45, False, links={"down": "TitanBackPlateHigh"}, over=(0.0, 0.0, -0.5)))
    # a lower ledge round the flank as a rest under the plateau's lip (titan_ledge_a: set dressing with a floor)
    on_bone(builder, titan, "Spine", "Titan Flank Ledge", (-6.6, 30.0, 7.0), 180.0,
            model={"is_visible": True, "model_name": "titan_ledge_a"},
            box_collider=solid((2.2, 0.3, 1.6), (0.0, -0.3, -1.6)),
            moving_surface={"carries_turn": True, "walkable_slope": 50.0, "stick_meters": 0.35})

    # ---- the upper back to the shrine: leaning back with the hump ----
    # (two lengths along the slope, 1.6 m apart, linked: 7 m at the king's 0.4 m/s took 18 s; its top 0.8 m under the
    # shrine's floor, so he climbs over up onto it)
    slope_up = (0.0, math.cos(math.radians(15.0)), -math.sin(math.radians(15.0)))
    for name, along, links, over in (("TitanShrineClimb", -2.2, {"up": "TitanShrineClimbHigh"}, None),
                                     ("TitanShrineClimbHigh", 2.2, {"down": "TitanShrineClimb"}, (0.0, 0.8, -0.5))):
        on_bone(builder, titan, "Chest", name, tuple(c + along * u for c, u in zip((-2.2, 41.0, 7.7), slope_up)), 0.0, -15.0,
                climbable=climbable(1.8, 1.4, False, links=links, over=over))

    # ---- the shrine on its shoulders: its door turned to the back, where the climb comes up ----
    shrine = on_bone(builder, titan, "Chest", "Titan Shrine", SHRINE, 180.0,
                     model={"is_visible": True, "model_name": "titan_shrine"},
                     box_collider=solid((6.0, SHRINE_FLOOR * 0.5, 6.0), (0.0, SHRINE_FLOOR * 0.5, 0.0)),
                     moving_surface={"carries_turn": True, "walkable_slope": 50.0, "stick_meters": 0.35})
    # its walls (the shrine's own frame: the door wall at z -4.5, the door 2.4 m wide; low ruined side walls, the back
    # wall; titan_shrine.gltf's heights)
    for name, center, half in (("Titan Shrine Wall Door L", (-3.1, 4.4, -4.5), (1.9, 3.5, 0.5)),
                               ("Titan Shrine Wall Door R", (3.1, 4.4, -4.5), (1.9, 3.5, 0.5)),
                               ("Titan Shrine Wall Side W", (-3.6, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Side E", (3.5, 2.4, -0.5), (0.5, 1.5, 3.5)),
                               ("Titan Shrine Wall Back", (0.0, 3.0, 3.5), (5.0, 2.1, 0.5))):
        builder.add({"tag": {"name": name}, "transform": scene.transform(center),
                     "box_collider": solid(half)}, parent=shrine)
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
    for name, model, bone, back, yaw in SEALS:
        on_bone(builder, titan, bone, name, back, yaw,
                model={"is_visible": True, "model_name": model, "emissive_strength": 2.2},
                # (the box stands out of the rune 1 m: the blade meets it before the titan's skin)
                box_collider={"half_extents": [1.25, 1.25, 0.65], "is_trigger": False, "layer": 4,
                              "local_offset": [0.0, 0.0, -0.45], "show_gizmos": False, "blocks_camera": False},
                health={"max_health": SEAL_HEALTH, "hit_effect": "Hit Sparks"},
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
    # the gap: a ruined arch over the way, the bonfire under the cliffs, the fog in the gap
    piece(builder, "Titan Gate Arch", "gc_arch_ruin", (40.0, 0.0, -133.6), 0.0, scale=1.25)
    bonfire = builder.copy_named("Gate Bonfire")
    builder.get(bonfire)["tag"]["name"] = "Titan Bonfire"
    scene.grave_shrine(builder, bonfire)
    # (facing the fog: the king rises from it 1.5 m before it, looking through the arch at the titan's back; on the
    # line from the way in to the arch it stood in the way, and E there knelt at it instead of crossing the fog)
    builder.get(bonfire)["transform"] = scene.transform((VALLEY_BONFIRE[0], 0.0, VALLEY_BONFIRE[1]), -45.0)
    builder.get(bonfire)["bonfire"]["respawn_offset"] = [0.0, 0.0, -1.5]
    fog = builder.copy_named("Arena Fog")
    builder.get(fog)["tag"]["name"] = "Titan Fog"
    builder.get(fog)["transform"] = scene.transform((VALLEY_FOG[0], 0.0, VALLEY_FOG[1]))
    for child in builder.entities:
        if child.get("parent", {}).get("index") == fog and "particle_emitter" in child:
            child["particle_emitter"].update({"start_color": [0.5, 0.3, 0.26], "intensity": 0.22})
    builder.get(fog)["fog_gate"].update({"arena_center": list(VALLEY_CENTER), "arena_half_extents": list(VALLEY_HALF),
                                         "cutscene": "", "battle_music": "", "victory_sound": "",
                                         "victory_message": "THE TITAN KNEELS"})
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
    for name, position, size in (("Titan Valley Fire", (30.0, 0.0, -147.0), 1.1),
                                 ("Titan Valley Fire 2", (55.5, 0.0, -149.0), 1.2),
                                 ("Titan Valley Fire 3", (27.0, 0.0, -172.0), 1.0),
                                 ("Titan Valley Fire 4", (59.0, 0.0, -176.0), 1.3),
                                 ("Titan Valley Fire 5", (36.5, 0.0, -186.0), 1.2),
                                 ("Titan Valley Fire 6", (50.0, 0.0, -187.0), 1.0),
                                 # (two low fires before its heels light the ankle seal's side and its back)
                                 ("Titan Heel Fire", (31.0, 0.0, -163.0), 0.8),
                                 ("Titan Heel Fire 2", (53.5, 0.0, -163.5), 0.8)):
        fire(builder, scene, name, position, size)
    for name, position, width in (("Titan Valley Smoke", (34.0, 1.0, -188.0), 3.5),
                                  ("Titan Valley Smoke 2", (54.0, 1.0, -189.0), 4.0),
                                  ("Titan Valley Smoke 3", (60.0, 1.0, -158.0), 3.0)):
        smoke(builder, scene, name, position, width)
    # embers rising through the whole valley, past the titan's back (the plains' ash falls; here it rises)
    builder.add(scene.named("Titan Valley Embers", (43.0, 4.0, -168.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 45.0, "lifetime_seconds": 9.0,
        "spawn_half_extents": [19.0, 3.0, 24.0], "velocity": [0.3, 1.6, 0.0], "velocity_randomness": 0.5,
        "gravity": [0.0, 0.15, 0.0], "start_size": 0.08, "end_size": 0.02, "start_color": [1.0, 0.6, 0.25],
        "end_color": [0.5, 0.08, 0.02], "intensity": 1.8, "max_particles": 500, "style": 1, "wind_response": 0.35}))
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


def add_titan_valley(builder, scene):
    """'scene': build_scene's module (its pieces: named, transform, piece, brazier, grave_shrine...)"""
    add_valley(builder, scene)
    add_titan(builder, scene)
    add_climber(builder)
