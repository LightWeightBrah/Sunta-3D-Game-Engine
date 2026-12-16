"""
Suggested places for the props-and-landmarks pass (props_upgrade_generator.py), for the level designer to move into
build_scene.py, and a preview tool that puts them into a TEST COPY's scene only (never the project's own Main.scene):

    python Projects/GraveCrown/Tools/props_upgrade_placements.py <test copy's Main.scene> [<test copy's Models folder>]

Each entry: (model, set folder, (x, y, z), yaw, scale, collider half or None, collider offset, extra model settings).
- x/z are world meters (the crypt's throne north at +z, the plains south at -z); y is meters above the ground: on the
  plains the terrain's height (terrain_map.height) is added, as build_scene.stand_on_terrain does for z < -0.5.
- yaw as build_scene's: the piece's shown face (the engine's -Z) turned towards (dx, dz) by atan2(-dx, -dz):
  0 faces south, 180 north, -90 east, 90 west.
- colliders are the model's own (the transform's scale scales the box), as build_scene's piece().
"""

import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import terrain_map  # noqa: E402

FAR = {"fog_amount": 0.55, "emissive_strength": 1.0}

PLACEMENTS = {
    # ===== The plains: landmarks that give the world its scale =====
    "plains": [
        # a kneeling god of the church, 30 m, on the eastern hills, facing the road
        ("lm_god_statue", "landmarks", (44.0, -0.4, -64.0), 90.0, 1.0, None, None, {}),
        # the fallen titan: his spine along the western plains, his skull where the ribs end in the north
        ("lm_titan_ribs", "landmarks", (-44.0, -1.5, -104.0), 8.0, 1.0, None, None, {}),
        ("lm_titan_skull", "landmarks", (-40.0, -1.0, -72.0), -70.0, 1.0, None, None, {}),
        # the church's cathedral on the south-western crags, a silhouette beyond the Warden's court
        ("lm_cathedral", "landmarks", (-72.0, 0.0, -196.0), -150.0, 1.0, None, None, FAR),
        # the gods' great chains staked into the plains, pulling south
        ("lm_chain_pillar", "landmarks", (30.0, -0.2, -38.0), 10.0, 1.0, None, None, {}),
        # (east of the road: at (-34, -92) it stood in front of the titan's ribs from the camps)
        ("lm_chain_pillar", "landmarks", (44.0, -0.2, -104.0), -15.0, 0.9, None, None, {}),
        # an aqueduct of the old realm running into the eastern mountains
        ("lm_aqueduct", "landmarks", (57.0, -0.5, -36.0), 90.0, 1.0, None, None, {}),
        # huge dead trees
        ("lm_dead_tree", "landmarks", (-44.0, -0.3, -50.0), 40.0, 1.0, None, None, {}),
        ("lm_dead_tree", "landmarks", (34.0, -0.3, -114.0), 200.0, 1.1, None, None, {}),
        ("lm_dead_tree", "landmarks", (26.0, -0.3, -8.0), 120.0, 0.85, None, None, {}),
        # a battlefield of the lost war east of the road, round the sword graves at (26, -76)
        ("wd_siege_engine", "landmarks", (34.0, -0.2, -84.0), 30.0, 1.0, None, None, {}),
        ("wd_spear_field", "landmarks", (28.5, -0.1, -81.0), 10.0, 1.0, None, None, {}),
        ("wd_spear_field", "landmarks", (38.0, -0.1, -91.0), 130.0, 1.1, None, None, {}),
        ("wd_spear_field", "landmarks", (31.0, -0.1, -90.5), 250.0, 0.9, None, None, {}),
    ],
    # ===== The road: shrines and cairns (the rider's lane x -9..-3, z -62..-20 kept clear) =====
    "road": [
        ("rd_wayside_shrine", "road", (7.2, 0.0, -30.0), 90.0, 1.0, None, None, {}),
        ("rd_wayside_shrine", "road", (-7.4, 0.0, -70.0), -90.0, 1.0, None, None, {}),
        ("rd_wayside_shrine", "road", (7.2, 0.0, -106.0), 90.0, 1.0, None, None, {}),
        ("rd_cairn", "road", (-10.6, 0.0, -30.0), -80.0, 1.0, None, None, {}),
        ("rd_cairn", "road", (7.8, 0.0, -64.0), 100.0, 0.9, None, None, {}),
        ("rd_cairn", "road", (-7.6, 0.0, -96.0), -100.0, 1.0, None, None, {}),
        ("rd_cairn", "road", (6.6, 0.0, -117.0), 80.0, 1.1, None, None, {}),
    ],
    # ===== The crypt (floor at 0; walls at x +-9, columns at x +-4.5, sarcophagi at x +-6.9 z 6/14/22/30) =====
    "crypt": [
        # kneeling knights in the aisles between the sarcophagi, facing the nave
        ("cr_kneeling_knight", "crypt", (-6.7, 0.0, 10.0), -90.0, 1.0, None, None, {}),
        ("cr_kneeling_knight", "crypt", (6.7, 0.0, 10.0), 90.0, 1.0, None, None, {}),
        ("cr_kneeling_knight", "crypt", (-6.7, 0.0, 26.0), -90.0, 1.0, None, None, {}),
        ("cr_kneeling_knight", "crypt", (6.7, 0.0, 26.0), 90.0, 1.0, None, None, {}),
        # ossuary niches on the side walls behind the sarcophagi, between the king's banners
        ("cr_ossuary_wall", "crypt", (-8.3, 0.0, 6.0), -90.0, 1.0, None, None, {}),
        ("cr_ossuary_wall", "crypt", (8.3, 0.0, 6.0), 90.0, 1.0, None, None, {}),
        ("cr_ossuary_wall", "crypt", (-8.3, 0.0, 22.0), -90.0, 1.0, None, None, {}),
        ("cr_ossuary_wall", "crypt", (8.3, 0.0, 22.0), 90.0, 1.0, None, None, {}),
        # mounds of candles
        ("cr_candle_cluster", "crypt", (-6.9, 0.0, 18.0), 30.0, 1.0, None, None, {}),
        ("cr_candle_cluster", "crypt", (6.9, 0.0, 2.6), 200.0, 0.9, None, None, {}),
        ("cr_candle_cluster", "crypt", (-6.9, 0.0, 34.0), 110.0, 1.0, None, None, {}),
        # chains hanging from the aisles' vaults
        ("cr_hanging_chains", "crypt", (-6.9, 7.9, 14.0), 0.0, 1.0, None, None, {}),
        ("cr_hanging_chains", "crypt", (6.9, 7.9, 30.0), 70.0, 1.0, None, None, {}),
    ],
    # ===== The throne end of the crypt (the throne at z 36.5, the window in the north wall at z 40) =====
    "throne": [
        ("tr_tapestry", "throne", (-5.3, 7.7, 39.2), 0.0, 1.0, None, None, {"emissive_strength": 0.0}),
        ("tr_tapestry", "throne", (5.3, 7.7, 39.2), 0.0, 1.0, None, None, {"emissive_strength": 0.0}),
        ("tr_chandelier", "throne", (0.0, 7.9, 22.0), 0.0, 1.0, None, None, {"emissive_strength": 1.0}),
        ("tr_chandelier_fallen", "throne", (6.4, 0.0, 18.0), 15.0, 1.0, None, None, {}),
    ],
    # ===== The Chain Warden's court (centre (0, -146), walls at +-22) =====
    "arena": [
        ("ar_chained_statue", "arena", (-7.0, 0.0, -166.0), 180.0, 1.0, None, None, {}),
        ("ar_chained_statue", "arena", (7.0, 0.0, -166.0), 180.0, 1.0, None, None, {}),
        ("ar_chained_statue", "arena", (-20.2, 0.0, -154.0), -90.0, 1.0, None, None, {}),
        ("ar_chained_statue", "arena", (20.2, 0.0, -154.0), 90.0, 1.0, None, None, {}),
    ],
}

# Colliders: (half extents, offset) in the model's own meters, from the bounds props_upgrade_generator.py prints
# (PROP lines); what hangs overhead or is flat has none. The camera may look past the low ones (blocks_camera False)
COLLIDERS = {
    "lm_god_statue": ((9.5, 4.0, 10.5), None),        # the plinth, walled up to 8 m: the statue is not climbed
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
LOW = ("cr_candle_cluster", "tr_chandelier_fallen", "wd_spear_field")


def entity(model, position, yaw, scale, half, offset, extra):
    x, y, z = position
    if z < -0.5:
        y += terrain_map.height(x, z)
    rad = math.radians(yaw) * 0.5
    settings = {"is_visible": True, "model_name": model}
    settings.update(extra)
    result = {"tag": {"name": "Upgrade " + model}, "model": settings,
              "transform": {"position": [x, y, z], "rotation": [0.0, yaw, 0.0],
                            "rotation_quaternion": [math.cos(rad), 0.0, math.sin(rad), 0.0], "scale": [scale] * 3}}
    half, offset = half or COLLIDERS.get(model, (None, None))[0], offset or COLLIDERS.get(model, (None, None))[1]
    if half:
        result["box_collider"] = {"half_extents": list(half), "is_trigger": False, "layer": 1,
                                  "local_offset": list(offset or (0.0, half[1], 0.0)),
                                  "show_gizmos": False}
        if model in LOW:
            result["box_collider"]["blocks_camera"] = False
    return result


def main():
    scene_path = sys.argv[1]
    scene = json.load(open(scene_path, encoding="utf-8"))
    count = 0
    for area, items in PLACEMENTS.items():
        for model, folder, position, yaw, scale, half, offset, extra in items:
            scene["entities"].append(entity(model, position, yaw, scale, half, offset, extra))
            count += 1
    json.dump(scene, open(scene_path, "w", encoding="utf-8"), indent=1)
    if len(sys.argv) > 2:
        models = sys.argv[2]
        source = os.path.normpath(os.path.join(HERE, "..", "res", "Models"))
        for folder in ("Props/landmarks", "Props/crypt", "Props/throne", "Props/road", "Props/arena", "Gothic"):
            shutil.copytree(os.path.join(source, folder), os.path.join(models, folder), dirs_exist_ok=True)
    print(count, "pieces placed in", scene_path)


if __name__ == "__main__":
    main()
