"""
Checks a rigged character's skin weights: where its vertices go wrong when the animations bend it, and why.

    blender --background --factory-startup --python Tools/Blender/weight_check.py -- \
        --model Projects/GraveCrown/res/Models/Characters/GraveKing/grave_king.gltf --out out/weight_check/GraveKing

What it measures:
    - at rest, far influence: a vertex weighted to a bone that lies far from it (a cape on a thigh, a pauldron on the
      head) - the main cause of vertices thrown to the wrong place
    - for every clip, frame by frame:
        stretch - how much the edges around a vertex grow or shrink against the rest pose (1.0 = unchanged)
        drift   - how far a vertex lands from where its main bone alone would carry it: large where it is shared by
                  bones that move very differently (a collapsed shoulder, a twisted wrist, a cape torn by a leg)
    - renders the worst frame of the worst clips front and side, the bad vertices in red, plus the far influences

Writes report.json, report.md and PNGs into --out. The engine draws the same skinning (linear blend of up to four
bones); what Blender cannot see: the spring bones (cape, loincloth) and the hand IK, which the engine adds on top
"""

import argparse
import json
import math
import os
import sys

import bpy
import numpy
from mathutils import Vector

# A vertex is bad when, at some frame:
STRETCH_LIMIT = 1.6            # its edges grow past this many times their rest length
SQUASH_LIMIT = 0.45            # or shrink below this
DRIFT_LIMIT = 0.06             # parts of the character's height away from where its main bone alone would put it
# At rest: a bone that pulls a vertex with this weight or more must be within this distance (parts of the height)
FAR_WEIGHT = 0.1
FAR_DISTANCE = 0.16
VISIBLE = 0.005               # and only when the edge changes by more than this part of the height (about 1 cm):
                             # a 2 mm edge doubling is not seen in a game; 0 = every stretched edge counts
FRAME_STEP = 2                 # check every this many frames
RENDERED_CLIPS = 4             # how many of the worst clips get pictures


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--clips", default="", help="only these clips (comma separated)")
    parser.add_argument("--no-squash", action="store_true", help="do not count edges squashed on the inside of a bend")
    parser.add_argument("--visible", type=float, default=None, help="override VISIBLE (part of the height)")
    parser.add_argument("--dual-quaternion", action="store_true", help="skin with dual quaternions (keeps volume)")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return parser.parse_args(argv)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == armature]
    return armature, meshes


def world_points(mesh, evaluated=True):
    source = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()) if evaluated else mesh
    count = len(source.data.vertices)
    coordinates = numpy.empty(count * 3)
    source.data.vertices.foreach_get("co", coordinates)
    matrix = numpy.array(mesh.matrix_world)
    return coordinates.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


class Skin:
    """One mesh's weights as arrays: up to four bones per vertex, like the engine"""

    def __init__(self, mesh, armature):
        self.mesh = mesh
        names = {group.index: group.name for group in mesh.vertex_groups}
        self.bones = [bone.name for bone in armature.data.bones]
        bone_index = {name: i for i, name in enumerate(self.bones)}
        count = len(mesh.data.vertices)
        self.index = numpy.zeros((count, 4), dtype=numpy.int32)
        self.weight = numpy.zeros((count, 4))
        for vertex in mesh.data.vertices:
            slots = sorted(((slot.weight, names[slot.group]) for slot in vertex.groups
                            if names.get(slot.group) in bone_index and slot.weight > 0.0), reverse=True)[:4]
            total = sum(weight for weight, _ in slots) or 1.0
            for k, (weight, name) in enumerate(slots):
                self.index[vertex.index, k] = bone_index[name]
                self.weight[vertex.index, k] = weight / total
        self.unweighted = int((self.weight.sum(axis=1) == 0).sum())
        edges = numpy.empty(len(mesh.data.edges) * 2, dtype=numpy.int32)
        mesh.data.edges.foreach_get("vertices", edges)
        self.edges = edges.reshape(-1, 2)
        self.rest = world_points(mesh, evaluated=False)
        lengths = numpy.linalg.norm(self.rest[self.edges[:, 0]] - self.rest[self.edges[:, 1]], axis=1)
        self.edges = self.edges[lengths > 1e-4]
        self.rest_lengths = lengths[lengths > 1e-4]


def bone_segments(armature):
    """Rest head and tail of every bone, world space"""
    matrix = armature.matrix_world
    return {bone.name: (numpy.array(matrix @ bone.head_local), numpy.array(matrix @ bone.tail_local))
            for bone in armature.data.bones}


def distance_to_segments(points, heads, tails):
    along = tails - heads
    length = numpy.maximum((along * along).sum(axis=1), 1e-12)
    t = numpy.clip(((points - heads) * along).sum(axis=1) / length, 0.0, 1.0)
    return numpy.linalg.norm(points - (heads + along * t[:, None]), axis=1)


def far_influences(skin, segments, height):
    """Vertices pulled (weight >= FAR_WEIGHT) by a bone far from them at rest, grouped by bone"""
    heads = numpy.array([segments[name][0] for name in skin.bones])
    tails = numpy.array([segments[name][1] for name in skin.bones])
    flagged = numpy.zeros(len(skin.rest), dtype=bool)
    by_bone = {}
    for k in range(4):
        bones = skin.index[:, k]
        distance = distance_to_segments(skin.rest, heads[bones], tails[bones])
        far = (skin.weight[:, k] >= FAR_WEIGHT) & (distance > FAR_DISTANCE * height)
        flagged |= far
        for bone in numpy.unique(bones[far]):
            name = skin.bones[bone]
            by_bone[name] = by_bone.get(name, 0) + int((far & (bones == bone)).sum())
    return flagged, dict(sorted(by_bone.items(), key=lambda item: -item[1]))


def skinning_matrices(armature):
    """Per bone: rest world -> posed world (what linear blend skinning applies)"""
    world = armature.matrix_world
    inverse = world.inverted()
    result = []
    for bone in armature.data.bones:
        pose = armature.pose.bones[bone.name]
        result.append(numpy.array(world @ pose.matrix @ bone.matrix_local.inverted() @ inverse))
    return numpy.array(result)


def frame_measures(skin, matrices, height):
    posed = world_points(skin.mesh)
    lengths = numpy.linalg.norm(posed[skin.edges[:, 0]] - posed[skin.edges[:, 1]], axis=1)
    ratio = lengths / skin.rest_lengths
    # an edge whose length changes by less than a visible distance counts as unchanged
    ratio = numpy.where(numpy.abs(lengths - skin.rest_lengths) > VISIBLE * height, ratio, 1.0)
    count = len(posed)
    most = numpy.ones(count)
    least = numpy.ones(count)
    for side in (0, 1):
        numpy.maximum.at(most, skin.edges[:, side], ratio)
        numpy.minimum.at(least, skin.edges[:, side], ratio)
    main = matrices[skin.index[:, 0]]
    rigid = numpy.einsum("nij,nj->ni", main[:, :3, :3], skin.rest) + main[:, :3, 3]
    drift = numpy.linalg.norm(posed - rigid, axis=1) / height
    weighted = skin.weight.sum(axis=1) > 0
    bad = weighted & ((most > STRETCH_LIMIT) | (least < SQUASH_LIMIT) | (drift > DRIFT_LIMIT))
    return bad, most, least, drift


CLOTH_PREFIXES = ("Cape", "Loin")


def is_cloth(name):
    return name.startswith(CLOTH_PREFIXES)


def pairs_of(skin, vertices):
    """Which bones share the bad vertices (main + second with weight >= 0.1): the pair that tears them"""
    found = {}
    for v in vertices:
        first = skin.bones[skin.index[v, 0]]
        second = skin.bones[skin.index[v, 1]] if skin.weight[v, 1] >= 0.1 else "-"
        key = f"{first}+{second}"
        found[key] = found.get(key, 0) + 1
    return found


def region_of(skin, vertices):
    """The main bones of these vertices, most common first: where on the body the trouble is"""
    if not len(vertices):
        return []
    bones, counts = numpy.unique(skin.index[vertices, 0], return_counts=True)
    order = numpy.argsort(-counts)[:4]
    return [f"{skin.bones[bones[i]]} ({int(counts[i])})" for i in order]


def check_clip(armature, skins, action, height):
    armature.animation_data.action = action
    start, end = (int(round(value)) for value in action.frame_range)
    worst = {"bad": -1}
    ever_bad = [numpy.zeros(len(skin.rest), dtype=bool) for skin in skins]
    most_drift = 0.0
    for frame in range(start, end + 1, FRAME_STEP):
        bpy.context.scene.frame_set(frame)
        matrices = skinning_matrices(armature)
        total = 0
        for i, skin in enumerate(skins):
            bad, most, least, drift = frame_measures(skin, matrices, height)
            ever_bad[i] |= bad
            total += int(bad.sum())
            most_drift = max(most_drift, float(drift.max()))
        if total > worst["bad"]:
            worst = {"bad": total, "frame": frame}
    vertices = sum(len(skin.rest) for skin in skins)
    regions = []
    pairs = {}
    body_bad = 0
    for skin, flags in zip(skins, ever_bad):
        vertices_bad = numpy.nonzero(flags)[0]
        regions += region_of(skin, vertices_bad)
        for key, count in pairs_of(skin, vertices_bad).items():
            pairs[key] = pairs.get(key, 0) + count
        body_bad += sum(1 for v in vertices_bad if not is_cloth(skin.bones[skin.index[v, 0]]))
    pairs = dict(sorted(pairs.items(), key=lambda item: -item[1])[:6])
    return {
        "clip": action.name, "frames": [start, end],
        "worst_frame": worst.get("frame", start), "bad_at_worst": worst["bad"],
        "bad_percent_at_worst": round(100.0 * worst["bad"] / max(vertices, 1), 2),
        "ever_bad": int(sum(flags.sum() for flags in ever_bad)),
        "most_drift_cm": round(most_drift * height * 100, 1),
        "where": regions[:5],
        "ever_bad_body": int(body_bad),
        "pairs": pairs,
    }


# ---- pictures ----

def paint(skin, flags, color_name="Check"):
    data = skin.mesh.data
    attribute = data.color_attributes.get(color_name) or data.color_attributes.new(color_name, "FLOAT_COLOR", "POINT")
    colors = numpy.tile(numpy.array([0.72, 0.72, 0.70, 1.0]), (len(data.vertices), 1))
    colors[flags] = (0.95, 0.08, 0.05, 1.0)
    attribute.data.foreach_set("color", colors.ravel())
    data.color_attributes.active_color = attribute


def set_up_render(resolution=720):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "VERTEX"
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.film_transparent = False
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.color = (0.08, 0.08, 0.09)
    if not scene.camera:
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        scene.collection.objects.link(camera)
        scene.camera = camera
    scene.camera.data.type = "ORTHO"


def frame_camera(skins, side):
    points = numpy.vstack([world_points(skin.mesh) for skin in skins])
    low, high = points.min(axis=0), points.max(axis=0)
    center = Vector(((low + high) / 2).tolist())
    size = float(max(high - low)) * 1.1
    camera = bpy.context.scene.camera
    camera.data.ortho_scale = size
    # Imported glTF characters face +Y in Blender here; front = looking at their face
    direction = Vector((0, 1, 0)) if side == "front" else Vector((1, 0, 0))
    camera.location = center + direction * (size * 3)
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera.data.clip_end = size * 10


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    options = arguments()
    os.makedirs(options.out, exist_ok=True)
    global VISIBLE, SQUASH_LIMIT
    if options.no_squash:
        SQUASH_LIMIT = 0.0
    if options.visible is not None:
        VISIBLE = options.visible
    armature, meshes = load(os.path.abspath(options.model))
    skins = [Skin(mesh, armature) for mesh in meshes]
    if options.dual_quaternion:
        for mesh in meshes:
            for modifier in mesh.modifiers:
                if modifier.type == "ARMATURE":
                    modifier.use_deform_preserve_volume = True
    if armature.animation_data is None:
        armature.animation_data_create()
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)
    rest = numpy.vstack([skin.rest for skin in skins])
    height = float(rest[:, 2].max() - rest[:, 2].min())
    segments = bone_segments(armature)

    report = {"model": options.model, "height_m": round(height, 3),
              "vertices": int(sum(len(s.rest) for s in skins)), "bones": len(armature.data.bones),
              "unweighted_vertices": sum(s.unweighted for s in skins),
              "limits": {"visible_cm": round(VISIBLE * height * 100, 1), "stretch": STRETCH_LIMIT, "squash": SQUASH_LIMIT, "drift_cm": round(DRIFT_LIMIT * height * 100, 1),
                         "far_cm": round(FAR_DISTANCE * height * 100, 1), "far_weight": FAR_WEIGHT}}
    far = []
    far_total = 0
    far_bones = {}
    for skin in skins:
        flags, by_bone = far_influences(skin, segments, height)
        far.append(flags)
        far_total += int(flags.sum())
        for name, count in by_bone.items():
            far_bones[name] = far_bones.get(name, 0) + count
    report["far_influence_vertices"] = far_total
    report["far_influence_by_bone"] = dict(sorted(far_bones.items(), key=lambda item: -item[1]))

    wanted = {name.strip() for name in options.clips.split(",") if name.strip()}
    actions = [a for a in bpy.data.actions if not wanted or a.name in wanted]
    clips = []
    for action in actions:
        result = check_clip(armature, skins, action, height)
        clips.append(result)
        print(f"[weight_check] {result['clip']}: worst frame {result['worst_frame']}, "
              f"{result['bad_percent_at_worst']}% bad, drift up to {result['most_drift_cm']} cm", flush=True)
    clips.sort(key=lambda c: -c["bad_percent_at_worst"])
    report["clips"] = clips

    set_up_render()
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)
    for skin, flags in zip(skins, far):
        paint(skin, flags)
    for side in ("front", "side"):
        frame_camera(skins, side)
        render(os.path.join(os.path.abspath(options.out), f"far_influence_{side}.png"))
    for clip in clips[:RENDERED_CLIPS]:
        action = bpy.data.actions[clip["clip"]]
        armature.animation_data.action = action
        bpy.context.scene.frame_set(clip["worst_frame"])
        matrices = skinning_matrices(armature)
        for skin in skins:
            bad, *_ = frame_measures(skin, matrices, height)
            paint(skin, bad)
        pictures = []
        for side in ("front", "side"):
            frame_camera(skins, side)
            name = f"clip_{clip['clip']}_{side}.png"
            render(os.path.join(os.path.abspath(options.out), name))
            pictures.append(name)
        # close-ups where the trouble usually is: shoulders, hands, knees (front and back)
        for part, bones, size in (("shoulders", ("Shoulder_L", "Shoulder_R"), 0.8), ("hand_L", ("Hand_L",), 0.35),
                                  ("hand_R", ("Hand_R",), 0.35), ("knees", ("Shin_L", "Shin_R"), 0.8)):
            if any(b not in armature.pose.bones for b in bones):
                continue
            center = sum((armature.matrix_world @ armature.pose.bones[b].head for b in bones), Vector()) / len(bones)
            for side, direction in (("front", Vector((0, 1, 0))), ("back", Vector((0, -1, 0)))):
                camera = bpy.context.scene.camera
                camera.data.ortho_scale = size
                camera.location = center + direction * 4
                camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
                name = f"clip_{clip['clip']}_{part}_{side}.png"
                render(os.path.join(os.path.abspath(options.out), name))
                pictures.append(name)
        clip["pictures"] = pictures

    with open(os.path.join(options.out, "report.json"), "w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
    lines = [f"# Weight check: {os.path.basename(options.model)}", "",
             f"Height {report['height_m']} m, {report['vertices']} vertices, {report['bones']} bones, "
             f"{report['unweighted_vertices']} unweighted.", "",
             f"Far influence (weight >= {FAR_WEIGHT} from a bone over {report['limits']['far_cm']} cm away): "
             f"{far_total} vertices; by bone: " + ", ".join(f"{k} {v}" for k, v in list(far_bones.items())[:8]), "",
             "| clip | worst frame | bad % | ever bad (body) | drift cm | tearing bone pairs (vertices) |",
             "|---|---|---|---|---|---|"]
    for clip in clips:
        lines.append(f"| {clip['clip']} | {clip['worst_frame']} | {clip['bad_percent_at_worst']} | {clip['ever_bad']} "
                     f"({clip['ever_bad_body']}) | {clip['most_drift_cm']} | "
                     f"{', '.join(f'{k} {v}' for k, v in clip['pairs'].items())} |")
    with open(os.path.join(options.out, "report.md"), "w", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
    print("[weight_check] done:", options.out, flush=True)


main()
