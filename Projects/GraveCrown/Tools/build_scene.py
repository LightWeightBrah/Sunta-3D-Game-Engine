"""
Builds res/Scenes/Main.scene of the sample game Grave Crown: the crypt-citadel of the dead king (the base: a bonfire,
his throne, the knights of his court), its gate onto the ash plains (ruins, camps of the gods' faithful, a second
bonfire) and the arena of the Chain Warden behind a fog gate at the far end.

    python Projects/GraveCrown/Tools/build_scene.py

The souls-like core (bonfires, a currency dropped on death, stamina, a flask, level ups, a fog gate and a boss bar) is the
engine's own components; their settings start as copies of Scrap Souls's (the first sample game) and are changed here.
The scene is generated: change this file and run it again rather than editing Main.scene by hand.
It also copies the shared level kit (walls, pillars, braziers...) of Scrap Souls into this project's res folder, since a
game loads only its own models.
"""

import copy
import json
import sys
import math
import random
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import terrain_map  # noqa: E402
import stealth_layout  # noqa: E402
import titan_layout  # noqa: E402
SOURCE_PROJECT = PROJECT.parent / "ScrapSouls"
SOURCE_SCENE = SOURCE_PROJECT / "res" / "Scenes" / "Main.scene"
TARGET_SCENE = PROJECT / "res" / "Scenes" / "Main.scene"

# Shared assets of Scrap Souls this game uses as they are (all made for the project or CC0, see their CREDITS)
SHARED_FOLDERS = ["Models/Kit", "Models/Arena", "Models/Level", "Skyboxes/AshenNight", "UI/HUD",
                  "Sounds/Ambience", "Sounds/Boss", "Sounds/Combat", "Sounds/Movement", "Sounds/Music"]
SHARED_FILES = ["Sounds/CREDITS.md", "App/window_icon.png"]

PLAYER_HITBOX_LAYER = 8
ENEMY_HITBOX_LAYER = 16

# ========== The map (meters; the crypt's throne in the north, +Z; the plains to the south, -Z) ==========

CRYPT_HALF_WIDTH = 12.0
CRYPT_FROM_Z, CRYPT_TO_Z = 0.0, 40.0
THRONE_Z = 36.5
# (off the nave's axis, by the west columns, off the line the awakening's cameras look along: on it, 4 m behind the king, it was the brightest thing in the awakening and
# the first thing the player walked into - the review, 2026-12-05)
# (mid-bay, 4 m from the columns: at z 19, beside a column, resting put the camera inside it - the QA, 2026-12-14)
CRYPT_BONFIRE = (-3.0, 0.0, 14.0)
PLAYER_START = (0.0, 0.0, 26.0)
PLAINS_HALF_WIDTH = 64.0
PLAINS_TO_Z = -120.0
PLAINS_BONFIRE = (-10.0, 0.0, -48.0)
FALL_DEATH_HEIGHT = -25.0
FOG_Z = -122.0
ARENA_CENTER = (0.0, 0.0, -146.0)
ARENA_HALF = 22.0

# ========== The look: a dark violet dusk over ash, painted ==========

ENVIRONMENT = {
    # (the user, 2026-12-16: the look of 2026-12-15 evening is clearly better - look E of
    # AIContext/pickers/look_compare_2026-12-16 - so no cloud shadows, full texture detail and no palette memory)
    "cloud_shadow": 0.0, "cloud_size": 45.0, "cloud_speed": 2.5, "cloud_angle": 35.0,
    # the one wind (the grass's waves, the clouds, capes and smoke all blow towards 35 degrees)
    "wind_angle": 35.0, "wind_strength": 3.0, "wind_gusts": 0.65,
    # (calm surfaces for the pixel look: the review of 2026-12-15 measured 7-8% of pixels crawling as the camera turns)
    "texture_blur": 0.0, "texture_detail": 1.0,
    # (the art grid follows the window: 360 lines - 3 screen pixels at 1080p, 2 at 720p - review 2026-12-15 #9)
    "pixel_lines": 360,
    # (the edges of shapes glide as the camera turns round the king, instead of stepping to and fro - review #1)
    "palette_temporal": 0.0, "palette_hysteresis": 0.0,
    # (a wall or a pole the camera comes up against is seen through - review 2026-12-15 #8)
    "near_camera_fade": 1.3,
    "skybox_folder": "@game/Skyboxes/VioletStorm", "sky_brightness": 1.0, "is_fog_enabled": True,
    # An ash-violet haze that takes the far hills into layers of silhouettes (the color of the storm's horizon),
    # ink on the near edges fading with it, colors a little drained and warm: one look for the whole world
    "fog_color": [0.22, 0.13, 0.19], "fog_density": 0.022,
    "outline_strength": 0.85, "outline_color": [0.06, 0.03, 0.07],
    # Pixel art, always on (PixelArt.shader, AIContext/PIXEL_ART_FUNDAMENTALS.md): small pixels (1080p -> 640 x 360),
    # color ramps of 9 lightness steps whose shadows turn violet and lights warm, one pixel outlines without doubles
    "pixel_size": 3, "palette_levels": 9, "dither_strength": 0.0, "hue_shift": 0.6, "shadow_hue": 300.0,
    "light_hue": 75.0, "clean_lines": True, "remove_orphans": True,
    # (no paint filter: its strokes turned the black armor into grey patches and blurred every figure)
    "paint_radius": 0, "saturation": 0.85, "contrast": 1.18, "color_tint": [1.04, 0.96, 0.93], "vignette": 0.22, "exposure": 1.35,
}
FIGURE_LIGHTS = False  # every fighter's rim glow and fill light (see the end of the build)
MOONLIGHT = {"ambient": [0.28, 0.25, 0.29], "diffuse": [0.9, 0.82, 0.8], "specular": [0.14, 0.12, 0.18],
             "casts_shadows": True, "shadow_distance": 45.0, "shadow_strength": 1.0, "shadow_softness": 1,
             "shadow_resolution": 2048}

# ========== The characters (Tools/characters_generator.py; STRIKE / STRIDE / WEAPON_HITBOX lines of its log) ==========

KING_MOVES = [
    # (the king made again from his model in parts, every clip finished by clip_finish.py, 2026-12-02: STRIKE lines of
    # characters_generator.py's log; gently retimed, no blow whirls round)
    # (2026-12-04 evening: the light combo made like the heavy - the diagonal cut down across the body, the chop
    # quicker than the heavy's, the low sweeping cut)
    # (later that evening: the stable outward cut with the feet planted, the heavy follow-up a level swing, the
    # running blow a lunging thrust - their STRIKE lines, a little wider)
    # (an independent animation audit, 2026-12-05: the light opener, the heavy follow-up, the running blow and the
    # riposte keyed by hand - Tools/Blender/keyed_moves.py; their STRIKE lines and where the blade crosses a foe at
    # 1.2-2.0 m)
    {"animation": "Attack_Light_1", "hit_from": 0.3, "hit_to": 0.46, "damage_multiplier": 1.0},
    {"animation": "Attack_Light_2", "hit_from": 0.38, "hit_to": 0.58, "damage_multiplier": 1.0},
    {"animation": "Attack_Light_3", "hit_from": 0.48, "hit_to": 0.6, "damage_multiplier": 1.15},
    {"animation": "Attack_Heavy", "hit_from": 0.38, "hit_to": 0.54, "damage_multiplier": 1.0},
    # (2026-12-04: the raised cut down across the body, and the leap into a chop - STRIKE lines)
    {"animation": "Attack_Heavy_2", "hit_from": 0.38, "hit_to": 0.5, "damage_multiplier": 1.0},
    {"animation": "Attack_Running", "hit_from": 0.36, "hit_to": 0.54, "damage_multiplier": 1.2},
    # the finisher: a thrust through the staggered foe (anim_polish: strike frames 18-24 of 91, retimed to 73)
    {"animation": "Riposte", "hit_from": 0.28, "hit_to": 0.45, "damage_multiplier": 1.0},
    # the deathblow from stealth (plan item 27; keyed_moves.stealth_thrust, 1.9 s): a lunging thrust from 1.6 m behind
    # (stealth_stand_distance below), the point at his back at ~0.39 s and through him by 0.43; a sure blow, landed at
    # the window's middle (0.41 s - the stealth damage multiplier of Character Actions makes it deadly), borne down with
    # him as he dies and drawn back out by 1.37 s; not cut short by walking away before 0.82 (1.56 s), when he is down
    # and the blade held clear of him (a cross-fade to walking earlier swept it up over him)
    {"animation": "Attack_Stealth", "hit_from": 0.19, "hit_to": 0.24, "damage_multiplier": 1.0, "cancel_from": 0.82},
    # Cuts from the saddle (keyed_moves.saddle_cut, 1.2 s): the blade sweeps out over the flank through a man standing
    # 1-2 m beside the horse from ~0.34 (out of the wind-up) until it passes ahead of the knee (~0.55)
    {"animation": "Ride_Attack_R", "hit_from": 0.34, "hit_to": 0.54, "damage_multiplier": 1.0},
    {"animation": "Ride_Attack_L", "hit_from": 0.34, "hit_to": 0.56, "damage_multiplier": 1.0},
    # The sword skill Sovereign's Arc (Z, a chain of three) and the change of form (T), keyed by hand (keyed_moves:
    # arc_rising, arc_cleave, arc_finisher, weapon_whirl; windows from the blade's fastest stretch, 2026-12-15)
    {"animation": "Skill_Arc_1", "hit_from": 0.31, "hit_to": 0.47, "damage_multiplier": 1.3, "cancel_from": 0.60, "strike_height": 1.3},
    {"animation": "Skill_Arc_2", "hit_from": 0.33, "hit_to": 0.48, "damage_multiplier": 1.4, "cancel_from": 0.62, "strike_height": 1.2},
    {"animation": "Skill_Arc_3", "hit_from": 0.33, "hit_to": 0.46, "damage_multiplier": 2.0, "cancel_from": 0.80, "strike_height": 1.1},
    {"animation": "Weapon_Transform", "hit_from": 0.30, "hit_to": 0.47, "damage_multiplier": 1.0, "cancel_from": 0.75, "strike_height": 1.3},
    # The skills the weapon drinks from the bosses (keyed_moves.grave_whirl, crownfall; 2026-12-16): the chain blade's
    # whirl hurts all through its one turn (the whip out level from the unwinding through the front to the hard stop),
    # the great sword's leap and slam as the blade comes down to the ground and the shockwave bursts round him
    # (Crownfall Shockwave; from 0.39 it hurt still in the air),
    # its leap not snapped back to the ground by a blow (armor)
    # (the whirl turns on the spot: any foe within 3 m of his front stops its step - the clip's 0.15 m and the lunge
    # alike; stepped round, the spin ended inside a knight 2 m away. The leap (1 m) lands short of a foe: it stops
    # 0.8 m before his body, about 1.4 m from him, where the blade comes down on him (min_distance, to back off a foe
    # closer than that, made the root shake 0.1 m to and fro each frame against a knight 1.4 m away). The blade drops from its
    # hang over the head at 0.415, fastest 0.42-0.45, on the ground at 0.45)
    # (the whirl's clip grew to 2.6 s for a slow reel at the end: its windows the same times as before, 66/78 of them)
    {"animation": "Skill_GraveWhirl", "hit_from": 0.27, "hit_to": 0.63, "damage_multiplier": 1.5, "cancel_from": 0.93, "strike_height": 1.1,
     "step_stops_short_of": 3.0},
    # The Chain Blade's own lashes (plan item 25; keyed_moves.chain_sweep, chain_backhand, chain_crack, chain_lash): the
    # chain's hitbox lies along the hilt's line out to 3.75 m, so each hurts while that line crosses the front at the
    # waist (the flat sweeps 0.37-0.48, the crack and the heavy lash from where the line comes down level ahead until
    # the hand has stopped); the chain hits for 26 against the sword's 34 (0.76 of it). Its whip reaches 4 m: the step
    # stops well short of a foe (any travel left shrinks to fit, ad07855)
    {"animation": "Chain_Light_1", "hit_from": 0.36, "hit_to": 0.50, "damage_multiplier": 1.0, "cancel_from": 0.70, "strike_height": 1.1,
     "step_stops_short_of": 1.5},
    {"animation": "Chain_Light_2", "hit_from": 0.35, "hit_to": 0.50, "damage_multiplier": 1.0, "cancel_from": 0.70, "strike_height": 1.1,
     "step_stops_short_of": 1.5},
    # (the crack reaches the foe about 0.13 s after the hand comes down - the second review of the chain blows)
    {"animation": "Chain_Light_3", "hit_from": 0.53, "hit_to": 0.64, "damage_multiplier": 1.1, "cancel_from": 0.74, "strike_height": 0.9,
     "step_stops_short_of": 1.5},
    {"animation": "Chain_Heavy", "hit_from": 0.50, "hit_to": 0.62, "damage_multiplier": 1.0, "cancel_from": 0.78, "strike_height": 1.1,
     "step_stops_short_of": 1.0},
    # (Crownfall hurts on the frame the blade meets the ground: the hit-stop then holds that frame, the burst in it)
    {"animation": "Skill_Crownfall", "hit_from": 0.45, "hit_to": 0.52, "damage_multiplier": 2.2, "cancel_from": 0.90, "strike_height": 0.6,
     "step_stops_short_of": 0.8,
     "armor_from": 0.22, "armor_to": 0.46},
    # (the stab from a hold, ClimbSystem: the 1.1 s clip's tip lands at 0.45 s, low before him, ~0.5-0.6 m over his feet
    # - the seals struck from a hold sit there, titan_layout.SEALS)
    {"animation": "Climb_Stab", "hit_from": 0.41, "hit_to": 0.59},
]
# (from the fist to the tip, WEAPON_HITBOX lines of characters_generator: the fists hold the grip's middle now)
KING_SWORD_HITBOX = {"local_offset": [0.0, 0.72, 0.0], "half_extents": [0.17, 0.72, 0.07]}
KNIGHT_SWORD_HITBOX = {"local_offset": [0.0, 0.49, 0.0], "half_extents": [0.12, 0.49, 0.05]}
COURT_SWORD_HITBOX = {"local_offset": [0.0, 0.51, 0.0], "half_extents": [0.12, 0.51, 0.05]}
STAFF_HITBOX = {"local_offset": [0.0, 0.54, 0.0], "half_extents": [0.16, 0.54, 0.09]}
# (the gods' cultist's own clips, 2026-11-27: sweeps strike at 0.52-0.71, the slam at 0.25-0.45)
CULTIST_WINDOWS = {"light_hit_from": 0.5, "light_hit_to": 0.72, "heavy_hit_from": 0.24, "heavy_hit_to": 0.46}
# (2026-12-04: the third blow the two-handed spell thrown forward, the slam an area spell)
# (2026-12-13: the first blow a palm thrust - the palm out at 0.38-0.58)
CULTIST_MOVES = [{"animation": "Attack_Light_1", "hit_from": 0.38, "hit_to": 0.58, "damage_multiplier": 1.0},
                 {"animation": "Attack_Light_2", "hit_from": 0.22, "hit_to": 0.46, "damage_multiplier": 1.0},
                 {"animation": "Attack_Light_3", "hit_from": 0.1, "hit_to": 0.24, "damage_multiplier": 1.1},
                 {"animation": "Attack_Heavy", "hit_from": 0.48, "hit_to": 0.63, "damage_multiplier": 1.0}]
# The hollow knight's sword cuts (the knight's, 2026-12-02: STRIKE 0.33-0.56, the heavy 0.46-0.80)
HOLLOW_WINDOWS = {"light_hit_from": 0.33, "light_hit_to": 0.56, "heavy_hit_from": 0.46, "heavy_hit_to": 0.8}
# (2026-12-04: Mesh2Motion's one-handed sword cuts and thrust, the third a lunging cut - STRIKE lines of
# characters_generator.py, narrowed to the cut seen in the frames: the measure caught the wind-up and the follow-through)
# (the cuts are played on into their recoveries: the cut is the first third of each clip)
# (2026-12-12: the light cut's sweep, brought round in front of the knight, flies at 0.12-0.21 - the old window
# 0.2-0.33 caught the blade already raised over the head, and the cut missed; its wind-up then slowed by 0.18 s, the
# sweep at 0.21-0.30. The backhand cut sweeps across his front at 0.11-0.21: its window 0.18-0.33 caught only the
# blade held out to his right after it, and it missed 8 times in 8)
HOLLOW_MOVES = [{"animation": "Attack_Light_1", "hit_from": 0.2, "hit_to": 0.32, "damage_multiplier": 1.0},
                {"animation": "Attack_Light_2", "hit_from": 0.11, "hit_to": 0.23, "damage_multiplier": 1.0},
                {"animation": "Attack_Light_3", "hit_from": 0.25, "hit_to": 0.5, "damage_multiplier": 1.1},
                {"animation": "Attack_Heavy", "hit_from": 0.22, "hit_to": 0.36, "damage_multiplier": 1.0}]

IDENTITY = [1.0, 0.0, 0.0, 0.0]


def transform(position, yaw=0.0, scale=1.0):
    half = math.radians(yaw) * 0.5
    size = list(scale) if isinstance(scale, (list, tuple)) else [scale] * 3
    return {"position": list(position), "rotation": [0.0, yaw, 0.0],
            "rotation_quaternion": [math.cos(half), 0.0, math.sin(half), 0.0], "scale": size}


def named(name, position=(0.0, 0.0, 0.0), yaw=0.0, scale=1.0, **components):
    entity = {"tag": {"name": name}, "transform": transform(position, yaw, scale)}
    entity.update(components)
    return entity


def collider(half, offset=None, trigger=False):
    return {"half_extents": list(half), "is_trigger": trigger, "layer": 1,
            "local_offset": list(offset if offset is not None else (0.0, half[1], 0.0)), "show_gizmos": False}


class SceneBuilder:
    def __init__(self, source):
        self.source = source
        self.entities = []

    def find_source(self, name):
        return next(i for i, e in enumerate(self.source) if e["tag"]["name"] == name)

    def source_children(self, index):
        return [i for i, e in enumerate(self.source) if e.get("parent", {}).get("index") == index]

    def add(self, entity, parent=None, bone=None):
        if parent is not None:
            entity["parent"] = {"index": parent, "bone_name": bone or ""}
        self.entities.append(entity)
        return len(self.entities) - 1

    def copy_tree(self, index, parent=None, skip=()):
        entity = copy.deepcopy(self.source[index])
        if parent is None:
            entity.pop("parent", None)
        else:
            entity["parent"]["index"] = parent
        self.entities.append(entity)
        new = len(self.entities) - 1
        for child in self.source_children(index):
            if self.source[child]["tag"]["name"] not in skip:
                self.copy_tree(child, new, skip)
        return new

    def copy_named(self, name, parent=None, skip=()):
        return self.copy_tree(self.find_source(name), parent, skip)

    def get(self, index):
        return self.entities[index]


# ========== Pieces of the level ==========

# The plains' scattered dressing kept out of the sunken monastery, its stair and forecourt (a ruined arch, a chain of the
# gods, boulders and roots stood in its nave; skipped where they fall, so every other one keeps its place)
MONASTERY_CLUTTER = ("Ruined Arch", "Chain of the Gods", "Dead Tree", "Namaqualand", "Tree Stump", "Root", "Dead Trunk",
                     "Branches", "Rock", "Boulder", "Rocks Moss")


def near_monastery(x, z):
    u, v = terrain_map.monastery_local(x, z)
    return terrain_map.monastery_distance(x, z) < 3.0 or (abs(u) < 8.0 and -11.0 < v < 0.0)


def piece(builder, name, model, position, yaw=0.0, half=None, offset=None, scale=1.0, blocks_camera=True):
    if name.startswith(MONASTERY_CLUTTER) and near_monastery(position[0], position[2]):
        return None
    entity = named(name, position, yaw, scale, model={"is_visible": True, "model_name": model})
    if half:
        entity["box_collider"] = collider(half, offset)
        # (thin or low things the camera looks past: in the crypt every column, brazier and the dais behind the
        # player pulled the camera in at once and let it slide out - the user, 2026-12-04: by the throne and the court
        # "the camera glitches and changes quickly and strangely")
        if not blocks_camera:
            entity["box_collider"]["blocks_camera"] = False
    return builder.add(entity)


def wall_line(builder, start, end, model="kit_wall", height=3.0, name="Wall"):
    """4 m wall pieces from 'start' to 'end' (x, z), turned along the line"""
    (x0, z0), (x1, z1) = start, end
    length = math.hypot(x1 - x0, z1 - z0)
    count = max(1, round(length / 4.0))
    yaw = math.degrees(math.atan2(x1 - x0, z1 - z0)) - 90.0
    for i in range(count):
        t = (i + 0.5) / count
        piece(builder, name, model, (x0 + (x1 - x0) * t, 0.0, z0 + (z1 - z0) * t), yaw, (2.0, height, 0.5))


def floor_slabs(builder, x_from, x_to, z_from, z_to):
    x = x_from + 4.0
    while x < x_to:
        z = z_from + 4.0
        while z < z_to:
            piece(builder, "Floor Slab", "kit_floor", (x, 0.0, z))
            z += 8.0
        x += 8.0


def invisible_wall(builder, center, half):
    builder.add(named("Border", center, box_collider=collider(half, (0.0, 0.0, 0.0))))


def brazier(builder, position):
    piece(builder, "Brazier", "arena_brazier", position, half=(0.4, 0.85, 0.4))
    fire = copy.deepcopy(builder.source[builder.find_source("Arena Fire")])
    fire["transform"] = transform((position[0], 1.6, position[2]))
    builder.add(fire)


def violet_flame(builder, position, name="Violet Flame"):
    """The dead king's cold fire: a violet brazier flame with its light"""
    builder.add(named(name, (position[0], 1.6, position[2]), particle_emitter={
        "is_emitting": True, "particles_per_second": 60.0, "lifetime_seconds": 0.8, "spawn_half_extents": [0.2, 0.05, 0.2],
        "velocity": [0.0, 1.4, 0.0], "velocity_randomness": 0.3, "gravity": [0.0, 0.9, 0.0], "start_size": 0.34,
        "end_size": 0.04, "start_color": [0.75, 0.4, 1.0], "end_color": [0.15, 0.02, 0.3], "intensity": 1.8, "max_particles": 120}))
    builder.add(named(name + " Light", (position[0], 2.0, position[2]), point_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.09, "attenuation_quadratic": 0.032},
        "color": {"ambient": [0.02, 0.01, 0.03], "diffuse": [0.62, 0.35, 1.0], "specular": [0.5, 0.3, 0.8]}}))
    piece(builder, "Brazier", "arena_brazier", position, half=(0.4, 0.85, 0.4), blocks_camera=False)


def add_sky_and_camera(builder):
    moon = builder.copy_named("Moonlight")
    builder.get(moon)["environment"].update(ENVIRONMENT)
    builder.get(moon)["directional_light"].update(MOONLIGHT)
    camera = builder.copy_named("Camera")
    # far enough for the chained titan on the horizon (scenery fades with the fog anyway)
    builder.get(camera)["camera"]["far_plane"] = 420.0
    # A little over the right shoulder, and when locked on the enemy is seen beside the king, not behind his back
    # (26 degrees after the visual review R2: at 18 the king still stood over a near boss - the Drowned Abbot - in a duel)
    builder.get(camera)["follow_camera"].update({"shoulder_offset": 0.45, "lock_on_side_degrees": 26.0})
    # (behind the king, who faces the throne: the follow camera starts behind the player anyway)
    builder.get(camera)["transform"] = transform((PLAYER_START[0], 2.4, PLAYER_START[2] - 4.5), 180.0)
    builder.get(camera)["follow_camera"].update({"distance": 5.2, "pivot_height": 1.75})


def add_effects(builder):
    for name in ("Lost Souls", "Hit Sparks", "Hit Embers", "Hit Blood", "Bone Dust", "Spell Charge", "Fireball Trail",
                 "Fireball Burst", "Pillar Warning", "Pillar Burst", "Cultist Fireball", "Cultist Fire Pillar",
                 "Shockwave Burst"):
        try:
            builder.copy_named(name)
        except StopIteration:
            pass
    # The lost ash waits where the king fell: grey-violet specks instead of green souls
    lost = next(e for e in builder.entities if e["tag"]["name"] == "Lost Souls")
    lost["particle_emitter"].update({"start_color": [0.75, 0.6, 1.0], "end_color": [0.12, 0.08, 0.2]})
    # Posture breaking and the finisher: a ring of white-gold sparks, a burst of the king's violet fire
    builder.add(named("Posture Break", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.5, "spawn_half_extents": [0.2, 0.3, 0.2],
        "velocity": [0.0, 0.5, 0.0], "velocity_randomness": 4.0, "gravity": [0.0, -2.0, 0.0], "start_size": 0.16,
        "end_size": 0.02, "start_color": [1.0, 0.95, 0.75], "end_color": [1.0, 0.5, 0.1], "intensity": 3.5, "max_particles": 400}))
    builder.add(named("Finisher Burst", (0.0, -100.0, 0.0), particle_emitter={
        # (a spray of small violet sparks and dark embers falling: big soft blobs hid the blow itself)
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.65, "spawn_half_extents": [0.15, 0.3, 0.15],
        "velocity": [0.0, 1.0, 0.0], "velocity_randomness": 7.0, "gravity": [0.0, -4.0, 0.0], "start_size": 0.09,
        "end_size": 0.01, "start_color": [0.85, 0.5, 1.0], "end_color": [0.35, 0.02, 0.08], "intensity": 2.4, "max_particles": 600}))
    # The wrist chain as it flies (wrist_chain_generator.py): stretched by the engine from the king's left hand to the foe
    builder.add(named("Wrist Chain", (0.0, -100.0, 0.0),
                      model={"is_visible": False, "model_name": "wrist_chain", "emissive_strength": 2.5}))
    # The wrath set loose: a column of violet fire bursting up and out around the king
    builder.add(named("Wrath Burst", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.9, "spawn_half_extents": [0.35, 0.9, 0.35],
        "velocity": [0.0, 3.0, 0.0], "velocity_randomness": 3.5, "gravity": [0.0, 2.0, 0.0], "start_size": 0.22,
        "end_size": 0.02, "start_color": [0.8, 0.45, 1.0], "end_color": [0.25, 0.02, 0.4], "intensity": 3.0, "max_particles": 300}))
    builder.add(named("Perilous Glint", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.45, "spawn_half_extents": [0.05, 0.05, 0.05],
        "velocity": [0.0, 0.0, 0.0], "velocity_randomness": 2.5, "gravity": [0.0, 0.0, 0.0], "start_size": 0.5,
        "end_size": 0.05, "start_color": [1.0, 0.12, 0.05], "end_color": [0.4, 0.0, 0.0], "intensity": 4.0, "max_particles": 200}))
    # Ash falling over the plains (around the middle of the map)
    builder.add(named("Falling Ash", (0.0, 8.0, -50.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 60.0, "lifetime_seconds": 14.0, "spawn_half_extents": [60.0, 6.0, 70.0],
        "velocity": [0.4, -0.5, 0.0], "velocity_randomness": 0.3, "gravity": [0.0, 0.0, 0.0], "start_size": 0.05,
        "end_size": 0.03, "start_color": [0.55, 0.5, 0.55], "end_color": [0.2, 0.18, 0.2], "intensity": 0.8, "max_particles": 900}))


# ========== The player: the dead king ==========

def add_player(builder):
    player = builder.copy_named("Player", skip=("Sword", "Shield"))
    entity = builder.get(player)
    entity["model"]["model_name"] = "grave_king"
    entity["model"]["emissive_strength"] = 1.6
    entity["transform"] = transform(PLAYER_START, 180.0)
    # Out of the level (every floor is at y >= 0): the king dies and his ash lies where he last stood (the QA, 2026-12-14)
    entity.setdefault("respawn", {})["fall_death_height"] = FALL_DEATH_HEIGHT
    actions = entity["character_actions"]
    actions.update({"attack_moves": KING_MOVES, "running_attack_animation": "Attack_Running",
                    "heavy_attack_2_animation": "Attack_Heavy_2", "attack_speed": 1.05,
                    "heavy_damage_multiplier": 1.7, "riposte_damage_multiplier": 3.0, "parry_from": 0.0, "parry_to": 0.35,
                    # the deflect: the block raised just before a blow turns it away (Sekiro's main defence)
                    "deflect_seconds": 0.22, "riposte_animation": "Riposte",
                    # stealth (plan item 27): an unaware foe within 1.8 m before him dies to a thrust in the back
                    "stealth_attack_animation": "Attack_Stealth",
                    # (its thrust is keyed for 1.6 m behind the foe: the 1.45 m blade held ready nearer rests in him)
                    "stealth_stand_distance": 1.6,
                    "swing_effect": "", "heavy_swing_effect": "",
                    # (the second review of his clips: a 3.4 m roll at a foe 3.5 m away ended inside him - the hand-keyed
                    # shoulder roll carries him ~2.6 m)
                    "roll_speed": 4.2,
                    # (the review of the roll in play: with W held the walk cut the roll at 0.77 s and the hips popped
                    # 0.2 m in a frame - he is back on his feet only at 0.9)
                    "dodge_cancel_from": 0.9,
                    # (the review of the enemies' round 6: thrown by the golem's shockwave he slid back in his flinch -
                    # his own throw, stumbling back on his feet, 1.2 s; the slide's dust and its guard against a
                    # second blow over its first 0.55 s)
                    "knockback_animation": "Knockback", "knockback_seconds": 0.55})
    # (the clips' strides, measure_strides.py: walk 1.36, run 4.20 m/s; the moves only a little faster, so the clips play
    # at ~1.2x - at 0.95 the walk ran at the engine's 1.6x cap, a hurried shuffle with sliding feet)
    # (2026-12-12: the walks re-strided - keyed_moves.restride - longer, even steps: walk 1.70, back 1.62, aside 1.62 /
    # 1.79 m/s; the walk at 1.9 m/s plays at ~1.1x, no longer a skip)
    entity["character_animation"].update({"walk_animation_speed": 1.70, "run_animation_speed": 4.2})
    # Crouched (Left Ctrl, plan item 27): Mixamo's sneaking crouch and crouched walk, stood flat on his feet and
    # re-strided to ~0.7 m steps (characters_generator); the walk's stride 1.21 m/s, played at ~0.9x at his 1.1 m/s
    entity["character_animation"].update({"crouch_idle_animation": "Crouch_Idle", "crouch_walk_animation": "Crouch_Walk",
                                          "crouch_walk_animation_speed": 1.21})
    # (the user, 2026-12-04: since the walk was slowed to 1.55 and the turn to 720 degrees/s he "moves differently" -
    # back nearer to how it was: walk 1.9 (the clip at 1.4x, under the engine's 1.6x cap), run 5.0, turn 1000)
    entity["character_controller"].update({"walk_speed": 1.9, "run_speed": 5.0, "turn_speed": 1000.0, "crouch_speed": 1.1})
    # The cape and the loincloth swing on their own bones (characters_generator: cloth_bones), kept off the legs
    entity.setdefault("animator", {}).update({
        "spring_bones": "Cape_,Loin_", "spring_stiffness": 0.6, "spring_stiffness_falloff": 0.71, "spring_damping": 0.35,
        "spring_gravity": 6.0, "spring_wind_response": 2.0,
        "spring_colliders": "Hips>Thigh_L,Hips>Thigh_R,Thigh_L>Shin_L,Shin_L>Foot_L,Thigh_R>Shin_R,Shin_R>Foot_R",
        "spring_collider_radius": 0.17, "spring_most_turn": 80.0,
        # (the second review of his clips, 2026-12-05: at stiffness 0.2 the cape lay flat out behind him through the
        # light cuts - held near the animation as the knights' capes are: each bone within 28 degrees of it, 8 more
        # down the chain, its end never faster than 10 m/s, 60% of the way to hanging straight down)
        "spring_swing": 28.0, "spring_swing_step": 8.0, "spring_max_speed": 10.0, "spring_plane_node": "Hips",
        "spring_hang": 0.2})
    entity["healing_flask"].update({"display_name": "Grave Draught", "hidden_while_drinking": "", "max_charges": 4,
                                    "heal_amount": 70.0})
    entity["currency"].update({"display_name": "Ash", "retrieve_prompt": "Gather your ash"})
    entity["level_up"].update({"health_attribute": "Vigor", "stamina_attribute": "Endurance", "damage_attribute": "Wrath"})
    # Grave Crown's own HUD (Tools/ui_generator.py): thin iron bars, the crown medallion of the wrath, quick slots
    entity["player_hud"].update({"death_message": "YOU FELL AGAIN", "style": "@game/UI/GraveCrownPixel/hud_style.json",
                                 "pixels_per_health_point": 2.0, "pixels_per_stamina_point": 2.2})
    entity["health"]["max_health"] = 140.0
    entity["health"]["hit_effect"] = "Hit Embers"
    # The rally (Bloodborne): the health a blow took can be won back by striking back within 3 seconds
    entity["health"].update({"rally_window_seconds": 3.0, "rally_per_damage": 0.5})
    entity["stamina"].update({"max_stamina": 110.0, "light_attack_cost": 18.0, "heavy_attack_cost": 32.0})
    entity["box_collider"]["half_extents"] = [0.34, 1.0, 0.34]
    entity["box_collider"]["local_offset"] = [0.0, 1.0, 0.0]
    entity["lock_on"]["max_distance"] = 26.0
    entity["inventory"] = {}
    # The bestiary: the first lock on to each kind of enemy tells its name and one thing worth knowing
    entity["script"] = [{"script_path": "@game/Scripts/bestiary.lua"}]
    # The court called to his side (G): two knights for fifty seconds, once between rests at a bonfire
    # (the QA, 2026-12-14: in 50 s the two knights cleared a camp alone while the king stood by: now a short help)
    entity["summon"] = {"allies": "Court Knight Ally, Court Knight Ally", "max_charges": 1, "lifetime_seconds": 25.0,
                        "summon_effect": "Wrath Burst", "called_text": "Your court answers"}
    # The king's wrath (God of War's rage): it fills as he fights, V sets it loose - eight seconds of violet fire, harder
    # blows that break guards faster
    entity["wrath"] = {"max_wrath": 100.0, "from_damage_dealt": 0.45, "from_damage_taken": 0.3, "from_deflects": 9.0,
                       "duration_seconds": 8.0, "damage_multiplier": 1.4, "posture_multiplier": 1.6,
                       "glow_color": [0.72, 0.3, 1.0], "release_effect": "Wrath Burst"}
    # The chain on his wrist (the concept: "pull enemies in"): C hooks the foe he looks at within 12 m - a man or a beast
    # is dragged to his blade, reeling; a giant or a boss (300 kg and up) pulls the king to him instead. The cast is a lash
    # of the left arm on his upper body (Tether_Throw); pulled to a giant he is yanked off his feet along the chain and
    # lands in a crouched guard (Tether_Zip, the whole body)
    entity["tether"] = {"reach": 12.0, "flight_seconds": 0.16, "release_seconds": 0.2, "turn_degrees_per_second": 660.0,
                        "pull_land_at": 0.58, "pull_delay_seconds": 0.07, "heavy_stop_distance": 2.7,
                        "pulled_animation": "Tether_Pulled", "pulled_land_at": 0.6, "pull_speed": 15.0, "stop_distance": 2.2,
                        "max_pull_seconds": 1.2, "heavy_mass": 250.0, "posture_damage": 18.0, "stamina_cost": 18.0,
                        "cooldown_seconds": 2.5, "throw_animation": "Tether_Throw", "pull_animation": "Tether_Zip",
                        "hand_bone": "Hand_L", "chain_entity": "Wrist Chain", "hook_effect": "Wrath Burst"}
    # A king's guard holds a long time, but a reckless one breaks: blocks wear his posture, a broken guard is a
    # quarter of his life to a finisher
    entity["posture"] = {"max_posture": 120.0, "from_hits": 0.4, "from_blocks": 0.7, "from_being_parried": 30.0,
                         "recover_per_second": 20.0, "recover_delay_seconds": 1.0, "low_health_recover_factor": 0.6,
                         "broken_seconds": 1.4, "finisher_damage": 0.25, "finisher_slow_motion": 0.0,
                         "finisher_slow_seconds": 0.0, "break_effect": "Posture Break", "finisher_effect": "Hit Blood"}
    # The great sword: no shield - his guard is the blade across (an unseen shield on the left fist takes the blows)
    sword = named("Grave Greatsword", model={"is_visible": True, "model_name": "grave_greatsword"})
    sword["hitbox"] = dict(KING_SWORD_HITBOX, damage=34.0, poise_damage=30.0, layer=PLAYER_HITBOX_LAYER,
                           show_gizmos=False, hit_stop_seconds=0.09, camera_shake=0.25)
    # A thin violet streak along the edge only (from the middle of the blade out): the whole length of a great sword
    # left a pale sheet over half the screen in the wide cleaves
    sword["weapon_trail"] = {"base_offset": [0.0, 0.85, 0.0], "tip_offset": [0.0, 1.42, 0.0], "color": [0.5, 0.22, 0.9],
                             "intensity": 0.75, "lifetime_seconds": 0.1, "only_while_striking": True}
    builder.add(sword, parent=player, bone="Weapon_R")
    builder.add(named("Blade Guard", shield={"damage_through": 0.15, "guard_angle_degrees": 120.0, "stamina_per_damage": 1.2,
                                             "block_effect": "Hit Sparks"}), parent=player, bone="Hand_L")
    return player


def add_beacons(builder):
    """A signature light over each place to go, seen across the plains through the haze (visual review 2026-12-15 #7:
    the eye had nowhere to go): the monastery's bell tower burns pale teal, the Chain Warden's arena glows ember orange
    under its chains. A glow (not fogged away) and a light on what is around it
    Visual review R2 #7: at 105-140 m the haze hid the arena's glow (the fog left a ten-thousandth of it) and the
    monastery's round glow read as a moon. Now each is a column of light rising from it, faded by the haze only a little
    (glow_sprite height, fog_amount) - the arena's a tall ember pillar over the plains, the monastery's a short teal
    flame on its bell tower, burning (a fire of specks) rather than a disc
    The independent beacon review (before / after, 3 -> 6 each): the arena's fire floated in the sky as a comet at 14 m
    - now it burns in the court, low behind its walls, the column rising out of it 58 m (it ended flat at 80), dimmer,
    its core warm; the monastery's column a third shorter and paler (it read as an antenna), its flame bigger"""
    for name, position, color, size, glow, light, column, column_width, column_height, column_glow, flame in (
            ("Beacon Monastery Bell", (-28.0, 13.0, -8.0), [0.7, 1.0, 0.9], 0.9, 1.6, [0.25, 0.6, 0.55],
             [0.72, 0.95, 0.88], 0.8, 11.0, 2.0, 1.1),
            ("Beacon Arena", (0.0, 3.0, -146.0), [1.0, 0.55, 0.2], 4.0, 2.0, [0.9, 0.4, 0.12],
             [1.0, 0.5, 0.16], 2.6, 58.0, 1.4, 1.4)):
        builder.add(named(name, position, glow_sprite={"is_visible": True, "color": color, "size": size,
                                                       "intensity": glow, "fog_amount": 0.35}))
        builder.add(named(name + " Column", (position[0], position[1] - 1.0, position[2]), glow_sprite={
            "is_visible": True, "color": column, "size": column_width, "intensity": column_glow, "height": column_height,
            "fog_amount": 0.08}))
        builder.add(named(name + " Fire", position, particle_emitter={
            "is_emitting": True, "particles_per_second": 40.0, "lifetime_seconds": 1.1,
            "spawn_half_extents": [max(size * 0.15, 0.3), 0.1, max(size * 0.15, 0.3)], "velocity": [0.0, 2.2, 0.0],
            "velocity_randomness": 0.35, "gravity": [0.0, 1.2, 0.0], "start_size": flame, "end_size": flame * 0.15,
            "start_color": [min(1.0, c * 1.1) for c in color], "end_color": [c * 0.25 for c in color],
            "intensity": 2.0, "style": 1, "max_particles": 90}))
        builder.add(named(name + " Light", position, point_light={
            "flicker": 0.25,
            "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.06, "attenuation_quadratic": 0.012},
            "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": light, "specular": [c * 0.5 for c in light]}}))


def add_eye_flames(builder):
    """A flame burning out of each of the king's eyes in his great moments (the wrath, a sword skill, a riposte - the
    user, 2026-12-15: the look of a flame in the eye, not all the time; eye_flame.lua). Violet as his eyes and cracks:
    a white-violet core streaming back into dark violet; the specks stay where they were born, so it trails as he moves"""
    player = next(i for i, e in enumerate(builder.entities) if e["tag"]["name"] == "Player")
    for side, x in (("L", -0.032), ("R", 0.032)):
        builder.add(named("King Eye Flame " + side, (x, 0.113, -0.138), particle_emitter={
            "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.34,
            "spawn_half_extents": [0.004, 0.004, 0.004], "velocity": [0.0, 0.35, 0.0], "velocity_randomness": 0.08,
            "gravity": [0.0, 0.7, 0.0], "start_size": 0.04, "end_size": 0.006, "size_randomness": 0.3,
            "start_color": [0.85, 0.7, 1.0], "has_middle_color": True, "middle_color": [0.62, 0.22, 1.0],
            "end_color": [0.18, 0.02, 0.32], "intensity": 1.7, "style": 1, "drag": 1.5, "max_particles": 80},
            script=[{"script_path": "@game/Scripts/eye_flame.lua"}]), parent=player, bone="Head")


def add_crows(builder):
    """Crows pecking on the plains that burst up when the king comes near, circle and land when it is quiet
    (VISUAL_ALIVE_STUDY #2; crow_generator.py). Each flock sits over 14 m from any enemy (enemies startle them too)"""
    for name, position, count, seed in (("Crows Crypt Road", (-4.0, 0.0, -8.0), 7, 11),
                                        ("Crows Cart", (18.0, 0.0, -66.0), 9, 12),
                                        ("Crows Titan Skull", (-37.0, 0.0, -67.0), 12, 13),
                                        ("Crows South Cart", (-10.0, 0.0, -101.0), 8, 14)):
        builder.add(named(name, position, flock={
            "model_name": "crow", "count": count, "area_radius": 2.6, "size": 1.0, "tint": [1.0, 1.0, 1.0],
            "wing_root": 0.045, "flee_distance": 5.5, "alarm_distance": 11.0, "fly_speed": 7.5, "circle_height": 10.0,
            "circle_radius": 8.0, "return_seconds": 14.0, "seed": seed}))


def add_rats(builder):
    """Rats along the crypt's walls and in the monastery that dart for their holes when the king comes near and creep
    back out once it is quiet (VISUAL_ALIVE_STUDY #17; rat_generator.py; Flock as a creature of the ground)"""
    for name, position, count, seed in (("Crypt Rats East", (6.0, FLOOR_LIFT, 30.0), 4, 21),
                                        ("Crypt Rats West", (-9.0, FLOOR_LIFT, 8.0), 3, 22),
                                        ("Monastery Rats", mon_at(6.0, 4.0, 0.0), 4, 23)):
        builder.add(named(name, position, flock={
            "model_name": "rat", "count": count, "area_radius": 1.2, "size": 1.3, "tint": [1.0, 1.0, 1.0],
            "wing_root": 5.0, "flee_distance": 3.5, "alarm_distance": 7.0, "fly_speed": 3.4, "circle_height": 0.0,
            "circle_radius": 0.0, "return_seconds": 9.0, "seed": seed, "is_ground": True, "hide_seconds": 1.0}))


def add_banner_sway(builder):
    """The standards on the roads wave in the wind (their cloth hangs from the crossbar at 3.75 m down to 1.1 m)"""
    for entity in builder.entities:
        model = entity.get("model")
        if model and model.get("model_name") == "gc_banner":
            model.update({"wind_sway": 0.08, "sway_top": 3.75, "sway_length": 2.7})
        # The sound of the wind swells with its gusts and is muffled in the crypt (VISUAL_ALIVE_STUDY #23)
        sound = entity.get("audio_source", {}).get("sound", "")
        if sound.endswith("wind.ogg"):
            entity["audio_source"]["wind_volume"] = 0.6


def add_resting_knights(builder):
    """Some of the hollow knights are busy before the fight (VISUAL_ALIVE_STUDY #11): kneeling in a long vigil until
    the king comes near (half their sight), then up on their feet and at him"""
    for entity in builder.entities:
        if entity["tag"]["name"] in ("Hollow Knight 2", "Hollow Knight 3", "Monastery Knight"):
            entity["enemy"].update({"starts_resting": True, "rest_sight_factor": 0.5})


def add_blood_and_water(builder):
    """What the fights leave behind (VISUAL_ALIVE_STUDY #3, #4) and the flooded rooms splashing (#13): the blood of the
    bleeding enemies (Hit Blood) on the ground - a splash along each blow, a pool where they fall - and on the king, who
    bleeds embers himself (his Hit Embers) but is splashed by what he cuts down close; washed off at a grave. Each step
    in the monastery's water throws up drops and leaves a ring"""
    builder.add(named("Blood Marks", (0.0, -100.0, 0.0), ground_marks={
        "color": [0.17, 0.025, 0.03], "inner_color": [0.09, 0.012, 0.018], "size": 0.8, "size_randomness": 0.35,
        "stretch": 1.6, "throw_distance": 0.9, "pool_size": 1.8, "lifetime_seconds": 90.0, "fade_seconds": 10.0,
        "max_marks": 128}))
    for entity in builder.entities:
        health = entity.get("health")
        if health and health.get("hit_effect") == "Hit Blood":
            health["hit_mark"] = "Blood Marks"
        if health and entity["tag"]["name"] == "Player":
            health.update({"stain_color": [0.2, 0.025, 0.03], "stain_per_blow": 0.03, "stain_per_kill": 0.1, "stain_max": 0.8})
    # Footprints of everyone walking the soft ground (the terrain: not the crypt's or the monastery's floors): dark
    # pressed earth, gone in half a minute
    builder.add(named("Footprints", (0.0, -100.0, 0.0), ground_marks={
        "color": [0.2, 0.19, 0.17], "inner_color": [0.13, 0.125, 0.115], "footprint_size": 0.34,
        "lifetime_seconds": 30.0, "fade_seconds": 8.0, "max_marks": 400}))
    for entity in builder.entities:
        sounds = entity.get("character_sounds")
        if sounds and entity["tag"]["name"] in ("Player", "Court Knight Ally") or (sounds and "Knight" in entity["tag"]["name"]):
            sounds["footprint_mark"] = "Footprints"
    # The king's blade mows the grass it sweeps low through: straw bits flung up, the stubble grows back in a minute
    builder.add(named("Grass Cuttings", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.9, "spawn_half_extents": [0.35, 0.1, 0.35],
        "velocity": [0.0, 1.8, 0.0], "velocity_randomness": 1.6, "gravity": [0.0, -3.5, 0.0], "start_size": 0.09,
        "end_size": 0.06, "start_color": [0.66, 0.58, 0.38], "end_color": [0.38, 0.32, 0.2], "intensity": 0.6,
        "max_particles": 400, "burst_amount": 26}))
    for entity in builder.entities:
        if "foliage" in entity:
            entity["foliage"].update({"cut_effect": "Grass Cuttings", "cut_height": 0.3, "regrow_seconds": 60.0})
    # Dust kicked up by heavy movement (a roll, a landing, a giant's step): a low ring of grey-brown smoke that hangs and
    # settles slowly
    builder.add(named("Kicked Dust", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 1.6, "spawn_half_extents": [0.3, 0.05, 0.3],
        "velocity": [0.0, 0.35, 0.0], "velocity_randomness": 0.9, "gravity": [0.0, -0.15, 0.0], "start_size": 0.22,
        "end_size": 0.7, "start_color": [0.66, 0.6, 0.52], "end_color": [0.4, 0.37, 0.33], "intensity": 0.9,
        "max_particles": 300, "style": 2, "burst_amount": 14}))
    # The wind carries the smoke, the embers and the flames of every fire burning on its own (not the bursts of blows)
    for entity in builder.entities:
        emitter = entity.get("particle_emitter")
        if emitter and emitter.get("is_emitting"):
            emitter["wind_response"] = {1: 0.35, 2: 0.8}.get(emitter.get("style", 0), 0.55)
    for entity in builder.entities:
        if entity.get("character_sounds") and "Wolf" not in entity["tag"]["name"]:
            entity["character_sounds"]["dust_effect"] = "Kicked Dust"
    # The horses' hooves on the soft ground (their front legs' feet: the hind ones step near them)
    builder.add(named("Hoof Prints", (0.0, -100.0, 0.0), ground_marks={
        "color": [0.2, 0.19, 0.17], "inner_color": [0.12, 0.115, 0.105], "footprint_size": 0.2, "is_hoof": True,
        "lifetime_seconds": 30.0, "fade_seconds": 8.0, "max_marks": 300}))
    for entity in builder.entities:
        if entity["tag"]["name"] in ("Black Horse", "Skeleton Steed"):
            entity.setdefault("character_sounds", {}).update({
                "left_foot_bone": "front_leg_foot_l", "right_foot_bone": "front_leg_foot_r", "footstep_meters": 1.6,
                "footprint_mark": "Hoof Prints", "dust_effect": "Kicked Dust"})
    # The air itself, around the camera (VISUAL_ALIVE_STUDY #10): seeds and pollen drifting with the wind in the open,
    # slow motes of dust under the hills in the crypt - single pale pixels in the near field, never still
    camera = next(i for i, e in enumerate(builder.entities) if e["tag"]["name"] == "Camera")
    builder.add(named("Air Seeds", (0.0, 0.0, -5.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 34.0, "lifetime_seconds": 4.5, "spawn_half_extents": [7.0, 3.0, 5.0],
        "velocity": [0.0, 0.05, 0.0], "velocity_randomness": 0.25, "gravity": [0.0, -0.02, 0.0], "start_size": 0.075,
        "end_size": 0.06, "start_color": [0.86, 0.8, 0.62], "end_color": [0.6, 0.55, 0.42], "intensity": 0.8,
        "max_particles": 160, "wind_response": 0.9, "shelter": 1}), parent=camera)
    builder.add(named("Air Dust", (0.0, 0.0, -4.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 16.0, "lifetime_seconds": 6.0, "spawn_half_extents": [6.0, 2.5, 4.5],
        "velocity": [0.0, 0.0, 0.0], "velocity_randomness": 0.08, "gravity": [0.0, -0.01, 0.0], "start_size": 0.065,
        "end_size": 0.06, "start_color": [0.75, 0.68, 0.55], "end_color": [0.45, 0.4, 0.34], "intensity": 0.6,
        "max_particles": 140, "shelter": 2}), parent=camera)
    # A step in the water: dark drops thrown up, and a pale ring spreading on the surface
    step = builder.add(named("Water Step", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.45, "spawn_half_extents": [0.12, 0.02, 0.12],
        "velocity": [0.0, 1.6, 0.0], "velocity_randomness": 1.1, "gravity": [0.0, -9.0, 0.0], "start_size": 0.06,
        "end_size": 0.03, "start_color": [0.45, 0.62, 0.6], "end_color": [0.12, 0.2, 0.2], "intensity": 0.9,
        "max_particles": 300, "burst_amount": 12}))
    # (an Effect Shape ring lies flat on the water; a particle ring faces the camera and stood up like a hoop)
    builder.add(named("Water Step Ring", (0.0, 0.0, 0.0), effect_shape={
        "kind": 0, "lifetime_seconds": 0.9, "start_radius": 0.12, "end_radius": 0.75, "thickness": 0.12,
        "core_color": [0.55, 0.72, 0.7], "edge_color": [0.12, 0.25, 0.25], "intensity": 0.6, "noise_scale": 2.0,
        "scroll_speed": 0.4, "dissolve": 0.5}), parent=step)
    for entity in builder.entities:
        if entity["tag"]["name"] == "Monastery Water":
            entity["water_area"] = {"half_width": 2.05, "half_length": 2.05, "depth": 1.2, "step_effect": "Water Step",
                                    "step_effect_count": 12, "step_sound": "", "step_volume": 0.8}


def add_weapon_forms(builder):
    """Plan item 25 (AIContext/autonomy/DESIGN_WEAPON_FORMS.md): the king's great sword changes into the Chain Blade
    (T, unlocked by the Rider's Bone Shard the Skeleton Steed drops) and swings its skill Sovereign's Arc (Z, wrath)"""
    player = next(i for i, e in enumerate(builder.entities) if e["tag"]["name"] == "Player")
    # The Chain Blade: the great sword's hilt, its blade broken into seven shards on a chain (gc-3d-artist,
    # grave_chain_blade.gltf); whip bones swing on springs, hidden until it is the form
    # (no weapon trail: a trail runs straight out of the hilt, but the whip bends on its springs - the trail drew a violet
    # streak to the edge of the screen where no chain was, visual review R2 N5; its burning shards glow brighter instead)
    chain = named("Grave Chain Blade", model={"is_visible": False, "model_name": "grave_chain_blade",
                                              "emissive_strength": 2.2})
    chain["animator"] = {"current_animation_name": "Chain_Rest", "spring_bones": "Whip_", "spring_stiffness": 0.12,
                         "spring_stiffness_falloff": 0.9, "spring_damping": 0.08, "spring_gravity": 9.0,
                         "spring_most_turn": 60.0, "spring_swing": 35.0, "spring_swing_step": 10.0,
                         # (a bone's end moves at most this fast: at 30 m/s the 4 m whip's tip could not keep up with a
                         # throw and still pointed at the sky as the hilt came level - the review of the chain's lashes)
                         "spring_max_speed": 70.0,
                         # (it never goes through the king who swings it: his head, chest, hips and legs)
                         "spring_owner_colliders": "Head>Neck,Neck>Chest,Chest>Hips,Hips>Thigh_L,Hips>Thigh_R,Thigh_L>Shin_L,Thigh_R>Shin_R",
                         "spring_collider_radius": 0.2,
                         # (tested along each link, not only at its end: with the ends alone a link lay through his
                         # thigh in the sweep's follow-through - the review of the chain's lashes)
                         "spring_collider_width": 0.02}
    chain["hitbox"] = {"local_offset": [0.0, 1.9, 0.0], "half_extents": [0.2, 1.85, 0.2], "damage": 26.0,
                       "poise_damage": 20.0, "layer": PLAYER_HITBOX_LAYER, "show_gizmos": False, "is_enabled": False,
                       "hit_stop_seconds": 0.07, "camera_shake": 0.2}
    builder.add(chain, parent=player, bone="Weapon_R")
    builder.get(player)["weapon_forms"] = {
        "forms": [
            {"display_name": "Grave Greatsword", "weapon_entity": "Grave Greatsword",
             "description": "The blade he was buried with, heavy as the crown that bound him to the grave."},
            {"display_name": "Chain Blade", "weapon_entity": "Grave Chain Blade", "unlock_item": "rider_bone_shard",
             # its own lashes (keyed_moves.chain_sweep, chain_backhand, chain_crack, chain_lash)
             "light_attack_1_animation": "Chain_Light_1", "light_attack_2_animation": "Chain_Light_2",
             "light_attack_3_animation": "Chain_Light_3", "heavy_attack_animation": "Chain_Heavy",
             "description": "Fed the rider's bone, the greatsword breaks into burning shards on a chain that lash four "
                            "paces wide."}],
        "skills": [
            {"display_name": "Sovereign's Arc", "form": 0, "animations": ["Skill_Arc_1", "Skill_Arc_2", "Skill_Arc_3"],
             "description": "Three cuts no throne could stand against: rising, cleaving and falling like a sentence.",
             "wrath_cost": 30.0, "stamina_cost": 0.0, "trail_color": [1.0, 0.8, 0.45], "trail_intensity": 1.0,
             # (a thin gold edge: at 2.2 / 0.25 s it left an opaque sheet over half the screen)
             "trail_lifetime": 0.12},
            # (the chain has no trail: its shards glow brighter while it spins - weapon_skills.lua)
            {"display_name": "Grave Whirl", "form": 1, "animations": ["Skill_GraveWhirl"],
             "description": "The abbot's censer chain taught the shards to circle: one turn, and all around him falls.",
             "wrath_cost": 35.0, "stamina_cost": 0.0, "trail_color": [1.0, 0.72, 0.5], "trail_intensity": 1.0,
             "trail_lifetime": 0.12, "unlock_item": "drowned_censer_chain"},
            # (a violet edge with gold in it, a little longer: the slam's one stroke down)
            {"display_name": "Crownfall", "form": 0, "animations": ["Skill_Crownfall"],
             "description": "The warden's broken link remembers the weight of chains: he leaps, and brings the crown "
                            "down on the earth.",
             "wrath_cost": 45.0, "stamina_cost": 0.0, "trail_color": [0.85, 0.55, 1.0], "trail_intensity": 1.1,
             "trail_lifetime": 0.14, "unlock_item": "wardens_broken_link"}],
        "transform_animation": "Weapon_Transform", "transform_switch_at": 0.45,
        "not_enough_text": "Not enough wrath", "unlocked_form_text": "New weapon form [T]",
        "unlocked_skill_text": "New sword skill [Z]", "transform_effect": "Wrath Burst"}
    # The shard the rider's steed leaves when it falls (a template far below the world, copied where it falls)
    builder.add(named("Loot Rider's Bone Shard", (0.0, -100.0, 0.0), particle_emitter=wisp((0.0, -100.0, 0.0)), pickup={
        "item_id": "rider_bone_shard", "display_name": "Rider's Bone Shard", "prompt": "Pick up   [E]",
        "interact_distance": 1.8, "read_text": "", "voice_sound": "", "read_seconds": 0.0, "pickup_sound": ""}))
    steed = next(e for e in builder.entities if e["tag"]["name"] == "Skeleton Steed" and "health" in e)
    steed["loot_drop"] = {"pickup_template": "Loot Rider's Bone Shard", "chance": 1.0, "only_once": True}
    # Crownfall's shockwave: a wide hitbox round the king (3.2 m each way), on only while the skill plays and hurting
    # only in its hit window - it throws foes back (weapon_skills.lua turns it on, bursts the wave as the blade meets the
    # ground, and makes the Chain Blade's shards glow in the Grave Whirl)
    builder.add(named("Crownfall Shockwave", hitbox={
        "local_offset": [0.0, 0.8, 0.0], "half_extents": [3.2, 0.8, 3.2], "damage": 34.0, "poise_damage": 60.0,
        "knockback": 1.4, "layer": PLAYER_HITBOX_LAYER, "show_gizmos": False, "is_enabled": False,
        "hit_stop_seconds": 0.12, "camera_shake": 0.45},
        script=[{"script_path": "@game/Scripts/weapon_skills.lua"}]), parent=player)
    # The materials of the two skills, left by the bosses who guard them (a template far below the world each, copied
    # where the boss falls by weapon_material_drop.lua: the engine's Loot Drop of each already leaves its book)
    for name, item, boss in (("Drowned Censer Chain", "drowned_censer_chain", "Drowned Abbot"),
                             ("Warden's Broken Link", "wardens_broken_link", "Chain Warden")):
        builder.add(named("Loot " + name, (0.0, -100.0, 0.0), particle_emitter=wisp((0.0, -100.0, 0.0)), pickup={
            "item_id": item, "display_name": name, "prompt": "Pick up   [E]", "interact_distance": 1.8, "read_text": "",
            "voice_sound": "", "read_seconds": 0.0, "pickup_sound": ""}))
        holder = next(e for e in builder.entities if e["tag"]["name"] == boss and "health" in e)
        holder["script"] = holder.get("script", []) + [{"script_path": "@game/Scripts/weapon_material_drop.lua"}]


# ========== Enemies ==========

def enemy_from(builder, source, name, model, position, yaw, display, health, reward, weapon=None):
    skip = {"Cleaver", "Staff", "Spear", "Bronze Shield", "Staff Fire Burst", "Executioner Cleaver", "Cleaver Slam Burst"}
    index = builder.copy_named(source, skip=skip)
    entity = builder.get(index)
    entity["tag"]["name"] = name
    entity["model"]["model_name"] = model
    entity["transform"] = transform(position, yaw)
    entity["enemy_health_bar"]["display_name"] = display
    entity["health"]["max_health"] = health
    entity["currency_reward"]["amount"] = reward
    if weapon:
        weapon_model, hitbox, damage, poise = weapon
        blade = named(name + " Weapon", model={"is_visible": True, "model_name": weapon_model})
        blade["hitbox"] = dict(hitbox, damage=damage, poise_damage=poise, layer=ENEMY_HITBOX_LAYER, show_gizmos=False,
                               hit_stop_seconds=0.07, camera_shake=0.25)
        builder.add(blade, parent=index, bone="Weapon_R")
    return index


def unseen_guard(builder, index, name):
    """A guard on the weapon hand (no shield model): what lets a swordsman block, as the king does (see 'guard_chance')"""
    builder.add(named(name + " Guard", shield={"damage_through": 0.0, "guard_angle_degrees": 110.0, "stamina_per_damage": 0.0,
                                               "block_effect": "Hit Sparks"}), parent=index, bone="Hand_L")


# A knight's cape swings on its own bones (characters_generator: cloth_bones), kept off the legs - as the king's
# (the user, 2026-12-05: the capes mixed with the armor - mostly the weights, see knight_cloth_bones; a little stiffer
# and heavier too, so the cape hangs behind the legs and does not fly out wide in a cut; stiff at the top, 0.3 at the hem)
KNIGHT_CAPE = {"spring_bones": "Cape_,Loin_", "spring_stiffness": 0.6, "spring_stiffness_falloff": 0.71,
               "spring_damping": 0.35, "spring_gravity": 6.0, "spring_wind_response": 2.0,
               "spring_colliders": "Hips>Thigh_L,Hips>Thigh_R,Thigh_L>Shin_L,Shin_L>Foot_L,Thigh_R>Shin_R,Shin_R>Foot_R",
               "spring_collider_radius": 0.16, "spring_most_turn": 80.0,
               # (the second review: in the light cut the hips turn 90-180 degrees in 0.2 s and the cape lagged without
               # a limit - wrapped round the kicked-back thigh, flew out like a board: each bone within 28 degrees of the
               # animation, 8 more down the chain, its end never faster than 10 m/s nor before the hips (at 5 m/s it lagged
               # behind the spin and leant aside); and its place 60% of the way to hanging straight down - on a body bent into
               # a lunge it stuck out behind like a board)
               "spring_swing": 28.0, "spring_swing_step": 8.0, "spring_max_speed": 10.0, "spring_plane_node": "Hips",
               "spring_hang": 0.6,
               # (the third review: in the run the kicked-back shin went through the cape - its one chain of bones runs
               # down the middle, the legs pass beside it: the colliders keep out a strip 0.22 m to each side of it)
               "spring_collider_width": 0.22,
               # (the fourth review: in the hollow knight's heavy blow the chest spins ~150 degrees from the hips, and
               # kept behind the hips the cape hung over the spun chest like an apron: the top bone keeps behind the
               # chest, the lower ones blend to the hips over two bones, and behind the chest alone when they part
               # more than 90 degrees; the lowest rows damped a little more by the falloff of stiffness)
               "spring_plane_node_top": "Chest", "spring_plane_blend_bones": 2.0}


def hollow_knight(builder, position, yaw, name="Hollow Knight"):
    index = enemy_from(builder, "Hollow Ghoul", name, "hollow_knight", position, yaw, "Hollow Knight of the Gods", 150.0, 120,
                       ("hollow_knight_sword", KNIGHT_SWORD_HITBOX, 22.0, 22.0))
    entity = builder.get(index)
    entity.setdefault("animator", {}).update(KNIGHT_CAPE)
    entity["character_actions"].update(HOLLOW_WINDOWS)
    entity["character_actions"]["attack_moves"] = HOLLOW_MOVES
    # (the knight's walk and run: strides 1.44 and 3.14 m/s, measure_strides.py; it moves ~1.1x as fast)
    entity["character_animation"].update({"walk_animation_speed": 1.44, "run_animation_speed": 3.14})
    entity["character_controller"].update({"walk_speed": 1.55, "run_speed": 3.5})
    # A Sekiro swordsman: it guards about one blow in three and answers at once; blocked blows wear its posture down
    # (1.45 m: from 2.0 m his heavy lunge - a 0.04 m step - fell 0.4 m short of the king; his blows reach ~1.35 m from
    # his centre. Two light cuts: the third circles over his head and lands at head height - the reviews of his blows)
    entity["melee_enemy"].update({"guard_chance": 0.35, "guard_seconds": 0.8, "attack_distance": 1.45, "max_light_combo": 2})
    unseen_guard(builder, index, name)
    entity["health"]["hit_effect"] = "Hit Sparks"  # (hollow armor: metal sparks, no blood)
    entity["box_collider"].update({"half_extents": [0.32, 0.97, 0.32], "local_offset": [0.0, 0.97, 0.0]})
    # (the QA, 2026-12-14: light blows broke postures in 1-3 hits and the Chain Warden fell to mashing in ~30 s. As in
    # Sekiro, plain hits now wear posture slowly; deflects and the heavy blows are what break it)
    entity["posture"] = {"max_posture": 70.0, "from_hits": 0.4, "from_blocks": 0.3, "from_being_parried": 35.0, "recover_per_second": 10.0,
                         "broken_seconds": 2.5, "finisher_damage": 1.0, "break_effect": "Posture Break",
                         "finisher_effect": "Finisher Burst"}
    return index


# (the review of the enemies' round 1, 2026-12-13: 1.1 m cubes hurt through 0.5-0.8 m of air - a fist's own size now)
GOLEM_FIST_HITBOX = {"local_offset": [0.0, 0.0, 0.0], "half_extents": [0.3, 0.3, 0.3]}


def obsidian_golem(builder, position, yaw):
    """An optional giant of the eastern plains: lava in the cracks of black stone (characters_generator.py, Mixamo's
    mutant moves); punches and a swipe, a crashing leap that can't be blocked, a posture that takes long to break"""
    index = enemy_from(builder, "Hollow Ghoul", "Obsidian Golem", "obsidian_golem", position, yaw, "Obsidian Golem", 650.0, 1800,
                       ("golem_fist", GOLEM_FIST_HITBOX, 40.0, 60.0))
    entity = builder.get(index)
    entity["model"]["emissive_strength"] = 2.2
    # A giant of stone: the king's chain can't drag him - it pulls the king to him instead (the Tether's heavy_mass)
    entity["physics_body"]["mass"] = 400.0
    entity["character_actions"].update({
        # (STRIKE lines after the punches were unspun, 2026-12-04)
        # (the review of the enemies, 2026-12-13: the punch chambered longer - its fist across the chest at 0.38-0.52;
        # the swipe is the left arm's, across the front at 0.45-0.57; the leap's fists come down at 0.40-0.52)
        # (the review of round 1, 2026-12-13: the leap hurt while it was still ~1 m in the air - it hurts as it crashes
        # down (its hips hit the ground at 0.44), and a hit in the air no longer snaps it to the ground (its armor from
        # the take-off to the crash); the crash's shockwave below is its real damage)
        "attack_moves": [{"animation": "Attack_Light_1", "hit_from": 0.38, "hit_to": 0.52, "damage_multiplier": 1.0},
                         # (the review of round 3: the swipe hurt ~3 frames after the fist reached the king's waist)
                         # (the review of round 4: swung from 1.76 m its head, shoulder and arm covered the king for
                         # 0.35 s - from closer than 1.95 m the combo ends with the punch)
                         {"animation": "Attack_Light_2", "hit_from": 0.42, "hit_to": 0.57, "damage_multiplier": 1.1,
                          "min_distance": 1.95},
                         # (the review of round 2: its crouched landing ended ~0.1 m from the king - its leap's own
                         # step stops while less than 0.82 m lies between the boxes, ~2.1 m between the centres)
                         {"animation": "Attack_Heavy", "hit_from": 0.44, "hit_to": 0.52, "damage_multiplier": 1.0,
                          "armor_from": 0.08, "armor_to": 0.47, "step_stops_short_of": 0.82,
                          # (the review of round 3: started 1.76 m from the king it came down with its shoulders in his
                          # legs - it leaps only from 2.0 m; closer it punches)
                          "min_distance": 2.0}],
        "heavy_hit_from": 0.44, "heavy_hit_to": 0.52,
        "heavy_attacks_are_perilous": True, "perilous_warning_effect": "Perilous Glint",
        "light_attack_3_animation": "", "block_animation": "", "parry_animation": "", "roll_animation": "",
        # (the same review: the king stood inside its chest - its leap carried it 3.1 m, its swipe 1.2 m; they carry it
        # 0.3 and 0.5 m now (characters_generator root_scale) and it steps in to 2.2 m between the centres, where its
        # punch and swipe reach the king and its crouched landing ends ~0.2 m before him)
        # (no step of its own besides its clips': the lunge makes up all the rest of the way)
        # (the review of round 4: a king at sword range never saw its leap - closer than the leap's 2.0 m it mostly
        # takes one heavy step back first (Backstep, ~0.5 m of root motion, characters_generator) and then leaps)
        "backstep_animation": "Backstep", "attack_reach": 2.2, "attack_lunge_speed": 3.0, "attack_step_speed": 0.0,
        "shockwave_radius": 1.6, "shockwave_damage": 45.0, "shockwave_distance": 1.2, "shockwave_effect": "Shockwave Burst",
        "shockwave_camera_shake": 0.6,
        # (the review of round 5: a king who ran in under its leap stayed tucked against its landing crouch for 0.6 s -
        # its shockwave throws those it hurts 0.7 m away from it)
        "shockwave_knockback": 0.7,
        # (the same review: the leap after its step back started from the step's middle, the feet shifting through the
        # blend - it starts once the step has settled into the stance, 0.86 of the ~1 s step)
        "dodge_chain_from": 0.86})
    # (the review of the enemies, 2026-12-13: its crouched idle and upright walk changed in a blink - a giant's weight
    # shifts slower)
    entity["character_animation"].update({"walk_animation_speed": 2.3, "run_animation_speed": 3.08, "blend_seconds": 0.4})
    entity["character_controller"].update({"walk_speed": 2.0, "run_speed": 3.4})
    # (it punched from 3.5 m and its fist stopped a meter short - the second review in a fight: from 2.4 m between centres
    # its 0.8 m wide body and the fist's reach meet the king)
    entity["melee_enemy"].update({"attack_distance": 2.4, "run_distance": 10.0, "max_light_combo": 2, "heavy_attack_chance": 0.35,
                                  # (it has no steps aside - the mutant pack has none: it circles only briefly, 2026-12-04)
                                  # (the review of round 1: 0.4 s of a step aside, a frame of walking, then the Idle - a
                                  # stutter: it stands its ground, breathing, between its blows)
                                  # (the review of round 4: it stood exactly 1.84 s after every blow, a clockwork
                                  # rhythm - its pauses drawn between 1.2 and 2.4 s; with the king inside its leap's
                                  # reach, a leap it rolls is taken after a step back 85% of the time - ~30% of its
                                  # attacks at sword range)
                                  "attack_cooldown_seconds": 1.2, "attack_cooldown_max_seconds": 2.4,
                                  "make_room_chance": 0.85, "dodge_chance": 0.0,
                                  # (the review of round 5: at sword range it only ever punched once - half the time
                                  # its two-blow combo comes after a step back too)
                                  "combo_make_room_chance": 0.5,
                                  # (the review of round 6: a king following its step back mostly met a punch after
                                  # it - the leap is still taken from 1.85 m, its own step backing off the rest)
                                  "make_room_slack": 0.15,
                                  "recover_seconds": 0.0, "give_up_distance": 26.0})
    # (the same review: wider, so others keep off its arms and crouch)
    entity["box_collider"].update({"half_extents": [0.95, 1.6, 0.95], "local_offset": [0.0, 1.6, 0.0]})
    wave = copy.deepcopy(builder.source[builder.find_source("Shockwave Burst")])
    wave.pop("parent", None)
    wave["transform"] = transform((0.0, 0.1, -1.2), 0.0)
    builder.add(wave, parent=index)
    entity["lock_on_target"]["aim_height"] = 2.2
    entity["enemy"]["eye_height"] = 2.8
    entity["poise"] = dict(entity.get("poise", {}), max_poise=400.0)
    entity["posture"] = {"max_posture": 200.0, "from_hits": 0.8, "from_being_parried": 40.0, "recover_per_second": 12.0,
                         "broken_seconds": 3.0, "finisher_damage": 0.5, "finisher_slow_motion": 0.25, "finisher_slow_seconds": 0.6,
                         "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    # the fist is only a hitbox on the hand (no model)
    for child in builder.entities:
        if child.get("tag", {}).get("name") == "Obsidian Golem Weapon":
            child["model"]["is_visible"] = False
    # (the review of the enemies, 2026-12-13: its swipe is the left arm's and its leap comes down on both fists - only the
    # right one hurt, and both missed: the left fist hurts too)
    left = named("Obsidian Golem Left Fist")
    # (its box on the fist, not the wrist)
    left["hitbox"] = dict(GOLEM_FIST_HITBOX, local_offset=[0.0, 0.15, 0.0], damage=40.0, poise_damage=60.0, layer=ENEMY_HITBOX_LAYER, show_gizmos=False,
                          hit_stop_seconds=0.07, camera_shake=0.25)
    builder.add(left, parent=index, bone="Hand_L")
    return index


def grave_shrine(builder, index):
    """A bonfire of Grave Crown: the king's grave shrine (gothic_kit_generator gc_grave_shrine), its fire his violet one"""
    entity = builder.get(index)
    entity["model"]["model_name"] = "gc_grave_shrine"
    entity["bonfire"].update({"rest_prompt": "Kneel at the grave", "leave_prompt": "Rise", "lit_message": "GRAVE KINDLED"})
    entity["model"]["emissive_strength"] = 1.5
    entity["particle_emitter"].update({"start_color": [0.78, 0.42, 1.0], "end_color": [0.18, 0.02, 0.32], "intensity": 1.9})
    for child in builder.entities:
        if child.get("parent", {}).get("index") == index and "point_light" in child:
            child["point_light"]["color"] = {"ambient": [0.03, 0.015, 0.05], "diffuse": [0.68, 0.38, 1.0], "specular": [0.5, 0.3, 0.8]}


def court_knight_ally(builder):
    """The knights of the king's court, called to his side with G (the player's Summon): a hollow knight's fighting
    with the court knight's body, on the player's side - its body on the player's layer, its blade on his hitbox layer.
    The template waits dormant behind the crypt's west wall"""
    index = hollow_knight(builder, (-11.0, 0.0, 38.0), 90.0, "Court Knight Ally")
    entity = builder.get(index)
    entity["model"]["model_name"] = "court_knight"
    entity["model"]["emissive_strength"] = 1.0
    # (the hollow knight's clips on the court knight's body, 2026-12-04: its windows, the court knight's strides)
    entity["character_animation"].update({"walk_animation_speed": 1.41, "run_animation_speed": 3.06})
    entity["character_controller"].update({"walk_speed": 1.55, "run_speed": 3.6})
    entity["enemy"].update({"starts_dormant": True, "is_ally": True, "sight_distance": 18.0, "sight_angle_degrees": 120.0})
    entity["enemy_health_bar"]["display_name"] = "Knight of the Court"
    entity["box_collider"]["layer"] = 2  # the player's layer (a bit mask: Player = 1 << 1)
    entity["health"]["max_health"] = 160.0
    entity.pop("currency_reward", None)
    entity.pop("loot_drop", None)
    entity["melee_enemy"].update({"give_up_distance": 30.0, "guard_chance": 0.25})
    for child in builder.entities:
        if child.get("parent", {}).get("index") == index and "hitbox" in child:
            child["hitbox"]["layer"] = PLAYER_HITBOX_LAYER
            child["hitbox"]["damage"] = 10.0
            child["hitbox"]["poise_damage"] = 12.0
    return index


def ash_wolf(builder, position, yaw, name="Ash Wolf"):
    """A gaunt wolf of the ash (the fox's clips of Mesh2Motion): quick bites, a leap from afar, no guard"""
    index = enemy_from(builder, "Hollow Ghoul", name, "ash_wolf", position, yaw, "Ash Wolf", 70.0, 50)
    entity = builder.get(index)
    entity["health"]["hit_effect"] = "Hit Blood"
    actions = entity["character_actions"]
    actions.update({"light_attack_1_animation": "Attack_Light_1", "light_attack_2_animation": "Attack_Light_1",
                    "light_attack_3_animation": "Attack_Light_1", "heavy_attack_animation": "Attack_Heavy",
                    "roll_animation": "", "backstep_animation": "", "block_animation": "", "block_impact_animation": "",
                    "parry_animation": "", "parried_animation": "Hit", "hit_reaction_animation": "Hit",
                    "death_animation": "Death", "rest_animation": "", "stand_up_animation": "",
                    # (the review of the enemies, 2026-12-13: its bite came from 1.08 m between the centres, the head in
                    # the king's thigh - a bite now ends ~1.5 m away (its jaws reach ~1 m ahead of its middle) and steps
                    # in no more than it must (no least step: 0.1 m a blow crept it to 1.08 m in a free fight); the
                    # bite winds up for 0.45 s, the jaws snap at 0.45-0.7 s of 1.13; the pounce takes off at 0.3 s and
                    # is down by 0.82 of 1.4, the jaws at chest height 0.42-0.8)
                    # (the review of round 1, 2026-12-13: the bite wound up too little and its snout ended in the
                    # king's thigh, the pounce's head sank into his waist as it landed. The bite crouches and holds,
                    # the jaws snap at 0.48-0.72 of 1.2 s, and it ends 1.62 m away; the pounce's flight (0.36 m) and its
                    # hop back (0.66 m) are root motion (wolf_moves), its flight stopping 0.36 m short of the king's
                    # box (~1.45 m between the centres), coming down already going back, the hop leaving it ~2 m away)
                    # (the review of round 2: the pounce hurt at 0.33, the snout still 0.27 m short - its jaws reach the
                    # king at 0.40; the bite's lunge slid it 0.27 m during the planted crouch - it steps only with the
                    # snap, from 0.42)
                    "light_hit_from": 0.48, "light_hit_to": 0.72, "heavy_hit_from": 0.4, "heavy_hit_to": 0.6,
                    "attack_moves": [{"animation": "Attack_Light_1", "hit_from": 0.48, "hit_to": 0.72, "damage_multiplier": 1.0,
                                      "step_from": 0.42},
                                     {"animation": "Attack_Heavy", "hit_from": 0.4, "hit_to": 0.6, "damage_multiplier": 1.8,
                                      # (0.42: its quicker take-off after the held crouch overshot 0.36 to 1.37-1.41 m)
                                      "step_stops_short_of": 0.42}],
                    "attack_reach": 1.62, "attack_lunge_speed": 7.0, "attack_step_speed": 0.0})
    entity["character_animation"].update({"idle_animation": "Idle", "walk_animation": "Walk", "run_animation": "Run",
                                          "walk_back_animation": "Walk", "strafe_left_animation": "Walk",
                                          "strafe_right_animation": "Walk", "walk_animation_speed": 1.2,
                                          "run_animation_speed": 6.5})
    # (the review of round 1: circling after a blow it slid sideways playing its walk forward - a wolf has no steps
    # aside: it turns along its path and circles, facing the king only when it stands)
    entity["character_controller"].update({"run_speed": 7.5, "walk_speed": 1.4, "faces_target_while_walking": False})
    # (it sees 12 m and ran only from 12 m: it walked in - it runs from 5 m, as a wolf closes on its prey)
    # (round 2: it circles a little longer - 1.0 s was mostly the turn onto its path)
    entity["melee_enemy"].update({"attack_distance": 1.7, "run_distance": 5.0, "max_light_combo": 1,
                                  "heavy_attack_chance": 0.35, "attack_cooldown_seconds": 1.2, "recover_seconds": 1.5})
    entity["box_collider"].update({"half_extents": [0.3, 0.55, 0.75], "local_offset": [0.0, 0.55, 0.0]})
    entity["lock_on_target"]["aim_height"] = 0.7
    entity["enemy"]["eye_height"] = 0.9
    # (the QA, 2026-12-14: every bite-sized blow broke it, so wolves were stagger-locked: now about three blows)
    entity["posture"] = {"max_posture": 40.0, "from_hits": 0.5, "recover_per_second": 10.0, "broken_seconds": 2.0,
                         "finisher_damage": 1.0, "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    jaws = named(name + " Jaws")
    # (round 2: the bite ends 1.62 m away and the pounce's flight 1.45 m - the jaws' box reaches to the nose's tip)
    jaws["hitbox"] = {"damage": 14.0, "poise_damage": 12.0, "local_offset": [0.0, 0.16, 0.0], "half_extents": [0.18, 0.26, 0.25],
                      "layer": ENEMY_HITBOX_LAYER, "show_gizmos": False, "hit_stop_seconds": 0.05, "camera_shake": 0.15}
    builder.add(jaws, parent=index, bone="head")
    return index


def gods_cultist(builder, position, yaw):
    index = builder.copy_named("Ash Cultist", skip={"Staff", "Staff Fire Burst"})
    entity = builder.get(index)
    entity["tag"]["name"] = "Gods' Cultist"
    entity["model"]["model_name"] = "gods_cultist"
    entity["transform"] = transform(position, yaw)
    entity["enemy_health_bar"]["display_name"] = "Masked Cultist"
    entity["health"]["hit_effect"] = "Hit Blood"
    entity["character_actions"].update(CULTIST_WINDOWS)
    entity["character_actions"]["attack_moves"] = CULTIST_MOVES
    # (Mesh2Motion's formal walk and jog, 2026-12-04: STRIDE 0.67 / 1.55 m/s - a priest's slow pace)
    entity["character_animation"].update({"walk_animation_speed": 0.67, "run_animation_speed": 1.55})
    entity["character_controller"].update({"walk_speed": 0.75, "run_speed": 1.75})
    staff = named("Cultist Staff", model={"is_visible": True, "model_name": "gods_cultist_staff"})
    staff["hitbox"] = dict(STAFF_HITBOX, damage=18.0, poise_damage=15.0, layer=ENEMY_HITBOX_LAYER, show_gizmos=False,
                           hit_stop_seconds=0.06, camera_shake=0.2)
    staff_index = builder.add(staff, parent=index, bone="Weapon_L")
    # Its spells, cast from the staff's tip (the user, 2026-12-04 evening: the cultist's attacks "you can't tell what
    # he does, and they often miss" - the Ash Cultist's spells hung on its old staff, skipped above with it: it only
    # waved its empty hand and its pinned staff, which never swings). A volley from afar, pillars around the target
    # from afar, and close by a pillar under the target's feet (its warning glows 1.3 s before it bursts: roll out)
    for source_name in ("Fire Volley Spell", "Fire Pillar Spell"):
        builder.add(copy.deepcopy(builder.source[builder.find_source(source_name)]), parent=staff_index)
    close = copy.deepcopy(builder.source[builder.find_source("Fire Pillar Spell")])
    close["tag"]["name"] = "Close Pillar Spell"
    close["spell_caster"].update({"projectile_count": 1, "min_distance": 0.0, "max_distance": 4.5, "cooldown_seconds": 6.0,
                                  "release_at": 0.4})
    builder.add(close, parent=staff_index)
    # Close by, its hand sweeps throw fire (the review in a fight: its sweeps of the empty hand at the player, the staff
    # pinned upright, struck nothing and showed nothing - each is a flame thrown from the staff now, plain to see and
    # to roll away from)
    # (the palm flame leaves the thrust palm at 0.42 - the review of the enemies, 2026-12-13)
    for spell_name, animation, count, spread, release, cooldown in (("Palm Flame Spell", "Attack_Light_1", 1, 0.0, 0.42, 3.0),
                                                                   ("Flame Sweep Spell", "Attack_Light_2", 2, 18.0, 0.3, 5.0)):
        flame = copy.deepcopy(builder.source[builder.find_source("Fire Volley Spell")])
        flame["tag"]["name"] = spell_name
        flame["spell_caster"].update({"cast_animation": animation, "projectile_count": count, "spread_degrees": spread,
                                      "release_at": release, "min_distance": 0.0, "max_distance": 4.5,
                                      "cooldown_seconds": cooldown, "charge_particles_per_second": 140.0})
        builder.add(flame, parent=staff_index)
    # (its slam was a melee blow that hit nothing: that clip is the close pillar's now)
    # (the review of the enemies, 2026-12-13: it still came as the last blow of a combo - the finisher - and missed)
    entity["melee_enemy"]["heavy_attack_chance"] = 0.0
    entity["melee_enemy"]["finisher_chance"] = 0.0
    # (the same review: its blows up close were a sweep of the empty hand, nothing shown, nothing hit - its palm
    # hurts now, and every blow bursts into flame before it as it strikes; the flame off the palm hurts a hand's
    # length past the fingers - from 1.45 m the bare hand fell 0.24 m short, its step stopped at the king's guard)
    palm = named("Cultist Palm")
    palm["hitbox"] = {"damage": 16.0, "poise_damage": 14.0, "local_offset": [0.0, 0.26, 0.0], "half_extents": [0.16, 0.26, 0.16],
                      "layer": ENEMY_HITBOX_LAYER, "show_gizmos": False, "hit_stop_seconds": 0.06, "camera_shake": 0.2}
    builder.add(palm, parent=index, bone="Hand_R")
    entity["character_actions"].update({"swing_effect": "Fireball Burst", "heavy_swing_effect": "Fireball Burst",
                                        "swing_effect_height": 1.2, "swing_effect_distance": 0.8, "swing_effect_at": 0.3,
                                        # (its palm stops ~1.2 m from its centre: from 1.45 m it fell 0.24 m short - it
                                        # steps in to 1.15 m as it thrusts)
                                        "attack_reach": 1.15, "attack_lunge_speed": 3.0})
    # (in a fight it swung its staff from 2.3 m and missed: the staff reaches ~1.6 m from its centre)
    entity["melee_enemy"]["attack_distance"] = 1.6
    # (the QA, 2026-12-14: two blows broke it; now about three)
    entity["posture"] = {"max_posture": 45.0, "from_hits": 0.5, "recover_per_second": 8.0, "broken_seconds": 2.5,
                         "finisher_damage": 1.0, "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    return index


def add_court(builder):
    """The knights of the court standing guard along the hall (not fighting yet: a model and its idle)"""
    for side in (-1.0, 1.0):
        for z in (10.0 - 4.0, 26.0 + 4.0):
            # (facing the hall: at -90 * side they stood with their backs to it, faces to the wall)
            knight = builder.add(named("Court Knight", (side * 3.2, 0.0, z), 90.0 * side,
                                       model={"is_visible": True, "model_name": "court_knight", "emissive_strength": 1.0},
                                       # (an honour guard, the sword planted before him - characters_generator)
                                       animator=dict(KNIGHT_CAPE, current_animation_name="Stand_Guard")))
            # (the sword it plants: they stood with an empty fist)
            builder.add(named("Court Knight Sword", model={"is_visible": True, "model_name": "court_knight_sword"}),
                        parent=knight, bone="Weapon_R")


def add_boss(builder):
    boss = builder.copy_named("Boss", skip={"Great Axe", "Armor Embers", "Axe Sparks", "Warden Defeat"})
    entity = builder.get(boss)
    entity["tag"]["name"] = "Chain Warden"
    # The horned black knight (characters_generator.py: the rider's model on foot, 2.55 m, the great sword pack)
    entity["model"]["model_name"] = "chain_warden"
    entity["model"]["emissive_strength"] = 2.6
    entity["transform"] = transform((ARENA_CENTER[0], 0.0, ARENA_CENTER[2] - 10.0), 0.0)
    entity["box_collider"].update({"half_extents": [0.45, 1.27, 0.45], "local_offset": [0.0, 1.27, 0.0]})
    entity["enemy_health_bar"]["display_name"] = "Chain Warden, Hand of the Gods"
    entity["health"]["max_health"] = 1400.0  # three deathblows (a third each) or a long fight
    entity["currency_reward"]["amount"] = 6000
    # The STRIKE lines of characters_generator.py's log (the blade's sweep through the space before him)
    entity["character_actions"].update({"attack_moves": [
        # (the diagonal cut, the level sweep - its strike read from the frames: the window measure catches the wind-up
        # - and the cut from the other side)
        # (its step - 0.45 m - carried him from 1.85 m back in to 1.35 m, the chop through the king's head: it stops
        # ~1.75 m between centres)
        {"animation": "Attack_Light_1", "hit_from": 0.36, "hit_to": 0.56, "damage_multiplier": 1.0, "step_stops_short_of": 0.95},
        # (the second cut is the third mirrored since the audit of 2026-12-13: its sweep across the front)
        {"animation": "Attack_Light_2", "hit_from": 0.39, "hit_to": 0.59, "damage_multiplier": 1.0},
        {"animation": "Attack_Light_3", "hit_from": 0.39, "hit_to": 0.59, "damage_multiplier": 1.1},
        {"animation": "Attack_Heavy", "hit_from": 0.41, "hit_to": 0.57, "damage_multiplier": 1.0},
        # (the spin's blow is its closing chop, high on his right down across the foe to his left shin, 0.59-0.67 - the
        # first turn passes over the king's head once phase two has grown the warden: the audit of 2026-12-13 found
        # 0.15-0.29, the blade above and behind him, missing every time)
        {"animation": "Attack_Heavy_2", "hit_from": 0.57, "hit_to": 0.70, "damage_multiplier": 1.0}],
        "heavy_attack_2_animation": "Attack_Heavy_2", "block_impact_animation": "Block_Impact"})
    # His heavy blows can't be blocked or parried: a red glint warns of them, only a dodge is safe
    entity["character_actions"].update({"heavy_attacks_are_perilous": True, "perilous_warning_effect": "Perilous Glint", "block_animation": "Block",
                                        "leap_attack_animation": ""})
    # (its light cut struck at the air from 3.2 m and stepped in only after the blow - the second review in a fight)
    # (min 1.8: 11 of 12 overhead chops started at 1.33-1.41 m and came down through the king's head - the review of
    # his fight clips; his blows land cleanly from 1.8-1.9 m)
    entity["melee_enemy"].update({"leap_attack_distance": 0.0, "attack_distance": 2.5, "min_attack_distance": 1.8,
                                  "guard_chance": 0.3, "guard_seconds": 0.9})
    unseen_guard(builder, boss, "Chain Warden")
    # The killing blow drops him to one knee on his planted sword (characters_generator: Defeat_Kneel, held at its end);
    # his defeat scene then topples him onto his face (Defeat_Fall) and he lies so
    entity["character_actions"]["death_animation"] = "Defeat_Kneel"
    entity["health"]["hit_effect"] = "Hit Sparks"
    # Phase two: he raises the great sword (the power-up) and fights with the spinning cleave as his heavy blow
    entity["boss"].update({"phase_two_glow": 5.0, "phase_two_animation": "Taunt", "phase_two_light_attack_1_animation": "Attack_Light_1",
                           "phase_two_light_attack_2_animation": "Attack_Light_2",
                           "phase_two_light_attack_3_animation": "Attack_Light_3",
                           "phase_two_heavy_attack_animation": "Attack_Heavy_2", "defeat_cutscene": "Chain Warden Defeat",
                           "defeat_cutscene_delay": 0.6,
                           "phase_two_light_hit_from": 0.33, "phase_two_light_hit_to": 0.56,
                           "phase_two_heavy_hit_from": 0.57, "phase_two_heavy_hit_to": 0.70})
    entity["character_animation"].update({"walk_animation_speed": 1.29, "run_animation_speed": 4.15})
    entity["character_controller"].update({"walk_speed": 1.5, "run_speed": 4.7})
    # (the QA, 2026-12-14: light blows broke postures in 1-3 hits and the Chain Warden fell to mashing in ~30 s. As in
    # Sekiro, plain hits now wear posture slowly; deflects and the heavy blows are what break it)
    # (the QA re-check, 2026-12-14: with no poise every light blow made him flinch, so mashing kept him reeling and he
    # struck 3 times in 37 s. Now the 4th blow in a row staggers him at most, and he strikes back before the next one)
    entity["poise"] = dict(entity.get("poise", {}), max_poise=100.0, recover_after_seconds=2.0, stagger_immunity_seconds=3.0)
    entity["posture"] = {"max_posture": 400.0, "from_hits": 0.4, "from_blocks": 0.5, "from_being_parried": 60.0,
                         "recover_per_second": 14.0, "recover_delay_seconds": 1.8, "low_health_recover_factor": 0.35,
                         "broken_seconds": 3.0, "finisher_damage": 0.34, "finisher_slow_motion": 0.25,
                         "finisher_slow_seconds": 0.7, "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    blade = named("Warden Blade", model={"is_visible": True, "model_name": "chain_warden_blade"})
    blade["hitbox"] = dict({"local_offset": [0.0, 0.82, 0.0], "half_extents": [0.18, 0.82, 0.07]}, damage=34.0, poise_damage=40.0, layer=ENEMY_HITBOX_LAYER, show_gizmos=False,
                           hit_stop_seconds=0.1, camera_shake=0.45)
    builder.add(blade, parent=boss, bone="Weapon_R")
    return boss


# ========== The black horse (Tools/beasts_generator.py) ==========

HORSE_START = (6.5, 0.0, -8.0)  # beside the portal, clear of its fires


def add_horse(builder):
    """The dead king's black horse waiting by the gate of the crypt: E mounts it (the engine's Mount component)"""
    template = builder.source[builder.find_source("Hollow Ghoul")]
    horse = named("Black Horse", HORSE_START, 180.0,
                  model={"is_visible": True, "model_name": "black_horse", "emissive_strength": 0.0},
                  animator={"current_animation_name": "Idle"},
                  physics_body=copy.deepcopy(template["physics_body"]),
                  box_collider={"half_extents": [0.45, 0.85, 1.15], "is_trigger": False, "layer": 4,
                                "local_offset": [0.0, 0.85, 0.0], "show_gizmos": False},
                  character_controller={"acceleration": 7.0, "facing_offset_degrees": 0.0, "is_player_controlled": False,
                                        "run_speed": 11.0, "turn_speed": 150.0, "walk_speed": 3.2},
                  character_animation={"blend_seconds": 0.3, "idle_animation": "Idle", "run_animation": "Gallop",
                                       "walk_animation": "Walk", "walk_back_animation": "Walk", "strafe_left_animation": "Walk",
                                       "strafe_right_animation": "Walk", "walk_animation_speed": 1.7,
                                       "run_animation_speed": 7.5},
                  # (the rider rides the bob of the horse's back: its riding clips barely move, 2026-12-04)
                  # (0.62: the king sat sunk into the horse's back, his legs out of its belly - the user, 2026-12-04)
                  mount={"seat_offset": [0.0, 0.87, 0.05], "seat_bone": "spine_3", "seat_bone_follow": 1.0, "mount_distance": 2.8, "mount_prompt": "Ride   [E]",
                         "dismount_prompt": "Dismount   [E]", "rider_idle_animation": "Ride_Idle",
                         "rider_walk_animation": "Ride_Walk", "rider_run_animation": "Ride_Gallop",
                         "run_animation_from_speed": 5.0, "camera_rise": 1.0, "camera_pull_back": 2.5,
                         # Fighting from the saddle (QA 2026-12-14: the rider was a sitting duck): LMB swings to the
                         # side of the nearest foe, and a gallop runs foes down
                         "rider_attack_left_animation": "Ride_Attack_L", "rider_attack_right_animation": "Ride_Attack_R",
                         # (the review, 2026-12-14: the cuts are keyed over the standing seat - whole-body at a gallop
                         # the king rose 12 cm out of the saddle; from Spine_Low up the hips keep the gait's seat)
                         "rider_attack_from_bone": "Spine_Low",
                         "attack_side_reach": 4.0, "trample_from_speed": 7.0, "trample_damage": 45.0,
                         "trample_knockback": 3.5, "trample_reach": 1.9, "trample_half_width": 0.75, "trample_cooldown": 1.5})
    horse["physics_body"]["mass"] = 450.0
    return builder.add(horse)


# ========== The undead rider of the plains (Tools/rider_generator.py, beasts_generator.py) ==========

# Its glaive (2.3 m, held at 0.42 of its length): the bone sits in the fist, the shaft runs 1.33 m on up to the blade;
# the blade and the upper shaft hurt (a cut from the saddle reaches a man on foot with the blade's low edge)
RIDER_GLAIVE_HITBOX = {"local_offset": [0.0, 0.8, 0.0], "half_extents": [0.1, 0.55, 0.14]}
# His cuts from the saddle (keyed_moves.saddle_cut on his rig): the blade through a man 1.5-2 m beside the horse
# (the animator's measures: the blade is 1-2 m out and 0.9-1.9 m up at 0.42-0.53 (R) and 0.39-0.56 (L); its swing
# back passes the zone again at 0.61-0.72, so the windows end by 0.56)
RIDER_MOVES = [{"animation": "Ride_Attack_R", "hit_from": 0.38, "hit_to": 0.56, "damage_multiplier": 1.0},
               {"animation": "Ride_Attack_L", "hit_from": 0.36, "hit_to": 0.56, "damage_multiplier": 1.0}]


def undead_horseman(builder, position, yaw, name="Skeleton Steed", rider_name="Undead Rider"):
    """A lancer of the gods' church on a skeleton horse (QA 2026-12-14: "no rider on the plains"). The horse is the
    enemy - its Enemy AI charges past the king, its Health is the pair's (the engine's MeleeEnemy charge); the rider
    sits in its saddle (Mount riderEntity) and cuts at the king in passing; when the horse falls, he falls with it"""
    index = enemy_from(builder, "Hollow Ghoul", name, "skeleton_horse", position, yaw, "Undead Rider of the Church", 250.0, 900)
    horse = builder.get(index)
    horse["model"]["emissive_strength"] = 1.6
    horse["animator"] = {"current_animation_name": "Idle"}
    horse["box_collider"].update({"half_extents": [0.45, 0.85, 1.15], "local_offset": [0.0, 0.85, 0.0]})
    horse["physics_body"]["mass"] = 450.0
    horse["character_controller"].update({"acceleration": 7.0, "facing_offset_degrees": 0.0, "run_speed": 9.5, "turn_radius": 6.5,
                                          "turn_speed": 150.0, "walk_speed": 3.2})
    horse["character_animation"] = {"blend_seconds": 0.3, "idle_animation": "Idle", "run_animation": "Gallop",
                                    "walk_animation": "Walk", "walk_back_animation": "Walk", "strafe_left_animation": "Walk",
                                    "strafe_right_animation": "Walk", "walk_animation_speed": 1.7, "run_animation_speed": 7.5}
    # (a horse doesn't roll, parry or block; blows don't stagger it - the rider's cuts are its attacks)
    horse["character_actions"].update({"death_animation": "Death", "hit_reaction_animation": "", "block_animation": "",
                                       "block_impact_animation": "", "parry_animation": "", "parried_animation": "",
                                       "roll_animation": "", "backstep_animation": "", "stand_up_animation": "",
                                       "rest_animation": "", "light_attack_1_animation": "", "light_attack_2_animation": "",
                                       "light_attack_3_animation": "", "heavy_attack_animation": "", "attack_moves": [],
                                       # (the review of the horseman: killed at a gallop it stopped dead in a frame, in a
                                       # 0.13 s blend - it carries on ~3 m, falling; its rider's deflected cut makes it
                                       # rear, carried on 2.5 m as it stops: the opening on its flank)
                                       "death_slide_seconds": 1.0, "knockback_animation": "Rear", "knockback_seconds": 1.0})
    horse["own_blend_seconds"] = 0.3
    # (wheeling wide between charges, its far end passed the king's 32 m and broke his lock - the horseman's review, round 10)
    horse["lock_on_target"]["keep_lock_distance"] = 45.0
    horse["melee_enemy"].update({"charge_pass_side": 1.15, "charge_from_distance": 9.0, "charge_overrun": 9.0,
                                 "charge_strike_reach": 3.0, "charge_strike_lead_seconds": 0.56,
                                 "attack_cooldown_seconds": 0.8, "attack_cooldown_max_seconds": 2.0,
                                 "give_up_distance": 45.0, "dodge_chance": 0.0, "guard_chance": 0.0})
    horse["poise"] = dict(horse.get("poise", {}), max_poise=1000.0)
    horse.pop("posture", None)
    horse.pop("loot_drop", None)
    horse.pop("character_sounds", None)  # (a ghoul's grunts - no horse sounds yet: POLISH_BACKLOG, chosen by ear)
    horse["health"]["hit_effect"] = "Hit Sparks"  # (bone and rusted barding: sparks, no blood)
    black = next(e for e in builder.entities if e["tag"]["name"] == "Black Horse")
    horse["mount"] = dict(black["mount"], rider_entity=rider_name, mount_prompt="", rider_attack_from_bone="Spine02",
                          trample_from_speed=0.0, deflect_balk_meters=2.5,
                          # (the review of the horseman: put down beside the horse in a frame, he died standing under it -
                          # thrown off its left flank as it falls, keyed against its sinking back: keyed_moves.saddle_fall)
                          rider_death_animation="Ride_Death",
                          # (off the flank away from the king - the review, round 2: he landed through a king on the left)
                          rider_death_right_animation="Ride_Death_R")

    rider = enemy_from(builder, "Hollow Ghoul", rider_name, "undead_rider", position, yaw, "", 1.0, 0,
                       ("undead_rider_glaive", RIDER_GLAIVE_HITBOX, 30.0, 35.0))
    entity = builder.get(rider)
    for part in ("enemy", "melee_enemy", "health", "enemy_health_bar", "currency_reward", "lock_on", "lock_on_target",
                 "loot_drop", "posture", "poise", "character_sounds"):
        entity.pop(part, None)
    entity["animator"] = {"current_animation_name": "Ride_Idle"}
    entity["character_actions"]["attack_moves"] = RIDER_MOVES
    entity["character_controller"]["is_player_controlled"] = False
    return index


# ========== The sunken monastery (plan item 24; its kit: monastery_generator.py, its abbot: drowned_abbot_generator.py) ==========

# The abbot's censer on its chain (from the fist up the chain to the bowl: drowned_abbot_generator's WEAPON_HITBOX)
ABBOT_CENSER_HITBOX = {"local_offset": [0.0, 0.47, 0.0], "half_extents": [0.125, 0.47, 0.126]}
# His blows (the Scrap Souls executioner's axe pack, slowed for his weight: drowned_abbot_generator's STRIKE lines)
# (the QA of the monastery, 2026-12-14: light combos staggered him 4 times, his posture broke at 31 s and the heavy
# blow's 5.2 s clip left ~1.8 s of free hits after it. Each swing is hyper armoured from its wind-up to its last
# frame of hurt (a hit then neither staggers him nor breaks his posture), and each ends early (cancel_from) into his
# next move or his walk: the heavy blow's recovery 0.66 -> 0.74 of 5.2 s, ~0.4 s, the lights' ~0.5 s)
ABBOT_MOVES = [{"animation": "Attack_Light_1", "hit_from": 0.28, "hit_to": 0.40, "damage_multiplier": 1.0,
                "armor_from": 0.1, "armor_to": 0.42, "cancel_from": 0.58},
               {"animation": "Attack_Light_2", "hit_from": 0.32, "hit_to": 0.46, "damage_multiplier": 1.0,
                "armor_from": 0.1, "armor_to": 0.48, "cancel_from": 0.62},
               {"animation": "Attack_Light_3", "hit_from": 0.26, "hit_to": 0.46, "damage_multiplier": 1.1,
                "armor_from": 0.08, "armor_to": 0.48, "cancel_from": 0.6},
               # (the animator's measures: three blows, only the last - 0.62, the fastest swing - reaches 2.4 m; at
               # 0.37-0.41 it missed the king at 2.33 m twice)
               {"animation": "Attack_Heavy", "hit_from": 0.58, "hit_to": 0.66, "damage_multiplier": 1.0,
                "armor_from": 0.12, "armor_to": 0.68, "cancel_from": 0.74},
               # (the spin: his second phase's heavy blow and the end of its three-blow strings, perilous - a red glint)
               {"animation": "Attack_Spin", "hit_from": 0.28, "hit_to": 0.36, "damage_multiplier": 1.0,
                "armor_from": 0.06, "armor_to": 0.4, "cancel_from": 0.56, "is_perilous": True}]


def drowned_abbot(builder, position, yaw):
    """The mini-boss of the sunken monastery: a bloated abbot of the gods' church, 2.4 m, swinging a bronze censer on a
    chain. A boss like the Chain Warden (his own fog gate, a bar with his name, a posture to break, a second phase), but
    slower and heavier: no guard, no roll - his overhead chop and his spinning sweep can't be blocked (a red glint)"""
    index = builder.copy_named("Boss", skip={"Great Axe", "Armor Embers", "Axe Sparks", "Warden Defeat"})
    entity = builder.get(index)
    entity["tag"]["name"] = "Drowned Abbot"
    entity["model"]["model_name"] = "drowned_abbot"
    entity["model"]["emissive_strength"] = 1.8
    entity["transform"] = transform(position, yaw)
    entity["box_collider"].update({"half_extents": [0.55, 1.2, 0.5], "local_offset": [0.0, 1.2, 0.0]})
    entity["enemy_health_bar"].update({"display_name": "The Drowned Abbot", "height_above_feet": 2.6})
    # (the first fight, 2026-12-14: at 900 the bot's mashing felled him in 30 s, and he struck 7 times)
    entity["health"].update({"max_health": 1100.0, "hit_effect": "Hit Embers"})
    entity["currency_reward"]["amount"] = 2500
    actions = entity["character_actions"]
    actions.update({"attack_moves": ABBOT_MOVES, "light_attack_1_animation": "Attack_Light_1",
                    "light_attack_2_animation": "Attack_Light_2", "light_attack_3_animation": "Attack_Light_3",
                    "heavy_attack_animation": "Attack_Heavy", "heavy_attack_2_animation": "Attack_Spin",
                    "light_hit_from": 0.28, "light_hit_to": 0.46, "heavy_hit_from": 0.58, "heavy_hit_to": 0.66,
                    # (his clips: no block, roll, back step, leap or stand up - drowned_abbot_generator)
                    "block_animation": "", "block_impact_animation": "", "parry_animation": "", "roll_animation": "",
                    "backstep_animation": "", "leap_attack_animation": "", "stand_up_animation": "", "rest_animation": "",
                    "parried_animation": "Parried", "hit_reaction_animation": "Hit", "death_animation": "Death",
                    "heavy_attacks_are_perilous": True, "perilous_warning_effect": "Perilous Glint",
                    # (his censer swings ~2 m out from his middle: he steps in to it)
                    "attack_reach": 2.0, "attack_lunge_speed": 2.0})
    # (the QA, 2026-12-14: pauses of 1.4-2.6 s and a second of circling after every swing left him standing for hits;
    # the lead's test, 2026-12-15: the heavy blow 4 times in 4 at sword range - a third of his choices heavy, his
    # strings of two to three lights the rest, a string mostly ended by the heavy blow no more)
    entity["melee_enemy"].update({"leap_attack_distance": 0.0, "attack_distance": 2.4, "min_attack_distance": 1.4,
                                  "guard_chance": 0.0, "dodge_chance": 0.0, "run_distance": 9.0,
                                  "heavy_attack_chance": 0.3, "finisher_chance": 0.15, "max_light_combo": 3,
                                  "recover_seconds": 0.0,
                                  "attack_cooldown_seconds": 0.9, "attack_cooldown_max_seconds": 1.8, "give_up_distance": 30.0})
    # (a slow trudge: the executioner's walk at 0.85 on a 2.4 m body)
    entity["character_animation"].update({"walk_animation_speed": 0.98, "run_animation_speed": 1.82, "blend_seconds": 0.35})
    entity["character_controller"].update({"walk_speed": 1.0, "run_speed": 2.3})
    entity["lock_on_target"]["aim_height"] = 1.7
    entity["enemy"]["eye_height"] = 2.3
    entity["physics_body"]["mass"] = 320.0
    entity["boss"].update({"phase_two_health_fraction": 0.5, "phase_two_animation": "Taunt", "phase_two_glow": 3.2,
                           "phase_two_growth": 1.06, "phase_two_light_attack_1_animation": "Attack_Light_1",
                           "phase_two_light_attack_2_animation": "Attack_Light_2",
                           # (the QA: the spin was never seen - in his second phase it ends every three-blow string
                           # and is his heavy blow)
                           "phase_two_light_attack_3_animation": "Attack_Spin",
                           "phase_two_heavy_attack_animation": "Attack_Spin",
                           "phase_two_light_hit_from": 0.28, "phase_two_light_hit_to": 0.46,
                           "phase_two_heavy_hit_from": 0.28, "phase_two_heavy_hit_to": 0.36,
                           "phase_two_shockwave_radius": 0.0, "phase_two_max_light_combo": 3, "phase_two_music": "",
                           "defeat_cutscene": "", "defeat_cutscene_delay": 0.0})
    # (the QA: four light combos staggered him - a full string of the king's lights between two staggers now; his
    # posture is broken by deflects and heavy blows, plain hits wear it slowly)
    entity["poise"] = dict(entity.get("poise", {}), max_poise=320.0, recover_after_seconds=2.5, stagger_immunity_seconds=5.0)
    entity["posture"] = {"max_posture": 420.0, "from_hits": 0.28, "from_blocks": 0.5, "from_being_parried": 60.0,
                         "recover_per_second": 12.0, "recover_delay_seconds": 1.8, "low_health_recover_factor": 0.4,
                         "broken_seconds": 3.0, "finisher_damage": 0.34, "finisher_slow_motion": 0.25,
                         "finisher_slow_seconds": 0.6, "break_effect": "Posture Break", "finisher_effect": "Finisher Burst"}
    censer = named("Abbot Censer", model={"is_visible": True, "model_name": "drowned_abbot_censer", "emissive_strength": 2.2})
    censer["hitbox"] = dict(ABBOT_CENSER_HITBOX, damage=32.0, poise_damage=38.0, layer=ENEMY_HITBOX_LAYER, show_gizmos=False,
                            hit_stop_seconds=0.1, camera_shake=0.4)
    censer_index = builder.add(censer, parent=index, bone="Weapon_R")
    # (the QA: the censer was lost lilac on lilac) a trail of drowned-green fire off the bowl while he swings it
    # (Scripts/drowned_abbot.lua lets it burn only in his blows, and darkens his robes, a cold rim round him)
    builder.add(named("Abbot Censer Trail", (0.0, 0.9, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 70.0, "lifetime_seconds": 0.4, "spawn_half_extents": [0.12, 0.12, 0.12],
        "velocity": [0.0, 0.1, 0.0], "velocity_randomness": 0.1, "gravity": [0.0, 0.0, 0.0], "start_size": 0.26,
        "end_size": 0.05, "start_color": [0.55, 1.0, 0.82], "end_color": [0.05, 0.3, 0.28], "intensity": 2.6,
        "max_particles": 90}), parent=censer_index)
    entity["script"] = [{"script_path": "@game/Scripts/drowned_abbot.lua"}]
    # His phase change: a ring of drowned water thrown out round him as he roars (drowned_abbot.lua bursts it)
    builder.add(named("Abbot Roar Ring", (0.0, -100.0, 0.0), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 0.7, "spawn_half_extents": [0.05, 0.05, 0.05],
        "velocity": [0.0, 0.0, 0.0], "velocity_randomness": 0.0, "gravity": [0.0, 0.0, 0.0], "start_size": 1.0,
        "end_size": 9.0, "start_color": [0.6, 1.0, 0.9], "end_color": [0.05, 0.25, 0.25], "intensity": 3.0,
        "max_particles": 4, "style": 4}))
    # the censer's incense: a thin violet smoke off the bowl as it swings
    builder.add(named("Abbot Incense", (0.0, 0.85, 0.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 24.0, "lifetime_seconds": 1.4, "spawn_half_extents": [0.08, 0.08, 0.08],
        "velocity": [0.0, 0.5, 0.0], "velocity_randomness": 0.2, "gravity": [0.0, 0.35, 0.0], "start_size": 0.16,
        "end_size": 0.45, "start_color": [0.62, 0.42, 0.85], "end_color": [0.12, 0.08, 0.18], "intensity": 0.9,
        "max_particles": 60}), parent=censer_index)
    return index


def mon_at(u, v, y=0.0):
    """A point of the monastery's own frame (terrain_map.MONASTERY_DOOR: u north along the portal, v west into it)"""
    x, z = terrain_map.monastery_world(u, v)
    return (x, y, z)


def mon_yaw(face_u, face_v):
    """The yaw that turns a piece's shown face (the engine's -Z), or a character's front, towards (u, v)"""
    dx, dz = -face_v, face_u
    return math.degrees(math.atan2(-dx, -dz))


# A monastery wall piece's box (4 x 8 m, 1 m thick, its pivot on the floor in its middle)
MON_WALL_HALF, MON_WALL_OFFSET = (2.0, 4.0, 0.5), (0.0, 4.0, 0.0)
MON_PILLAR_HALF, MON_PILLAR_OFFSET = (1.0, 4.0, 1.0), (0.0, 4.0, 0.0)


def mon_wall(builder, u, v, face, model="mon_wall_window", name="Monastery Wall"):
    piece(builder, name, model, mon_at(u, v), mon_yaw(*face), MON_WALL_HALF, MON_WALL_OFFSET)
    if model == "mon_wall_window":
        # (dimmer than they were, 1.8: a few strong lights inside, the windows a glow - the QA, 2026-12-14)
        builder.entities[-1]["model"]["emissive_strength"] = 1.2


def mon_arch(builder, u, v, face, scale=1.0, name="Monastery Arch"):
    """A broken arch: its opening (1.56 m wide and ~4 m high at scale 1) between two piers, solid above it - a box each
    ('scale' a number or (across, up, through))"""
    yaw = mon_yaw(*face)
    builder.add(named(name, mon_at(u, v), yaw, scale, model={"is_visible": True, "model_name": "mon_broken_arch"}))
    opening, width, height = 0.8, 2.0, 4.1
    for side in (-1.0, 1.0):
        builder.add(named(name + " Pier", mon_at(u, v), yaw, scale, box_collider=collider(
            ((width - opening) * 0.5, 4.0, 0.5), (side * (width + opening) * 0.5, 4.0, 0.0))))
    builder.add(named(name + " Lintel", mon_at(u, v), yaw, scale, box_collider=collider(
        (opening, (8.0 - height) * 0.5, 0.5), (0.0, height + (8.0 - height) * 0.5, 0.0))))


def mon_pillar(builder, u, v, name="Monastery Pillar"):
    piece(builder, name, "mon_pillar", mon_at(u, v), 0.0, MON_PILLAR_HALF, MON_PILLAR_OFFSET)


def mon_floor(builder, us, vs):
    for u in us:
        for v in vs:
            # (turned a quarter now and then: the puddles don't repeat in rows)
            piece(builder, "Monastery Floor", "mon_floor_puddles", mon_at(u, v), 90.0 * ((int(u * 7 + v * 3) // 4) % 4))


def mon_vault(builder, u0, u1, v0, v1, name="Monastery Vault"):
    """The crypt's ribbed vault over a bay of the monastery (u0..u1 across, v0..v1 along), on the walls' tops"""
    u, v = (u0 + u1) * 0.5, (v0 + v1) * 0.5
    builder.add(named(name, mon_at(u, v, VAULT_TOP), 0.0, ((v1 - v0) / 8.0, 1.0, (u1 - u0) / 8.0),
                      model={"is_visible": True, "model_name": "gc_crypt_vault"}))


def mon_light(builder, name, position, color, linear=0.09, quadratic=0.032):
    builder.add(named(name, position, point_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": linear, "attenuation_quadratic": quadratic},
        "color": {"ambient": [c * 0.03 for c in color], "diffuse": list(color), "specular": [c * 0.6 for c in color]}}))


SPECTRAL_VIOLET = (0.62, 0.35, 1.0)
# The monastery's own light: the cold blue-green of deep water (the crypt's is violet, the plains' ash-violet)
DROWNED_GREEN = (0.35, 0.85, 0.72)
DROWNED_DARK = (0.12, 0.3, 0.32)


def swinging_censer(builder, name, u, v, chain):
    """A censer swinging on a long chain from the vault across the nave (Scripts/swinging_censer.lua: it swings across
    u and hurts and throws back a king its bowl meets; one with "Still" in its name only sways a little and hurts
    no one). The entity is the chain's top, the pivot; the chain and the censer hang under it; its light follows the
    bowl (the script moves it)"""
    pivot = builder.add(named(name, mon_at(u, v, VAULT_TOP - 0.1), 0.0,
                              script=[{"script_path": "@game/Scripts/swinging_censer.lua"}]))
    builder.add(named(name + " Chain", (0.0, -chain, 0.0), 0.0, (2.2, chain, 2.2),
                      model={"is_visible": True, "model_name": "wrist_chain", "emissive_strength": 0.0,
                             "fade_before_camera_radius": 0.9}), parent=pivot)
    builder.add(named(name + " Bowl", (0.0, -chain, 0.0), 0.0,
                      model={"is_visible": True, "model_name": "mon_censer_hanging", "emissive_strength": 2.4,
                             "fade_before_camera_radius": 1.1}), parent=pivot)
    if not name.startswith("Still"):
        # (the QA, 2026-12-14: a weak telegraph) a trail of drowned-green fire behind the bowl draws its arc in the air -
        # where it swings and how fast (the script makes the bowl glow hottest at the bottom of its swing)
        builder.add(named(name + " Trail", (0.0, -chain - 2.1, 0.0), particle_emitter={
            "is_emitting": True, "particles_per_second": 55.0, "lifetime_seconds": 0.55, "spawn_half_extents": [0.14, 0.1, 0.14],
            "velocity": [0.0, 0.05, 0.0], "velocity_randomness": 0.05, "gravity": [0.0, 0.0, 0.0], "start_size": 0.24,
            "end_size": 0.05, "start_color": [0.5, 1.0, 0.8], "end_color": [0.04, 0.28, 0.26], "intensity": 2.4,
            "max_particles": 60}), parent=pivot)
    builder.add(named(name + " Smoke", (0.0, -chain - 2.0, 0.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 18.0, "lifetime_seconds": 2.2, "spawn_half_extents": [0.15, 0.1, 0.15],
        "velocity": [0.0, 0.4, 0.0], "velocity_randomness": 0.15, "gravity": [0.0, 0.25, 0.0], "start_size": 0.22,
        "end_size": 0.8, "start_color": [0.34, 0.5, 0.48], "end_color": [0.07, 0.11, 0.12], "intensity": 0.7,
        "max_particles": 60}), parent=pivot)
    mon_light(builder, name + " Light", mon_at(u, v, VAULT_TOP - chain - 2.0), DROWNED_GREEN, 0.14, 0.07)
    return pivot


def flame_font(builder, name, u, v):
    """A font of the gods' fire in the reliquary floor (Scripts/flame_font.lua): embers smoulder in it, and every few
    seconds it throws a fire pillar (the projectile 'Monastery Font Fire': a violet glow warns 1.1 s before it bursts)"""
    position = mon_at(u, v)
    font = piece(builder, name, "arena_brazier", position, 0.0, (0.3, 0.45, 0.3), (0.0, 0.45, 0.0), scale=0.65,
                 blocks_camera=False)
    builder.get(font).update(script=[{"script_path": "@game/Scripts/flame_font.lua"}])
    # (the QA, 2026-12-14: the fire gave no warning one could read in a fight) a bright ring on the floor, as wide as
    # the pillar burns, flares round the font 0.6 s before it fires and again as it does (flame_font.lua): a dome of
    # specks squashed flat, thickest at its rim
    builder.add(named(name + " Ring", (0.0, 0.08, 0.0), 0.0, (1.0 / 0.65, 0.04, 1.0 / 0.65), particle_emitter={
        "is_emitting": False, "particles_per_second": 0.0, "lifetime_seconds": 1.0, "spawn_half_extents": [0.1, 0.1, 0.1],
        "velocity": [0.0, 0.35, 0.0], "velocity_randomness": 0.05, "gravity": [0.0, 0.0, 0.0], "start_size": 0.13,
        "end_size": 0.05, "start_color": [1.0, 0.85, 1.0], "end_color": [0.55, 0.2, 1.0], "intensity": 3.2,
        "max_particles": 500, "spawn_shape": 2, "spawn_radius": 1.15}), parent=font)
    builder.add(named(name + " Embers", (position[0], 1.05, position[2]), particle_emitter={
        "is_emitting": True, "particles_per_second": 16.0, "lifetime_seconds": 0.9, "spawn_half_extents": [0.12, 0.03, 0.12],
        "velocity": [0.0, 0.8, 0.0], "velocity_randomness": 0.25, "gravity": [0.0, 0.5, 0.0], "start_size": 0.14,
        "end_size": 0.03, "start_color": [0.72, 0.4, 1.0], "end_color": [0.15, 0.02, 0.3], "intensity": 1.6, "max_particles": 40}))


def add_font_fire(builder):
    """The fonts' fire pillar (as the cultist's, the gods' fire turned violet): its warning and its burst"""
    for source, name, color in (("Pillar Warning", "Font Warning", None), ("Pillar Burst", "Font Burst", None)):
        effect = copy.deepcopy(builder.source[builder.find_source(source)])
        effect.pop("parent", None)
        effect["tag"]["name"] = name
        effect["transform"] = transform((0.0, -100.0, 0.0))
        effect["particle_emitter"].update({"start_color": [0.78, 0.45, 1.0], "end_color": [0.2, 0.02, 0.4]})
        builder.add(effect)
    pillar = copy.deepcopy(builder.source[builder.find_source("Cultist Fire Pillar")])
    pillar.pop("parent", None)
    pillar["tag"]["name"] = "Monastery Font Fire"
    pillar["transform"] = transform((0.0, -100.0, 0.0))
    pillar["projectile"].update({"damage": 30.0, "poise_damage": 30.0, "radius": 1.15, "fuse_seconds": 1.1,
                                 "trail_effect": "Font Warning", "hit_effect": "Font Burst", "trail_particles_per_second": 120.0,
                                 "hit_burst": 160})
    builder.add(pillar)


PORTAL_SCALE = (1.9, 1.5, 1.5)


def local_offset(yaw, offset_x, offset_z):
    """A world offset from a piece turned by 'yaw' in the piece's own frame (the bonfire's respawn_offset is turned
    with it): the engine turns (x, z) by yaw to (x cos + z sin, -x sin + z cos)"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [offset_x * c - offset_z * s, 0.0, offset_x * s + offset_z * c]


def monastery_knight(builder, position, yaw, name):
    """A hollow knight of the monastery: deeper in the world than the plains' guards, so harder (the QA, 2026-12-14: the
    nave's knights fell like the first camp's) - more health, guards half the blows, a posture that takes longer"""
    index = hollow_knight(builder, position, yaw, name)
    entity = builder.get(index)
    entity["health"]["max_health"] = 200.0
    entity["currency_reward"]["amount"] = 170
    entity["melee_enemy"].update({"guard_chance": 0.5, "attack_cooldown_seconds": 0.9, "attack_cooldown_max_seconds": 1.6})
    entity["posture"].update({"max_posture": 95.0, "recover_per_second": 13.0})
    return index


def water_surface(builder, us, vs):
    """Shallow black-green water over the floor of the flooded rooms (monastery_water.py: a 4 m tile, dark, glinting
    with every light), 8 cm deep: the feet stand in it"""
    for u in us:
        for v in vs:
            builder.add(named("Monastery Water", mon_at(u, v, 0.08), 90.0 * ((int(u * 3 + v * 5) // 4) % 4),
                              model={"is_visible": True, "model_name": "mon_water", "emissive_strength": 0.6}))


def add_monastery(builder):
    """The sunken monastery west of the old road (terrain_map.MONASTERY_*: the hill banked round it, its floor at the
    plains' floor): a ruined church of the gods sunk into a hill, the abbot drowned with his flock still preaching in it.
    From the road: violet braziers on a forecourt, a tall broken portal between two buttress pillars, glowing windows
    over the bank, incense smoke rising out of its fallen vault. Inside, west along the frame's v:
      - the narthex (v 0..4): a grave shrine to rest at by the door, a pile of the fallen vault;
      - the nave (v 4..20): pillars, sunken pews, two censers swinging across its middle on long chains (clear of the fog:
        crossing it under a swinging censer was unfair), the moon through the fallen vault of its last bay on a hollow
        knight guarding the fog, the incense rising out of it; two hollow knights and a cultist;
      - the bell chapel off its north side (v 4..12): the great bell hanging, a cultist praying under it;
      - the reliquary off its south side (v 12..20): fonts of the gods' fire burst in turn round a book;
      - the abbot's hall (v 20..36) behind a fog in a second broken portal: the glowing altar between two windows, still
        censers, the Drowned Abbot"""
    add_font_fire(builder)
    # ---- the forecourt and the portal (the way in from the road, east) ----
    for side in (-1.0, 1.0):
        violet_flame(builder, mon_at(side * 3.4, -6.2), "Monastery Gate Flame")
    # (the stair's landing 2 m up, its steps down to the threshold - the ground's slope under them, terrain_map)
    stair_v = (terrain_map.MONASTERY_STAIR[0] + terrain_map.MONASTERY_STAIR[1]) * 0.5
    builder.add(named("Monastery Stair", mon_at(0.0, stair_v), mon_yaw(0.0, -1.0), (1.0, 1.0, 1.0),
                      model={"is_visible": True, "model_name": "mon_stair"}))
    # The portal: a broken arch half again as big (its opening 2.3 m wide, 6 m high) between two buttress pillars
    # (the facade's windows face the road: what is seen from afar)
    # (the QA, 2026-12-14: in the 2.4 m opening the camera was crushed against a jamb 45% of the way through: 3 m wide
    # now, its piers into the buttresses; the hall's portal too - the fog's 3.5 m still closes it)
    mon_arch(builder, 0.0, 0.0, (0.0, -1.0), PORTAL_SCALE, "Monastery Portal")
    for side in (-1.0, 1.0):
        mon_pillar(builder, side * 3.7, 0.0, "Monastery Buttress")
        mon_wall(builder, side * 6.0, 0.0, (0.0, -1.0))
    # ---- the nave's walls; the openings to the chapel (north, v 6) and the reliquary (south, v 14) ----
    for v in (2.0, 6.0, 10.0, 14.0, 18.0):
        if v == 6.0:
            mon_arch(builder, 8.0, v, (-1.0, 0.0))
        else:
            mon_wall(builder, 8.0, v, (-1.0, 0.0))
        if v == 14.0:
            mon_arch(builder, -8.0, v, (1.0, 0.0))
        else:
            mon_wall(builder, -8.0, v, (1.0, 0.0))
    # the wall between the nave and the abbot's hall, its broken portal with the fog
    mon_arch(builder, 0.0, 20.0, (0.0, -1.0), PORTAL_SCALE, "Monastery Hall Portal")
    for side in (-1.0, 1.0):
        mon_pillar(builder, side * 3.7, 20.0, "Monastery Hall Buttress")
        mon_wall(builder, side * 6.0, 20.0, (0.0, -1.0))
    # ---- the abbot's hall ----
    for v in (22.0, 26.0, 30.0, 34.0):
        mon_wall(builder, 8.0, v, (-1.0, 0.0))
        mon_wall(builder, -8.0, v, (1.0, 0.0))
    for u in (-6.0, -2.0, 2.0, 6.0):
        mon_wall(builder, u, 36.0, (0.0, -1.0))
    # (a pillar on the seam behind the altar: the altar's axis, the two windows either side)
    mon_pillar(builder, 0.0, 35.4, "Monastery Altar Pillar")
    for u in (-6.4, 6.4):
        for v in (24.5, 31.5):
            mon_pillar(builder, u, v)
    # ---- the bell chapel (north) and the reliquary (south) ----
    for v in (6.0, 10.0):
        mon_wall(builder, 16.0, v, (-1.0, 0.0))
    for u in (10.0, 14.0):
        mon_wall(builder, u, 4.0, (0.0, 1.0))
        mon_wall(builder, u, 12.0, (0.0, -1.0))
    for v in (14.0, 18.0):
        mon_wall(builder, -16.0, v, (1.0, 0.0))
    for u in (-10.0, -14.0):
        mon_wall(builder, u, 12.0, (0.0, 1.0))
        mon_wall(builder, u, 20.0, (0.0, -1.0))
    # ---- the nave's pillars, its vaults (the last bay's fallen: the moon on its rubble and on the fog) ----
    for v in (4.0, 10.0, 16.0):
        for side in (-1.0, 1.0):
            mon_pillar(builder, side * 4.5, v)
    for v0, v1 in ((0.0, 4.0), (4.0, 10.0), (10.0, 16.0), (16.0, 20.0)):
        if (v0, v1) != (16.0, 20.0):
            mon_vault(builder, -4.5, 4.5, v0, v1)
        mon_vault(builder, 4.5, 8.0, v0, v1, "Monastery Aisle Vault")
        mon_vault(builder, -8.0, -4.5, v0, v1, "Monastery Aisle Vault")
    for v0, v1 in ((20.0, 28.0), (28.0, 36.0)):
        for u0, u1 in ((-8.0, 0.0), (0.0, 8.0)):
            mon_vault(builder, u0, u1, v0, v1)
    mon_vault(builder, 8.0, 16.0, 4.0, 12.0)
    mon_vault(builder, -16.0, -8.0, 12.0, 20.0)
    # ---- floors (the puddled stone: the flood that drowned it has sunk into the floor) ----
    mon_floor(builder, (-6.0, -2.0, 2.0, 6.0), (2.0, 6.0, 10.0, 14.0, 18.0, 22.0, 26.0, 30.0, 34.0))
    mon_floor(builder, (10.0, 14.0), (6.0, 10.0))
    mon_floor(builder, (-10.0, -14.0), (14.0, 18.0))
    # ---- the narthex: a grave shrine of the king's to rest at, the fallen vault's stones ----
    bonfire = builder.copy_named("Gate Bonfire")
    builder.get(bonfire)["tag"]["name"] = "Monastery Bonfire"
    grave_shrine(builder, bonfire)
    # (on the nave's axis between its first pillars, its face to the door: the king kneels to it and rises from it
    # facing down the nave, the moonlit fog at its end in the middle of the view - the QA, 2026-12-15: in the narthex's
    # north corner it faced him out of the door, the camera against the portal's pier, and the rest view a pillar)
    bonfire_yaw = mon_yaw(0.0, -1.0)
    builder.get(bonfire)["transform"] = transform(mon_at(0.0, 5.0), bonfire_yaw)
    # (risen 1.7 m before it at the nave's mouth, clear of the portal for the camera, 3.7 m from the first censer's
    # swing, 12.6 m from the moonlit knight, who sees 9, 14 m from the chapel's knight behind the nave's first pillar)
    bonfire_x, _, bonfire_z = mon_at(0.0, 5.0)
    rise_x, _, rise_z = mon_at(0.4, 3.3)
    builder.get(bonfire)["bonfire"]["respawn_offset"] = local_offset(bonfire_yaw, rise_x - bonfire_x, rise_z - bonfire_z)
    piece(builder, "Monastery Rubble", "mon_rubble", mon_at(-5.6, 2.2), 35.0, (1.5, 0.5, 1.4), (0.0, 0.5, 0.0),
          blocks_camera=False)
    # ---- the nave: sunken pews, the fallen vault's rubble in the moonlight, candles ----
    # (the QA, 2026-12-14: a pew on the main line, a pocket between a pew and a pillar the king was stuck in for 23 s,
    # a 0.9 m gap under a censer and a censer's throw stopped by a pew after 0.5 m. Nothing stands within 2.5 m of a
    # censer's swing (v 7 and 13); each pew is flush with a pillar or a wall (no pocket), the way down the nave at
    # least 3.5 m wide: one in the narthex against the rubble and the first pillar, one between the censers against
    # the north pillar, one along the north aisle's wall)
    for u, v, face, turn in ((-2.6, 2.9, (0.0, -1.0), 4.0), (2.05, 10.0, (0.0, -1.0), -3.0), (7.0, 13.4, (-1.0, 0.0), 2.0)):
        piece(builder, "Monastery Pew", "mon_pew_sunken", mon_at(u, v), mon_yaw(*face) + turn, (1.45, 0.45, 0.45),
              (0.0, 0.45, 0.0), blocks_camera=False)
    # (the fallen vault's stones, clear of the fog's door: 2.7 m wide, from u 1.7)
    piece(builder, "Monastery Rubble", "mon_rubble", mon_at(3.1, 17.2), 120.0, (1.5, 0.5, 1.4), (0.0, 0.5, 0.0),
          scale=0.75, blocks_camera=False)
    builder.add(named("Monastery Moon Dust", mon_at(0.0, 18.0, 4.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 10.0, "lifetime_seconds": 6.0, "spawn_half_extents": [1.8, 3.5, 3.0],
        "velocity": [0.04, -0.08, 0.0], "velocity_randomness": 0.06, "gravity": [0.0, 0.0, 0.0], "start_size": 0.03,
        "end_size": 0.02, "start_color": [0.8, 0.95, 1.0], "end_color": [0.2, 0.32, 0.36], "intensity": 1.6, "max_particles": 80}))
    # The moon through the fallen vault: a shaft of cold light on the water of the last bay, where the knight waits before
    # the fog - with the altar, the brightest thing inside (the QA, 2026-12-14: flat, bright, lilac everywhere)
    builder.add(named("Monastery Moon Shaft", mon_at(0.0, 18.0, 15.0), 0.0, spot_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.02, "attenuation_quadratic": 0.002},
        "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": [0.75, 1.0, 1.15], "specular": [0.8, 1.0, 1.1]},
        "inner_cut_off": 14.0, "outer_cut_off": 24.0}))
    builder.entities[-1]["transform"].update({"rotation": [-90.0, 0.0, 0.0],
                                              "rotation_quaternion": [math.cos(math.radians(-45.0)), math.sin(math.radians(-45.0)), 0.0, 0.0]})
    # The landmark from the road: incense smoke rising out of the fallen vault
    builder.add(named("Monastery Incense Column", mon_at(0.0, 18.0, 6.5), particle_emitter={
        "is_emitting": True, "particles_per_second": 14.0, "lifetime_seconds": 9.0, "spawn_half_extents": [1.4, 0.4, 1.4],
        "velocity": [0.25, 1.6, 0.0], "velocity_randomness": 0.25, "gravity": [0.0, 0.1, 0.0], "start_size": 0.9,
        "end_size": 3.2, "start_color": [0.4, 0.55, 0.55], "end_color": [0.1, 0.12, 0.14], "intensity": 0.55,
        "max_particles": 140}))
    for side, v in ((1.0, 3.0), (-1.0, 17.5)):
        candles(builder, mon_at(side * 6.6, v))
    # The flood: shallow black-green water over the nave, the hall and the side rooms (the narthex, up the threshold,
    # is only puddled), a low mist on it
    water_surface(builder, (-6.0, -2.0, 2.0, 6.0), (6.0, 10.0, 14.0, 18.0, 22.0, 26.0, 30.0, 34.0))
    water_surface(builder, (10.0, 14.0), (6.0, 10.0))
    water_surface(builder, (-10.0, -14.0), (14.0, 18.0))
    for v, half in ((10.0, 9.5), (28.0, 7.5)):
        builder.add(named("Monastery Floor Mist", mon_at(0.0, v, 0.25), particle_emitter={
            "is_emitting": True, "particles_per_second": 9.0, "lifetime_seconds": 7.0, "spawn_half_extents": [half, 0.1, 7.0],
            "velocity": [0.0, 0.02, 0.1], "velocity_randomness": 0.08, "gravity": [0.0, 0.0, 0.0], "start_size": 1.4,
            "end_size": 2.4, "start_color": [0.2, 0.32, 0.34], "end_color": [0.06, 0.1, 0.11], "intensity": 0.35,
            "max_particles": 80}))
    # The nave's dim cold light (the windows' glow on the water), low: the moon, the censers and the candles light it
    for v in (7.0, 17.0):
        mon_light(builder, "Monastery Nave Light", mon_at(0.0, v, 5.5), DROWNED_DARK, 0.07, 0.02)
    # Inside, the world turns dark and cold (Scripts/monastery_mood.lua: the moon's light and the haze blend to the
    # drowned blue-green while the king is in its rooms, and back as he leaves)
    builder.add(named("Monastery Mood", mon_at(0.0, 10.0), script=[{"script_path": "@game/Scripts/monastery_mood.lua"}]))
    # The traps: two censers swinging across the nave's middle, ~6.4 m from their pivots to the bowls (their planes 4 m
    # and more from the fog's door)
    swinging_censer(builder, "Swinging Censer 1", 0.0, 7.0, 4.3)
    swinging_censer(builder, "Swinging Censer 2", 0.0, 13.0, 4.3)
    # ---- the bell chapel ----
    builder.add(named("Monastery Bell", mon_at(12.0, 8.0, VAULT_TOP - 0.2), 25.0,
                      model={"is_visible": True, "model_name": "mon_bell"}))
    mon_light(builder, "Monastery Chapel Light", mon_at(12.0, 8.0, 3.0), (0.3, 0.62, 0.66), 0.12, 0.06)
    candles(builder, mon_at(14.6, 5.6), light=False)
    candles(builder, mon_at(14.6, 10.4), light=False)
    piece(builder, "Monastery Pew", "mon_pew_sunken", mon_at(10.6, 10.6), mon_yaw(1.0, 0.0) + 8.0, (1.45, 0.45, 0.45),
          (0.0, 0.45, 0.0), blocks_camera=False)
    # ---- the reliquary: a row of fonts of fire across it, its book beyond them ----
    # (the QA, 2026-12-14: the book lay 2 m from a font, which burned the king as he read: the fonts stand in a row
    # across the room between the door and the book, crossed between their turns; the book (books.py, at (-15, 16))
    # lies 3.6 m and more from each, out of reach while he reads it)
    for i, (u, v) in enumerate(((-11.4, 13.4), (-11.4, 16.0), (-11.4, 18.6)), 1):
        flame_font(builder, "Monastery Font {}".format(i), u, v)
    mon_light(builder, "Monastery Reliquary Light", mon_at(-12.0, 16.0, 3.2), (0.3, 0.6, 0.64), 0.12, 0.06)
    piece(builder, "Monastery Rubble", "mon_rubble", mon_at(-14.2, 13.0), 200.0, scale=0.6)
    # ---- the abbot's hall: the altar between the windows, still censers either side, candles ----
    piece(builder, "Monastery Altar", "mon_altar", mon_at(0.0, 33.0), mon_yaw(0.0, -1.0), (1.4, 0.9, 1.25), (0.0, 0.9, 0.0),
          blocks_camera=False)
    builder.entities[-1]["model"]["emissive_strength"] = 2.2
    # (the hall's one strong light: the altar behind the abbot rims him for the king coming in from the fog; a cold key
    # high over the fog's side lights his front - the QA: "the boss is unreadable")
    mon_light(builder, "Monastery Altar Light", mon_at(0.0, 31.4, 2.6), (1.15, 0.6, 1.3), 0.06, 0.016)
    mon_light(builder, "Monastery Hall Key Light", mon_at(0.0, 23.0, 5.5), (0.3, 0.6, 0.62), 0.06, 0.02)
    for side in (-1.0, 1.0):
        swinging_censer(builder, "Still Censer {}".format("L" if side < 0 else "R"), side * 3.6, 33.6, 3.2)
        candles(builder, mon_at(side * 2.2, 31.8))
    piece(builder, "Monastery Rubble", "mon_rubble", mon_at(-6.2, 35.0), 70.0, scale=0.7)
    # ---- who keeps it ----
    # (the first in the moonlit bay 4 m out from the fog - under the hall's buttress the camera had no room, the QA,
    # 2026-12-14)
    # (the QA, 2026-12-15: the second knight, 10 m from the bonfire, killed the king as he rose, and the two always fought
    # him together in the first censer's swing. Now one knight keeps the nave, seeing only 9 m: he wakes as the king
    # passes the first censer; the second keeps the bell chapel at its back, 14 m from the bonfire behind the nave's
    # first pillar - a fight of its own for the one who turns in)
    knight = monastery_knight(builder, mon_at(0.6, 15.9), mon_yaw(0.0, -1.0), "Monastery Knight")
    builder.get(knight)["enemy"]["sight_distance"] = 9.0
    monastery_knight(builder, mon_at(14.0, 7.0), mon_yaw(-1.0, -0.1), "Monastery Knight 2")
    for u, v, face in ((12.0, 9.4, (-1.0, -0.4)), (-5.9, 18.3, (0.2, -1.0))):
        cultist = gods_cultist(builder, mon_at(u, v), mon_yaw(*face))
        builder.get(cultist)["tag"]["name"] = "Monastery Cultist" + (" 2" if u < 0 else "")
    # ---- the fog before the hall, the abbot ----
    fog = builder.copy_named("Arena Fog")
    builder.get(fog)["tag"]["name"] = "Monastery Fog"
    builder.get(fog)["transform"] = transform(mon_at(0.0, 20.0), mon_yaw(0.0, 1.0))
    for child in builder.entities:
        if child.get("parent", {}).get("index") == fog and "particle_emitter" in child:
            child["particle_emitter"].update({"start_color": [0.5, 0.38, 0.62], "intensity": 0.3})
    hall_x, _, hall_z = mon_at(0.0, 28.2)
    builder.get(fog)["fog_gate"].update({"arena_center": [hall_x, 0.0, hall_z], "arena_half_extents": [7.9, 6.0, 7.9],
                                         "cutscene": "", "victory_message": "THE ABBOT IS SILENCED"})
    drowned_abbot(builder, mon_at(0.0, 29.0), mon_yaw(0.0, -1.0))


# ========== Books and the court (Tools/books.py, Tools/narrate_books.py) ==========

def wisp(position, color=(1.0, 0.92, 0.7)):
    """The glow of an item lying on the ground, as in souls-likes: a small rising swirl of light"""
    return {"is_emitting": True, "particles_per_second": 28.0, "lifetime_seconds": 1.1, "spawn_half_extents": [0.08, 0.05, 0.08],
            "velocity": [0.0, 0.55, 0.0], "velocity_randomness": 0.25, "gravity": [0.0, 0.3, 0.0], "start_size": 0.12,
            "end_size": 0.02, "start_color": list(color), "end_color": [0.3, 0.2, 0.5], "intensity": 2.4, "max_particles": 60}


def voice_seconds(book_id):
    import wave
    path = PROJECT / "res" / "Sounds" / "Voice" / (book_id + ".wav")
    if not path.exists():
        return 0.0
    with wave.open(str(path)) as audio:
        return audio.getnframes() / audio.getframerate() + 1.0


def pickup(name, position, book_id, title, text):
    return named(name, position, particle_emitter=wisp(position), pickup={
        "item_id": book_id, "display_name": title, "prompt": "Pick up   [E]", "interact_distance": 1.8,
        "read_text": text, "voice_sound": "@game/Sounds/Voice/" + book_id + ".wav", "read_seconds": voice_seconds(book_id),
        "pickup_sound": ""})


def add_books(builder):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from books import BOOKS
    for book_id, (title, where, text) in BOOKS.items():
        if where == "throne":
            builder.add(pickup(title, (1.6, 0.15, THRONE_Z - 2.2), book_id, title, text))
        elif where.startswith("monastery:"):
            # lying in the sunken monastery, at (u, v) of its own frame
            u, v = (float(n) for n in where[10:].split(","))
            builder.add(pickup(title, mon_at(u, v, 0.15), book_id, title, text))
        elif where.startswith("drop:"):
            # A template far below the world, copied where its enemy falls (the engine's Loot Drop)
            template = "Loot " + title
            builder.add(pickup(template, (0.0, -100.0, 0.0), book_id, title, text))
            enemy = next(e for e in builder.entities if e["tag"]["name"] == where[5:] and "health" in e)
            enemy["loot_drop"] = {"pickup_template": template, "chance": 1.0, "only_once": True}


def add_court_npcs(builder):
    """The lich (who reads the found books aloud) and the butler, by the throne"""
    for name, model, position, yaw in (("Court Lich", "court_lich", (-3.2, 0.0, THRONE_Z - 2.5), 200.0),
                                       ("Court Butler", "court_butler", (3.4, 0.0, THRONE_Z - 2.8), 160.0)):
        builder.add(named(name, position, yaw, model={"is_visible": True, "model_name": model},
                          animator={"current_animation_name": "Idle"}))


# ========== The level ==========

# The slabs lie a little above the terrain's flattened ground (both at 0 flickered through each other)
FLOOR_LIFT = 0.06
NAVE_HALF = 9.0        # the crypt's walls (gothic_kit_generator.py pieces: walls 4 m long, 8 m high)
COLUMN_X = 4.5
BAY_ROWS = (2.0, 10.0, 18.0, 26.0, 34.0)
VAULT_TOP = 7.9        # where the columns' capitals end and the ribs of the vault start


# A crypt wall piece's box: its pilasters and blind arches stand 1.05 m out of the wall's line on the inner side (the
# piece's -Z), so the box reaches out to them - with a box only around the line (0.5 m) the player walked into the
# pilasters and the camera slid along inside them, the review 2026-12-07
CRYPT_WALL_HALF = (2.0, 4.0, 0.8)
CRYPT_WALL_OFFSET = (0.0, 4.0, -0.27)


def gothic_wall_line(builder, start, end, yaw, name="Crypt Wall", skip=()):
    """4 m gothic wall pieces from 'start' to 'end' (x, z), their inner face (the blind arches) turned by 'yaw'
    (0: facing -Z, 180: +Z, -90: +X, 90: -X)"""
    (x0, z0), (x1, z1) = start, end
    count = max(1, round(math.hypot(x1 - x0, z1 - z0) / 4.0))
    for i in range(count):
        if i in skip:
            continue
        t = (i + 0.5) / count
        piece(builder, name, "gc_crypt_wall", (x0 + (x1 - x0) * t, 0.0, z0 + (z1 - z0) * t), yaw, CRYPT_WALL_HALF,
              CRYPT_WALL_OFFSET)


def candles(builder, position, light=True):
    piece(builder, "Candles", "gc_candles", position)
    if light:
        builder.add(named("Candle Light", (position[0], position[1] + 0.9, position[2]), point_light={
            "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.14, "attenuation_quadratic": 0.09},
            "color": {"ambient": [0.01, 0.006, 0.003], "diffuse": [0.75, 0.45, 0.22], "specular": [0.3, 0.2, 0.1]}}))


# ========== Landmarks and set dressing (props_upgrade_generator.py, Meshy; first places: props_upgrade_placements.py) ==========

# Each model's own box (half extents, offset; None: the half's height over the pivot), from the bounds the generator
# prints: the transform's scale scales it. What hangs overhead or lies flat has none
UPGRADE_COLLIDERS = {
    "lm_god_statue": ((9.5, 4.0, 10.5), None),        # the plinth walled up to 8 m: the statue is not climbed
    "lm_titan_ribs": ((1.5, 1.5, 20.0), None),        # only the spine: the player rides under the arching ribs
    "lm_titan_skull": ((6.0, 3.5, 5.0), None),
    "lm_cathedral": ((26.0, 20.0, 26.0), None),       # on the crags beyond reach anyway
    "lm_chain_pillar": ((2.2, 8.0, 2.5), None),
    "lm_aqueduct": ((18.0, 8.0, 3.5), None),
    "lm_dead_tree": ((1.2, 4.0, 1.2), None),          # the trunk
    "wd_siege_engine": ((3.5, 2.0, 2.3), None),
    "wd_spear_field": ((1.4, 1.0, 1.3), None),
    "cr_kneeling_knight": ((0.6, 1.25, 0.9), None),
    "cr_ossuary_wall": ((1.5, 1.75, 0.6), None),
    "cr_candle_cluster": ((0.7, 0.4, 0.7), None),
    "tr_chandelier_fallen": ((1.5, 0.35, 1.5), None),
    "rd_wayside_shrine": ((0.6, 1.3, 0.55), None),
    "rd_cairn": ((0.6, 1.1, 0.5), None),
    "ar_chained_statue": ((1.2, 3.0, 0.9), None),
}
# Low or slim things the camera looks past (as the crypt's sarcophagi): a kneeling stone knight in an aisle pulled the
# camera in to the king's back every time he passed it
UPGRADE_SEE_THROUGH = ("cr_candle_cluster", "tr_chandelier_fallen", "wd_spear_field", "cr_kneeling_knight", "rd_cairn",
                       "rd_wayside_shrine")
# The far silhouettes: the haze lies only lightly over them
FAR_LANDMARK = {"fog_amount": 0.55, "emissive_strength": 1.0}
# The giants of the plains 40-90 m off the road: fogged fully at that distance they were lost in the haze (the first
# frames from the crypt's gate); a little less, they stand as layered silhouettes
GIANT_LANDMARK = {"fog_amount": 0.72}


def upgrade_piece(builder, name, model, position, yaw, scale=1.0, look=None, solid=True):
    """One landmark or prop of the upgrade pass with its own box (UPGRADE_COLLIDERS); 'look': more model settings"""
    half, offset = UPGRADE_COLLIDERS.get(model, (None, None)) if solid else (None, None)
    index = piece(builder, name, model, position, yaw, half, offset, scale=scale,
                  blocks_camera=model not in UPGRADE_SEE_THROUGH)
    if index is not None and look:
        builder.get(index)["model"].update(look)
    return index


def warm_light(builder, name, position, strength=1.0, height=0.9):
    """A candle-warm point light over a mound of candles (as candles(), a little stronger: a mound of tens of them)"""
    builder.add(named(name, (position[0], position[1] + height, position[2]), point_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.12, "attenuation_quadratic": 0.07},
        "color": {"ambient": [0.012, 0.007, 0.003], "diffuse": [0.9 * strength, 0.52 * strength, 0.24 * strength],
                  "specular": [0.35, 0.22, 0.1]}}))


def add_landmarks(builder):
    """What gives the plains their scale, laid out for the two views the player gets first - from the crypt's gate down
    the road, and from the road itself: on the left (east) hills a kneeling god of the church 30 m tall turned to the
    road, the gods' great chains and an aqueduct of the old realm going into the eastern mountains; on the right (west)
    the fallen titan, his spine along the plains and his skull turned to the road; on the south-western crags the church's
    cathedral as a far silhouette; east of the road the field of the lost war round its sword graves. The rider's lane
    (RIDER_LANE), the camps' rings (CAMPS) and the monastery's approach (x -20..-10, z ~-20) stay clear; the plains'
    terrain lifts each one (stand_on_terrain), the y given is its sink into the ground"""
    # The god kneels on the eastern hills, 44 m from the road: from the crypt's gate he fills the left third, the road
    # running past his knee (his plinth, 21 x 19 m, ends 8 m short of the golem's ruins)
    upgrade_piece(builder, "Kneeling God", "lm_god_statue", (44.0, -0.4, -64.0), 90.0, look=GIANT_LANDMARK)
    # The fallen titan: his spine runs south along the western plains, the ribs arching over the ground a horse rides
    # under; his skull lies where they end in the north, turned to the road (it closes the view west of the second camp)
    upgrade_piece(builder, "Titan Ribs", "lm_titan_ribs", (-44.0, -1.5, -104.0), 8.0, look=GIANT_LANDMARK)
    upgrade_piece(builder, "Titan Skull", "lm_titan_skull", (-40.0, -1.0, -72.0), -70.0, look=GIANT_LANDMARK)
    # On the south-western crags the church's cathedral, beyond the Warden's court: the goal seen from the whole road
    upgrade_piece(builder, "Cathedral of the Gods", "lm_cathedral", (-72.0, 0.0, -196.0), -150.0, look=FAR_LANDMARK)
    # The gods' great chains staked into the plains, pulling south towards the god beyond the fog: one by the golem's
    # ruins (cover in its fight, 10 m from its home), one east of the road before the court
    upgrade_piece(builder, "Great Chain Pillar", "lm_chain_pillar", (30.0, -0.2, -38.0), 10.0)
    upgrade_piece(builder, "Great Chain Pillar", "lm_chain_pillar", (44.0, -0.2, -104.0), -15.0, scale=0.9, look=GIANT_LANDMARK)
    # The old realm's aqueduct running into the eastern mountains behind the golem (x 53-61, under the cliffs)
    upgrade_piece(builder, "Aqueduct", "lm_aqueduct", (57.0, -0.5, -36.0), 90.0, look=GIANT_LANDMARK)
    # Huge dead trees: one framing the crypt's gate on the east (the first thing seen leaving it), one west beyond the
    # monastery, one by the court's east corner
    for x, z, yaw, scale in ((26.0, -8.0, 120.0, 0.85), (-44.0, -50.0, 40.0, 1.0), (34.0, -114.0, 200.0, 1.1)):
        upgrade_piece(builder, "Great Dead Tree", "lm_dead_tree", (x, -0.3, z), yaw, scale=scale)
    # The lost war's field round the sword graves at (26, -76): a wrecked trebuchet, spears stuck in the ground (out of
    # the third camp's ring, west of Hollow Knight 4's ground)
    upgrade_piece(builder, "Wrecked Trebuchet", "wd_siege_engine", (34.0, -0.2, -84.0), 30.0)
    for x, z, yaw, scale in ((28.5, -81.0, 10.0, 1.0), (38.0, -91.0, 130.0, 1.1), (31.0, -90.5, 250.0, 0.9)):
        upgrade_piece(builder, "Spear Field", "wd_spear_field", (x, -0.1, z), yaw, scale=scale)


def add_memorials(builder):
    """Traces of the funeral procession, away from the central road and the mounted patrol.
    Positions use terrain-relative heights. Boxes follow the solid body, excluding projecting trim."""
    def relic(key, label, x, y, z, yaw, half=None, scale=1.0, offset=None):
        index = piece(builder, label, "gc_relic_" + key, (x, y, z), yaw, half, offset, scale=scale,
                      blocks_camera=bool(half and half[1] >= 0.9))
        if half and half[1] < 0.9:
            builder.get(index)["model"]["fade_before_camera_radius"] = 0.85

    # Last rites outside the gate. Keep the horse's approach open on the east.
    relic("procession", "Bearers of the King", -8.7, -0.07, -2.5, -26, (2.05, 2.1, 0.65))
    relic("urns", "Ashes of the Court", -7.5, 0, -3.5, -22, (0.32, 0.41, 0.3))
    relic("candles", "Spent Candles", -6.5, 0, -3.25, 12)
    relic("cenotaph", "Raven Cenotaph", 7.6, -0.04, -2.6, 35, (0.35, 1.4, 0.31))
    relic("tomes", "Register of the Dead", 6.5, 0, -3.25, 34, (0.29, 0.65, 0.24))
    relic("reliquary", "Court Reliquary", -7.32, 0, 16.62, -90, (0.32, 0.7, 0.31))
    relic("cart", "Stranded Funeral Cart", -10.6, -0.19, -10.4, -62, (1.55, 1.1, 0.86))
    relic("coffer", "Spilled Ossuary", -7.3, -0.12, -9.5, -42, (0.79, 0.52, 0.75), 0.81)

    # Spoils of the church, then the remains of the titans beyond the battlefield.
    relic("bell", "Silenced Bell", -15.6, -0.17, -4.7, -40, (1.48, 1.32, 1.11))
    relic("wheel", "Judgement Wheel", 12.4, -0.12, -38.2, 104, (0.55, 1.2, 0.29))
    relic("sun", "Sun in Chains", 14.4, -0.36, -52.8, 118, (1.88, 2.3, 0.73))
    relic("helm", "Helm of the Fallen", 15.0, -0.65, -73.6, 131, (1.93, 2.7, 1.82))
    relic("crown", "Crown of the Usurper", -15.1, -0.95, -101.5, -137, (3.85, 2.9, 3.03))

    # The church's court of judgement and the abandoned chapel of hours.
    relic("stocks", "Pillory", 14.8, -0.13, -38.5, 158, (0.9, 0.96, 0.48))
    relic("gallows", "Iron Gibbet", 17.8, -0.25, -38.9, 168, (0.48, 2.26, 0.45), offset=(-0.97, 2.26, 0))
    relic("altar", "Table of Offerings", 12.3, -0.22, -51.8, 118, (1.24, 0.69, 0.23))
    relic("votive", "Last Offering", 12.0, -0.16, -49.95, 230, (0.38, 1.08, 0.45))
    relic("sundial", "Stopped Dial", 24.0, -0.16, -19.0, 83, (0.28, 0.57, 0.28))
    relic("astrolabe", "Silent Heavens", 27.1, -0.2, -16.7, 139, (0.45, 1.28, 0.45))
    relic("cradle", "Glass of Hours", 25.35, -0.25, -25.4, 67, (1.78, 0.85, 0.86))

    # Siege debris east of the road. The hearse marks the final bend before the court.
    relic("ballista", "Broken Ballista", 33.6, -0.36, -99.5, 62, (1.58, 1.22, 1.92))
    relic("hearse", "Last Procession", 7.4, -0.33, -112.65, 62, (1.24, 0.75, 0.8))
    relic("raven", "Watchful Raven", -7.2, -0.12, -114.05, -130, (0.38, 0.75, 0.32))
    for side in (-1, 1):
        relic("beacon", "Cold Beacon", side * 4.65, -0.03, -121.0, 180, (0.42, 1.55, 0.41))

    # Below the hanging bell, a pipe organ against the chapel's east wall.
    relic("organ", "Choir of Pipes", -25.3, 0, -8.75, 90, (2.12, 3.0, 0.79), 0.85)
    relic("harness", "Abandoned Saddle", 10.1, -0.07, -5.5, 65, (0.73, 0.72, 0.3))
    relic("thorns", "Thorn Grave", -8.7, -0.15, -112.7, -136, (0.31, 0.67, 0.3))
    relic("fountain", "Dry Font", 14.3, -0.18, -5.3, 142, (1.86, 1.28, 1.85))
    relic("axe", "Stone Splitter", -34.4, -0.48, -54.7, -84, (1.9, 2.8, 1.03))

    relic("cage", "Fallen Cage", 20.7, -0.29, -39.9, 153, (1.01, 1.2, 0.94), 0.8)
    relic("chalice", "Cup of Chains", 20.1, -0.29, -54.0, 115, (1.2, 2.45, 1.23), 0.87)
    relic("gauntlet", "Empty Grasp", -19.0, -0.65, -94.1, 21, (1.53, 1.46, 3.2))
    relic("dragon", "Horned Skull", 47.6, -1.3, -89.6, 116, (2.91, 2.9, 3.01), 0.87)
    relic("tomb", "Tomb of the Regents", -12.8, -0.27, -6.9, -94, (1.3, 1.22, 1.33), 0.79)


def dress_road(builder):
    """The old road's wayside shrines and cairns, either side of it every ~20-40 m: a pair at the crypt's gate, a pair
    where the rider's lane ends, one before each camp's mouth and the court's fog. They stand 7 m out (the road is 10 m
    wide), never in the rider's lane, a camp's mouth (between its standards) or beside a lantern or a rune stone"""
    for model, x, z, yaw in (
            # (first seen from the crypt's gate, each side of the road)
            ("rd_wayside_shrine", 7.2, -17.5, 90.0),
            # (the cairn on the west marks the turn-off to the sunken monastery, north of its way in; at (-10.6, -30) it
            # stood inside the ring the rider wheels round the king in, ~17 m round (-6, -40))
            ("rd_cairn", -9.8, -15.5, -80.0),
            # (the rider's lane ends at z -62: a gate of two stones past it; a shrine at -70 stood 1 m from a lantern)
            ("rd_cairn", 7.8, -64.0, 100.0),
            # (round 19 of the rider's review: at (-7.6, -66) it was where he galloped into it riding out south)
            ("rd_wayside_shrine", -9.2, -68.0, -90.0),
            ("rd_cairn", -7.6, -96.0, -100.0), ("rd_wayside_shrine", 7.2, -106.0, 90.0), ("rd_cairn", 6.6, -117.0, 80.0)):
        name = "Wayside Shrine" if model == "rd_wayside_shrine" else "Road Cairn"
        assert not in_rider_lane(x, z, 0.8) and math.hypot(x - RIDER_RING[0], z - RIDER_RING[1]) > RIDER_RING[2], name
        upgrade_piece(builder, name, model, (x, 0.0, z), yaw)


def dress_crypt_relics(builder):
    """The aisles of the crypt (sarcophagi at x +-6.9, z 6/14/22/30; columns at x +-4.5): stone knights kneeling to the
    nave in the bays at z 10 and 26, their backs to the wall (1.1 m left to the column: no pocket to be caught in);
    ossuary niches in the blind arches behind the first and third sarcophagi; mounds of candles lighting the aisles
    warm against the violet; chains hanging from the aisles' vaults"""
    for side in (-1.0, 1.0):
        for z in (10.0, 26.0):
            upgrade_piece(builder, "Kneeling Stone Knight", "cr_kneeling_knight", (side * 7.15, 0.0, z), 90.0 * side)
        for z in (6.0, 22.0):
            upgrade_piece(builder, "Ossuary", "cr_ossuary_wall", (side * 8.3, 0.0, z), 90.0 * side)
    # (a mound at 6.9, 2.6 stood in the urns and the violet brazier of the gate's corner: the east one moves to the
    # throne's end, a pair framing the dais)
    for x, z, yaw in ((-6.9, 18.0, 30.0), (6.9, 34.0, 200.0), (-6.9, 34.0, 110.0)):
        upgrade_piece(builder, "Candle Mound", "cr_candle_cluster", (x, 0.0, z), yaw)
        warm_light(builder, "Candle Mound Light", (x, 0.0, z), 1.0, 1.0)
    for x, z, yaw in ((-6.9, 14.0, 0.0), (6.9, 30.0, 70.0)):
        builder.add(named("Hanging Chains", (x, VAULT_TOP, z), yaw, model={"is_visible": True, "model_name": "cr_hanging_chains"}))


def dress_throne_hall(builder):
    """The throne's end: the king's tapestries either side of the stained glass window, a chandelier of candles hanging
    over the nave (its warm light on the floor before the court) and one fallen into the east aisle long ago"""
    for x in (-5.3, 5.3):
        builder.add(named("Royal Tapestry", (x, 7.7, CRYPT_TO_Z - 0.8), 0.0,
                          model={"is_visible": True, "model_name": "tr_tapestry", "emissive_strength": 0.0}))
    builder.add(named("Chandelier", (0.0, VAULT_TOP, 22.0), 0.0,
                      model={"is_visible": True, "model_name": "tr_chandelier", "emissive_strength": 1.0}))
    warm_light(builder, "Chandelier Light", (0.0, VAULT_TOP - 3.2, 22.0), 0.8, 0.0)
    # (low: the king sees over it; from the column's face to the wall, no gap to be caught in)
    upgrade_piece(builder, "Fallen Chandelier", "tr_chandelier_fallen", (6.6, 0.0, 18.0), 15.0)


def add_crypt(builder):
    """The dead king's crypt: a gothic nave of clustered columns under ribbed vaults, aisles of sarcophagi lit by
    candles, the throne on its dais under a stained glass window, the gate south to the plains"""
    rng_crypt = random.Random(17)
    builder.add(named("Floor Crypt", (0.0, 0.0, 20.0), box_collider=collider((CRYPT_HALF_WIDTH, 0.15, 20.0), (0.0, -0.15, 0.0))))
    for x in (-8.0, 8.0):
        for z in (8.0, 24.0, 40.0):
            piece(builder, "Crypt Floor", "gc_crypt_floor", (x, FLOOR_LIFT, z))
    w, z0, z1 = NAVE_HALF, CRYPT_FROM_Z, CRYPT_TO_Z
    gothic_wall_line(builder, (-w, z0), (-w, z1), -90.0)
    gothic_wall_line(builder, (w, z0), (w, z1), 90.0)
    # The north wall: the stained glass window in its middle, behind the throne
    for x in (-7.0, -3.5, 3.5, 7.0):
        piece(builder, "Crypt Wall", "gc_crypt_wall", (x, 0.0, z1), 0.0, CRYPT_WALL_HALF, CRYPT_WALL_OFFSET)
    piece(builder, "Stained Glass Window", "gc_stained_window", (0.0, 0.0, z1 - 0.1), 0.0)
    # The king's banners down the nave's walls, his crown on crimson, and dust drifting in the window's light
    for z in (10.0, 18.0, 26.0, 34.0):
        for side, yaw in ((-1.0, 90.0), (1.0, -90.0)):
            builder.add(named("King's Banner", (side * (w - 0.65), 7.2, z), yaw,
                              model={"is_visible": True, "model_name": "gc_king_banner", "emissive_strength": 0.8}))
    builder.add(named("Window Dust", (0.0, 4.0, z1 - 3.0), particle_emitter={
        "is_emitting": True, "particles_per_second": 14.0, "lifetime_seconds": 7.0, "spawn_half_extents": [2.6, 3.0, 2.2],
        "velocity": [0.05, -0.04, 0.0], "velocity_randomness": 0.08, "gravity": [0.0, 0.0, 0.0], "start_size": 0.025,
        "end_size": 0.02, "start_color": [1.0, 0.78, 0.9], "end_color": [0.4, 0.2, 0.4], "intensity": 1.6, "max_particles": 120}))
    # The window's colored light on the throne and the dais
    builder.add(named("Window Light", (0.0, 5.0, z1 - 3.0), point_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.05, "attenuation_quadratic": 0.012},
        "color": {"ambient": [0.03, 0.01, 0.03], "diffuse": [0.85, 0.35, 0.75], "specular": [0.6, 0.3, 0.6]}}))
    # The south wall with the gate: a wall piece over the opening
    for x in (-7.0, -4.0, 4.0, 7.0):
        piece(builder, "Crypt Wall", "gc_crypt_wall", (x, 0.0, z0), 180.0, CRYPT_WALL_HALF, CRYPT_WALL_OFFSET)
    builder.add(named("Gate Lintel", (0.0, 4.6, z0), 180.0, (1.0, 0.45, 1.0), model={"is_visible": True, "model_name": "gc_crypt_wall"}))
    # The portal the plains see: buttresses, stepped pointed arches, a gable with a dark rose, the gate swung in
    builder.add(named("Gate Portal", (0.0, 0.0, z0 - 1.3), 180.0, model={"is_visible": True, "model_name": "gc_portal"}))
    for side in (-1.0, 1.0):
        violet_flame(builder, (side * 4.8, 0.0, z0 - 3.4), "Gate Flame")
    for side in (-1.0, 1.0):
        builder.add(named("Gate Pier", (side * 3.0, 0.0, z0), box_collider=collider((1.0, 4.0, 0.5))))
    # The nave: clustered columns and the ribbed vault over the nave and the aisles
    for z in BAY_ROWS:
        for side in (-1.0, 1.0):
            # (they block the camera again: turning round in an aisle it ended inside one, the review 2026-12-05; the
            # camera's thick five-line probe no longer flickers at their edges; a little wider than the shaft. Pushed
            # right up to the king by one, the camera rises over his head and hides him - FollowCameraSystem)
            piece(builder, "Crypt Column", "gc_crypt_column", (side * COLUMN_X, 0.0, z), 0.0, (0.6, 4.0, 0.6), (0.0, 4.0, 0.0))
    bays = list(zip(BAY_ROWS, BAY_ROWS[1:])) + [(BAY_ROWS[-1], z1)]
    for z_from, z_to in bays:
        depth = (z_to - z_from) / 8.0
        middle = (z_from + z_to) * 0.5
        builder.add(named("Crypt Vault", (0.0, VAULT_TOP, middle), 0.0, (COLUMN_X * 2.0 / 8.0, 1.0, depth),
                          model={"is_visible": True, "model_name": "gc_crypt_vault"}))
        for side in (-1.0, 1.0):
            builder.add(named("Aisle Vault", (side * (COLUMN_X + w) * 0.5, VAULT_TOP, middle), 0.0, ((w - COLUMN_X) / 8.0, 0.8, depth),
                              model={"is_visible": True, "model_name": "gc_crypt_vault"}))
    builder.add(named("Gate Vault", (0.0, VAULT_TOP, (z0 + BAY_ROWS[0]) * 0.5), 0.0, (w * 2.0 / 8.0, 1.0, 0.3),
                      model={"is_visible": True, "model_name": "gc_crypt_vault"}))
    # The aisles: the king's fallen knights in their sarcophagi, candles at their heads
    for side in (-1.0, 1.0):
        for z in (6.0, 14.0, 22.0, 30.0):
            piece(builder, "Sarcophagus", "gc_sarcophagus", (side * 6.9, 0.0, z), 90.0, (0.55, 0.6, 1.25), (0.0, 0.6, 0.0),
                  blocks_camera=False)
            candles(builder, (side * 6.9, 0.0, z + 1.75))
    # Iron candelabras in the nave between the columns, urns of the court at the aisles' ends, bones by the walls
    for z in (6.0, 22.0):
        for side in (-1.0, 1.0):
            piece(builder, "Candelabra", "gc_candelabra", (side * 2.6, 0.0, z), rng_crypt.uniform(0, 360), (0.2, 1.0, 0.2), (0.0, 1.0, 0.0),
                  blocks_camera=False)
    for side in (-1.0, 1.0):
        piece(builder, "Urns", "gc_urns", (side * 7.8, 0.0, 36.5), 90.0 * side, (0.3, 0.5, 0.9), (0.0, 0.5, 0.0))
        piece(builder, "Urns", "gc_urns", (side * 7.8, 0.0, 2.2), 90.0 * side, (0.3, 0.5, 0.9), (0.0, 0.5, 0.0))
        for z in (10.0, 26.0):
            piece(builder, "Bones", "gc_bones", (side * 8.2, 0.0, z), rng_crypt.uniform(0, 360))
    # The throne on its dais, candles and violet fire at its sides
    piece(builder, "Throne Dais", "gc_throne_dais", (0.0, 0.0, THRONE_Z), 180.0, (2.4, 0.3, 1.9), (0.0, 0.3, 0.0),
          blocks_camera=False)
    # (the camera swung behind it rose over its 3.4 m back and looked down on the king - the user, 2026-12-04: by the
    # throne "the camera shouldn't change like that")
    piece(builder, "Throne of the Dead King", "arena_throne", (0.0, 0.6, THRONE_Z + 0.4), 180.0, (1.55, 1.7, 1.53),
          blocks_camera=False)
    for side in (-1.0, 1.0):
        # (named apart: the awakening makes them flare as the king rises - awakening.lua)
        violet_flame(builder, (side * 3.6, 0.0, THRONE_Z - 1.5), "Throne Flame " + ("Left" if side < 0 else "Right"))
        candles(builder, (side * 2.0, 0.6, THRONE_Z - 1.4), light=False)
        piece(builder, "Knight Statue", "arena_knight_statue", (side * 7.3, 0.0, 37.0), -90.0 * side, (1.22, 1.9, 1.33))
        violet_flame(builder, (side * 6.5, 0.0, 3.0))
    # The game opens on the king's awakening (Scripts/awakening.lua plays it), three shots cut together (next_shot):
    # (a) 4 s, a crane from over the dais down the nave to the king kneeling where he fell - the place, then the man;
    # (b) 3.2 s, low and close before him as he rises, a slow push, his eyes kindling and the violet fires flaring;
    # (c) 5 s, over his right shoulder the throne and the court revealed as the camera draws back, the knights kneeling
    #     to their risen king, the game's name; it ends where the game's camera takes over, behind him
    # (every camera stays on the king's right, -X, of the line from him to the throne: he always faces screen right.
    # The review, 2026-12-05: one 8 s move with an idle king who popped into the kneel at 3.2 s, the helmet cut by the
    # frame's edge, a hard cut to black, and a game camera that started in front of him - turned round)
    px, _, pz = PLAYER_START
    shots = (
        # (aimed at his hips, kneeling: the view tilts down enough to show the knights below the crane whole)
        ("Awakening", 4.0, {"look_at_entity": "Player", "look_at_bone": "Hips", "look_at_height": 0.0,
                            "animation_at_seconds": 60.0, "fade_seconds": 1.0, "next_shot": "Awakening Rise"},
         # (high enough that the two knights standing guard below are seen whole, not cut at the neck by the bar)
         ((px - 0.6, 5.2, THRONE_Z - 0.8), (px - 1.2, 3.6, pz + 6.4), (px - 1.4, 2.5, pz + 3.5))),
        # (nearly square on to his face, a little to his right: further round, the greatsword he raises crossed it)
        ("Awakening Rise", 3.2, {"look_at_entity": "Player", "look_at_bone": "Chest", "look_at_height": 0.3,
                                 "animation_at_seconds": 0.8, "next_shot": "Awakening Reveal"},
         ((px - 0.5, 0.55, pz + 2.8), (px - 0.45, 0.7, pz + 2.25))),
        ("Awakening Reveal", 5.0, {"look_at_entity": "Throne of the Dead King", "look_also_at_entity": "Player",
                                   "look_at_height": 1.5, "title": "GRAVE CROWN", "title_seconds": 3.5,
                                   "crowd_animation_entity": "Court Knight", "crowd_animation_name": "Rest",
                                   "crowd_animation_at_seconds": 1.0, "fade_seconds": 1.0,
                                   "animation_entity": "", "hold_animation_first_frame": False},
         # (wide enough from the start that his cape doesn't hide the left knight as the court kneels)
         ((px - 1.6, 1.9, pz - 2.6), (px - 1.1, 2.1, pz - 3.6), (px - 0.6, 2.3, pz - 4.5))),
    )
    # A faint cold light over where he wakes, before him: the king stands out of the dark nave (the bonfire, off to the
    # side, stays the brightest thing)
    builder.add(named("Waking Light", (px - 0.8, 2.8, pz + 1.8), point_light={
        "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.35, "attenuation_quadratic": 0.45},
        "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": [0.42, 0.36, 0.62], "specular": [0.3, 0.26, 0.45]}}))
    for name, seconds, settings, points in shots:
        # (the king kneels from the first frame - the first frame of Stand_Up held - until the rise; the first shot's
        # animation time lies past its end, so the held kneel carries into the next shot, which lets it go)
        cutscene = {"duration_seconds": seconds, "animation_entity": "Player", "animation_name": "Stand_Up",
                    "hold_animation_first_frame": True, "can_be_skipped": True, "video_file": ""}
        cutscene.update(settings)
        extra = {"script": [{"script_path": "@game/Scripts/awakening.lua"}]} if name == "Awakening" else {}
        shot = builder.add(named(name, cutscene=cutscene, **extra))
        for i, point in enumerate(points):
            builder.add(named("Camera Point {}".format(i + 1), point), parent=shot)
    bonfire = builder.copy_named("Shrine Bonfire")
    builder.get(bonfire)["tag"]["name"] = "Crypt Bonfire"
    grave_shrine(builder, bonfire)
    builder.get(bonfire)["transform"] = transform(CRYPT_BONFIRE)
    # (risen from it into the nave, facing the throne)
    builder.get(bonfire)["bonfire"]["respawn_offset"] = [1.5, 0.0, 0.9]
    dress_crypt_relics(builder)
    dress_throne_hall(builder)
    add_court(builder)
    court_knight_ally(builder)


# The rider of the church's lane along the west edge of the old road (undead_horseman at (-6, -52) charges up and down
# it at 9.5 m/s, 9 m past the king each time; in the test he wheeled round as far as x -9.6): nothing tall or solid
# stands in x from..to, z from..to, and what marks the road there stands 2 m back from it (the plains bonfire at x -10
# stays: a landmark the rider wheels round)
RIDER_LANE = (-9.0, -3.0, -62.0, -20.0)
# and the ring he wheels round the king in between his charges (x, z, radius): no new solid thing in it
RIDER_RING = (-6.0, -40.0, 17.0)


def in_rider_ring(x, z, half=0.0):
    return math.hypot(x - RIDER_RING[0], z - RIDER_RING[1]) < RIDER_RING[2] + half


# the ground round the rider's home where he fights a king who came to him (x, z, radius) - round 18 of his review: a
# king by the Rune Stone and the Statue of the Old Faith 9 m from home got no charge in 45 s (every line blocked)
RIDER_HOME = (-6.0, -52.0, 15.0)


def in_rider_home(x, z, half=0.0):
    return math.hypot(x - RIDER_HOME[0], z - RIDER_HOME[1]) < RIDER_HOME[2] + half


def out_of_rider_ring(x, z, half):
    """A scattered solid thing moved out along its line from the ring's middle until its box clears the ring"""
    dx, dz = x - RIDER_RING[0], z - RIDER_RING[1]
    d = math.hypot(dx, dz)
    least = RIDER_RING[2] + half
    if d >= least or d < 1e-3:
        return x, z
    return RIDER_RING[0] + dx / d * least, RIDER_RING[1] + dz / d * least


def in_rider_lane(x, z, margin=0.0):
    return RIDER_LANE[0] - margin <= x <= RIDER_LANE[1] + margin and RIDER_LANE[2] - margin <= z <= RIDER_LANE[3] + margin


def clear_of_camps(x, z, radius):
    """A solid thing scattered on the plains moved out to 'radius' from a camp's middle: the camps keep an open ring
    round them to ride (a boulder 9 m from the first camp's fire closed its north side, QA 2026-12-14)"""
    for cx_, cz_ in CAMPS:
        d = math.hypot(x - cx_, z - cz_)
        if d < radius:
            k = radius / max(d, 0.01)
            return cx_ + (x - cx_) * k, cz_ + (z - cz_) * k
    return x, z


def scatter(rng, count, x_range, z_range, clear_road=7.0, avoid=()):
    """'count' places on the plains, off the old road (|x| < clear_road) and away from the 'avoid' points (x, z, r)"""
    places = []
    tries = 0
    while len(places) < count and tries < count * 40:
        tries += 1
        x, z = rng.uniform(*x_range), rng.uniform(*z_range)
        if abs(x) < clear_road or any(math.hypot(x - ax, z - az) < r for ax, az, r in avoid):
            continue
        if any(math.hypot(x - px, z - pz) < 4.0 for px, pz in places):
            continue
        places.append((x, z))
    return places


def dress_plains(builder, rng):
    """The ash plains of the fallen realm: the old road marked by rune stones, ruined arches of its churches, the
    gods' chains staked into the ground all pulling south (towards the god beyond the fog), dead trees, boulders, roots,
    graves by the camps, cliffs closing the world (gothic_kit_generator.py, and Poly Haven's CC0 models in Nature/)"""
    camps = [(14.0, -28.0, 9.0), (-18.0, -78.0, 9.0), (16.0, -96.0, 9.0), (-10.0, -48.0, 6.0), (-30.0, -43.0, 8.0)]
    x_range, z_range = (-PLAINS_HALF_WIDTH + 6, PLAINS_HALF_WIDTH - 6), (PLAINS_TO_Z + 6, -8.0)
    # The old road: pairs of rune stones every 22 m, leaning a little
    # (on the rider's lane west of the road they stand back from it, out of his charge - see RIDER_LANE)
    for z in (-14.0, -36.0, -58.0, -80.0, -102.0):
        for side in (-1.0, 1.0):
            x = side * 5.2
            z_stone = z + rng.uniform(-1.5, 1.5)
            stands_back = in_rider_lane(x, z_stone)
            if stands_back:
                x = RIDER_LANE[0] - 2.0
            # (the horseman's review, round 11: the one stood back from the lane at (-11, -36) was 6.5 m inside the
            # ring he wheels round the king in - every turn-in near it swerved off its charge: that one is left out,
            # its draws kept so the rest keep their places)
            yaw = 90.0 * side + rng.uniform(-12, 12)
            if stands_back and in_rider_ring(x, z_stone, 0.5):
                continue
            # (moved out to the home ground's edge they walled in its south-west side: left out, like the lane's one)
            if in_rider_home(x, z_stone, 0.6):
                continue
            piece(builder, "Rune Stone", "gc_runestone", (x, 0.0, z_stone), yaw,
                  (0.5, 1.4, 0.25), (0.0, 1.4, 0.0))
    for x, z in scatter(rng, 7, x_range, z_range, 10.0, camps):
        piece(builder, "Ruined Arch", "gc_arch_ruin", (x, 0.0, z), rng.uniform(0, 360), scale=rng.uniform(0.9, 1.25))
    for x, z in ((-24.0, -20.0), (30.0, -58.0), (-40.0, -92.0), (40.0, -110.0), (-50.0, -60.0)):
        piece(builder, "Chain of the Gods", "gc_chain_anchor", (x, 0.0, z), 90.0 + rng.uniform(-15, 15),
              (0.6, 1.0, 0.6), (0.0, 1.0, 0.0), scale=rng.uniform(1.4, 2.0))
    for x, z in scatter(rng, 26, x_range, z_range, 8.0, camps):
        x, z = clear_of_camps(x, z, 12.5)
        # (the horseman's review, round 13: a dead tree and a boulder just outside the ring made a pocket south-west
        # of his home that his line to the king ran through - he pivoted there with his nose on the king: they stand
        # a few meters further out)
        x, z = out_of_rider_ring(x, z, 3.0)
        piece(builder, "Dead Tree", "dead_quiver_trunk", (x, 0.0, z), rng.uniform(0, 360), (0.3, 2.0, 0.3), (0.0, 2.0, 0.0),
              scale=rng.uniform(2.0, 3.2))
    for model, count, sizes, half in (("namaqualand_boulder_02", 8, (1.0, 2.2), (1.1, 0.7, 0.6)),
                                      ("namaqualand_boulder_04", 8, (0.8, 1.6), (1.1, 0.9, 1.1)),
                                      ("dead_tree_trunk_02", 6, (1.0, 1.4), None),
                                      ("tree_stump_01", 8, (1.2, 1.8), None),
                                      ("root_cluster_01", 5, (1.0, 1.5), None)):
        for x, z in scatter(rng, count, x_range, z_range, 8.0, camps):
            size = rng.uniform(*sizes)
            if half:
                x, z = clear_of_camps(x, z, 12.0 + max(half[0], half[2]) * size)
                x, z = out_of_rider_ring(x, z, max(half[0], half[2]) * size + 4.0)
            # (the half is the model's own: the transform's scale already scales the box - multiplied by the size
            # again, a boulder of 2.2 stood in a 10 x 6 m unseen wall, QA 2026-12-14: the horse jammed on the plains)
            piece(builder, model.replace("_", " ").title(), model, (x, 0.0, z), rng.uniform(0, 360), half,
                  (0.0, half[1], 0.0) if half else None, scale=size)
    for x, z, _ in camps[:3]:
        # (the camps' graves and standards are laid out with the camp, dress_camps; the draws stay so that the
        # cliffs below keep their places)
        rng.uniform(-6, 6), rng.uniform(0, 360)
        for k in range(2):
            rng.uniform(0, 2 * math.pi), rng.uniform(0, 360)
    # (the west one stood at (-20, -60), in the stone pocket south-west of the rider's home - round 13)
    for x, z in ((-30.0, -56.0), (26.0, -76.0)):
        piece(builder, "Sword Graves", "arena_sword_graves", (x, 0.0, z), rng.uniform(0, 360), (0.99, 0.75, 0.95))
    # Cliffs along the edges of the world
    for i in range(12):
        side = -1.0 if i % 2 == 0 else 1.0
        z = -10.0 - (i // 2) * 20.0 + rng.uniform(-4, 4)
        piece(builder, "Cliff", "namaqualand_cliff_01", (side * (PLAINS_HALF_WIDTH - 2.0), 0.0, z), 90.0 * side + rng.uniform(-20, 20),
              scale=rng.uniform(2.2, 3.2))


CAMPS = ((14.0, -28.0), (-18.0, -78.0), (16.0, -96.0))


def dress_camps(builder, rng):
    """The camps of the gods' faithful, laid out to be ridden through (QA 2026-12-14: the black horse, 0.9 x 2.3 m,
    jammed among the tents and the small props): two islands - a tent each, with its fire, its standard, the rack or
    the table, the supplies tucked behind the tent - either side of a yard and a lane at least 5 m wide that runs from
    the road through the camp and out of its far side; past the islands (r > 8.5 m) a ring stays open round the camp.
    The way in from the road is framed by the two standards, a fire behind each, so the camp reads from the road.
    Small things (stools, jugs, urns, bones, a dropped shield, a spade) have no collider; the barrels and the chest
    share one smooth box against the tent's back. The old road gets lantern posts with violet flames and carts left
    broken by it"""
    for index, (cx_, cz_) in enumerate(CAMPS):
        # The camp's own frame: u towards the road, v along it (the second camp mirrored, so no two look alike)
        s, f = (1.0 if cx_ > 0 else -1.0), (-1.0 if index == 1 else 1.0)

        def at(u, v, jitter=0.0):
            return (cx_ - s * (u + rng.uniform(-jitter, jitter)), 0.0, cz_ + f * (v + rng.uniform(-jitter, jitter)))

        def facing_u(extra=0.0):
            return (90.0 if s > 0 else -90.0) + extra
        for v_side in (1.0, -1.0):
            x, _, z = at(-1.2, 5.4 * v_side, 0.3)
            # (the tent's open front faces -Y in Blender, -Z... turned towards the camp's middle)
            yaw = math.degrees(math.atan2(cx_ - x, cz_ - z)) + 180.0
            piece(builder, "Camp Tent", "gc_tent", (x, 0.0, z), yaw, (1.6, 1.1, 1.6), (0.0, 1.1, 0.0))
        # The way in from the road: two standards of the gods, a fire behind each (one at the road's corner, one at
        # the far one, away from where the guards fight: a fire in the middle filled the screen in a fight)
        for v_side in (1.0, -1.0):
            piece(builder, "Standard of the Gods", "gc_banner", at(5.0, 3.8 * v_side, 0.15), facing_u(rng.uniform(-20, 20)),
                  (0.3, 2.2, 0.3), (0.0, 2.2, 0.0))
        brazier(builder, at(3.0, 6.6))
        brazier(builder, at(-3.6, -7.0))
        # Island one: the rack of weapons on the far side, a shield dropped by it; the supplies behind the tent
        piece(builder, "Weapon Rack", "gc_weapon_rack", at(-4.4, 3.4), rng.uniform(-8, 8), (0.9, 0.9, 0.2), (0.0, 0.9, 0.0),
              blocks_camera=False)
        piece(builder, "Dropped Shield", "ph_shield", at(-3.7, 2.3, 0.2), rng.uniform(0, 360))
        supplies_yaw = rng.uniform(0, 360)
        piece(builder, "Barrel", "ph_barrel_a", at(-0.7, 7.7), supplies_yaw)
        piece(builder, "Barrel", "ph_barrel_b", at(0.1, 7.9), supplies_yaw + 40.0)
        piece(builder, "Chest", "ph_chest", at(-1.6, 8.0), facing_u(rng.uniform(-10, 10)))
        builder.add(named("Camp Supplies", at(-0.75, 7.9), box_collider=dict(collider((1.3, 0.45, 0.5)), blocks_camera=False)))
        # Island two: the table with its stool and jug on the far side, urns behind the tent
        tx, _, tz = at(-4.4, -4.2)
        piece(builder, "Camp Table", "ph_table", (tx, 0.0, tz), rng.uniform(-8, 8), (0.6, 0.4, 0.4), (0.0, 0.4, 0.0), scale=1.1,
              blocks_camera=False)
        piece(builder, "Camp Stool", "ph_stool", (tx, 0.0, tz + f * 0.95), rng.uniform(0, 360), scale=1.1)
        piece(builder, "Jug", "ph_jug", (tx + rng.uniform(-0.3, 0.3), 0.8, tz), rng.uniform(0, 360), scale=1.2)
        piece(builder, "Urn", "ph_urn", at(-0.4, -7.8, 0.2), rng.uniform(0, 360), scale=1.3)
        piece(builder, "Urn", "ph_vase", at(-2.3, -7.6, 0.2), rng.uniform(0, 360), scale=2.0)
        if index == 0:
            piece(builder, "Gibbet Cage", "gc_cage", at(-5.8, -3.4), 30.0, (0.2, 1.9, 0.2), (0.0, 1.9, 0.0))
        # In the yard the bones of the last fight; past the far corner of island one the camp's graves and their spade
        piece(builder, "Bones", "gc_bones", at(0.6, -0.9, 1.0), rng.uniform(0, 360))
        piece(builder, "Graves", "gc_graves", at(-7.6, 7.4), rng.uniform(0, 360))
        x, _, z = at(-6.0, 5.4)
        piece(builder, "Grave Spade", "ph_spade", (x, -0.25, z), rng.uniform(0, 360), scale=1.2)
    # The old road: a lantern every 22 m, on alternate sides, every other one lit
    for k, z in enumerate((-25.0, -47.0, -69.0, -91.0, -113.0)):
        side = -1.0 if k % 2 == 0 else 1.0
        # (on the rider's lane it stands back from the road, out of his charge)
        x = RIDER_LANE[0] - 2.0 if in_rider_lane(side * 6.3, z) else side * 6.3
        piece(builder, "Road Lantern", "gc_lantern_post", (x, 0.0, z), 90.0 + 90.0 * side, (0.12, 1.3, 0.12), (0.0, 1.3, 0.0))
        if k % 2 == 0:
            builder.add(named("Road Lantern Light", (x - side * 0.65, 2.0, z), point_light={
                "attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.14, "attenuation_quadratic": 0.07},
                "color": {"ambient": [0.01, 0.005, 0.015], "diffuse": [0.55, 0.3, 0.85], "specular": [0.3, 0.2, 0.5]}}))
    # (round 18: the first, at (9, -58) by a boulder, was where the rider galloped into a prop after his charges)
    for x, z, yaw in ((14.0, -64.0, 30.0), (-9.5, -104.0, 200.0)):
        piece(builder, "Broken Cart", "gc_cart", (x, 0.0, z), yaw, (1.1, 0.6, 0.6), (0.0, 0.6, 0.0))


def dress_with_scans(builder):
    """Poly Haven's scanned props (props_from_scans.py, toned to the plains): in every camp a table with a stool, a jug
    and urns, a spade stuck by the graves and a shield against the rack; over the plains mossy rocks, fallen dead trunks,
    dry branches and roots; broken statues of the old faith by the road. A random of its own (the rest of the scene
    keeps its places)"""
    rng = random.Random(1127)
    # (the camps' table, stool, jug, urns, spade and shield are laid out with the camp, dress_camps; the 11 draws a
    # camp took here stay, so the rocks and trunks below keep their places)
    for _ in range(3 * 11):
        rng.random()
    x_range, z_range = (-PLAINS_HALF_WIDTH + 6, PLAINS_HALF_WIDTH - 6), (PLAINS_TO_Z + 6, -8.0)
    camps = [(14.0, -28.0, 10.0), (-18.0, -78.0, 10.0), (16.0, -96.0, 10.0), (-10.0, -48.0, 7.0), (-30.0, -43.0, 9.0),
             (0.0, PLAINS_TO_Z + 10.0, 24.0)]
    for model, count, sizes, half in (("ph_rocks_moss", 6, (0.7, 1.1), (3.5, 0.6, 1.4)),
                                      ("ph_boulder", 7, (1.0, 1.8), (0.6, 0.5, 0.8)),
                                      ("ph_dead_trunk", 8, (1.0, 1.3), None),
                                      ("ph_branches", 14, (1.0, 1.6), None),
                                      ("ph_root", 10, (1.0, 1.6), None),
                                      ("ph_rock_a", 16, (4.0, 8.0), None)):
        for x, z in scatter(rng, count, x_range, z_range, 7.5, camps):
            size = rng.uniform(*sizes)
            if half:
                x, z = clear_of_camps(x, z, 12.0 + max(half[0], half[2]) * size)
                # (round 11: the moss rocks' 5 m slab reached 1 m into the rider's ring by the road's east side)
                x, z = out_of_rider_ring(x, z, max(half[0], half[2]) * size + 1.0)
            # (the model's own half: the transform's scale scales the box, see dress_plains)
            piece(builder, model.replace("ph_", "").replace("_", " ").title(), model, (x, 0.0, z), rng.uniform(0, 360),
                  half, (0.0, half[1], 0.0) if half else None, scale=size)
    # (the first stood 1.6 m from the rider's lane, its box reaching into it; then at (-12.5, -28.5) inside the ring the
    # rider wheels round the king in (RIDER_RING): by the road west of the plains bonfire now, out of both)
    # (round 18: a third, at (-13, -58) 9 m from the rider's home, blocked his charges at a king beside it - left out)
    for x, z, yaw in ((8.5, -84.0, 250.0),):
        piece(builder, "Statue of the Old Faith", "ph_statue", (x, 0.0, z), yaw, (0.7, 0.9, 0.7), (0.0, 0.9, 0.0), scale=1.5)


# The grass as one field (kept with look E: a blind review 2026-12-16 scored it 7.5 against 5.0-5.5; the user, 2026-12-15: grass 10x better; AIContext/autonomy/GRASS_STUDY.md): lit as the
# ground, its root the ground's own color (ash_plains_diffuse.png averages 0.24, 0.23, 0.20), dry ash-olive tips, dark
# damp patches (rusty in the tall grass), pale accents, wind waves rolling from the south-west, the sway stepped at 8 pictures a second (pixel art)
GRASS_WIND = {"field_look": True, "root_color": [0.24, 0.23, 0.2], "picture_influence": 0.35, "patch_size": 7.0,
              "patch_strength": 0.75, "accent_chance": 0.05, "wind_angle": 35.0, "wind_wave_size": 9.0,
              "wind_wave_speed": 3.2, "sway_frame_rate": 8.0, "push_radius": 0.95}
GRASS_FIELD_LOOK = {
    "scan_grass_low": dict(GRASS_WIND, tip_color=[0.44, 0.41, 0.3], patch_color=[0.27, 0.25, 0.19],
                           accent_color=[0.66, 0.58, 0.42], blade_height=0.5),
    "scan_grass_tall": dict(GRASS_WIND, tip_color=[0.5, 0.45, 0.32], patch_color=[0.42, 0.3, 0.22],
                            accent_color=[0.72, 0.64, 0.46], blade_height=0.75, push_radius=1.1),
}


def add_foliage(builder):
    """Ash grass, tall dead grass, pale grave flowers and thistles over the plains (foliage_generator.py; the engine's
    Foliage draws thousands of them near the camera, swaying), off the road, camps and arena (grass_mask.png)"""
    center = (terrain_map.CENTER_X, 0.0, terrain_map.CENTER_Z)
    for name, model, count, scale, sway, distance, tint, seed in (
            # Poly Haven's scanned clumps rendered into cards (foliage_from_scans.py), toned to the ash; the drawn
            # violet grave flowers and thistles stay for the king's colour
            ("Ash Grass", "scan_grass_low", 80000, (0.8, 1.3), 0.10, 50.0, [1.0, 1.0, 1.0], 1),
            ("Tall Grass", "scan_grass_tall", 12000, (0.8, 1.35), 0.14, 60.0, [1.0, 1.0, 1.0], 2),
            ("Nettles", "scan_nettle", 1600, (0.8, 1.2), 0.08, 45.0, [0.62, 0.6, 0.6], 5),
            ("Ferns", "scan_fern", 900, (0.7, 1.1), 0.06, 45.0, [0.6, 0.58, 0.58], 6),
            ("Celandine", "scan_celandine", 900, (0.8, 1.2), 0.08, 40.0, [0.72, 0.7, 0.68], 7),
            ("Grave Flowers", "grave_flowers", 1000, (0.7, 1.1), 0.08, 45.0, [1.0, 1.0, 1.0], 3),
            ("Thistles", "thistle", 500, (0.8, 1.3), 0.05, 50.0, [1.0, 1.0, 1.0], 4)):
        foliage = {
            "model_name": model, "count": count, "area_size_x": terrain_map.SIZE_X, "area_size_z": terrain_map.SIZE_Z,
            "density_mask": "@game/Terrain/grass_mask.png", "min_scale": scale[0], "max_scale": scale[1], "sway": sway,
            "sway_speed": 1.5, "draw_distance": distance, "tint": tint, "tint_variation": 0.25, "seed": seed}
        foliage.update(GRASS_FIELD_LOOK.get(model, {}))
        builder.add(named(name, center, foliage=foliage))


def add_plains(builder, rng):
    # The ground: hills, the old road, mountains at the edges (Tools/terrain_map.py, terrain_generator.py)
    builder.add(named("Ash Plains", (terrain_map.CENTER_X, 0.0, terrain_map.CENTER_Z),
                      model={"is_visible": True, "model_name": "ash_plains"},
                      terrain={"heightmap": "@game/Terrain/plains_height.png", "size_x": terrain_map.SIZE_X,
                               "size_z": terrain_map.SIZE_Z, "height_scale": terrain_map.HEIGHT_SCALE}))
    builder.add(named("Floor Plains", (0.0, 0.0, -60.0), box_collider=collider((PLAINS_HALF_WIDTH, 0.3, 70.0), (0.0, -0.3, 0.0))))
    # The map's edges: unseen walls (the open world comes with the terrain component)
    invisible_wall(builder, (-PLAINS_HALF_WIDTH, 5.0, -60.0), (0.5, 10.0, 70.0))
    invisible_wall(builder, (PLAINS_HALF_WIDTH, 5.0, -60.0), (0.5, 10.0, 70.0))
    # Along the plains' north edge, from the crypt's own walls (NAVE_HALF) outwards: from the crypt floor's edge
    # (CRYPT_HALF_WIDTH) a 3 m gap let the player (and a horse) onto the floor's ledge outside the crypt and off its end
    # (the QA, 2026-12-14)
    edge_half = (PLAINS_HALF_WIDTH - NAVE_HALF) / 2.0
    for side in (-1.0, 1.0):
        invisible_wall(builder, (side * (NAVE_HALF + edge_half), 5.0, 0.0), (edge_half, 10.0, 0.5))
        # and the ledge itself closed along the crypt's outer walls, should anything get there
        invisible_wall(builder, (side * (CRYPT_HALF_WIDTH - 0.5), 5.0, (CRYPT_FROM_Z + CRYPT_TO_Z) / 2.0), (0.5, 10.0, (CRYPT_TO_Z - CRYPT_FROM_Z) / 2.0))
    dress_plains(builder, rng)
    add_foliage(builder)
    dress_camps(builder, rng)
    dress_with_scans(builder)
    add_landmarks(builder)
    dress_road(builder)
    # Camps of the faithful: their guards (the fires come with the camp's layout, dress_camps)
    bonfire = builder.copy_named("Gate Bonfire")
    builder.get(bonfire)["tag"]["name"] = "Plains Bonfire"
    grave_shrine(builder, bonfire)
    builder.get(bonfire)["transform"] = transform(PLAINS_BONFIRE)
    hollow_knight(builder, (12.0, 0.0, -24.0), 180.0)
    hollow_knight(builder, (17.0, 0.0, -31.0), 220.0, "Hollow Knight 2")
    gods_cultist(builder, (10.0, 0.0, -32.0), 160.0)
    hollow_knight(builder, (-16.0, 0.0, -74.0), 40.0, "Hollow Knight 3")
    gods_cultist(builder, (-21.0, 0.0, -81.0), 20.0)
    hollow_knight(builder, (2.0, 0.0, -60.0), 0.0, "Road Knight")
    # (off the road to the arena: by the fog it followed the king to the gate and stood in lock-on reach of the court
    # when the fog cleared - the review of the boss scenes, 2026-12-11)
    hollow_knight(builder, (24.0, 0.0, -80.0), 300.0, "Hollow Knight 4")
    gods_cultist(builder, (19.0, 0.0, -93.0), 250.0)
    # A pack of wolves roaming the west of the plains
    for i, (x, z) in enumerate(((-30.0, -40.0), (-33.0, -44.0), (-27.0, -46.0))):
        ash_wolf(builder, (x, 0.0, z), 90.0, "Ash Wolf" if i == 0 else "Ash Wolf {}".format(i + 1))
    # The golem keeps the eastern ruins (away from the road: optional)
    obsidian_golem(builder, (40.0, 0.0, -44.0), 250.0)


def add_arena(builder):
    """The Chain Warden's court: the floor of a roofless gothic church, its broken walls and arches around, the gods'
    chains staked at its corners, braziers; the borders are unseen walls, the fog in the north gap"""
    cx, _, cz = ARENA_CENTER
    h = ARENA_HALF
    builder.add(named("Floor Arena", (cx, 0.0, cz), box_collider=collider((h, 0.15, h), (0.0, -0.15, 0.0))))
    for x in (-16.0, 0.0, 16.0):
        for z in (-16.0, 0.0, 16.0):
            piece(builder, "Arena Floor", "gc_crypt_floor", (cx + x, FLOOR_LIFT, cz + z))
    for center, half in (((cx, 4.0, cz - h), (h, 8.0, 0.5)), ((cx - h, 4.0, cz), (0.5, 8.0, h)),
                         ((cx + h, 4.0, cz), (0.5, 8.0, h)), ((cx - h * 0.55, 4.0, cz + h), (h * 0.45, 8.0, 0.5)),
                         ((cx + h * 0.55, 4.0, cz + h), (h * 0.45, 8.0, 0.5))):
        invisible_wall(builder, center, half)
    # The church's walls: whole stretches and gaps, its arches standing alone where the walls fell
    # (the facade on the road's side fell first, and the side walls' ends with it: low broken stubs, so the cathedral on
    # the crags stands over the court from the road - the QA, 2026-12-15: a whole wall was a flat brick box before it)
    rng = random.Random(31)
    fallen = random.Random(47)
    for side, yaw in ((-1.0, -90.0), (1.0, 90.0)):
        for i in range(11):
            z = cz - h + 2.0 + i * 4.0
            if i in (3, 7):
                piece(builder, "Arena Arch", "gc_arch_ruin", (cx + side * (h + 0.5), 0.0, z), yaw)
            elif rng.random() < 0.8:
                height = fallen.uniform(0.35, 0.5) if i == 10 else fallen.uniform(0.55, 0.75) if i == 9 else 1.0
                piece(builder, "Arena Wall", "gc_crypt_wall", (cx + side * (h + 0.5), 0.0, z), yaw, scale=(1.0, height, 1.0))
    for i in range(11):
        x = cx - h + 2.0 + i * 4.0
        if i == 5:
            piece(builder, "Arena Window", "gc_stained_window", (x, 0.0, cz - h - 0.6), 0.0)
        elif rng.random() < 0.85:
            piece(builder, "Arena Wall", "gc_crypt_wall", (x, 0.0, cz - h - 0.5), 180.0)
    for i in range(11):
        x = cx - h + 2.0 + i * 4.0
        if abs(x - cx) > 4.0 and rng.random() < 0.7:
            piece(builder, "Arena Wall", "gc_crypt_wall", (x, 0.0, cz + h + 0.5), 0.0,
                  scale=(1.0, fallen.uniform(0.3, 0.55), 1.0))
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            # the chains rise towards the middle of the court, over the Warden
            yaw = math.degrees(math.atan2(sz, -sx))
            piece(builder, "Arena Chain", "gc_chain_anchor", (cx + sx * (h - 3.0), 0.0, cz + sz * (h - 3.0)), yaw,
                  (0.6, 1.0, 0.6), (0.0, 1.0, 0.0), scale=1.6)
            piece(builder, "Arena Column", "gc_crypt_column", (cx + sx * 9.0, 0.0, cz + sz * 9.0), 0.0, (0.55, 4.0, 0.55), (0.0, 4.0, 0.0),
                  scale=0.9, blocks_camera=False)
        brazier(builder, (cx + sx * 12.0, 0.0, cz - 12.0))
        brazier(builder, (cx + sx * 12.0, 0.0, cz + 12.0))
    for x, z in ((-15.0, -12.0), (14.0, 6.0), (-6.0, 15.0), (17.0, -16.0)):
        piece(builder, "Arena Bones", "gc_bones", (cx + x, FLOOR_LIFT, cz + z), rng.uniform(0, 360))
    add_arena_statues(builder)
    fog = builder.copy_named("Arena Fog")
    builder.get(fog)["transform"] = transform((cx, 0.0, cz + h))
    # the fog's mist in the world's ash-violet (a grey-white cloud stood out of the haze around it), dim: a pink cloud of
    # puffs was the brightest thing at the gate and fought the arena's beacon (visual review R2 #7)
    for child in builder.entities:
        if child.get("parent", {}).get("index") == fog and "particle_emitter" in child:
            child["particle_emitter"].update({"start_color": [0.36, 0.3, 0.44], "intensity": 0.16})
    builder.get(fog)["fog_gate"].update({"arena_center": list(ARENA_CENTER), "arena_half_extents": [h, 8.0, h],
                                         "cutscene": "Chain Warden Intro", "victory_message": "A GOD'S HAND SEVERED"})
    add_boss(builder)
    add_boss_scenes(builder)
    # Beyond the court, over the southern mountains: the chained titan the gods built on (scenery_models.py), every
    # chain of the plains pulling towards him; the fog lies only lightly over him, a silhouette in the haze
    builder.add(named("Chained Titan", (cx + 18.0, -6.0, cz - 110.0), 200.0,
                      model={"is_visible": True, "model_name": "chained_titan", "fog_amount": 0.55, "emissive_strength": 0.0}))


def add_arena_statues(builder):
    """The gods' chained statues of the court: two flanking the stained glass window of the far wall, one in front of
    each side wall, all turned to the court's middle. Stood against the walls' blind arches they were lost in the
    reliefs - 3.5-4.5 m out from the walls now, each lit from below in front by a cold light, as a statue in a church
    by its candles: a pale figure against the dark arcade"""
    cx, _, cz = ARENA_CENTER
    h = ARENA_HALF
    for x, z in ((-7.0, -h + 4.5), (7.0, -h + 4.5), (-h + 4.0, -8.0), (h - 4.0, -8.0)):
        position = (cx + x, 0.0, cz + z)
        # turned to the court's middle (the shown face, the engine's -Z, towards it)
        yaw = math.degrees(math.atan2(x, z))
        upgrade_piece(builder, "Arena Chained Statue", "ar_chained_statue", position, yaw)
        # (1.6 m before it, low, a pale cold light up its front; 2 statues of 4 at once among the court's braziers)
        length = math.hypot(x, z)
        builder.add(named("Arena Statue Light", (position[0] - x / length * 1.6, 1.0, position[2] - z / length * 1.6),
                          point_light={"attenuation": {"attenuation_constant": 1.0, "attenuation_linear": 0.22,
                                                       "attenuation_quadratic": 0.12},
                                       "color": {"ambient": [0.0, 0.0, 0.0], "diffuse": [1.0, 1.02, 1.3],
                                                 "specular": [0.3, 0.3, 0.4]}}))


def add_cut_shots(builder, shots):
    """Shots cut one after the other (next_shot): (name, seconds, cutscene settings, camera points); points of a shot
    with 'points_around_entity' are placed around that entity when the shot starts (x right, y up, z towards
    'points_toward_entity')"""
    for i, (name, seconds, settings, points) in enumerate(shots):
        cutscene = {"duration_seconds": seconds, "can_be_skipped": True, "video_file": ""}
        cutscene.update(settings)
        if i + 1 < len(shots):
            cutscene["next_shot"] = shots[i + 1][0]
        shot = builder.add(named(name, cutscene=cutscene))
        for j, point in enumerate(points):
            builder.add(named("Camera Point {}".format(j + 1), point), parent=shot)


def add_boss_scenes(builder):
    """The Chain Warden's intro (played when the fog closes behind the king) and his fall (BossComponent.defeatCutscene).
    Every shot is placed around the two of them, wherever they stand (points_around_entity), and every camera stays on
    the king's right of the line between them (the 180-degree rule: +x around the king, -x around the Warden).
    The review, 2026-12-11: one 7.5 s flight through the king, past the Warden to 1.3 m from his helmet, the raise of the
    sword out of the picture, an 18 m whip into play - and no scene at all when he fell"""
    king_to_warden = {"points_around_entity": "Player", "points_toward_entity": "Chain Warden"}
    warden_to_king = {"points_around_entity": "Chain Warden", "points_toward_entity": "Player"}
    add_cut_shots(builder, (
        # (a) 2.4 s, in the court before him, the king stepping out of the fog (still walking through it - BossSystem)
        ("Chain Warden Intro", 2.4, dict(king_to_warden, look_at_entity="Player", look_at_bone="Chest", look_at_height=0.2),
         ((1.4, 1.4, 8.6), (1.1, 1.4, 7.9))),  # (0.5 m in from the near column: it blacked out a fifth of the right)
        # (b) 5.2 s, the Warden: low and 6-7 m before him, a slow drift across as he raises the great sword (Taunt); at
        # its height the beat - a shake, a flash, embers; his name lands over it. The drift ends low and almost on the
        # line between them, the lit window of the court's far wall behind the raised blade (the dark sword was lost
        # against the dark arcade - the review, 2026-12-12)
        ("Chain Warden Reveal", 5.2, dict(warden_to_king, look_at_entity="Chain Warden", look_at_height=2.0,
                                          animation_entity="Chain Warden", animation_name="Taunt", animation_at_seconds=0.9,
                                          beat_at_seconds=2.6, beat_shake=0.6, beat_flash=0.3, beat_effect="Hit Embers",
                                          beat_effect_count=140, title="Chain Warden, Hand of the Gods", title_seconds=3.2),
         ((-2.6, 1.1, 7.0), (-1.5, 1.1, 6.4), (-0.1, 1.1, 5.8), (0.1, 1.1, 5.8))),
        # (c) 1.5 s, behind the king's right shoulder, the Warden far down the court: where the game's camera takes over
        ("Chain Warden Intro End", 1.5, dict(king_to_warden, look_at_entity="Chain Warden", look_at_height=1.6),
         ((0.9, 2.1, -3.2), (0.8, 2.0, -2.9))),
    ))
    add_cut_shots(builder, (
        # (D1) 1.3 s in the killing blow's slow motion (Health.deathSlowMotion): from the side, 4 m off the line between
        # them, the two of them in the picture
        ("Chain Warden Defeat", 1.3, dict(warden_to_king, look_at_entity="Chain Warden", look_also_at_entity="Player",
                                          look_at_height=1.5),
         ((-4.2, 1.6, 1.4), (-3.8, 1.5, 1.3))),
        # (D2) 2.2 s, low and wide behind the Warden's shoulder, the king beyond him as the Warden sinks to one knee
        # (his death animation, Defeat_Kneel, begun in the slow motion of the blow): a light shake as the knee hits,
        # then he holds, head bowed over the planted sword (his helmet and horns stay in the picture). Three-quarters
        # behind him: straight behind his back the bent knee and the sword were hidden and the kneel read as a stoop
        ("Chain Warden Defeat Fall", 2.2, dict(warden_to_king, look_at_entity="Player", look_also_at_entity="Chain Warden",
                                               look_at_height=1.0, beat_at_seconds=1.3, beat_shake=0.25),
         ((-3.9, 1.3, -3.2), (-3.5, 1.1, -2.7))),
        # (D3) 2.4 s, from his side (he falls towards the king), a slow push following his helmet as he topples from the
        # kneel onto his face (Defeat_Fall, played on the dead boss and held at its end); the last embers thrown up as
        # it hits the ground
        ("Chain Warden Defeat Close", 2.4, dict(warden_to_king, look_at_entity="Chain Warden", look_at_bone="Head",
                                                look_at_height=0.1, animation_entity="Chain Warden",
                                                animation_name="Defeat_Fall", animation_at_seconds=0.15,
                                                beat_at_seconds=1.0, beat_shake=0.2,
                                                beat_effect="Hit Embers", beat_effect_count=90),
         ((-3.4, 1.4, 2.2), (-2.6, 0.9, 2.0))),
        # (D4) 1.6 s, rising up and back behind the king over the court, darkening at the end; the game takes over from
        # behind him and the victory banner follows (BossSystem). It looks just over the body: the fallen Warden lies in
        # the lower third beside the king to the end (looking at his standing height lost him under the picture), the
        # crane drifting out to the king's right so his body doesn't hide the one at his feet
        ("Chain Warden Defeat End", 1.6, dict(king_to_warden, look_at_entity="Chain Warden", look_at_height=0.9,
                                              fade_seconds=0.5),
         ((1.3, 2.0, -2.4), (2.9, 3.4, -5.0))),
    ))


# ========== Readiness before the bosses (Cautious Hero; plan item 26; engine PreparationComponent) ==========

# The props (readiness_props_meshy.py): the gods' idols that feed the Chain Warden, the Drowned Abbot's reliquaries, the
# raven's perches before the fogs. Box: (offset y, half x, half y, half z) in the model's own size
# (each 2.2 / 1.2 / 2.4 m tall, its front to -Z; the perch's crossbar runs along x, its top 2.1 m up)
CHAIN_IDOL = {"model": "gc_chain_idol", "box": (1.1, 0.45, 1.1, 0.47), "debris": "debris_stone", "count": 14, "size": 1.5}
RELIQUARY = {"model": "gc_drowned_reliquary", "box": (0.6, 0.35, 0.6, 0.25), "debris": "debris_bronze", "count": 10, "size": 1.3}
RAVEN_PERCH = {"model": "gc_raven_perch", "crossbar": 2.1, "seat": 0.22, "turn": 90.0, "size": 1.25}
# Where: the idols at the far side of two camps of the faithful (r ~10 m, out of the lane the horse rides through),
# the reliquaries in the monastery's side aisles (its own frame, u, v), the perches before each fog
CHAIN_IDOLS = ((-28.5, -79.0, 70.0), (26.5, -95.0, -110.0))
RELIQUARIES = ((-6.5, 10.5), (6.5, 13.0))
WARDEN_PERCH = (4.6, -116.5)
ABBOT_PERCH = (3.2, 16.4)


def readiness_breakable(builder, name, kind, position, yaw):
    offset_y, hx, hy, hz = kind["box"]
    index = piece(builder, name, kind["model"], position, yaw, (hx, hy, hz), (0.0, offset_y, 0.0))
    builder.get(index)["breakable"] = {"local_offset": [0.0, offset_y, 0.0], "half_extents": [hx, hy, hz],
                                       "debris_model": kind["debris"], "debris_count": kind["count"],
                                       "debris_size": kind["size"], "debris_speed": 4.0, "effect": "Hit Embers",
                                       "sound": "@game/Sounds/Combat/BodyFall/bodyfall_417994.ogg", "sound_volume": 1.0}
    return index


def raven_perch(builder, name, position, yaw, way):
    """A perch with the king's raven sitting on it (raven_scout.lua sends it over the arena). The raven that takes wing
    is a second one, "<perch> Raven Flight", hidden where the sitting one sits (in the world, not on the perch): the
    script swaps them and flies it up and away to "<perch> Raven Way" (the point 'way', where the flight's next shot
    takes over as the raven's own eye) while the scouting's first shot follows it"""
    index = piece(builder, name, RAVEN_PERCH["model"], position, yaw, (0.2, 1.2, 0.2), (0.0, 1.2, 0.0), blocks_camera=False)
    builder.get(index)["script"] = [{"script_path": "@game/Scripts/raven_scout.lua"}]
    # (sitting along the crossbar, a quarter larger than the plains' crows: seen from the road it shows its profile)
    builder.add(named(name + " Raven", (RAVEN_PERCH["seat"], RAVEN_PERCH["crossbar"], 0.0), RAVEN_PERCH["turn"],
                      RAVEN_PERCH["size"], model={"is_visible": True, "model_name": "crow"}), parent=index)
    builder.add(named(name + " Raven Flight", raven_seat(position, yaw), yaw + RAVEN_PERCH["turn"], RAVEN_PERCH["size"],
                      model={"is_visible": False, "model_name": "crow"}))
    builder.add(named(name + " Raven Way", way))
    return index


def raven_seat(position, yaw):
    """Where the raven sits on a perch (its feet), in the world"""
    turn = math.radians(yaw)
    return (position[0] + RAVEN_PERCH["seat"] * math.cos(turn), position[1] + RAVEN_PERCH["crossbar"],
            position[2] - RAVEN_PERCH["seat"] * math.sin(turn))


def behind_flight(seat, way, back, side, up):
    """A camera place behind a raven's take-off from 'seat' towards 'way': 'back' meters behind the seat, 'side' to the
    right of its flight, 'up' meters above the ground"""
    dx, dz = way[0] - seat[0], way[2] - seat[2]
    length = math.hypot(dx, dz)
    dx, dz = dx / length, dz / length
    return (seat[0] - dx * back - dz * side, up, seat[2] - dz * back + dx * side)


def add_readiness(builder):
    """How ready the king is for each boss (the readiness page of the inventory, I then A/D): a book about him read, his
    arena scouted by the raven, the things that feed his strength broken. Readiness takes up to a fifth of his health
    and fills up to half the wrath bar when the fight starts; the king may go in unprepared"""
    cx, _, cz = ARENA_CENTER
    # ---- the Chain Warden: the cultist's letter, the raven over his court, two chain idols on the plains ----
    for i, (x, z, yaw) in enumerate(CHAIN_IDOLS):
        readiness_breakable(builder, "Warden's Chain Idol", CHAIN_IDOL, (x, 0.0, z), yaw)
    # The scouting (8.4 / 7.5 s, E held skips it): (1) over the king's shoulder the raven takes wing off its perch and away
    # towards the fog; (2) its own eye, over the wall into the court; (3) it circles high over the boss, who is seen
    # whole from above with his arena around him, his place named. The first shot comes in from the game's camera (no
    # black: the king sent it, it goes at once; in the monastery a hard cut); the last one fades out
    # (every look of (2) and (3) is aimed in the air, not at a floor: a look from the floor's level counted the floor
    # tiles as scenery in the way and pulled the camera down beside it - see CutsceneComponent's clearDistance)
    px, pz = WARDEN_PERCH
    # (it leaves the picture just over the fog's east side: the court's ember beacon burns 10 m before the Warden on the
    # line from the gate - every look from the gate at him went through its fire - so the eye comes in over the court's
    # north-east corner, high, the beacon passing out to the left, and circles him from the east, his columns under it)
    way = (14.0, 4.8, cz + ARENA_HALF + 1.0)
    seat = raven_seat((px, 0.0, pz), 200.0)
    raven_perch(builder, "Raven Perch Warden", (px, 0.0, pz), 200.0, way)
    builder.add(named("Raven Scout Warden Gaze", (12.0, 3.0, cz - 20.0)))
    add_cut_shots(builder, (
        # (1) 1.6 s: high behind the raven's way, a little to its left (the king, sending it, stands at the perch below
        # the line): it turns its head to the court, drops off the crossbar and climbs away to the north-east corner of
        # the court's wall, the camera craning after it; the beacon stays out of the picture on the left; cut while the raven
        # is still big enough to read (the review: 1.2 s on a dot in the sky)
        ("Raven Scout Warden", 1.6, {"look_at_entity": "Raven Perch Warden Raven Flight", "look_at_height": 0.1,
                                     "blend_in_seconds": 0.5},
         (behind_flight(seat, way, 3.6, -1.2, 3.0), behind_flight(seat, way, 3.2, -1.0, 3.3))),
        # (2) 2.4 s: the raven's eye low over the corner's wall, banking east and round as the court opens up below,
        # its gaze down the court's east side to its far corner, the Warden off to the right (the beacon's fire burns 10 m
        # before him: every eye nearer than ~15 m or looking within ~50 degrees of it had it filling a third of the
        # picture, so the eye keeps east and far from it; the line from the gaze to the camera clear of the columns
        # at x 9: a column between them pulls the camera in)
        ("Raven Scout Warden Flight", 2.4, {"look_at_entity": "Raven Scout Warden Gaze", "look_at_height": 0.0},
         ((13.0, 4.5, cz + ARENA_HALF + 0.5), (17.0, 7.0, cz + 8.0), (11.0, 7.0, cz - 4.0))),
        # (3) 4.4 s: it turns on him and drifts low round his east side, sinking (a short arc: only there are both the
        # beacon behind the camera and the column at (9, cz - 9) clear of the picture and of the line to him): the Warden a
        # quarter of the picture, the west arcade and its columns behind him, the beacon and the near column out of the
        # picture on either side
        # (the circle stays north of the line from him to the column at (9, cz - 9): crossing it pulled the camera in);
        # the court is named as the circle slows
        ("Raven Scout Warden Circle", 4.4, {"look_at_entity": "Chain Warden", "look_at_height": 1.9,
                                           "blend_in_seconds": 0.9, "title": "The Warden's Court",
                                           "title_seconds": 2.6, "fade_seconds": 0.5},
         ((11.0, 7.0, cz - 4.0), (10.8, 5.8, cz - 6.0), (10.0, 5.0, cz - 7.5))),
    ))
    # ---- the Drowned Abbot: the psalm in his monastery, the raven into his hall, two reliquaries of his flock ----
    for u, v in RELIQUARIES:
        # (turned to the nave's middle)
        readiness_breakable(builder, "Abbot's Reliquary", RELIQUARY, mon_at(u, v), mon_yaw(1.0 if u < 0 else -1.0, 0.0))
    pu, pv = ABBOT_PERCH
    perch = mon_at(pu, pv)
    # (the monastery stands on the plains' ground there: everything in it is raised to it, the camera points are not)
    floor = terrain_map.height(perch[0], perch[2])

    def mon_up(u, v, y):
        x, _, z = mon_at(u, v)
        return (x, y + floor, z)
    # (into the hall through the top of its portal, over the fog: the opening is 3 m wide and 6 m high, the vaults
    # start at 7.9 m)
    raven_perch(builder, "Raven Perch Abbot", perch, mon_yaw(-1.0, 0.0), mon_up(0.4, 19.0, 4.7))
    seat = raven_seat(perch, mon_yaw(-1.0, 0.0))
    builder.add(named("Raven Scout Abbot Gaze", mon_up(-1.0, 27.0, 3.0)))
    add_cut_shots(builder, (
        # (1) 1.5 s, a cut (a blend in from the game's camera swung past a pillar): from the north aisle behind the perch, between its pillars (the hall's portal stands straight
        # behind the perch from there): the king beside it facing us, the raven on its crossbar; it takes wing and flies
        # away from us into the depth, over the moonlit fallen bay to the top of the portal and its fog
        ("Raven Scout Abbot", 1.5, {"look_at_entity": "Raven Perch Abbot Raven Flight", "look_at_height": 0.1},
         (mon_up(6.5, 9.9, 2.7), mon_up(6.3, 10.4, 2.9))),
        # (2) 2.4 s: its eye through the top of the portal, over the fog, into the flooded hall
        ("Raven Scout Abbot Flight", 2.4, {"look_at_entity": "Raven Scout Abbot Gaze", "look_at_height": 0.0},
         (mon_up(0.5, 18.0, 4.6), mon_up(0.1, 20.4, 4.6), mon_up(-1.8, 23.4, 6.0))),
        # (3) 3.6 s: it turns on the Abbot and circles from before him round to his side under the vault, high, the
        # altar's glow behind him
        ("Raven Scout Abbot Circle", 3.6, {"look_at_entity": "Drowned Abbot", "look_at_height": 1.2,
                                          "blend_in_seconds": 0.9, "title": "The Abbot's Hall",
                                          "title_seconds": 2.4, "fade_seconds": 0.5},
         (mon_up(-1.8, 23.4, 6.0), mon_up(-4.0, 23.8, 6.2), mon_up(-5.4, 27.6, 5.8))),
    ))
    common = {"health_cut_at_full": 0.2, "wrath_at_full": 0.5, "page_title": "READINESS",
              "start_note": "Prepared for this fight: {percent}%",
              "bonus_text": "At the fight: {health}% of his health gone, your wrath {wrath}% full", "done_text": "Fallen"}
    preparations = {
        "Chain Warden": dict(common, description="The gods' jailer of the road east. He waits behind the fog at the far end of the ash plains.",
                             steps=[
            {"label": "Read what his own faithful write of him", "item_id": "letter_of_a_cultist", "weight": 1.0,
             "hint": "The masked cultists of the plains carry letters."},
            {"label": "Send the raven over his court", "item_id": "raven_report_warden", "weight": 1.5,
             "hint": "A raven's perch stands by the road, before his fog."},
            {"label": "Break the idols that bind his strength", "broken_entity": "Warden's Chain Idol", "weight": 1.5,
             "hint": "Two chained idols of the gods stand behind the camps of their faithful."}]),
        "Drowned Abbot": dict(common, description="The abbot of the sunken monastery, who keeps the king's stolen fire in his censer.",
                              steps=[
            {"label": "Read the psalm of his flock", "item_id": "psalm_of_the_flood", "weight": 1.0,
             "hint": "A psalm lies by the fonts of the monastery's reliquary."},
            {"label": "Send the raven into his hall", "item_id": "raven_report_abbot", "weight": 1.5,
             "hint": "A raven's perch stands in the nave, before his fog."},
            {"label": "Break the reliquaries that keep his flame", "broken_entity": "Abbot's Reliquary", "weight": 1.5,
             "hint": "Two reliquaries of his flock stand in the side aisles of the nave."}]),
    }
    for entity in builder.entities:
        found = preparations.get(entity["tag"]["name"])
        if found and "boss" in entity:
            entity["preparation"] = found


def stand_on_terrain(builder):
    """Everything placed on the plains rises to the ground's height where it stands (the floors, the borders and the
    templates far below the world stay where they are)"""
    keep = ("Floor", "Border", "Ash Plains", "Falling Ash", "Ash Grass", "Dead Grass", "Grave Flowers", "Thistles", "Gate Pier", "Gate Lintel", "Gate Portal", "Arena", "Chained Titan", "Camera Point", "Chain Warden ",
            "Monastery Stair")
    half_x, half_z = terrain_map.SIZE_X * 0.5, terrain_map.SIZE_Z * 0.5
    for entity in builder.entities:
        if "parent" in entity or entity["tag"]["name"].startswith(keep):
            continue
        x, y, z = entity["transform"]["position"]
        if z > -0.5 or y < -10.0 or abs(x - terrain_map.CENTER_X) > half_x or abs(z - terrain_map.CENTER_Z) > half_z:
            continue
        entity["transform"]["position"][1] = y + terrain_map.height(x, z)


def copy_shared_assets():
    source = SOURCE_PROJECT / "res"
    target = PROJECT / "res"
    for folder in SHARED_FOLDERS:
        shutil.copytree(source / folder, target / folder, dirs_exist_ok=True)
    for file in SHARED_FILES:
        (target / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / file, target / file)


ACTION_BLEND_SECONDS = 0.13
# (stealth, plan item 27: seconds an unaware foe needs to be sure it saw the king at mid range, and to forget him)
ENEMY_NOTICE_SECONDS = 1.6
ENEMY_FORGET_SECONDS = 5.0


# The engine's plain defaults are the older games' feel; Grave Crown turns on the newer camera, cutscene and combat
# options for itself (the engine serves many souls-likes: Scrap Souls and the second game keep theirs)
GAME_FEEL_CAMERA = {"max_rise": 2.4, "characters_block_view": False, "fade_bodies_before_lens": True,
                    "hide_player_within": 1.0, "frame_tall_targets": True, "avoid_walls": True,
                    "start_behind_player": True, "glide_from_cutscenes": True}


def apply_game_feel(builder):
    for entity in builder.entities:
        if "follow_camera" in entity:
            entity["follow_camera"].update(GAME_FEEL_CAMERA)
        if "cutscene" in entity:
            # a hold skips a scene (a key mashed through a fog gate skipped the boss's intro)
            entity["cutscene"].setdefault("skip_hold_seconds", 0.6)
        if "environment" in entity:
            entity["environment"].setdefault("anti_aliasing", True)
        if "character_controller" in entity:
            entity["character_controller"].setdefault("release_turn_seconds", 0.6)
        if "character_actions" in entity:
            entity["character_actions"].setdefault("step_gap", 0.55)
            entity["character_actions"].setdefault("running_step_gap", 0.75)


def main():
    copy_shared_assets()
    source = json.loads(SOURCE_SCENE.read_text(encoding="utf-8"))["entities"]
    builder = SceneBuilder(source)
    rng = random.Random(7)
    add_sky_and_camera(builder)
    add_player(builder)
    add_effects(builder)
    add_crypt(builder)
    add_plains(builder, rng)
    add_arena(builder)
    add_monastery(builder)
    add_horse(builder)
    # A rider of the church on the open road of the plains, between the knights (he charges past, cuts, wheels round;
    # after the black horse: his mount is set up as it)
    undead_horseman(builder, (-6.0, 0.0, -52.0), 160.0)
    add_court_npcs(builder)
    add_books(builder)
    add_weapon_forms(builder)
    add_blood_and_water(builder)
    add_rats(builder)
    add_resting_knights(builder)
    add_banner_sway(builder)
    add_crows(builder)
    add_eye_flames(builder)
    add_beacons(builder)
    add_readiness(builder)
    stealth_layout.add_stealth(builder)
    # The Earth Titan's burning valley (plan item 28): the gap, the bonfire, the fog, the titan and its climb
    titan_layout.add_titan_valley(builder, sys.modules[__name__])
    add_memorials(builder)
    stand_on_terrain(builder)
    # Foes notice the king over a moment, not at once (plan item 27, stealth): a "?" grows over an unaware one that
    # glimpses him, it turns to look, and fights only when sure; out of sight it forgets. Not the bosses (they wake
    # with their fog), not the summoned court, not the horse riders (they charge from afar)
    for entity in builder.entities:
        enemy = entity.get("enemy")
        if enemy and "boss" not in entity and not enemy.get("is_ally") and "mount" not in entity:
            enemy.setdefault("notice_seconds", ENEMY_NOTICE_SECONDS)
            enemy.setdefault("forget_seconds", ENEMY_FORGET_SECONDS)
    TARGET_SCENE.parent.mkdir(parents=True, exist_ok=True)
    # Every fighter eases into a move over 0.13 s (the engine's 0.08 s cut into a blow in about 2 frames: a pop at the
    # start of every cut, roll and dodge - the review of the moves in a fight, 2026-12-04)
    for entity in builder.entities:
        if "character_actions" in entity:
            entity["character_actions"]["blend_seconds"] = entity.pop("own_blend_seconds", ACTION_BLEND_SECONDS)
    # Every fighter (and horse) outlined by the cold storm sky (VISUAL_ALIVE_STUDY #7: rim light - figures read against
    # the dark ground in the low resolution picture, as Hollow Knight keeps its figures a value apart)
    # (off since 2026-12-16: look E, chosen by the user, has neither rim nor fill light)
    for entity in (builder.entities if FIGURE_LIGHTS else []):
        if "character_actions" in entity and "model" in entity and not entity["model"].get("rim_glow"):
            entity["model"]["rim_glow"] = [0.1, 0.085, 0.16]
    # ...and lit softly from the camera's side, so a fighter with the sun behind him keeps two or three tones instead of
    # a black blob (visual review 2026-12-15 #3); the king a little more, to stay the clearest figure in a fight
    for entity in (builder.entities if FIGURE_LIGHTS else []):
        if "character_actions" in entity and "model" in entity and not entity["model"].get("fill_light"):
            is_king = entity["tag"]["name"] == "Player"
            entity["model"]["fill_light"] = [0.42, 0.4, 0.5] if is_king else [0.26, 0.25, 0.3]
    # Thin standing things (poles, banners, braziers, columns, lanterns): the camera goes past them and they are seen
    # through while they stand between the lens and the king (visual review 2026-12-15 #8: a banner pole hid him 3 s)
    for entity in builder.entities:
        box = entity.get("box_collider")
        if not box or "model" not in entity or "character_actions" in entity or "parent" in entity:
            continue
        half, scale = box.get("half_extents", [1, 1, 1]), entity["transform"].get("scale", [1, 1, 1])
        if max(half[0] * scale[0], half[2] * scale[2]) <= 0.6 and half[1] * scale[1] >= 0.8:
            box["blocks_camera"] = False
            entity["model"].setdefault("fade_before_camera_radius", 0.75)

    # Barrels, chests, stools, jugs and urns break under a blow into pieces that stay (VISUAL_ALIVE_STUDY #3;
    # debris_generator.py). Box: (offset y, half x, half y, half z) in the model's own size
    breakables = {"ph_barrel_a": ("debris_wood", (0.45, 0.32, 0.45, 0.32), 9, 1.2),
                  "ph_barrel_b": ("debris_wood", (0.45, 0.32, 0.45, 0.32), 9, 1.2),
                  "ph_chest": ("debris_wood", (0.3, 0.45, 0.3, 0.3), 8, 1.1),
                  "ph_stool": ("debris_wood", (0.25, 0.22, 0.25, 0.22), 5, 0.8),
                  "ph_jug": ("debris_pottery", (0.18, 0.13, 0.18, 0.13), 6, 0.9),
                  "ph_urn": ("debris_pottery", (0.3, 0.2, 0.3, 0.2), 8, 1.2),
                  "ph_vase": ("debris_pottery", (0.3, 0.2, 0.3, 0.2), 8, 1.2)}
    for entity in builder.entities:
        found = breakables.get(entity.get("model", {}).get("model_name"))
        if not found or "parent" in entity:
            continue
        debris, (offset_y, hx, hy, hz), count, size = found
        entity["breakable"] = {"local_offset": [0.0, offset_y, 0.0], "half_extents": [hx, hy, hz],
                               "debris_model": debris, "debris_count": count, "debris_size": size,
                               "debris_speed": 3.5, "effect": "Bone Dust",
                               "sound": "@game/Sounds/Combat/BodyFall/bodyfall_417994.ogg", "sound_volume": 0.9}

    # Flames never stand still (VISUAL_ALIVE_STUDY #6): every light of a fire, brazier, candle or lantern flickers;
    # windows, spells and the moon stay steady
    for entity in builder.entities:
        name = str(entity.get("tag", {}).get("tag", entity.get("tag", {}).get("name", ""))).lower()
        if "point_light" in entity and not any(w in name for w in ("window", "waking", "glow", "spell", "rune")):
            if any(w in name for w in ("brazier", "candle", "lantern", "torch", "fire", "flame", "censer", "chandelier")):
                entity["point_light"]["flicker"] = 0.3 if "candle" in name else 0.45
    apply_game_feel(builder)
    TARGET_SCENE.write_text(json.dumps({"entities": builder.entities, "scene_name": "Main"}, indent=1), encoding="utf-8")
    print(f"{len(builder.entities)} entities -> {TARGET_SCENE}")


if __name__ == "__main__":
    main()
