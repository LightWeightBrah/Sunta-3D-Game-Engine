"""
The modular kit of the sunken monastery (plan item 24) for the engine: Meshy models (monastery_meshy.py) cut to the
level grid, graded to the game's palette, with their engine textures and glow maps

Run from the repository root:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/monastery_generator.py -- --out Projects/GraveCrown/res/Models/Props/monastery
    (--preview <folder>: every piece from three sides, a line-up beside a man's height and a small room put together
     on the grid; --only <name> makes one piece, --only lineup only renders the line-up and the room)

Writes <out>/<name>.gltf (+ .bin, _diffuse.png, _specular.png, and _emissive.png where something glows). A scene
uses them with "model_name": "<name>".

The grid: 4 m. A wall piece is 4 m long (along X), 1 m thick (Y) and 8 m tall, as the crypt's (gothic_kit_generator.py),
so the two kits meet. Every piece stands on its origin: the middle of its footprint on the floor (z = 0 is where
feet stand: the floor tile's walking surface is at 0, its slab below), its face that shows towards +Y (Blender axes;
the engine's -Z after glTF's Y-up export, as the crypt's walls). The hanging censer and the bell hang from their
origin: the ring at the top is at 0, the rest below it.

Where they come from: Tools/Blender/Concepts/ThirdGame/Variants/monastery_*.png (Meshy Text to Image) -> Meshy Image
to 3D (Tools/Blender/Generated/GraveCrown/monastery_*.glb), every task in Tools/Blender/Generated/meshy_log.json
"""

import argparse
import math
import os
import sys
from dataclasses import dataclass

import bpy
import bmesh
import numpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Tools", "Blender"))
sys.path.insert(0, BLENDER)

import character_from_mesh  # noqa: E402
from sunta_blender import clear_scene, export_gltf, show_only  # noqa: E402

GENERATED = os.path.join(BLENDER, "Generated", "GraveCrown")
GRID = 4.0

# The violet of the gods' spectral fire (hue in degrees): the only color that glows
VIOLET = (255.0, 305.0)


@dataclass
class Piece:
    source: str
    # "box": scaled on each axis to exactly 'size' (pieces that snap to the grid); "fit": scaled evenly so its longest
    # side along 'axis' ("x" = the longest horizontal side, "z" = the height) is 'size'
    fit: str
    size: tuple
    axis: str = "x"
    # "floor": the lowest point at 0; "top": the walking surface at 0 (a floor tile); "hang": the highest point at 0
    pivot: str = "floor"
    # turned about Z after it is squared to the axes (degrees): which side faces +Y
    turn: float = 0.0
    # how dark and how grey its color is made (the concepts' stone is lighter and more lavender than the crypt's)
    value: float = 0.72
    saturation: float = 0.6
    glow: bool = False
    glow_saturation: float = 0.3  # the least saturation of the violet that glows (the stone is lavender, but grey)
    glow_hues: tuple = VIOLET  # (the altar's carving is a pale blue-violet)
    glow_value: float = 0.4  # and its least brightness (the altar's carved sun is pale, but much lighter than its stone)
    faces: int = 8000           # the most triangles it keeps
    texture: int = 1024
    # a stair: which way it climbs is found and turned to +Y
    is_stair: bool = False
    # puddles: Meshy's smoothest patches (the still water) made to shine like water
    wet: bool = False


PIECES = {
    "mon_wall_window":   Piece("monastery_wall_window.glb", "box", (GRID, 1.0, 8.0), glow=True, glow_saturation=0.26, faces=8000, texture=2048),
    "mon_pillar":        Piece("monastery_pillar.glb", "fit", 8.0, axis="z", faces=5000),
    "mon_broken_arch":   Piece("monastery_broken_arch.glb", "box", (GRID, 1.0, 8.0), faces=8000, texture=2048),
    "mon_stair":         Piece("monastery_stair.glb", "box", (GRID, GRID, 2.0), is_stair=True, faces=5000),
    "mon_floor_puddles": Piece("monastery_floor.glb", "box", (GRID, GRID, 0.35), pivot="top", wet=True, faces=6000, texture=2048),
    "mon_altar":         Piece("monastery_altar.glb", "fit", 2.8, glow=True, glow_saturation=0.1, glow_value=0.58, glow_hues=(215.0, 310.0), faces=6000),
    "mon_pew_sunken":    Piece("monastery_pew.glb", "fit", 3.0, faces=5000, value=0.8, saturation=0.7),
    "mon_rubble":        Piece("monastery_rubble.glb", "fit", 3.6, faces=5000),
    "mon_censer_hanging": Piece("monastery_censer.glb", "fit", 3.0, axis="z", pivot="hang", glow=True, faces=4000,
                                value=0.85, saturation=0.8),
    "mon_bell":          Piece("monastery_bell.glb", "fit", 2.2, axis="z", pivot="hang", faces=4000, value=0.85,
                               saturation=0.8),
}


def parse_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--preview", default="")
    parser.add_argument("--only", default="")
    return parser.parse_args(argv)


# ========== The mesh ==========


def load_mesh(source):
    """The Meshy model as one mesh object with its transforms applied (the engine takes no scale from the nodes)"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GENERATED, source))
    imported = [obj for obj in bpy.data.objects if obj not in before]
    meshes = [obj for obj in imported if obj.type == "MESH"]
    for mesh in meshes:
        mesh.data.transform(mesh.matrix_world)
        mesh.parent = None
        mesh.matrix_world = Matrix.Identity(4)
    for obj in imported:
        if obj not in meshes:
            bpy.data.objects.remove(obj)
    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for mesh in meshes:
            mesh.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    return meshes[0]


def points_of(mesh):
    points = numpy.empty(len(mesh.data.vertices) * 3, dtype=numpy.float64)
    mesh.data.vertices.foreach_get("co", points)
    return points.reshape(-1, 3)


def square_to_axes(mesh):
    """Turned about Z (within 45 degrees) so its footprint's tightest box lies along X and Y: a wall Meshy made a few
    degrees askew would leave a gap at every joint"""
    points = points_of(mesh)[:, :2]
    best = (None, 0.0)
    for tenth in range(-450, 451, 5):
        angle = math.radians(tenth / 10.0)
        cos, sin = math.cos(angle), math.sin(angle)
        x = points[:, 0] * cos - points[:, 1] * sin
        y = points[:, 0] * sin + points[:, 1] * cos
        area = (x.max() - x.min()) * (y.max() - y.min())
        if best[0] is None or area < best[0] - 1e-9:
            best = (area, angle)
    mesh.data.transform(Matrix.Rotation(best[1], 4, "Z"))
    # the long side along X
    points = points_of(mesh)
    if numpy.ptp(points[:, 1]) > numpy.ptp(points[:, 0]) * 1.05:
        mesh.data.transform(Matrix.Rotation(math.pi * 0.5, 4, "Z"))
    return math.degrees(best[1])


def climb_to_plus_y(mesh):
    """A stair turned so it climbs towards +Y: the axis along which its top rises the most, its high end at +Y"""
    points = points_of(mesh)
    best = None
    for turn in (0.0, 90.0, 180.0, 270.0):
        angle = math.radians(turn)
        y = points[:, 0] * -math.sin(angle) + points[:, 1] * math.cos(angle)
        slope = numpy.corrcoef(y, points[:, 2])[0, 1]
        if best is None or slope > best[0]:
            best = (slope, turn)
    mesh.data.transform(Matrix.Rotation(math.radians(best[1]), 4, "Z"))
    return best[1]


def fit_and_pivot(mesh, piece):
    points = points_of(mesh)
    low, high = points.min(axis=0), points.max(axis=0)
    extent = high - low
    if piece.fit == "box":
        scale = Vector([wanted / max(have, 1e-6) for wanted, have in zip(piece.size, extent)])
    else:
        have = extent[2] if piece.axis == "z" else max(extent[0], extent[1])
        scale = Vector((piece.size / have,) * 3)
    middle = (low + high) * 0.5
    mesh.data.transform(Matrix.Diagonal(scale.to_4d()) @ Matrix.Translation((-middle[0], -middle[1], -low[2])))
    points = points_of(mesh)
    if piece.pivot == "hang":
        mesh.data.transform(Matrix.Translation((0.0, 0.0, -points[:, 2].max())))
    elif piece.pivot == "top":
        # the walking surface: the height most of the upward-facing surface lies at (puddles below it, tilted slabs
        # a little above)
        mesh.data.update()
        tops = [polygon.center.z for polygon in mesh.data.polygons if polygon.normal.z > 0.8]
        top = float(numpy.median(tops)) if tops else float(points[:, 2].max())
        mesh.data.transform(Matrix.Translation((0.0, 0.0, -top)))
    mesh.data.update()


def limit_faces(mesh, most):
    count = len(mesh.data.polygons)
    if count <= most:
        return count
    modifier = mesh.modifiers.new("Decimate", "DECIMATE")
    modifier.ratio = most / count
    modifier.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return len(mesh.data.polygons)


# ========== The textures ==========


def rgb_to_hsv(rgb):
    maximum, minimum = rgb.max(axis=-1), rgb.min(axis=-1)
    delta = maximum - minimum
    hue = numpy.zeros_like(maximum)
    safe = numpy.where(delta > 1e-6, delta, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = numpy.where(maximum == r, ((g - b) / safe) % 6.0, hue)
    hue = numpy.where(maximum == g, (b - r) / safe + 2.0, hue)
    hue = numpy.where(maximum == b, (r - g) / safe + 4.0, hue)
    hue = numpy.where(delta > 1e-6, hue * 60.0, 0.0)
    saturation = numpy.where(maximum > 1e-6, delta / numpy.maximum(maximum, 1e-6), 0.0)
    return hue, saturation, maximum


def glow_mask(rgb, least, least_value, hues=VIOLET):
    """The violet fire: violet, strongly saturated and bright (the lavender stone is violet too, but grey and dim)"""
    hue, saturation, value = rgb_to_hsv(rgb)
    in_hue = (hue >= hues[0]) & (hue <= hues[1])
    return numpy.clip((saturation - least) / 0.12, 0.0, 1.0) * numpy.clip((value - least_value) / 0.15, 0.0, 1.0) * in_hue


def grade(pixels, value, saturation, keep=None):
    """Darker and greyer, as the crypt's stone under the game's moonlight; what glows ('keep', 0..1) is left as it is"""
    rgb = pixels[..., :3]
    grey = (rgb * numpy.array([0.299, 0.587, 0.114], dtype=numpy.float32)).sum(axis=-1, keepdims=True)
    graded = (grey + (rgb - grey) * saturation) * value
    if keep is not None:
        graded = graded * (1.0 - keep[..., None]) + rgb * keep[..., None]
    pixels[..., :3] = numpy.clip(graded, 0.0, 1.0)
    return pixels


def resized(image, size):
    if image.size[0] != size:
        image.scale(size, size)
    return image


def wet_puddles(folder, name, water_from=0.24):
    """The specular texture's smoothest patches (Meshy's roughness map knows the water: ~0.29 against the stone's
    ~0.19) raised to a wet shine; the rest stays"""
    image = bpy.data.images.load(os.path.join(folder, name + "_specular.png"), check_existing=False)
    pixels = character_from_mesh.image_pixels(image).copy()
    shine = pixels[..., 0]
    wet = numpy.clip((shine - water_from) / 0.04, 0.0, 1.0)
    shine = shine * (1.0 - wet) + 0.85 * wet
    pixels[..., 0] = pixels[..., 1] = pixels[..., 2] = shine
    image.pixels.foreach_set(pixels.ravel())
    image.save()
    print("WET {}: {:.1%} of the surface is water".format(name, float((wet > 0.5).mean())), flush=True)


def make_textures(mesh, folder, name, piece):
    """The engine's diffuse and specular textures (character_from_mesh.make_engine_textures), the color graded first;
    the violet fire also as the *_emissive texture (the engine finds it by its name)"""
    material = mesh.data.materials[0]
    color_image = resized(character_from_mesh.find_texture(material, "Base Color"), piece.texture)
    rough = character_from_mesh.find_texture(material, "Metallic") or character_from_mesh.find_texture(material, "Roughness")
    if rough:
        resized(rough, piece.texture)
    pixels = character_from_mesh.image_pixels(color_image).copy()
    mask = glow_mask(pixels[..., :3], piece.glow_saturation, piece.glow_value, piece.glow_hues) if piece.glow else None
    glow_share = float(mask.mean()) if mask is not None else 0.0
    graded = grade(pixels, piece.value, piece.saturation, keep=mask)
    color_image.pixels.foreach_set(graded.ravel())
    character_from_mesh.make_engine_textures(mesh, folder, name, 1.0)
    if piece.wet:
        wet_puddles(folder, name)
    emissive_path = os.path.join(folder, name + "_emissive.png")
    if mask is not None and glow_share > 0.0005:
        glow = numpy.zeros_like(graded)
        glow[..., :3] = numpy.clip(graded[..., :3] * 2.2 * mask[..., None], 0.0, 1.0)
        glow[..., 3] = 1.0
        character_from_mesh.save_image(name + "_emissive", folder, glow, is_color=True)
    elif os.path.exists(emissive_path):
        os.remove(emissive_path)
    return glow_share


# ========== Making ==========


def make_piece(name, piece, out):
    clear_scene()
    mesh = load_mesh(piece.source)
    mesh.name = name
    squared = square_to_axes(mesh)
    climb = climb_to_plus_y(mesh) if piece.is_stair else 0.0
    # Meshy's front faces -Y; the kit's shown face is +Y
    mesh.data.transform(Matrix.Rotation(math.radians(180.0 + piece.turn), 4, "Z"))
    fit_and_pivot(mesh, piece)
    faces = limit_faces(mesh, piece.faces)
    glow = make_textures(mesh, out, name, piece)
    for polygon in mesh.data.polygons:
        polygon.use_smooth = True
    export_gltf(os.path.join(out, name + ".gltf"), [mesh], with_animations=False)
    points = points_of(mesh)
    low, high = points.min(axis=0), points.max(axis=0)
    print("PIECE {} squared {:.1f} deg, climb turn {:.0f}, {} triangles, bounds x {:.2f}..{:.2f} y {:.2f}..{:.2f} "
          "z {:.2f}..{:.2f}, glow {:.2%}".format(name, squared, climb, faces, low[0], high[0], low[1], high[1], low[2],
                                                 high[2], glow), flush=True)
    return mesh


# ========== Previews ==========


def setup_render(width, height):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    # (the textures are as dark as the crypt's, made for the game's lit scenes: the previews a stop brighter)
    scene.view_settings.exposure = 1.0
    world = bpy.data.worlds.new("PreviewWorld")
    world.color = (0.12, 0.11, 0.14)
    scene.world = world
    camera = bpy.data.objects.new("PreviewCamera", bpy.data.cameras.new("PreviewCamera"))
    camera.data.lens = 50
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def look_at(camera, target, angle, distance, elevation):
    yaw, pitch = math.radians(angle), math.radians(elevation)
    offset = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * distance
    camera.location = target + offset
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()


def man(height=1.8):
    """A grey stand-in for the king, for scale"""
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=height, location=(0, 0, height * 0.5))
    body = bpy.context.active_object
    material = bpy.data.materials.new("man")
    material.diffuse_color = (0.8, 0.2, 0.15, 1.0)
    body.data.materials.append(material)
    return body


def render_piece_views(mesh, folder, name):
    camera = setup_render(640, 640)
    points = points_of(mesh)
    low, high = points.min(axis=0), points.max(axis=0)
    center = Vector(((low + high) * 0.5).tolist())
    radius = float(numpy.linalg.norm(high - low)) * 0.5
    show_only([mesh])
    for label, angle, elevation in (("front", 25.0, 15.0), ("side", 115.0, 12.0), ("back", 205.0, 20.0)):
        look_at(camera, center, angle, radius * 2.6, elevation)
        bpy.context.scene.render.filepath = os.path.join(folder, "{}_{}.png".format(name, label))
        bpy.ops.render.render(write_still=True)


def render_lineup(pieces, out, folder):
    """Every piece side by side with a 1.8 m man, and a small room put together on the 4 m grid"""
    clear_scene()
    camera = setup_render(1600, 700)
    loaded = {}
    for name in pieces:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(out, name + ".gltf"))
        loaded[name] = [obj for obj in bpy.data.objects if obj not in before]
    x = 0.0
    for name, objects in loaded.items():
        width = max(abs(c[0]) for obj in objects for c in obj.bound_box) * 2.0
        lift = 3.5 if name in ("mon_censer_hanging", "mon_bell") else 0.0
        for obj in objects:
            if obj.parent is None:
                obj.location = (x + width * 0.5, 0.0, obj.location.z + lift)
        x += width + 0.6
    figure = man()
    figure.location = (x + 0.5, 0.0, 0.9)
    # (orthographic, from the front: sizes compare truly)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = x + 2.0
    look_at(camera, Vector(((x + 1.0) * 0.5, 0.0, 3.5)), 180.0, 60.0, 4.0)
    bpy.context.scene.render.filepath = os.path.join(folder, "lineup.png")
    bpy.ops.render.render(write_still=True)

    # The room: 3 x 3 floor tiles, walls with windows down the left, a broken arch in the far wall, pillars at the
    # joints, a stair up to the altar's dais, a pew and rubble, the censer hanging
    clear_scene()
    camera = setup_render(1280, 800)

    def place(name, location, turn=0.0):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(out, name + ".gltf"))
        for obj in bpy.data.objects:
            if obj not in before and obj.parent is None:
                obj.location = location
                obj.rotation_mode = "XYZ"
                obj.rotation_euler = (0.0, 0.0, math.radians(turn))
    for i in range(3):
        for j in range(3):
            place("mon_floor_puddles", (i * GRID, j * GRID, 0.0))
    for j in range(3):
        place("mon_wall_window", (-GRID * 0.5 - 0.5, j * GRID, 0.0), turn=-90.0)
    place("mon_wall_window", (0.0, 2.5 * GRID + 0.5, 0.0), turn=180.0)
    place("mon_broken_arch", (GRID, 2.5 * GRID + 0.5, 0.0), turn=180.0)
    place("mon_wall_window", (2 * GRID, 2.5 * GRID + 0.5, 0.0), turn=180.0)
    for j in range(4):
        place("mon_pillar", (-GRID * 0.5 - 0.5, (j - 0.5) * GRID, 0.0))
    place("mon_stair", (2 * GRID, GRID, 0.0))
    place("mon_altar", (GRID, 2 * GRID - 0.2, 0.0), turn=0.0)
    place("mon_pew_sunken", (0.3, 0.6, 0.0), turn=8.0)
    place("mon_rubble", (2 * GRID, -0.6, 0.0))
    place("mon_censer_hanging", (GRID, GRID, 6.5))
    figure = man()
    figure.location = (GRID, GRID * 0.6, 0.9)
    camera.data.lens = 24
    look_at(camera, Vector((GRID, GRID * 1.2, 1.5)), 210.0, 19.0, 32.0)
    bpy.context.scene.render.filepath = os.path.join(folder, "room.png")
    bpy.ops.render.render(write_still=True)


def main():
    arguments = parse_arguments()
    out = os.path.abspath(arguments.out)
    os.makedirs(out, exist_ok=True)
    for name, piece in PIECES.items():
        if arguments.only and arguments.only != name:
            continue
        mesh = make_piece(name, piece, out)
        if arguments.preview:
            os.makedirs(arguments.preview, exist_ok=True)
            render_piece_views(mesh, os.path.abspath(arguments.preview), name)
    if arguments.preview and arguments.only in ("", "lineup"):
        render_lineup(list(PIECES), out, os.path.abspath(arguments.preview))
    print("MONASTERY_KIT_DONE")


if __name__ == "__main__":
    main()
