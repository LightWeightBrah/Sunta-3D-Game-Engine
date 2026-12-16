"""Stealth encounters of Grave Crown (plan item 27, AIContext/autonomy/DESIGN_STEALTH.md), called from build_scene.py
after the world is laid out and before stand_on_terrain lifts it.

- The sunken monastery: its two cultists walk the nave's dark side aisles (Enemy patrol_points), each pausing at the
  reliquary of its aisle and at the aisle's end. Their turning points stand behind the nave's pillars (out of the
  bonfire's sight), their walks leave the nave's middle and the aisles behind them to slip past or creep up on.
- The camps of the plains: hollow knights (the foes with a Rest clip: they kneel) kneel by a camp fire, facing it, their
  backs to the open ring round the camp - a crouched king can come up behind one and kill it in its vigil; a walking or
  running one is heard and it rises."""
import math

import terrain_map

# The monastery's patrols (its own frame, terrain_map.MONASTERY_DOOR: u north across the nave, v west into it).
# The nave's pillars stand at u +-4.5 (2 m square), v 4, 10, 16; the side aisles run from u +-5.5 to the walls at +-7.5;
# the reliquaries (build_scene RELIQUARIES) at (-6.5, 10.5) and (6.5, 13); the fog at (0, 20); the bonfire at (0, 5),
# the king rising from it at (0.4, 3.3).
# North aisle: from behind the middle pillar (the pillar hides it from the bonfire) to the reliquary, where it stops to
# pray with its back to the narthex, on to the aisle's end by the fog, and back the same way.
NORTH_PATROL = {"name": "Monastery Cultist", "home": (6.2, 10.0),
                "points": ((5.6, 13.0), (6.0, 17.2), (5.6, 13.0)), "pause": 2.5}
# South aisle: from the aisle's end by the fog down to the bay before its reliquary (its view of the narthex cut off
# by the middle pillar), the reliquary room's arch at v 14 on its way, and back. Its pause is longer (4 s): with its
# back to the nave at the fog's end it is the aisle's window for a deathblow (tested: from the nave behind the south
# middle pillar, crouched, the king reaches it 1.7 m behind with ~1.5 s to spare). The two patrols' rounds differ
# (~28 s and ~22 s), so how they cover each other across the nave's open middle bays changes from round to round.
SOUTH_PATROL = {"name": "Monastery Cultist 2", "home": (-6.1, 17.4),
                "points": ((-6.1, 12.0),), "pause": 4.0}

# The camps' sleepers: (knight, the camp fire (a brazier) it kneels by, its place from the fire's middle in world x, z)
# - it faces the fire, so its back is to the open ring of the camp (east): the camp's waking guards face the road
CAMP_SLEEPERS = (
    # the first camp (14, -28): the far fire behind its south tent; the camp's knight and cultist face the road
    ("Hollow Knight 2", (17.6, -35.0), (1.35, -0.55)),
    # the third camp (16, -96): its far fire; the camp's cultist looks east, the sleeper 97 degrees off its sight
    ("Hollow Knight 4", (19.6, -103.0), (1.35, -0.6)),
)
# How far a kneeling sleeper sees (a share of its 12 m): ~4.8 m - it faces its fire; behind it, only hearing counts
# (within 3 m it hears him: a walking king wakes it at once, a crouched one only grows its awareness over ~2.5 s - time
# to close to the 1.8 m of the stealth deathblow; within 1.5 m crouched it wakes at once). The cultists have no Rest
# clip, so the sleepers are the camps' knights.
SLEEPER_SIGHT_FACTOR = 0.4


def mon_point(u, v):
    x, z = terrain_map.monastery_world(u, v)
    return x, z


def yaw_facing(dx, dz):
    """The yaw that turns a character's front (the engine's -Z) along the world direction (dx, dz)"""
    return math.degrees(math.atan2(-dx, -dz))


def find(builder, name):
    for entity in builder.entities:
        if entity["tag"]["name"] == name and "enemy" in entity:
            return entity
    raise KeyError(name)


def place(entity, x, z, yaw):
    entity["transform"]["position"] = [x, 0.0, z]
    entity["transform"]["rotation"] = [0.0, yaw, 0.0]
    half = math.radians(yaw) * 0.5
    entity["transform"]["rotation_quaternion"] = [math.cos(half), 0.0, math.sin(half), 0.0]


def add_patrol(builder, patrol):
    entity = find(builder, patrol["name"])
    hx, hz = mon_point(*patrol["home"])
    fx, fz = mon_point(*patrol["points"][0])
    place(entity, hx, hz, yaw_facing(fx - hx, fz - hz))
    # (world points: the monastery's floor is the plains' floor there - the same rise stand_on_terrain gives the enemy)
    entity["enemy"]["patrol_points"] = [[round(x, 3), round(terrain_map.height(x, z), 3), round(z, 3)]
                                        for x, z in (mon_point(u, v) for u, v in patrol["points"])]
    entity["enemy"]["patrol_pause_seconds"] = patrol["pause"]


def add_sleeper(builder, name, fire, offset):
    entity = find(builder, name)
    x, z = fire[0] + offset[0], fire[1] + offset[1]
    place(entity, x, z, yaw_facing(fire[0] - x, fire[1] - z))
    entity["enemy"].update({"starts_resting": True, "rest_sight_factor": SLEEPER_SIGHT_FACTOR})


def add_stealth(builder):
    for patrol in (NORTH_PATROL, SOUTH_PATROL):
        add_patrol(builder, patrol)
    for name, fire, offset in CAMP_SLEEPERS:
        add_sleeper(builder, name, fire, offset)
