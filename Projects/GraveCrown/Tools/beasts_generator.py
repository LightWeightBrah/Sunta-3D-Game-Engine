"""
Generates the four-legged beasts of Grave Crown: the dead king's black horse, the undead horse of the rider (the
skeleton horse: the black horse's concept redrawn as bones, so it has its size and build and wears the same rig and
clips) and the wolf. Meshy made their meshes; Mesh2Motion (CC0, app.mesh2motion.org) gives a quadruped skeleton with motion
capture-like clips (horse: idle, walk, trot, gallop, rear, kick, death...; fox: for the wolf). The skeleton is fitted to the
mesh (the length of the body and the height), the mesh is skinned to it by Blender's automatic weights and the clips
play as they are.

    blender --background --factory-startup --python Projects/GraveCrown/Tools/beasts_generator.py -- --out Projects/GraveCrown/res/Models/Characters
    (--only black_horse / skeleton_horse / ash_wolf, --preview <folder>)

Writes <out>/<Folder>/<name>.gltf (+ textures). The beast faces +Y in Blender (the engine's forward, -Z)
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Tools", "Blender"))
sys.path.insert(0, BLENDER)
sys.path.insert(0, HERE)

import character_from_mesh  # noqa: E402
import wolf_moves  # noqa: E402
from sunta_blender import clear_scene, export_gltf, select_only, place_preview_camera, setup_preview_render, show_only  # noqa: E402

GENERATED = os.path.join(BLENDER, "Generated", "GraveCrown")
MESH2MOTION = os.path.join(BLENDER, "Mesh2Motion")


class Beast:
    def __init__(self, source, folder, name, height, skeleton, clips, renames, brightness=1.4, glow=None, caparison=False):
        self.source, self.folder, self.name, self.height = source, folder, name, height
        self.skeleton, self.clips, self.renames, self.brightness = skeleton, clips, renames, brightness
        # (hue ranges in degrees, the lowest saturation and value): the texels that shine by themselves (<name>_emissive.png)
        self.glow = glow
        # a cloth over the back and the hips that follows the body, never the legs (see caparison_share)
        self.caparison = caparison


# The clip names the engine sees: idle, walk, the trot as the run of a led horse, the gallop as the run of a ridden one
HORSE_CLIPS = os.path.join(MESH2MOTION, "horse", "horse-animations.glb")
HORSE_NAMES = {"Idle": "Idle", "Walk": "Walk", "Trot": "Trot", "Run": "Gallop", "Rear": "Rear", "Kick": "Kick",
               "Death": "Death", "Head_But": "Head_Butt", "Eating": "Eat", "Turn_Left": "Turn_Left",
               "Turn_Right": "Turn_Right"}

# The wolf: the fox's skeleton and clips (one file per clip), named as a melee enemy's moves
FOX = os.path.join(MESH2MOTION, "fox")
WOLF_CLIPS = {"idle": "Idle", "walk": "Walk", "run": "Run", "bite": "Attack_Light_1", "jump": "Attack_Heavy",
              "death": "Death", "shake-off": "Hit", "howl": "Howl", "idle-alert": "Alert"}

# The skeleton horse's violet fire (the eye sockets, the embers in the rib cage) shines; the faded violet trim of its
# caparison is darker and greyer and does not
SKELETON_HORSE_GLOW = ([(255.0, 315.0)], 0.35, 0.42)

BEASTS = [
    Beast("horse.glb", "BlackHorse", "black_horse", 2.25, HORSE_CLIPS, None, HORSE_NAMES, brightness=0.9),
    # The undead horse of the rider (QA 2026-12-14: no rider on a skeleton horse on the plains): Meshy Image to 3D of
    # Concepts/ThirdGame/Variants/skeleton_horse_v2.png (horse_b.png redrawn as bones in the same pose), as tall as the
    # black horse - the same Mesh2Motion horse rig and clips
    Beast("skeleton_horse.glb", "SkeletonHorse", "skeleton_horse", 2.25, HORSE_CLIPS, None, HORSE_NAMES, brightness=1.15,
          glow=SKELETON_HORSE_GLOW, caparison=True),
    Beast("enemy_wolf.glb", "AshWolf", "ash_wolf", 1.25, os.path.join(FOX, "skeleton.glb"),
          {os.path.join(FOX, "animations", name + ".glb"): ours for name, ours in WOLF_CLIPS.items()}, None),
]


def parse_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", default="")
    parser.add_argument("--preview", default="")
    return parser.parse_args(argv)


def bounds(points):
    return (Vector([min(p[i] for p in points) for i in range(3)]), Vector([max(p[i] for p in points) for i in range(3)]))


def load_beast_mesh(beast):
    """The mesh standing on the ground, its length along Y with the head towards +Y, 'height' tall"""
    mesh = character_from_mesh.load_mesh(os.path.join(GENERATED, beast.source), beast.height)
    points = [v.co for v in mesh.data.vertices]
    low, high = bounds(points)
    # The body's length lies along X or Y: turn it onto Y
    if (high.x - low.x) > (high.y - low.y):
        mesh.data.transform(Matrix.Rotation(math.radians(90.0), 4, "Z"))
        low, high = bounds([v.co for v in mesh.data.vertices])
    # The head is the higher end (the neck rises, the tail hangs)
    middle = (low.y + high.y) * 0.5
    front = [v.co.z for v in mesh.data.vertices if v.co.y > high.y - (high.y - low.y) * 0.15]
    back = [v.co.z for v in mesh.data.vertices if v.co.y < low.y + (high.y - low.y) * 0.15]
    if max(back) > max(front):
        mesh.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    low, high = bounds([v.co for v in mesh.data.vertices])
    mesh.data.transform(Matrix.Translation((-(low.x + high.x) * 0.5, -(low.y + high.y) * 0.5, 0.0)))
    print("BEAST_MESH", beast.name, "length", round(high.y - low.y, 2), "height", round(high.z - low.z, 2), "middle", round(middle, 2))
    return mesh


def load_skeleton(beast):
    """The Mesh2Motion armature with all its clips (actions), facing +Y"""
    before_objects, before_actions = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=beast.skeleton)
    imported = [o for o in bpy.data.objects if o not in before_objects]
    armature = next(o for o in imported if o.type == "ARMATURE")
    for obj in imported:
        if obj is not armature:
            bpy.data.objects.remove(obj)
    actions = [a for a in bpy.data.actions if a not in before_actions]
    if isinstance(beast.clips, dict):
        # One file per clip: each brings its own copy of the skeleton, only its action is kept (renamed to ours)
        actions = []
        for path, name in beast.clips.items():
            objects, known = set(bpy.data.objects), set(bpy.data.actions)
            bpy.ops.import_scene.gltf(filepath=path)
            for obj in [o for o in bpy.data.objects if o not in objects]:
                bpy.data.objects.remove(obj)
            new = [a for a in bpy.data.actions if a not in known]
            if new:
                new[0].name = name
                actions.append(new[0])
                for extra in new[1:]:
                    bpy.data.actions.remove(extra)
    head = armature.data.bones["head"].head_local
    tail = armature.data.bones["tail_1"].head_local if "tail_1" in armature.data.bones else Vector((0, 0, 0))
    turn = 0.0 if (armature.matrix_world @ head).y > (armature.matrix_world @ tail).y else math.pi
    return armature, actions, turn


def hooves(points, height):
    """The middle (y) of the front and of the hind feet: the lowest vertices, split at their middle along the body"""
    low = sorted(p.y for p in points if p.z < height * 0.06)
    middle = (low[0] + low[-1]) * 0.5
    back = [y for y in low if y < middle]
    front = [y for y in low if y >= middle]
    return sum(front) / len(front), sum(back) / len(back)


def fit_skeleton(armature, turn, mesh):
    """Scales the armature's rest pose to the mesh: the distance between its front and hind hooves along the body, its
    height to the top of the head; then lays the tail bones along the mesh's own tail (which hangs, theirs points back).
    The clips' moves of the root and the hips are scaled the same way (scale_root_moves)"""
    points = [v.co for v in mesh.data.vertices]
    mesh_low, mesh_high = bounds(points)
    height = mesh_high.z - mesh_low.z
    mesh_front, mesh_back = hooves(points, height)

    armature.matrix_world = Matrix.Rotation(turn, 4, "Z") @ armature.matrix_world
    select_only([armature])
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bones = armature.data.bones
    feet_front = (bones["front_leg_foot_l"].head_local.y + bones["front_leg_foot_r"].head_local.y) * 0.5
    feet_back = (bones["back_leg_foot_l"].head_local.y + bones["back_leg_foot_r"].head_local.y) * 0.5
    top = max(max(b.head_local.z, b.tail_local.z) for b in bones)
    along = (mesh_front - mesh_back) / max(feet_front - feet_back, 1e-3)
    up = height / max(top, 1e-3)
    across = (along + up) * 0.5
    armature.matrix_world = Matrix.Diagonal((across, along, up, 1.0))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    feet_back = (bones["back_leg_foot_l"].head_local.y + bones["back_leg_foot_r"].head_local.y) * 0.5
    armature.location = Vector((0.0, mesh_back - feet_back, 0.0))
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # The tail: the mesh behind the hind legs and off the ground, from its highest point down to its end
    tail = [p for p in points if p.y < mesh_back - 0.12 * (mesh_front - mesh_back) and p.z > height * 0.12]
    chain = [b for b in ("tail_1", "tail_2", "tail_3", "tail_4", "tail_leaf", "tail_tip") if b in bones]
    if tail and chain:
        root = max(tail, key=lambda p: p.z)
        end = min(tail, key=lambda p: p.z - (root.y - p.y) * 0.3)
        bpy.context.view_layer.objects.active = armature
        bpy.ops.object.mode_set(mode="EDIT")
        edit = armature.data.edit_bones
        for i, name in enumerate(chain):
            bone = edit[name]
            bone.head = root.lerp(end, i / len(chain))
            bone.tail = root.lerp(end, (i + 1) / len(chain))
        bpy.ops.object.mode_set(mode="OBJECT")
    print("SKELETON_FIT along {:.2f} up {:.2f}, hooves {:.2f}..{:.2f}, tail {} vertices".format(
        along, up, mesh_back, mesh_front, len(tail)))
    return Vector((across, along, up))


def channel_curves(action):
    """Every F-curve of an action (Blender 5 keeps them in the layers' channel bags; 'action.fcurves' is gone)"""
    curves = list(getattr(action, "fcurves", []))
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    return curves


def scale_root_moves(actions, factors):
    """The location keys of the clips move bones in their own (scaled) space: scale them like the rest pose
    (before 2026-12-13 Blender 5 found no 'action.fcurves' and nothing was scaled: the wolf's jump rose 1.4 times as high)"""
    for action in actions:
        for curve in channel_curves(action):
            if curve.data_path.endswith(".location"):
                factor = factors[curve.array_index]
                for point in curve.keyframe_points:
                    point.co.y *= factor
                    point.handle_left.y *= factor
                    point.handle_right.y *= factor


# The bones a caparison may follow: the spine, the rib cage and the hips (not the legs, the neck or the tail)
BODY_BONES = ("hips", "spine_1", "spine_2", "spine_3", "ribcage_middle", "ribcage_front", "back_leg_pelvis_l", "back_leg_pelvis_r")


def caparison_share(mesh, dark=0.16, passes=8):
    """Each vertex's share (0..1) of the caparison: dark or violet texels (the black cloth, its violet trim, the saddle)
    over the trunk - from behind the hind hooves to the front ones, above the belly line. Nearest-bone weights gave its
    hanging edge to the thighs beside it: in the gallop it swung with the hind legs and tore open under the saddle
    (2026-12-14). The share is blurred over the mesh so the cloth's edge does not seam"""
    import numpy
    material = mesh.data.materials[0]
    image = character_from_mesh.find_texture(material, "Base Color")
    pixels = character_from_mesh.image_pixels(image)
    height_px, width_px = pixels.shape[:2]
    uv = mesh.data.uv_layers.active.data
    count = len(mesh.data.vertices)
    total, seen = numpy.zeros(count), numpy.zeros(count)
    for loop in mesh.data.loops:
        u, v = uv[loop.index].uv
        texel = pixels[int(v % 1.0 * (height_px - 1)), int(u % 1.0 * (width_px - 1)), :3]
        brightest, faintest = float(texel.max()), float(texel.min())
        violet = texel[2] > texel[1] * 1.25 and texel[0] > texel[1] and brightest - faintest > 0.05
        total[loop.vertex_index] += 1.0 if (brightest < dark or violet) else 0.0
        seen[loop.vertex_index] += 1.0
    is_dark = total / numpy.maximum(seen, 1.0)
    points = numpy.array([v.co[:] for v in mesh.data.vertices])
    low, high = points.min(axis=0), points.max(axis=0)
    height = high[2] - low[2]
    front, back = hooves([v.co for v in mesh.data.vertices], height)
    along = numpy.clip((points[:, 1] - (back - 0.45)) / 0.15, 0.0, 1.0) * numpy.clip(((front + 0.05) - points[:, 1]) / 0.15, 0.0, 1.0)
    above = numpy.clip((points[:, 2] - height * 0.40) / (height * 0.06), 0.0, 1.0)
    share = is_dark * along * above
    # blurred over the edges (the vertices glTF split along UV seams moved together)
    keys = numpy.round(points / 1e-4).astype(numpy.int64)
    _, same = numpy.unique(keys, axis=0, return_inverse=True)
    same = same.ravel()
    edges = numpy.array([e.vertices[:] for e in mesh.data.edges])
    a, b = same[edges[:, 0]], same[edges[:, 1]]
    groups = same.max() + 1
    for _ in range(passes):
        merged = numpy.zeros(groups)
        numpy.maximum.at(merged, same, share)
        neighbours, links = numpy.zeros(groups), numpy.zeros(groups)
        numpy.add.at(neighbours, a, merged[b])
        numpy.add.at(neighbours, b, merged[a])
        numpy.add.at(links, a, 1.0)
        numpy.add.at(links, b, 1.0)
        merged = 0.5 * merged + 0.5 * neighbours / numpy.maximum(links, 1.0)
        share = merged[same]
    share = numpy.clip(share * 1.6, 0.0, 1.0)
    print("CAPARISON {} of {} vertices follow the body".format(int((share > 0.5).sum()), count))
    return share


def skin(armature, mesh, nearest=2, sharpness=4.0, caparison=None):
    """Every vertex follows its 'nearest' bones, weighted by 1/distance^sharpness to each bone's segment. Blender's
    automatic weights (bone heat) find nothing on generated meshes full of loose, overlapping pieces. 'caparison': each
    vertex's share (0..1) of a cloth that follows only the BODY_BONES"""
    import numpy
    bones = [b for b in armature.data.bones if b.use_deform and not b.name.endswith(("_leaf", "_tip")) and b.name != "root"]
    points = numpy.array([v.co[:] for v in mesh.data.vertices])
    distances = numpy.empty((len(bones), len(points)))
    for i, bone in enumerate(bones):
        head, tail = numpy.array(bone.head_local[:]), numpy.array(bone.tail_local[:])
        segment = tail - head
        t = numpy.clip(((points - head) @ segment) / max(segment @ segment, 1e-9), 0.0, 1.0)
        distances[i] = numpy.linalg.norm(points - (head + t[:, None] * segment), axis=1)
    # The tail follows only the tail bones and the body never does (a hanging tail passes close to the hind legs)
    tail_rows = numpy.array([b.name.startswith("tail") for b in bones])
    if tail_rows.any():
        tail_distance = distances[tail_rows].min(axis=0)
        body_distance = distances[~tail_rows].min(axis=0)
        is_tail = tail_distance < body_distance * 0.8
        distances[numpy.ix_(tail_rows, ~is_tail)] = 1e6
        distances[numpy.ix_(~tail_rows, is_tail)] = 1e6
    def nearest_weights(rows):
        """bones x vertices: each vertex's weights to its 'nearest' bones among 'rows'"""
        limited = numpy.where(rows[:, None], distances, 1e6)
        order = numpy.argsort(limited, axis=0)[:nearest]
        chosen = numpy.take_along_axis(limited, order, axis=0)
        weights = 1.0 / numpy.maximum(chosen, 1e-3) ** sharpness
        weights /= weights.sum(axis=0)
        full = numpy.zeros_like(distances)
        numpy.put_along_axis(full, order, weights, axis=0)
        return full

    everything = nearest_weights(numpy.ones(len(bones), dtype=bool))
    if caparison is not None:
        body = nearest_weights(numpy.array([b.name in BODY_BONES for b in bones]))
        everything = everything * (1.0 - caparison) + body * caparison
    groups = [mesh.vertex_groups.get(b.name) or mesh.vertex_groups.new(name=b.name) for b in bones]
    for vertex in range(len(points)):
        for row in numpy.nonzero(everything[:, vertex] > 1e-4)[0]:
            groups[row].add([vertex], float(everything[row, vertex]), "REPLACE")
    mesh.parent = armature
    modifier = mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = armature
    print("SKIN {} vertices to {} bones".format(len(points), len(bones)))


def make_glow(folder, name, glow):
    """<name>_emissive.png from <name>_diffuse.png: the texels of the glow's hues, saturated and bright enough, shine
    (the same rule as glow_maps.py, which makes the characters' glows; Blender's Python has no Pillow)"""
    import numpy
    hues, lowest_saturation, lowest_value = glow
    image = bpy.data.images.load(os.path.join(folder, name + "_diffuse.png"))
    image.colorspace_settings.name = "Non-Color"  # the file's own (sRGB) numbers, as Pillow reads them
    rgba = character_from_mesh.image_pixels(image)
    color = rgba[..., :3]
    value = color.max(axis=2)
    spread = value - color.min(axis=2)
    saturation = numpy.where(value > 1e-6, spread / numpy.maximum(value, 1e-6), 0.0)
    r, g, b = color[..., 0], color[..., 1], color[..., 2]
    safe = numpy.maximum(spread, 1e-6)
    hue = numpy.where(value == r, (g - b) / safe % 6.0, numpy.where(value == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0)) * 60.0
    in_hues = numpy.zeros(hue.shape, dtype=bool)
    for low, high in hues:
        in_hues |= (hue >= low) & (hue <= high)
    mask = in_hues & (saturation > lowest_saturation) & (value > lowest_value)
    strength = numpy.clip((value - lowest_value) / 0.3, 0.0, 1.0) * mask
    shine = numpy.ones_like(rgba)
    shine[..., :3] = numpy.clip(color * (2.4 * strength[..., None]), 0.0, 1.0)
    character_from_mesh.save_image(name + "_emissive", folder, shine, is_color=True)
    print("GLOW {}: {:.2%} of the texture shines".format(name, float(mask.mean())))


def make_beast(beast, arguments):
    clear_scene()
    out_folder = os.path.join(os.path.abspath(arguments.out), beast.folder)
    os.makedirs(out_folder, exist_ok=True)
    mesh = load_beast_mesh(beast)
    armature, actions, turn = load_skeleton(beast)
    factors = fit_skeleton(armature, turn, mesh)
    scale_root_moves(actions, factors)
    skin(armature, mesh, caparison=caparison_share(mesh) if beast.caparison else None)
    mesh.name = beast.name
    character_from_mesh.make_engine_textures(mesh, out_folder, beast.name, beast.brightness)
    if beast.glow:
        make_glow(out_folder, beast.name, beast.glow)
    for action in actions:
        base = action.name.split(".")[0]
        if beast.renames is None:
            continue
        if base in beast.renames:
            action.name = beast.renames[base]
        else:
            bpy.data.actions.remove(action)
    if not armature.animation_data:
        armature.animation_data_create()
    if beast.name == "ash_wolf":
        # (the review of the enemies, 2026-12-13: a bite it winds up for, a pounce forward, a short flinch)
        wolf_moves.make(armature)
    kept = [a for a in bpy.data.actions]
    print("BEAST_CLIPS", beast.name, [(a.name, int(a.frame_range[1])) for a in kept])
    armature.animation_data.action = bpy.data.actions.get("Idle")
    # (with no slot the glTF exporter left the active action out: the wolf had no Idle - the review of the enemies)
    if hasattr(armature.animation_data, "action_slot") and armature.animation_data.action and armature.animation_data.action.slots:
        armature.animation_data.action_slot = armature.animation_data.action.slots[0]
    export_gltf(os.path.join(out_folder, beast.name + ".gltf"), [armature, mesh], with_animations=True)
    if beast.name == "ash_wolf":
        wolf_moves.write_root_file(os.path.join(out_folder, beast.name + "_root.json"))
    if arguments.preview:
        render_previews(os.path.abspath(arguments.preview), armature, mesh, beast)


def render_previews(folder, armature, mesh, beast):
    """The beast standing (its Idle's first frame) from the front, the side, three quarters and behind, then frames
    of its clips from the side and from three quarters (the skinning of the legs and the neck through the strides)"""
    os.makedirs(folder, exist_ok=True)
    show_only([mesh])
    camera = setup_preview_render(520, 400)
    scene = bpy.context.scene
    size = max(mesh.dimensions)

    def use(action):
        armature.animation_data.action = action
        if hasattr(armature.animation_data, "action_slot") and action.slots:
            armature.animation_data.action_slot = action.slots[0]

    def shoot(angle, file_name):
        place_preview_camera(camera, angle, distance=size * 2.9, height=size * 0.62, target_height=size * 0.45)
        scene.render.filepath = os.path.join(folder, file_name)
        bpy.ops.render.render(write_still=True)

    idle = bpy.data.actions.get("Idle")
    if idle:
        use(idle)
        scene.frame_set(int(idle.frame_range[0]))
        for angle, view in ((0, "front"), (90, "side"), (40, "three_quarter"), (215, "back_three_quarter")):
            shoot(angle, "{}_view_{}.png".format(beast.name, view))
    for name in ("Idle", "Walk", "Gallop", "Rear", "Run", "Attack_Light_1", "Attack_Heavy"):
        action = bpy.data.actions.get(name)
        if not action:
            continue
        use(action)
        start, end = (int(f) for f in action.frame_range)
        steps = 4 if name in ("Idle", "Gallop") else 3
        for step in range(steps):
            scene.frame_set(start + round((end - start) * step / steps))
            shoot(90, "{}_{}_{}.png".format(beast.name, name, step))
            if name == "Gallop":
                shoot(40, "{}_{}_{}_three_quarter.png".format(beast.name, name, step))


def main():
    arguments = parse_arguments()
    for beast in BEASTS:
        if not arguments.only or arguments.only == beast.name:
            make_beast(beast, arguments)
    print("BEASTS_DONE")


if __name__ == "__main__":
    main()
