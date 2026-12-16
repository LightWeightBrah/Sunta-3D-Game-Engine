"""
The props-and-landmarks pass (2026-12-14) for the engine: Meshy models (props_upgrade_meshy.py) squared to the axes,
scaled to real-world size, the pivot on the floor (or at the hook for hanging things), cut to a triangle budget,
graded to the game's darkness, with glow maps where something burns

Run from the repository root:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/props_upgrade_generator.py -- --out Projects/GraveCrown/res/Models/Props
    (--preview <folder>: every piece from three sides and two line-ups beside a 1.8 m man; --only <name> makes one)

Writes <out>/<set>/<name>.gltf (+ .bin, _diffuse.png, _specular.png, _emissive.png where something glows); a scene uses
them with "model_name": "<name>". The two replacements of the camps (gc_tent, gc_banner) go to res/Models/Gothic with
the same names, footprints and fronts as the pieces gothic_kit_generator.py made, so the scene needs no change.

Conventions (Blender axes, Z up; glTF's export turns Blender +Y into the engine's -Z):
- every piece stands on its origin: the middle of its footprint, its lowest point at 0; hanging pieces (the chains, the
  chandelier, the tapestry) hang from their origin: the hook at 0, the rest below;
- the new pieces show their front towards +Y (the engine's -Z), as the crypt's and the monastery's walls; the
  replacements keep the old pieces' front at -Y (the tent's open end, the standard's painted side).

Where they come from: Tools/Blender/Concepts/ThirdGame/Variants/props_*.png (Meshy Text to Image) -> Meshy Image to 3D
(Tools/Blender/Generated/GraveCrown/props_*.glb), every task in Tools/Blender/Generated/meshy_log.json
"""

import argparse
import math
import os
import sys
from dataclasses import dataclass

import bpy
import numpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import monastery_generator as kit  # noqa: E402  (its mesh, texture and preview machinery)
from sunta_blender import clear_scene, export_gltf, show_only  # noqa: E402

GOTHIC = os.path.normpath(os.path.join(HERE, "..", "res", "Models", "Gothic"))

VIOLET = kit.VIOLET
FLAME = (12.0, 55.0)  # the warm candle flames


@dataclass
class Prop:
    source: str
    folder: str               # the set's folder under --out ("" = the Gothic folder: a replacement)
    fit: str                  # "fit": scaled evenly, 'size' along 'axis'; "box": each axis to 'size'
    size: object
    axis: str = "z"           # "x": the longest horizontal side, "z": the height
    pivot: str = "floor"      # "floor" or "hang"
    front: float = 180.0      # turned about Z after squaring (Meshy's front faces -Y: 180 shows it to +Y)
    value: float = 0.72
    saturation: float = 0.6
    glow: bool = False
    glow_hues: tuple = VIOLET
    glow_saturation: float = 0.35
    glow_value: float = 0.45
    faces: int = 8000
    texture: int = 1024
    # a flat hanging cloth: squared by its cloth (the thinnest horizontal direction of the part above this height
    # becomes Y) instead of by its footprint (the standard's heap of stones turned it 34 degrees)
    thin_from: float = None


PROPS = {
    # ===== Landmarks (res/Models/Props/landmarks): colossal, for the plains' horizon =====
    "lm_god_statue":        Prop("props_lm_god_statue.glb", "landmarks", "fit", 30.0, faces=16000, texture=2048),
    "lm_titan_ribs":        Prop("props_lm_titan_ribs.glb", "landmarks", "fit", 44.0, axis="x", faces=16000, texture=2048,
                                 value=0.9, saturation=0.7),  # (bleached bone: lighter than the stone around it)
    "lm_titan_skull":       Prop("props_lm_titan_skull.glb", "landmarks", "fit", 14.0, axis="x", faces=12000, texture=2048,
                                 value=0.9, saturation=0.7),
    "lm_cathedral":         Prop("props_lm_cathedral.glb", "landmarks", "fit", 70.0, faces=16000, texture=2048, glow=True,
                                 glow_saturation=0.2, glow_value=0.25),  # (its rose window is a dim violet)
    "lm_chain_pillar":      Prop("props_lm_chain_pillar.glb", "landmarks", "fit", 16.0, faces=12000, texture=2048),
    "lm_aqueduct":          Prop("props_lm_aqueduct.glb", "landmarks", "fit", 36.0, axis="x", faces=12000, texture=2048),
    "lm_dead_tree":         Prop("props_lm_dead_tree.glb", "landmarks", "fit", 16.0, faces=12000, texture=2048),
    "wd_siege_engine":      Prop("props_wd_siege_engine.glb", "landmarks", "fit", 8.0, axis="x", faces=10000, texture=2048,
                                 value=0.75),
    "wd_spear_field":       Prop("props_wd_spear_field.glb", "landmarks", "fit", 3.6, axis="x", faces=8000, value=0.75),
    # ===== The crypt (res/Models/Props/crypt) =====
    "cr_kneeling_knight":   Prop("props_cr_kneeling_knight.glb", "crypt", "fit", 2.5, faces=8000, texture=2048),
    "cr_ossuary_wall":      Prop("props_cr_ossuary_wall.glb", "crypt", "fit", 3.0, axis="x", faces=9000, texture=2048),
    "cr_candle_cluster":    Prop("props_cr_candle_cluster.glb", "crypt", "fit", 1.6, axis="x", faces=6000, glow=True,
                                 glow_hues=FLAME, glow_saturation=0.35, glow_value=0.6, value=0.8, saturation=0.7),
    "cr_hanging_chains":    Prop("props_cr_hanging_chains.glb", "crypt", "fit", 5.0, pivot="hang", faces=5000, value=0.8),
    # ===== The throne room (res/Models/Props/throne) =====
    "tr_tapestry":          Prop("props_tr_tapestry.glb", "throne", "fit", 5.0, pivot="hang", faces=4000, value=0.8,
                                 saturation=0.8, thin_from=0.0),
    "tr_chandelier_fallen": Prop("props_tr_chandelier_fallen.glb", "throne", "fit", 3.2, axis="x", faces=8000, value=0.8),
    "tr_chandelier":        Prop("props_tr_chandelier.glb", "throne", "fit", 2.8, axis="x", pivot="hang", faces=8000,
                                 value=0.8, glow=True),
    # ===== The road (res/Models/Props/road) and the arena (res/Models/Props/arena) =====
    "rd_wayside_shrine":    Prop("props_rd_wayside_shrine.glb", "road", "fit", 2.6, faces=6000),
    "rd_cairn":             Prop("props_rd_cairn.glb", "road", "fit", 2.2, faces=5000),
    "ar_chained_statue":    Prop("props_ar_chained_statue.glb", "arena", "fit", 6.0, faces=9000, texture=2048),
    # ===== Replacements of the camps (res/Models/Gothic, same names and footprints) =====
    # the old tent: 4.2 x 3.5 m with its ropes, 2.1 m tall, the ridge along Y, the open end at -Y
    # (Meshy made this one with its open end at +Y: turned round to -Y)
    "gc_tent":              Prop("props_camp_tent.glb", "", "box", (3.6, 3.4, 2.3), front=180.0, faces=6000, value=0.62,
                                 saturation=0.55),
    # the old standard: 4.6 m tall, its crossbar 1.3 m wide along X, the cloth's painted side at -Y
    "gc_banner":            Prop("props_camp_standard.glb", "", "fit", 4.6, front=0.0, faces=5000, value=0.62,
                                 saturation=0.55, thin_from=0.45),
}


def parse_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--preview", default="")
    parser.add_argument("--only", default="")
    return parser.parse_args(argv)


def square_keeping_front(mesh):
    """Turned about Z within 45 degrees so the footprint's tightest box lies along the axes (Meshy's front stays at -Y:
    the long side is not swung onto X as the monastery's walls were)"""
    points = kit.points_of(mesh)[:, :2]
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
    return math.degrees(best[1])


def square_by_cloth(mesh, from_share):
    """Turned about Z so the cloth hanging above 'from_share' of the height lies in the XZ plane (its thin direction
    along Y); of the two ways, the one that keeps Meshy's front (-Y) nearer"""
    points = kit.points_of(mesh)
    low, high = points[:, 2].min(), points[:, 2].max()
    upper = points[points[:, 2] >= low + (high - low) * from_share][:, :2]
    upper = upper - upper.mean(axis=0)
    values, vectors = numpy.linalg.eigh(numpy.cov(upper.T))
    thin = vectors[:, 0]  # the smallest spread
    angle = math.atan2(thin[0], thin[1])  # turning by this brings 'thin' onto +Y
    if angle > math.pi * 0.5:
        angle -= math.pi
    elif angle < -math.pi * 0.5:
        angle += math.pi
    mesh.data.transform(Matrix.Rotation(angle, 4, "Z"))
    return math.degrees(angle)


def as_piece(prop):
    """The monastery kit's Piece with this prop's settings (its fit, grade and glow code take one)"""
    return kit.Piece(prop.source, prop.fit, prop.size, axis=prop.axis, pivot=prop.pivot, value=prop.value,
                     saturation=prop.saturation, glow=prop.glow, glow_saturation=prop.glow_saturation,
                     glow_hues=prop.glow_hues, glow_value=prop.glow_value, faces=prop.faces, texture=prop.texture)


def folder_of(name, out):
    prop = PROPS[name]
    return os.path.join(out, prop.folder) if prop.folder else GOTHIC


def make_prop(name, prop, out):
    clear_scene()
    mesh = kit.load_mesh(prop.source)
    mesh.name = name
    squared = square_by_cloth(mesh, prop.thin_from) if prop.thin_from is not None else square_keeping_front(mesh)
    mesh.data.transform(Matrix.Rotation(math.radians(prop.front), 4, "Z"))
    piece = as_piece(prop)
    kit.fit_and_pivot(mesh, piece)
    faces = kit.limit_faces(mesh, prop.faces)
    folder = folder_of(name, out)
    os.makedirs(folder, exist_ok=True)
    glow = kit.make_textures(mesh, folder, name, piece)
    for polygon in mesh.data.polygons:
        polygon.use_smooth = True
    export_gltf(os.path.join(folder, name + ".gltf"), [mesh], with_animations=False)
    points = kit.points_of(mesh)
    low, high = points.min(axis=0), points.max(axis=0)
    print("PROP {} squared {:.1f} deg, {} triangles, bounds x {:.2f}..{:.2f} y {:.2f}..{:.2f} z {:.2f}..{:.2f}, glow {:.2%}"
          .format(name, squared, faces, low[0], high[0], low[1], high[1], low[2], high[2], glow), flush=True)
    return mesh


def render_lineup(names, out, path, gap=0.6):
    """The pieces side by side (orthographic, from the front: +Y faces the camera) with a 1.8 m man"""
    clear_scene()
    camera = kit.setup_render(1800, 700)
    x, top = 0.0, 2.0
    for name in names:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(folder_of(name, out), name + ".gltf"))
        objects = [obj for obj in bpy.data.objects if obj not in before]
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(corner) for obj in objects if obj.type == "MESH" for corner in obj.bound_box]
        width = max(c.x for c in corners) - min(c.x for c in corners)
        low_z = min(c.z for c in corners)
        lift = -low_z if PROPS[name].pivot == "hang" else 0.0
        top = max(top, max(c.z for c in corners) + lift)
        for obj in objects:
            if obj.parent is None:
                obj.location = (x + width * 0.5, 0.0, obj.location.z + lift)
        x += width + gap
    figure = kit.man()
    figure.location = (x + 0.5, 0.0, 0.9)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(x + 2.0, top * 2.7)
    kit.look_at(camera, Vector(((x + 1.0) * 0.5, 0.0, top * 0.5)), 0.0, 300.0, 4.0)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    arguments = parse_arguments()
    out = os.path.abspath(arguments.out)
    made = []
    for name, prop in PROPS.items():
        if arguments.only and arguments.only != name:
            continue
        if not os.path.isfile(os.path.join(kit.GENERATED, prop.source)):
            print("MISSING", prop.source, flush=True)
            continue
        mesh = make_prop(name, prop, out)
        made.append(name)
        if arguments.preview:
            os.makedirs(arguments.preview, exist_ok=True)
            kit.render_piece_views(mesh, os.path.abspath(arguments.preview), name)
    if arguments.preview and not arguments.only:
        preview = os.path.abspath(arguments.preview)
        big = [name for name in made if name.startswith(("lm_", "wd_siege"))]
        small = [name for name in made if name not in big]
        if big:
            render_lineup(big, out, os.path.join(preview, "lineup_landmarks.png"), gap=3.0)
        if small:
            render_lineup(small, out, os.path.join(preview, "lineup_props.png"))
    print("PROPS_DONE", len(made))


if __name__ == "__main__":
    main()
