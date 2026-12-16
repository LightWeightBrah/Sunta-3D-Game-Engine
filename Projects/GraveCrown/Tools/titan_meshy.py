"""
The Earth Titan set piece (plan item 28, 2026-12-16, design AIContext/autonomy/DESIGN_TITAN_CLIMB.md "Assets"): the
titan itself (a hunched colossus of stone and earth, plated, lava in its cracks, chains on its belt and shoulders,
rigged as a humanoid by Meshy so Mixamo-style clips drive it), the rigid pieces hung on its bones (armour plates and
stone ledges to climb, a long hanging chain, three glowing rune seals - its weak spots) and the ruined shrine on its
back. Concept pictures (Meshy Text to Image / Image to Image from the approved titan_a.png, itself from the concept
ashen_sovereign_v6.png), then 3D models (Meshy Image to 3D, PBR), the titan's skeleton (Meshy Rigging), then squared,
scaled, graded and exported for the engine with the props pass's machinery (props_upgrade_generator.py /
monastery_generator.py) and the characters' (character_from_mesh.py).

    python Projects/GraveCrown/Tools/titan_meshy.py images [name]   # concept pictures not made yet
    python Projects/GraveCrown/Tools/titan_meshy.py redo <name>     # a picture made again (the old one kept as _old)
    python Projects/GraveCrown/Tools/titan_meshy.py models [name]   # 3D models (and the titan's rig) not made yet
    blender --background --factory-startup --python Projects/GraveCrown/Tools/titan_meshy.py -- \
        [--only <name>] [--preview AIContext/autonomy/titan_assets]
    python Projects/GraveCrown/Tools/glow_maps.py is NOT needed: the glow maps are made here (same hue rule)

Where things land:
- pictures: Tools/Blender/Concepts/ThirdGame/Variants/titan_*.png
- raw models: Tools/Blender/Generated/GraveCrown/titan_*.glb, the titan earth_titan.glb and its rig earth_titan_rigged.glb (the source an
  Enemy(...) entry of characters_generator.py takes when its clips are made: height 3.0)
- every Meshy task: Tools/Blender/Generated/meshy_log.json (the key is read from MESHY_API_KEY only)
- the engine's models:
    res/Models/Titan/earth_titan/earth_titan.gltf   the rigged titan in its bind pose (no clips yet), 3.0 m tall
    res/Models/Titan/<prop>/<prop>.gltf             the plates, ledges, the chain and the seals
    res/Models/Props/titan_shrine/titan_shrine.gltf the shrine on its back
  each with _diffuse.png, _specular.png and _emissive.png where something glows.

Scale: the titan is authored 3.0 m tall (the scene scales it x15, ~45 m). Everything else is authored at the size it
must have IN THE SCENE (meters the king climbs): a bone child of the x15 titan needs a scale of 1/15 in its
ParentComponent's local transform to keep it.

Conventions: Blender Z up, glTF's export turns Blender +Y into the engine's -Z; every piece shows its front (the
climbable face, the rune, the shrine's door) towards Blender +Y = the engine's -Z. Pivots:
- the seals and titan_plate_a: the middle of the face, the back at Y=0 (stuck flat onto the skin, the face to +Y);
- the ledges: the middle of the width, the back at Y=0, the walking top at Z=0;
- titan_plate_b (a pauldron, an arch of three stepped bands) and the shrine: the middle of the footprint, the lowest
  point at 0 (the shrine's walking top, its slab, is printed: ~0.92 m);
- the chain: hangs from its origin (the top link's top at 0, the rest below, ~14.4 m);
- the titan: on the ground at the origin, facing +Y (Blender) = -Z (engine), as every Meshy-rigged character.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
GAME = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

VARIANTS = os.path.join(ROOT, "Tools", "Blender", "Concepts", "ThirdGame", "Variants")
GENERATED = os.path.join(ROOT, "Tools", "Blender", "Generated", "GraveCrown")
TITAN_OUT = os.path.join(GAME, "res", "Models", "Titan")
PROPS_OUT = os.path.join(GAME, "res", "Models", "Props")

# The look shared with the props pass (props_upgrade_meshy.py, readiness_props_meshy.py): painterly, muted, big readable
# shapes for the 640x360 pixel filter
STYLE = ("dark fantasy, painterly realistic concept art, NOT anime, muted desaturated colors, stylised but grounded, "
         "bold simple readable silhouette, chunky shapes, game asset model reference, single object only, isolated, "
         "centered, whole object visible, plain flat light grey background, even soft lighting, no text, no people")
# the titan's skin (the approved titan_a.png): grey-brown weathered rock with dead moss; its armour dark iron
EARTH = "dark grey-brown weathered rock with patches of dead olive moss, cracked"
ARMOUR = "thick dark rusted black iron armour plate, heavy rivets, dented and chipped"
LAVA = "thin glowing orange lava cracks"
STONE = "pale cold violet-grey weathered limestone, worn and chipped, dark streaks of grime"
CHAIN_SUN = "the gods' sigil: a sun bound by chains"

# The titan: Image to Image from titan_a.png (the approved titan of the concept) without its city, waterfalls and
# scaffolding, a broad flat back (the shrine stands there), plated, lava in the cracks, chains; A-pose for the rig
TITAN_PROMPT = (
    "The same colossal stone titan, same rock skin and proportions, but: remove the ruined city, the waterfalls, the "
    "trees and the wooden scaffolding completely. A hunched brute: very broad massive shoulders, the small head sunk low "
    "and forward between the shoulders, a thick neck, the top of the back and shoulders one broad and fairly flat rocky "
    "plateau. Its skin " + EARTH + " with " + LAVA + " running between the rocks, large " + ARMOUR + "s strapped on its "
    "chest, shoulders, forearms and shins, a thick stone belt with heavy rusted iron chains hanging from it in loops, "
    "short broken chain ends hanging from the shoulders, a few small glowing golden runes. Standing in a neutral A-pose "
    "with arms held straight down and out at 30 degrees from the body, legs slightly apart, empty open hands holding "
    "nothing, full body, front view. dark fantasy, painterly realistic concept art, NOT anime, muted colors, game "
    "character model reference sheet, single character, plain flat light grey background, no text")

# The draft's loose chains (dangling from the elbows, looping over the thighs) would be thin strands fused to the arms and
# legs and torn by every stride: a second edit keeps them tight on the body (the long climbable chain is its own piece)
TITAN_FIX = (
    "Keep this exact titan, same pose, same face, same armour, colors and lighting, but remove every loose chain that "
    "hangs free: no chains dangling from the arms or elbows, no chain loops hanging over the thighs. Instead heavy "
    "rusted iron chains wrapped tightly two times around the thick stone belt, lying flat on it, and a short thick "
    "chain lying flat across each shoulder plate. Nothing hangs free from the body. Plain flat light grey background, "
    "full body, front view, A-pose.")

# name: (prompt, aspect ratio, faces Meshy makes)
ITEMS = {
    "titan_plate_a": (
        "A single huge flat armour plate torn from a stone titan: a broad slightly curved rectangular slab, " + ARMOUR +
        ", its top edge thick and flat like a ledge to stand on, chunky bevelled rim, a few big rivets, one corner "
        "broken off, " + LAVA + " along one broken edge, three-quarter view from above showing its thickness. " + STYLE,
        "4:3", 4000),
    "titan_plate_b": (
        "A single huge pauldron-like armour plate of a stone titan: a wide thick flat slab with three overlapping "
        "horizontal bands like steps, " + ARMOUR + ", the top of each band flat, chunky rim, big rivets, three-quarter "
        "view from above showing its thickness. " + STYLE, "4:3", 4000),
    "titan_ledge_a": (
        "A single thick flat shelf of rock broken off a cliff: a chunky slab of " + EARTH + ", its top flat and wide "
        "enough to stand on, its front edge rough, its underside tapering to a wedge, a few roots and a little dead "
        "grass on top, three-quarter view from above. " + STYLE, "4:3", 4000),
    "titan_ledge_b": (
        "A single narrow long stone ledge: a thick horizontal beam of " + EARTH + " with a flat top, rough chipped "
        "edges, a rusted iron spike driven into its front, " + LAVA + " in one crack, three-quarter view from above "
        "showing its thickness. " + STYLE, "16:9", 4000),
    "titan_seal_a": (
        "A single round thick stone seal disc like a big medallion, " + STONE + ", a bold simple golden rune of a sun "
        "with rays carved deep into its face and glowing bright gold from within, a thick raised rim with small "
        "rivets, a few cracks, seen straight from the front. " + STYLE, "1:1", 3000),
    "titan_seal_b": (
        "A single round thick stone seal disc like a big medallion, " + STONE + ", a bold simple golden sigil of the "
        "God of Chains: three thick interlocked chain links in a row, the middle link locked by a small padlock, "
        "carved deep into its face and glowing bright gold from within, a thick raised rim with "
        "small rivets, a few cracks, seen straight from the front. " + STYLE, "1:1", 3000),
    "titan_seal_c": (
        "A single round thick stone seal disc like a big medallion, " + STONE + ", a bold simple golden rune of a "
        "crown pierced by three vertical lines carved deep into its face and glowing bright gold from within, a thick "
        "raised rim with small rivets, a few cracks, seen straight from the front. " + STYLE, "1:1", 3000),
    "titan_shrine": (
        "A small ruined gothic shrine of the cruel gods standing on a thick square stone floor slab: the slab wider "
        "than the shrine, its edges broken; a front wall with one tall pointed gothic arched doorway, open and empty, "
        "wide and tall enough for a man to walk through; the side walls half collapsed to waist height; four broken "
        "clustered columns at the corners, two snapped halfway; no roof, the inside open to the sky; a few fallen "
        "blocks on the floor; " + CHAIN_SUN + " carved above the door; " + STONE + "; three-quarter view from above "
        "showing the floor inside. " + STYLE, "4:3", 16000),
}


# ========== Meshy (plain Python) ==========


def picture(name):
    return os.path.join(VARIANTS, name + ".png")


def make_image(name):
    import meshy_client
    path = picture(name)
    if os.path.isfile(path):
        return name, "kept"
    try:
        if name == "titan":
            draft = picture("titan_draft")
            if not os.path.isfile(draft):
                meshy_client.edit_image(os.path.join(VARIANTS, "titan_a.png"), TITAN_PROMPT, draft)
            meshy_client.edit_image(draft, TITAN_FIX, path)
        else:
            prompt, aspect, _ = ITEMS[name]
            meshy_client.make_image(prompt, path, aspect_ratio=aspect)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def make_model(name):
    import meshy_client
    sys.path.insert(0, HERE)
    import models_meshy
    # (the titan's model is earth_titan.glb: titan.glb is the older titan of the first picker, 2026-11-26)
    model = os.path.join(GENERATED, ("earth_titan" if name == "titan" else name) + ".glb")
    try:
        if name == "titan":
            if not os.path.isfile(model):
                meshy_client.make_model(picture(name), model, "a-pose", 30000)
            rigged = os.path.join(GENERATED, "earth_titan_rigged.glb")
            if not os.path.isfile(rigged):
                meshy_client.rig_model(models_meshy.task_id_of(model), 3.0, rigged)
        elif not os.path.isfile(model):
            meshy_client.make_model(picture(name), model, None, ITEMS[name][2])
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def run(jobs):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for name, result in pool.map(lambda job: job[0](*job[1:]), jobs):
            print(name, result, flush=True)


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "images"
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
    names = ["titan"] + list(ITEMS)
    import meshy_client
    print("BALANCE before", meshy_client.balance(), flush=True)
    if stage == "images":
        run([(make_image, name) for name in names if not only or name == only])
    elif stage == "redo":
        path = picture(only)
        if os.path.isfile(path):
            os.replace(path, path[:-4] + "_old.png")
        print(*make_image(only))
    elif stage == "models":
        run([(make_model, name) for name in names if not only or name == only])
    print("BALANCE after", meshy_client.balance(), flush=True)


# ========== Blender: the engine's models ==========

# The lava in the titan's cracks and on its broken plates (orange-red), the seals' golden runes
LAVA_HUES = (0.0, 35.0)
GOLD_HUES = (36.0, 58.0)

# the bone names the engine's characters use (motion_retarget.MESHY: theirs -> ours); Spine02 keeps its name
TITAN_HEIGHT = 3.0


def blender_main():
    import argparse
    import math
    import bpy
    import numpy
    from mathutils import Matrix, Vector

    import monastery_generator as kit
    import props_upgrade_generator as props
    sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
    import character_from_mesh
    import motion_retarget
    from sunta_blender import clear_scene, export_gltf, make_textured_material

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--preview", default="")
    arguments = parser.parse_args(argv)
    preview = os.path.abspath(arguments.preview) if arguments.preview else ""
    if preview:
        os.makedirs(preview, exist_ok=True)

    # ----- the rigid pieces -----
    # 'pivot': "back" = the middle of its face, its back at Y=0 (stuck flat onto the titan's skin, the face to +Y);
    # "ledge" = the middle of its width, its back at Y=0, the top it is stood on at Z=0; "floor" = the props' rule
    # 'flat': squared by its thin direction (a disc, a slab seen from the front) instead of by its footprint
    # (the seals stay a little lighter than the titan's dark skin: weak spots read from afar; their runes glow)
    pieces = {
        "titan_plate_a": (props.Prop("titan_plate_a.glb", "", "fit", 5.0, axis="x", faces=3000, texture=1024,
                                     value=1.0, saturation=0.8, glow=True, glow_hues=LAVA_HUES,
                                     glow_saturation=0.6, glow_value=0.4), "back", True),
        # (a pauldron of three stepped bands, an arch seen from the front: it sits astride a shoulder, its rim on Z=0)
        "titan_plate_b": (props.Prop("titan_plate_b.glb", "", "fit", 5.0, axis="x", faces=3000, texture=1024,
                                     value=1.0, saturation=0.8), "floor", False),
        # (its footprint is deeper than wide as Meshy made it: turned so its long side runs along the skin, X)
        "titan_ledge_a": (props.Prop("titan_ledge_a.glb", "", "fit", 4.5, axis="x", front=90.0, faces=3000,
                                     texture=1024, value=1.1, saturation=0.85), "ledge", False),
        "titan_ledge_b": (props.Prop("titan_ledge_b.glb", "", "fit", 6.0, axis="x", faces=3000, texture=1024,
                                     value=1.1, saturation=0.85, glow=True, glow_hues=LAVA_HUES,
                                     glow_saturation=0.6, glow_value=0.4), "ledge", False),
        "titan_seal_a": (props.Prop("titan_seal_a.glb", "", "fit", 2.5, axis="z", faces=2000, texture=1024,
                                    value=0.6, saturation=0.6, glow=True, glow_hues=GOLD_HUES, glow_saturation=0.28,
                                    glow_value=0.5), "back", True),
        # (its gold is brighter and wider than the other two seals': the glow kept to the rune's bright core, or it
        # blooms into a blob in the game)
        "titan_seal_b": (props.Prop("titan_seal_b.glb", "", "fit", 2.5, axis="z", faces=2000, texture=1024,
                                    value=0.6, saturation=0.6, glow=True, glow_hues=GOLD_HUES, glow_saturation=0.5,
                                    glow_value=0.62), "back", True),
        "titan_seal_c": (props.Prop("titan_seal_c.glb", "", "fit", 2.5, axis="z", faces=2000, texture=1024,
                                    value=0.6, saturation=0.6, glow=True, glow_hues=GOLD_HUES, glow_saturation=0.28,
                                    glow_value=0.5), "back", True),
        # the shrine on the titan's back: 12 m across its slab, at the scene's own scale (its pale stone graded down to
        # the monastery's and the crypt's architecture, ~0.2-0.25 mean: the first pass stood out white in the game)
        "titan_shrine": (props.Prop("titan_shrine.glb", "", "fit", 12.0, axis="x", faces=12000, texture=2048,
                                    value=0.55, saturation=0.6), "floor", False),
    }

    # the thickest a flat piece may be (Y, meters)
    THICKNESS = {"titan_seal_b": 0.38}

    def top_height(mesh):
        """The height most of the upward-facing surface lies at (the slab's or the ledge's walking top)"""
        mesh.data.update()
        tops = [(polygon.center.z, polygon.area) for polygon in mesh.data.polygons if polygon.normal.z > 0.85]
        if not tops:
            return float(kit.points_of(mesh)[:, 2].max())
        heights = numpy.array([t[0] for t in tops])
        areas = numpy.array([t[1] for t in tops])
        order = numpy.argsort(heights)
        cumulative = numpy.cumsum(areas[order])
        # the area-weighted 75th percentile: the upper walking surface, not the fallen blocks or the slab's rim
        return float(heights[order][numpy.searchsorted(cumulative, cumulative[-1] * 0.75)])

    def make_piece(name, prop, pivot, flat):
        clear_scene()
        mesh = kit.load_mesh(prop.source)
        mesh.name = name
        squared = props.square_by_cloth(mesh, 0.0) if flat else props.square_keeping_front(mesh)
        mesh.data.transform(Matrix.Rotation(math.radians(prop.front), 4, "Z"))
        piece = props.as_piece(prop)
        kit.fit_and_pivot(mesh, piece)
        points = kit.points_of(mesh)
        low, high = points.min(axis=0), points.max(axis=0)
        if pivot == "back":
            mesh.data.transform(Matrix.Translation((0.0, -low[1], -(low[2] + high[2]) * 0.5)))
            if name in THICKNESS:
                # (Meshy made it a drum: pressed flat to the other seals' thickness, about its back)
                mesh.data.transform(Matrix.Diagonal((1.0, THICKNESS[name] / (high[1] - low[1]), 1.0, 1.0)))
        elif pivot == "ledge":
            mesh.data.transform(Matrix.Translation((0.0, -low[1], -top_height(mesh))))
        faces = kit.limit_faces(mesh, prop.faces)
        folder = os.path.join(PROPS_OUT if name == "titan_shrine" else TITAN_OUT, name)
        os.makedirs(folder, exist_ok=True)
        glow = kit.make_textures(mesh, folder, name, piece)
        for polygon in mesh.data.polygons:
            polygon.use_smooth = True
        export_gltf(os.path.join(folder, name + ".gltf"), [mesh], with_animations=False)
        points = kit.points_of(mesh)
        low, high = points.min(axis=0), points.max(axis=0)
        extra = " walk-top z {:.2f}".format(top_height(mesh)) if name == "titan_shrine" else ""
        print("PIECE {} squared {:.1f} deg, {} triangles, size x {:.2f} y {:.2f} z {:.2f}, bounds x {:.2f}..{:.2f} "
              "y {:.2f}..{:.2f} z {:.2f}..{:.2f}, glow {:.2%}{}".format(
                  name, squared, faces, *(high - low), low[0], high[0], low[1], high[1], low[2], high[2], glow, extra),
              flush=True)
        return mesh

    # ----- the hanging chain (made here: Meshy fuses a long chain's links into one strand) -----
    CHAIN_LINKS = 24
    LINK_LENGTH = 1.1   # outer, along the chain
    LINK_WIDTH = 0.66   # outer
    WIRE = 0.13         # the bar's radius
    PATH_STEPS = 12  # (x2 round a link: 24 rings of 6 sides, ~290 triangles a link)
    SIDES = 6

    def chain_texture(folder, name, size=512):
        """Dark forged iron, rust in patches, the worn outer edges lighter (u along the link, v around the bar: v=0 the
        outside of the link)"""
        rng = numpy.random.default_rng(28)

        def noise(cells):
            grid = rng.random((cells, cells)).astype(numpy.float32)
            reps = size // cells
            big = numpy.kron(grid, numpy.ones((reps, reps), dtype=numpy.float32))
            # (a cheap blur: box-smoothed along both axes, wrapping)
            for axis in (0, 1):
                big = sum(numpy.roll(big, shift, axis=axis) for shift in range(-reps // 2, reps // 2 + 1)) / (reps + 1)
            return big

        rust = numpy.clip((0.55 * noise(8) + 0.3 * noise(32) + 0.15 * noise(128) - 0.42) * 3.0, 0.0, 1.0)
        v = numpy.linspace(0.0, 1.0, size, dtype=numpy.float32)[:, None] * numpy.ones((1, size), dtype=numpy.float32)
        worn = numpy.clip(1.0 - numpy.minimum(v, 1.0 - v) * 5.0, 0.0, 1.0) * (1.0 - rust)  # the outer edge
        grain = 0.85 + 0.3 * noise(128)
        iron = numpy.array([0.17, 0.16, 0.16], dtype=numpy.float32)
        rusty = numpy.array([0.30, 0.15, 0.07], dtype=numpy.float32)
        bright = numpy.array([0.32, 0.30, 0.29], dtype=numpy.float32)
        color = (iron * (1.0 - rust[..., None]) + rusty * rust[..., None]) * grain[..., None]
        color = color * (1.0 - worn[..., None] * 0.7) + bright * worn[..., None] * 0.7
        rgba = numpy.ones((size, size, 4), dtype=numpy.float32)
        rgba[..., :3] = numpy.clip(color, 0.0, 1.0)
        diffuse = character_from_mesh.save_image(name + "_diffuse", folder, rgba, is_color=True)
        shine = numpy.clip(0.08 + 0.22 * (1.0 - rust) + 0.2 * worn, 0.0, 1.0)
        specular = numpy.ones((size, size, 4), dtype=numpy.float32)
        specular[..., 0] = specular[..., 1] = specular[..., 2] = shine
        character_from_mesh.save_image(name + "_specular", folder, specular, is_color=False)
        return diffuse

    def make_chain():
        clear_scene()
        name = "titan_chain"
        folder = os.path.join(TITAN_OUT, name)
        os.makedirs(folder, exist_ok=True)
        straight = LINK_LENGTH - LINK_WIDTH  # the straight sides' length (between the two half circles)
        middle_radius = LINK_WIDTH * 0.5 - WIRE  # the bar's centre line
        half = straight * 0.5
        # the path of one link's bar (a stadium in its local XZ plane, Z along the chain), evenly by length
        perimeter = 2.0 * straight + 2.0 * math.pi * middle_radius

        def path_point(t):
            d = t * perimeter
            if d < straight:  # the right side, downwards
                return Vector((middle_radius, 0.0, half - d)), Vector((1.0, 0.0, 0.0))
            d -= straight
            arc = math.pi * middle_radius
            if d < arc:  # the bottom half circle
                a = d / middle_radius
                out = Vector((math.cos(a), 0.0, -math.sin(a)))
                return Vector((0.0, 0.0, -half)) + out * middle_radius, out
            d -= arc
            if d < straight:  # the left side, upwards
                return Vector((-middle_radius, 0.0, -half + d)), Vector((-1.0, 0.0, 0.0))
            d -= straight
            a = math.pi + d / middle_radius
            out = Vector((math.cos(a), 0.0, -math.sin(a)))
            return Vector((0.0, 0.0, half)) + out * middle_radius, out

        steps = PATH_STEPS * 2
        verts, faces, uvs = [], [], []
        pitch = LINK_LENGTH - 4.0 * WIRE  # (the inner length: each link hangs in the one above)
        for link in range(CHAIN_LINKS):
            centre_z = -LINK_LENGTH * 0.5 - link * pitch
            turn = Matrix.Rotation(math.pi * 0.5 * (link % 2), 3, "Z")
            # (a link turned a little from the plane of every other: a forged chain is never perfectly straight)
            wobble = Matrix.Rotation(math.radians(((link * 37) % 11 - 5) * 1.5), 3, "Z")
            base = len(verts)
            for i in range(steps):
                point, out = path_point(i / steps)
                tangent = (path_point((i + 0.5) / steps)[0] - path_point((i - 0.5) / steps % 1.0)[0]).normalized()
                side = Vector((0.0, 1.0, 0.0))
                normal = side.cross(tangent).normalized()
                for k in range(SIDES):
                    a = 2.0 * math.pi * k / SIDES
                    offset = (normal * math.cos(a) + side * math.sin(a)) * WIRE
                    p = wobble @ turn @ (point + offset)
                    verts.append((p.x, p.y, p.z + centre_z))
            for i in range(steps):
                for k in range(SIDES):
                    a = base + i * SIDES + k
                    b = base + i * SIDES + (k + 1) % SIDES
                    c = base + ((i + 1) % steps) * SIDES + (k + 1) % SIDES
                    d = base + ((i + 1) % steps) * SIDES + k
                    faces.append((a, b, c, d))
                    u0, u1 = i / steps, (i + 1) / steps
                    v0, v1 = k / SIDES, (k + 1) / SIDES
                    uvs.append(((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
        data = bpy.data.meshes.new(name)
        data.from_pydata(verts, [], faces)
        layer = data.uv_layers.new(name="UVMap")
        for polygon, quad in zip(data.polygons, uvs):
            for loop_index, uv in zip(polygon.loop_indices, quad):
                layer.data[loop_index].uv = uv
        # the outward side of the bar is v=0..: flip so the normal of the tube points out
        mesh = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(mesh)
        bpy.context.view_layer.objects.active = mesh
        mesh.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.mesh.quads_convert_to_tris()
        bpy.ops.object.mode_set(mode="OBJECT")
        for polygon in data.polygons:
            polygon.use_smooth = True
        data.materials.append(make_textured_material(name, chain_texture(folder, name)))
        export_gltf(os.path.join(folder, name + ".gltf"), [mesh], with_animations=False)
        points = kit.points_of(mesh)
        low, high = points.min(axis=0), points.max(axis=0)
        print("PIECE {} {} links, {} triangles, length {:.2f}, bounds x {:.2f}..{:.2f} y {:.2f}..{:.2f} z {:.2f}..{:.2f}"
              .format(name, CHAIN_LINKS, len(data.polygons), high[2] - low[2], low[0], high[0], low[1], high[1],
                      low[2], high[2]), flush=True)
        return mesh

    # ----- the titan -----
    def make_titan():
        clear_scene()
        name = "earth_titan"
        folder = os.path.join(TITAN_OUT, name)
        os.makedirs(folder, exist_ok=True)
        our_names = {theirs: ours for ours, theirs in motion_retarget.MESHY.bone_of.items()}
        armature, body = character_from_mesh.load_rigged_character(
            os.path.join(GENERATED, "earth_titan_rigged.glb"), TITAN_HEIGHT, our_names)
        body.name = name
        armature.name = name + "_rig"
        character_from_mesh.make_engine_textures(body, folder, name, 1.15)
        # the lava and the runes also as its *_emissive texture (glow_maps.py's rule, stricter: the rusted iron is
        # orange-brown too, but dull)
        diffuse = bpy.data.images.load(os.path.join(folder, name + "_diffuse.png"), check_existing=False)
        pixels = character_from_mesh.image_pixels(diffuse).copy()
        mask = numpy.maximum(kit.glow_mask(pixels[..., :3], 0.6, 0.4, LAVA_HUES),
                             kit.glow_mask(pixels[..., :3], 0.45, 0.5, GOLD_HUES))
        glow = numpy.zeros_like(pixels)
        glow[..., :3] = numpy.clip(pixels[..., :3] * 2.4 * mask[..., None], 0.0, 1.0)
        glow[..., 3] = 1.0
        character_from_mesh.save_image(name + "_emissive", folder, glow, is_color=True)
        export_gltf(os.path.join(folder, name + ".gltf"), [armature, body], with_animations=True)
        points = numpy.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
        low, high = points.min(axis=0), points.max(axis=0)
        print("TITAN {} triangles, {} vertices, size x {:.2f} y {:.2f} z {:.2f}, glow {:.2%}".format(
            len(body.data.polygons), len(body.data.vertices), *(high - low), float((mask > 0.5).mean())), flush=True)
        print("TITAN_BONES", ", ".join("{}{}".format(b.name, "<" + b.parent.name if b.parent else "")
                                        for b in armature.data.bones), flush=True)
        # the most bones a vertex has, and vertices with no weight (would stay behind in every clip)
        groups = {g.index: g.name for g in body.vertex_groups}
        unweighted = sum(1 for v in body.data.vertices if not any(g.weight > 0.01 and groups.get(g.group) in
                                                                    armature.data.bones for g in v.groups))
        print("TITAN_WEIGHTS unweighted vertices {}, most influences {}".format(
            unweighted, max(len(v.groups) for v in body.data.vertices)), flush=True)
        # the back between the shoulders (Spine02's tail .. the shoulders): how flat is it - the heights of the
        # back's skin over a grid behind the chest
        chest = armature.data.bones.get("Chest") or armature.data.bones.get("Spine02")
        return armature, body

    # ----- previews -----
    def render_turntable(objects, name, height_hint, with_man=True, angles=None, extra=()):
        camera = kit.setup_render(560, 560)
        meshes = [o for o in objects if o.type == "MESH"]
        # (the posed, deformed surface: the armature modifier evaluated)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        points = numpy.concatenate([numpy.array([tuple(m.matrix_world @ v.co) for v in
                                                 m.evaluated_get(depsgraph).to_mesh().vertices]) for m in meshes])
        low, high = points.min(axis=0), points.max(axis=0)
        figure = None
        if with_man:
            figure = kit.man()
            # (beside its lowest point: a hanging chain's foot, a prop's floor)
            figure.location = (high[0] + 0.7, 0.0, low[2] + 0.9)
            low = numpy.minimum(low, numpy.array([high[0] + 0.45, -0.25, low[2]]))
            high = numpy.maximum(high, numpy.array([high[0] + 0.95, 0.25, low[2] + 1.8]))
        center = Vector(((low + high) * 0.5).tolist())
        radius = float(numpy.linalg.norm(high - low)) * 0.5
        shots = []
        for label, angle, elevation in (angles or (("front", 0.0, 10.0), ("three_quarter", 45.0, 20.0),
                                                   ("side", 90.0, 10.0), ("back", 180.0, 15.0),
                                                   ("back_three_quarter", 225.0, 25.0), ("top", 30.0, 70.0))):
            kit.look_at(camera, center, angle, radius * 2.5, elevation)
            path = os.path.join(preview, "{}_{}.png".format(name, label))
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            shots.append(path)
        for label, target, angle, distance, elevation in extra:
            kit.look_at(camera, Vector(target), angle, distance, elevation)
            path = os.path.join(preview, "{}_{}.png".format(name, label))
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            shots.append(path)
        if figure:
            bpy.data.objects.remove(figure)
        return shots

    def rotate_world(armature, bone_name, axis, degrees):
        """Turns a posed bone about a world axis through its head (the rig's own bone axes differ bone to bone)"""
        pose_bone = armature.pose.bones[bone_name]
        head = pose_bone.head.copy()
        turn = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-head)
        pose_bone.matrix = turn @ pose_bone.matrix
        bpy.context.view_layer.update()

    def range_of_motion(armature, body):
        """Extreme poses (a stride, arms up and forward, the hunch, a kneel) rendered front and side: torn or
        stretched skin shows at once. The titan faces +Y"""
        poses = {
            "rom_stride": [("Thigh_L", "X", 40), ("Shin_L", "X", -10), ("Thigh_R", "X", -35), ("Shin_R", "X", -55)],
            "rom_arms": [("UpperArm_L", "Y", -75), ("UpperArm_R", "X", 80), ("LowerArm_R", "X", 60),
                         ("LowerArm_L", "Y", -30)],
            "rom_hunch": [("Spine", "X", -22), ("Chest", "X", -18), ("Neck", "X", -15), ("UpperArm_L", "X", 30),
                          ("UpperArm_R", "X", 30)],
            "rom_kneel": [("Thigh_L", "X", 85), ("Shin_L", "X", -95), ("Thigh_R", "X", -10), ("Shin_R", "X", -100),
                          ("Spine", "X", -15)],
        }
        shots = []
        for label, turns in poses.items():
            for pose_bone in armature.pose.bones:
                pose_bone.matrix_basis = Matrix.Identity(4)
            bpy.context.view_layer.update()
            for bone_name, axis, degrees in turns:
                if bone_name in armature.pose.bones:
                    rotate_world(armature, bone_name, axis, degrees)
            hips = armature.pose.bones["Hips"].head
            shots += render_turntable([body], "earth_titan_" + label, TITAN_HEIGHT, with_man=False,
                                      angles=(("front", 20.0, 10.0), ("side", 100.0, 10.0), ("back", 200.0, 15.0)),
                                      extra=(("hips_close", tuple(hips), 30.0, 2.4, 0.0),
                                             ("shoulder_close", tuple(armature.pose.bones["UpperArm_R"].head),
                                              -50.0, 1.3, 15.0)))
        for pose_bone in armature.pose.bones:
            pose_bone.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        return shots

    wanted = lambda name: not arguments.only or arguments.only == name  # noqa: E731
    if wanted("earth_titan"):
        if os.path.isfile(os.path.join(GENERATED, "earth_titan_rigged.glb")):
            armature, body = make_titan()
            if preview:
                render_turntable([body], "earth_titan", TITAN_HEIGHT,
                                 extra=(("back_plateau", (0.0, 0.0, TITAN_HEIGHT * 0.85), 200.0, 2.2, 55.0),
                                        ("face", (0.0, 0.2, TITAN_HEIGHT * 0.85), 15.0, 1.6, 5.0)))
                range_of_motion(armature, body)
        else:
            print("MISSING earth_titan_rigged.glb", flush=True)
    for name, (prop, pivot, flat) in pieces.items():
        if not wanted(name):
            continue
        if not os.path.isfile(os.path.join(GENERATED, prop.source)):
            print("MISSING", prop.source, flush=True)
            continue
        mesh = make_piece(name, prop, pivot, flat)
        if preview:
            render_turntable([mesh], name, 0.0)
    if wanted("titan_chain"):
        mesh = make_chain()
        if preview:
            render_turntable([mesh], "titan_chain", 0.0,
                             extra=(("closeup", (0.0, 0.0, -2.0), 30.0, 3.5, 10.0),))
    print("TITAN_ASSETS_DONE", flush=True)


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
