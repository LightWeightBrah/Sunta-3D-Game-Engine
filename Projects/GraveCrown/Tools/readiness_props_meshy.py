"""
The props of "Readiness" before boss fights (plan item 26, 2026-12-16): things the king can find and break before a
boss to weaken it, as the hero of Cautious Hero prepares - an idol of the gods that feeds the Chain Warden, the Drowned
Abbot's reliquary holding the king's stolen fire, and the iron perch of the king's raven. Concept pictures (Meshy Text
to Image), then 3D models (Meshy Image to 3D, PBR textures), then squared, scaled, graded and exported for the engine
with the props pass's machinery (props_upgrade_generator.py / monastery_generator.py); and the stone debris they break
into.

    python Projects/GraveCrown/Tools/readiness_props_meshy.py images [name]   # concept pictures not made yet
    python Projects/GraveCrown/Tools/readiness_props_meshy.py redo <name>     # a picture made again (the old one kept as _old)
    python Projects/GraveCrown/Tools/readiness_props_meshy.py models [name]   # 3D models not made yet
    python Projects/GraveCrown/Tools/readiness_props_meshy.py debris          # res/Models/Debris/debris_stone, debris_bronze
    blender --background --factory-startup --python Projects/GraveCrown/Tools/readiness_props_meshy.py -- \
        [--only <name>] [--preview AIContext/autonomy/reviews/readiness_props]

The pictures land in Tools/Blender/Concepts/ThirdGame/Variants/readiness_*.png, the raw models in
Tools/Blender/Generated/GraveCrown/readiness_*.glb, every Meshy task in Tools/Blender/Generated/meshy_log.json. The key
is read from MESHY_API_KEY only. The engine's models: res/Models/Props/<name>/<name>.gltf (+ .bin, _diffuse.png,
_specular.png, _emissive.png where something glows).

Conventions: Blender Z up, glTF's export turns Blender +Y into the engine's -Z. Every piece stands on its origin (the
middle of its footprint, its lowest point at 0) and shows its front towards Blender +Y = the engine's -Z.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
GAME = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

VARIANTS = os.path.join(ROOT, "Tools", "Blender", "Concepts", "ThirdGame", "Variants")
GENERATED = os.path.join(ROOT, "Tools", "Blender", "Generated", "GraveCrown")
PROPS_OUT = os.path.join(GAME, "res", "Models", "Props")

# The look shared with the props pass (props_upgrade_meshy.py): painterly, muted, the gods' church's cold violet-grey
# stone, black iron, the violet spectral fire the only saturated color; big readable shapes for the 640x360 pixel filter
STYLE = ("dark fantasy, painterly realistic concept art, NOT anime, muted desaturated colors, stylised but grounded, "
         "bold simple readable silhouette, chunky shapes, game asset model reference, single object only, isolated, "
         "centered, whole object visible, plain flat light grey background, even soft lighting, no text, no people")
STONE = "pale cold violet-grey weathered limestone, worn and chipped, dark streaks of grime"
CHAIN_SUN = "the gods' sigil: a sun bound by chains"

# name: (prompt, aspect ratio, faces Meshy makes)
ITEMS = {
    "gc_chain_idol": (
        "An idol of the cruel gods: a tall narrow square stone stele obelisk standing on a low stepped stone base, "
        "its shaft wrapped tightly in several heavy black rusted iron chains with big links, crossing over it, "
        "a large flat round dull gold gilded halo disc with sun rays at its very top, " + CHAIN_SUN + " carved on "
        "the front of the shaft, many melted white candles and thick puddles of old wax and a few skulls at its foot "
        "on the base, the chains' loose ends staked into the base with big iron spikes, no anchor, " + STONE + ", menacing, sacred, front view slightly from the side. " + STYLE, "9:16", 14000),
    "gc_drowned_reliquary": (
        "A drowned abbot's reliquary: a gothic bronze casket with a pointed peaked lid like a tiny chapel roof, "
        "a small dull gold sun with rays bound by a little chain as the finial on the ridge of the lid (no cross, no christian symbols), "
        "covered in dull grey-green verdigris and patches of dried silt and barnacles, small arched windows of pierced metal "
        "on its sides through which a bright violet spectral fire glows from inside, the lid slightly open with "
        "violet light spilling out, set on a short thick square weathered stone pedestal with a wet dark stain at "
        "its foot, about as tall as a man's chest, three-quarter view. " + STYLE, "3:4", 12000),
    "gc_raven_perch": (
        "A tall perch post for a king's raven: a thin straight black wrought iron pole standing upright in a low "
        "square rough stone block base, at the top a horizontal iron crossbar for the bird to stand on, with curled "
        "hooks hanging under both ends of the crossbar, a small iron crown on the very top of the pole above the "
        "crossbar, a small human skull fixed on the pole a little below the crossbar, a frayed dark rag tied on "
        "the pole, no bird, tall and very narrow, front view. " + STYLE, "9:16", 8000),
}


# ========== Meshy (plain Python) ==========


def make_image(name):
    import meshy_client
    path = os.path.join(VARIANTS, "readiness_" + name + ".png")
    if os.path.isfile(path):
        return name, "kept"
    prompt, aspect, _ = ITEMS[name]
    try:
        meshy_client.make_image(prompt, path, aspect_ratio=aspect)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def make_model(name):
    import meshy_client
    model = os.path.join(GENERATED, "readiness_" + name + ".glb")
    try:
        if not os.path.isfile(model):
            meshy_client.make_model(os.path.join(VARIANTS, "readiness_" + name + ".png"), model, None, ITEMS[name][2])
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def run(jobs):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for name, result in pool.map(lambda job: job[0](*job[1:]), jobs):
            print(name, result, flush=True)


# ========== Debris (plain Python, the debris_generator's format) ==========


def chunk(mesh, seed, size, squash):
    """A rough stone chunk: a jittered octahedron-like blob of a few faces, flat shaded, a broken face (edge color) on
    one side"""
    import math
    import random
    rng = random.Random(seed)
    ring = 6
    top = (rng.uniform(-0.2, 0.2) * size, size * squash * rng.uniform(0.8, 1.1), rng.uniform(-0.2, 0.2) * size)
    bottom = (rng.uniform(-0.2, 0.2) * size, -size * squash * rng.uniform(0.5, 0.8), rng.uniform(-0.2, 0.2) * size)
    middle = []
    for k in range(ring):
        angle = k / ring * math.tau + rng.uniform(-0.25, 0.25)
        radius = size * rng.uniform(0.7, 1.15)
        middle.append((math.cos(angle) * radius, rng.uniform(-0.25, 0.25) * size * squash, math.sin(angle) * radius))
    for k in range(ring):
        a, b = middle[k], middle[(k + 1) % ring]
        # (counter clockwise seen from outside)
        mesh.tri(top, b, a, 0.75 if k == 0 else 0.25)
        mesh.tri(bottom, a, b, 0.25)


def make_debris():
    import math
    import debris_generator as debris
    stone = debris.Mesh()
    chunk(stone, 7, 0.11, 0.75)
    debris.write("debris_stone", stone, (122, 116, 126), (168, 162, 170))
    # a bent bronze plate with verdigris (the reliquary's casket): the face green-grey, the broken edge bronze
    bronze = debris.Mesh()
    outline = [(-0.08, -0.06), (0.07, -0.07), (0.09, 0.03), (0.02, 0.07), (-0.07, 0.05)]
    part = debris.Mesh()
    part.slab(outline, 0.01)
    bend = math.radians(18)
    for k in range(0, len(part.indices), 3):
        points = []
        for i in part.indices[k:k + 3]:
            x, y, z = part.positions[i]
            angle = bend * (1 if x > 0 else -1)
            c, s = math.cos(angle), math.sin(angle)
            points.append((c * x - s * y, s * x + c * y, z) if abs(x) > 0.02 else (x, y, z))
        bronze.tri(*points, part.uvs[part.indices[k]][0])
    debris.write("debris_bronze", bronze, (70, 96, 84), (128, 92, 52))


# ========== Blender: the engine's models ==========


def blender_main():
    import argparse
    import math
    import bpy
    import numpy
    from mathutils import Matrix, Vector

    import monastery_generator as kit
    import props_upgrade_generator as props
    from sunta_blender import export_gltf

    # each in its own folder Props/<name>/, scaled evenly to its height; 1024 textures (a prop is a few dozen pixels
    # tall at 640x360). 'front' turns it about Z after squaring (Meshy's front faces -Y: 180 shows it to +Y = the
    # engine's -Z); 'trim' cuts away everything below this height share outside the middle footprint (the reliquary's
    # wet floor slab: the casket on its pedestal stands on the game's own ground)
    settings = {
        "gc_chain_idol": props.Prop("readiness_gc_chain_idol.glb", "gc_chain_idol", "fit", 2.2, faces=12000,
                                    texture=1024, value=0.8, saturation=0.65),
        # (its long side, with the open lid's glow and three windows, to the front)
        "gc_drowned_reliquary": props.Prop("readiness_gc_drowned_reliquary.glb", "gc_drowned_reliquary", "fit", 1.2,
                                           front=90.0, faces=10000, texture=1024, value=0.85, saturation=1.0,
                                           glow=True, glow_saturation=0.35, glow_value=0.4),
        # (squared by its crossbar: the bar along X, the skull to the front)
        "gc_raven_perch": props.Prop("readiness_gc_raven_perch.glb", "gc_raven_perch", "fit", 2.4, faces=8000,
                                     texture=1024, thin_from=0.8, value=0.8, saturation=0.6),
    }
    trims = {"gc_drowned_reliquary": 0.06}

    def trim_floor(mesh, share):
        """The faces lying wholly below 'share' of the height and outside the footprint of the part above it removed:
        a floor slab Meshy grew under the object"""
        import bmesh
        points = kit.points_of(mesh)
        low, high = points[:, 2].min(), points[:, 2].max()
        cut = low + (high - low) * share
        # (the footprint of the band just above the cut: the pedestal, not the casket's wider overhang)
        above = points[(points[:, 2] > cut) & (points[:, 2] < cut + (high - low) * 0.15)]
        x0, y0 = above[:, 0].min() - 0.01, above[:, 1].min() - 0.01
        x1, y1 = above[:, 0].max() + 0.01, above[:, 1].max() + 0.01
        work = bmesh.new()
        work.from_mesh(mesh.data)
        doomed = [face for face in work.faces
                  if all(v.co.z <= cut for v in face.verts)
                  and not all(x0 <= v.co.x <= x1 and y0 <= v.co.y <= y1 for v in face.verts)]
        bmesh.ops.delete(work, geom=doomed, context="FACES")
        loose = [v for v in work.verts if not v.link_faces]
        bmesh.ops.delete(work, geom=loose, context="VERTS")
        work.to_mesh(mesh.data)
        work.free()
        mesh.data.update()
        return len(doomed)

    def make(name, prop):
        """props_upgrade_generator.make_prop with the floor trim between squaring and fitting"""
        props.clear_scene()
        mesh = kit.load_mesh(prop.source)
        mesh.name = name
        squared = (props.square_by_cloth(mesh, prop.thin_from) if prop.thin_from is not None
                   else props.square_keeping_front(mesh))
        mesh.data.transform(Matrix.Rotation(math.radians(prop.front), 4, "Z"))
        if name in trims:
            print("TRIM {} removed {} floor faces".format(name, trim_floor(mesh, trims[name])), flush=True)
        piece = props.as_piece(prop)
        kit.fit_and_pivot(mesh, piece)
        faces = kit.limit_faces(mesh, prop.faces)
        folder = os.path.join(PROPS_OUT, name)
        os.makedirs(folder, exist_ok=True)
        glow = kit.make_textures(mesh, folder, name, piece)
        for polygon in mesh.data.polygons:
            polygon.use_smooth = True
        export_gltf(os.path.join(folder, name + ".gltf"), [mesh], with_animations=False)
        print("PROP {} squared {:.1f} deg, {} triangles, glow {:.2%}".format(name, squared, faces, glow), flush=True)
        return mesh

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--preview", default="")
    arguments = parser.parse_args(argv)

    def crossbar_top(mesh):
        """The top of the perch's crossbar: of the upper half, the highest slice whose width across X is at least
        three times the pole's (the pole's width is the median of the slices)"""
        points = kit.points_of(mesh)
        high = points[:, 2].max()
        slices = numpy.arange(0.0, high, 0.01)
        widths = []
        for z in slices:
            band = points[(points[:, 2] >= z) & (points[:, 2] < z + 0.01)]
            widths.append(numpy.ptp(band[:, 0]) if len(band) > 2 else 0.0)
        widths = numpy.array(widths)
        pole = float(numpy.median(widths[(slices > high * 0.3) & (slices < high * 0.6)]))
        wide = [(z, w) for z, w in zip(slices, widths) if z > high * 0.5 and w > max(pole * 3.0, 0.25)]
        return (max(z for z, _ in wide) + 0.01, max(w for _, w in wide), pole) if wide else (None, None, pole)

    def render_views(mesh, folder, name):
        """Front, 3/4, side and back (Blender +Y is the front) with a 1.8 m man beside it for scale"""
        camera = kit.setup_render(720, 900)
        points = kit.points_of(mesh)
        low, high = points.min(axis=0), points.max(axis=0)
        figure = kit.man()
        figure.location = (high[0] + 0.6, 0.0, 0.9)
        center = Vector(((low[0] + high[0] + 0.6) * 0.5, 0.0, high[2] * 0.5))
        size = max(high[2], high[0] - low[0] + 1.2)
        for label, angle, elevation in (("front", 0.0, 8.0), ("three_quarter", 45.0, 15.0), ("side", 90.0, 8.0),
                                        ("back", 180.0, 12.0)):
            figure.hide_render = label in ("side", "back")  # (he would stand in front of it)
            kit.look_at(camera, center if not figure.hide_render else Vector((0.0, 0.0, high[2] * 0.5)), angle,
                        (size if not figure.hide_render else high[2]) * 1.9, elevation)
            bpy.context.scene.render.filepath = os.path.join(folder, "{}_{}.png".format(name, label))
            bpy.ops.render.render(write_still=True)
        # a close-up of the top (the idol's halo, the reliquary's lid, the perch's crossbar) from 3/4 above
        figure.hide_render = True
        top = Vector((0.0, 0.0, high[2] * 0.8))
        kit.look_at(camera, top, 35.0, max(high[2] * 0.7, 1.0), 25.0)
        bpy.context.scene.render.filepath = os.path.join(folder, "{}_closeup.png".format(name))
        bpy.ops.render.render(write_still=True)

    for name, prop in settings.items():
        if arguments.only and arguments.only != name:
            continue
        if not os.path.isfile(os.path.join(kit.GENERATED, prop.source)):
            print("MISSING", prop.source, flush=True)
            continue
        mesh = make(name, prop)
        points = kit.points_of(mesh)
        low, high = points.min(axis=0), points.max(axis=0)
        print("SIZE {} height {:.2f} width(x) {:.2f} depth(y) {:.2f} triangles {}".format(
            name, high[2] - low[2], high[0] - low[0], high[1] - low[1], len(mesh.data.polygons)), flush=True)
        if name == "gc_raven_perch":
            top, width, pole = crossbar_top(mesh)
            print("CROSSBAR top {} width {} pole {:.3f}".format(
                "{:.3f}".format(top) if top is not None else "?", "{:.2f}".format(width) if width else "?", pole),
                flush=True)
        if arguments.preview:
            preview = os.path.abspath(arguments.preview)
            os.makedirs(preview, exist_ok=True)
            render_views(mesh, preview, name)
    print("READINESS_DONE")


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "images"
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
    if stage == "images":
        run([(make_image, name) for name in ITEMS if not only or name == only])
    elif stage == "redo":
        path = os.path.join(VARIANTS, "readiness_" + only + ".png")
        if os.path.isfile(path):
            os.replace(path, os.path.join(VARIANTS, "readiness_" + only + "_old.png"))
        print(*make_image(only))
    elif stage == "models":
        run([(make_model, name) for name in ITEMS if not only or name == only])
    elif stage == "debris":
        make_debris()
        return
    import meshy_client
    print(meshy_client.balance())


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        IN_BLENDER = True
    except ImportError:
        IN_BLENDER = False
    if IN_BLENDER:
        blender_main()
    else:
        main()
