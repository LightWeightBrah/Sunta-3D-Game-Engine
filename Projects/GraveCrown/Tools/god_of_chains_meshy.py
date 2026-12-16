"""
The God of Chains (plan item 28, 2026-12-16): the god who waits in the shrine on the Earth Titan's back - the god of the
chains the gods' church bound the world with. Three concept variants (Meshy Text to Image), one picked; from it an A-pose
body with empty hands and the chain weapon alone (Meshy Image to Image, as the Drowned Abbot's in monastery_meshy.py),
then 3D models (Image to 3D) and the body's humanoid skeleton (Rigging, 2.6 m)

    python Projects/GraveCrown/Tools/god_of_chains_meshy.py images      # the three variants not made yet
    python Projects/GraveCrown/Tools/god_of_chains_meshy.py parts       # the picked one's A-pose body and its weapon alone
    python Projects/GraveCrown/Tools/god_of_chains_meshy.py models      # the 3D models and the rig not made yet
    blender --background --factory-startup --python Projects/GraveCrown/Tools/god_of_chains_meshy.py -- \
        --preview AIContext/autonomy/god_of_chains_assets      # turntables, a range-of-motion test, the weapon

The pictures land in Tools/Blender/Concepts/ThirdGame/Variants/god_of_chains_*.png (the picker:
AIContext/pickers/god_of_chains/index.html), the models in Tools/Blender/Generated/GraveCrown/god_of_chains.glb,
god_of_chains_rigged.glb and weapon_god_chain.glb, every task in Tools/Blender/Generated/meshy_log.json (the key is
read from MESHY_API_KEY only). The engine's model is made later by an Enemy(...) entry of characters_generator.py
(height 2.6), as the other bosses'.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

VARIANTS = os.path.join(ROOT, "Tools", "Blender", "Concepts", "ThirdGame", "Variants")
OUT = os.path.join(ROOT, "Tools", "Blender", "Generated", "GraveCrown")
HEIGHT = 2.6

# The look of the other characters' concepts (monastery_meshy.py's CHARACTER)
CHARACTER = ("dark fantasy, painterly realistic concept art, NOT anime, muted colors, game character model reference "
             "sheet, single character, full body, plain flat light grey background, even soft lighting, no text, front view")

# Shared by the variants: what makes him the God of Chains and not the Chain Warden (a bulky armoured jailer)
GOD = ("The God of Chains, a boss of a dark fantasy souls-like game: one of the cruel gods whose church chained the world, "
       "a very tall gaunt divine humanoid, unnaturally long thin limbs and a narrow waist, divine but cruel and cold, "
       "pale tarnished gold and bronze and dark rusted iron, heavy black iron chains wound tightly around his body and "
       "limbs, ")
# (the robes split into panels with the legs visible: a closed robe would be skinned to both legs and tear in a stride)
ROBE_NOTE = "his long robe split at the front and the sides into long hanging panels, both legs visible between them, "

# name: (prompt, aspect ratio)
IMAGES = {
    "god_of_chains_v1": (
        GOD + "a smooth expressionless gilded mask for a face with narrow dark eye slits, a halo of large linked iron "
              "chain rings standing in a circle behind his head, " + ROBE_NOTE + "the robe pale faded gold and ivory "
              "with dark iron chains crossing it, bronze bracers. Holding in his right hand a chain scythe: a long "
              "curved iron sickle blade at the end of a heavy chain coiled around his forearm. " + CHARACTER, "3:4"),
    "god_of_chains_v2": (
        GOD + "an emaciated pale gold face like a gilded statue with empty glowing gold eyes, a tall crown made of "
              "upright iron chain links, slender tarnished bronze plate armour over the chest and shoulders, "
              + ROBE_NOTE + "the robe dark iron grey with tarnished gold trim, hanging chain ends with small iron "
              "shackles at his belt. Holding in his right hand a chain flail: a short gilded handle, a heavy chain "
              "and a spiked iron sun-shaped weight. " + CHARACTER, "3:4"),
    "god_of_chains_v3": (
        GOD + "a bare gaunt torso of pale gold skin cracked like old gilding with dark iron beneath, chains wrapped around "
              "the chest and arms, a hood of chain mail over his head and a crown of chain links, his face hidden in "
              "shadow but for two gold glints, " + ROBE_NOTE + "a ragged bronze-brown loincloth robe, iron greaves. "
              "Holding in his right hand a long chain whip ending in a hooked iron blade, the chain trailing to the "
              "ground. " + CHARACTER, "3:4"),
}

# Picked after looking at the three (see the report and the picker page)
PICK = "god_of_chains_v1"

# (the first body, arms ~10 degrees out, hands against the robe: Meshy's rig weighted robe to the forearm and a raised
# arm tore a sheet of robe up from the hip - the arms now wide apart from the robe)
BODY = ("Keep exactly the same character, same face, crown or halo, robes, chains, materials and colors, but standing "
        "upright in a wide A-pose: arms held straight and out at 45 degrees from the body, a wide clear gap of empty "
        "background between each arm and hand and the robe, the hands far from the robe, open with the fingers "
        "slightly curled as if ready to grip, completely EMPTY, holding nothing: remove the weapon and its "
        "chain entirely (the chains wound on his body stay, tight, nothing hanging free from the hands). Legs apart and "
        "straight, both feet visible, the robe's panels hanging between and beside the legs without covering the hands. "
        + CHARACTER)
# (v1's sickle hangs at the chain's end: for a rigid weapon the fist needs a grip - a short iron haft wrapped in chain,
# the sickle's blade on its top, a short chain end hanging from its pommel)
WEAPON = ("The curved iron sickle blade from this picture made into a single weapon: the same long curved rusted iron "
          "sickle blade fixed on top of a short straight iron haft as long as a forearm, the haft wrapped tightly in "
          "dark iron chain as its grip, a short chain end of four links hanging from the bottom of the haft. Show ONLY "
          "this object alone, nothing else, no character, no hands: the haft vertical, the blade at the top curving to "
          "one side, the whole weapon visible, centered, front view, same materials and colors, plain light grey "
          "background.")

# name: (picture, A-pose, rig height or None, faces)
MODELS = {
    "god_of_chains": ("god_of_chains_body.png", True, HEIGHT, 30000),
    "weapon_god_chain": ("god_of_chains_weapon.png", False, None, 6000),
}


def picture(name):
    return os.path.join(VARIANTS, name + ".png")


def image(name):
    import meshy_client
    if os.path.isfile(picture(name)):
        return name, "kept"
    try:
        meshy_client.make_image(IMAGES[name][0], picture(name), aspect_ratio=IMAGES[name][1])
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def edit(name, prompt):
    import meshy_client
    if os.path.isfile(picture(name)):
        return name, "kept"
    try:
        meshy_client.edit_image(picture(PICK), prompt, picture(name))
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def model(name):
    import meshy_client
    import models_meshy
    source, is_apose, rig_height, faces = MODELS[name]
    path = os.path.join(OUT, name + ".glb")
    try:
        if not os.path.isfile(path):
            meshy_client.make_model(picture(source[:-4]), path, "a-pose" if is_apose else None, faces)
        rigged = os.path.join(OUT, name + "_rigged.glb")
        if rig_height and not os.path.isfile(rigged):
            meshy_client.rig_model(models_meshy.task_id_of(path), rig_height, rigged)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def run(jobs):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for name, result in pool.map(lambda job: job[0](*job[1:]), jobs):
            print(name, result, flush=True)


def main():
    sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
    import meshy_client
    stage = sys.argv[1] if len(sys.argv) > 1 else "images"
    print("BALANCE before", meshy_client.balance(), flush=True)
    if stage == "images":
        run([(image, name) for name in IMAGES])
    elif stage == "parts":
        run([(edit, "god_of_chains_body", BODY), (edit, "god_of_chains_weapon", WEAPON)])
    elif stage == "models":
        run([(model, name) for name in MODELS])
    print("BALANCE after", meshy_client.balance(), flush=True)


# ========== Blender: previews (the engine's model is made by characters_generator.py later) ==========


def blender_main():
    import argparse
    import math
    import bpy
    import numpy
    from mathutils import Matrix, Vector

    import monastery_generator as kit
    sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
    import character_from_mesh
    import motion_retarget
    from sunta_blender import clear_scene

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", required=True)
    preview = os.path.abspath(parser.parse_args(argv).preview)
    os.makedirs(preview, exist_ok=True)

    def evaluated_points(meshes):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        return numpy.concatenate([numpy.array([tuple(m.matrix_world @ v.co) for v in
                                               m.evaluated_get(depsgraph).to_mesh().vertices]) for m in meshes])

    def shoot(meshes, name, views, extra=(), with_man=True):
        camera = bpy.context.scene.camera or kit.setup_render(560, 560)
        points = evaluated_points(meshes)
        low, high = points.min(axis=0), points.max(axis=0)
        figure = None
        if with_man:  # (the king, 1.8 m, for scale)
            figure = kit.man()
            figure.location = (high[0] + 0.6, 0.0, low[2] + 0.9)
            high = numpy.maximum(high, numpy.array([high[0] + 0.85, 0.25, low[2] + 1.8]))
        center = Vector(((low + high) * 0.5).tolist())
        radius = float(numpy.linalg.norm(high - low)) * 0.5
        for label, angle, elevation in views:
            kit.look_at(camera, center, angle, radius * 2.5, elevation)
            bpy.context.scene.render.filepath = os.path.join(preview, "{}_{}.png".format(name, label))
            bpy.ops.render.render(write_still=True)
        for label, target, angle, distance, elevation in extra:
            kit.look_at(camera, Vector(target), angle, distance, elevation)
            bpy.context.scene.render.filepath = os.path.join(preview, "{}_{}.png".format(name, label))
            bpy.ops.render.render(write_still=True)
        if figure:
            bpy.data.objects.remove(figure)

    turntable = (("front", 0.0, 8.0), ("three_quarter", 45.0, 12.0), ("side", 90.0, 8.0), ("back", 180.0, 12.0),
                 ("back_three_quarter", 225.0, 15.0))

    # ----- the body -----
    clear_scene()
    our_names = {theirs: ours for ours, theirs in motion_retarget.MESHY.bone_of.items()}
    armature, body = character_from_mesh.load_rigged_character(os.path.join(OUT, "god_of_chains_rigged.glb"), HEIGHT,
                                                               our_names)
    kit.setup_render(560, 560)
    points = evaluated_points([body])
    low, high = points.min(axis=0), points.max(axis=0)
    groups = {g.index: g.name for g in body.vertex_groups}
    unweighted = sum(1 for v in body.data.vertices if not any(
        g.weight > 0.01 and groups.get(g.group) in armature.data.bones for g in v.groups))
    print("GOD {} triangles, {} vertices, size x {:.2f} y {:.2f} z {:.2f}, unweighted {}".format(
        len(body.data.polygons), len(body.data.vertices), *(high - low), unweighted), flush=True)
    print("GOD_BONES", ", ".join("{}{}".format(b.name, "<" + b.parent.name if b.parent else "")
                                  for b in armature.data.bones), flush=True)
    for side in ("L", "R"):
        hand = armature.data.bones["Hand_" + side]
        print("HAND_{} head {} tail {}".format(side, tuple(round(c, 3) for c in hand.head_local),
                                               tuple(round(c, 3) for c in hand.tail_local)), flush=True)
    head = armature.pose.bones["Head"].head
    shoot([body], "god_of_chains", turntable,
          extra=(("face", tuple(head + Vector((0, 0, 0.1))), 10.0, 1.0, 5.0),
                 ("hand_r", tuple(armature.pose.bones["Hand_R"].head), 20.0, 0.7, 5.0)))

    def rotate_world(bone_name, axis, degrees):
        pose_bone = armature.pose.bones[bone_name]
        h = pose_bone.head.copy()
        pose_bone.matrix = (Matrix.Translation(h) @ Matrix.Rotation(math.radians(degrees), 4, axis)
                            @ Matrix.Translation(-h) @ pose_bone.matrix)
        bpy.context.view_layer.update()

    # (the character faces +Y: a positive turn about X swings a hanging limb forward, leans the spine back)
    poses = {
        "rom_stride": [("Thigh_L", "X", 40), ("Shin_L", "X", -10), ("Thigh_R", "X", -35), ("Shin_R", "X", -55)],
        "rom_swing": [("UpperArm_R", "X", 110), ("LowerArm_R", "X", 40), ("UpperArm_L", "Y", -60),
                      ("Spine", "Z", 25), ("Chest", "Z", 15)],
        "rom_kneel": [("Thigh_L", "X", 85), ("Shin_L", "X", -95), ("Thigh_R", "X", -10), ("Shin_R", "X", -100),
                      ("Spine", "X", -15)],
    }
    for label, turns in poses.items():
        for pose_bone in armature.pose.bones:
            pose_bone.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        for bone_name, axis, degrees in turns:
            rotate_world(bone_name, axis, degrees)
        hips = armature.pose.bones["Hips"].head
        shoot([body], "god_of_chains_" + label, (("front", 20.0, 10.0), ("side", 100.0, 10.0), ("back", 200.0, 12.0)),
              extra=(("hips_close", tuple(hips), 25.0, 1.6, 0.0),), with_man=False)
    for pose_bone in armature.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)

    # ----- the weapon (raw: characters_generator's Weapon(...) scales and grips it later) -----
    clear_scene()
    kit.setup_render(560, 560)
    weapon = kit.load_mesh(os.path.join(OUT, "weapon_god_chain.glb"))
    points = kit.points_of(weapon)
    low, high = points.min(axis=0), points.max(axis=0)
    print("WEAPON {} triangles, raw size x {:.2f} y {:.2f} z {:.2f}".format(len(weapon.data.polygons), *(high - low)),
          flush=True)
    shoot([weapon], "weapon_god_chain", turntable[:4], with_man=False)
    print("GOD_DONE", flush=True)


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
