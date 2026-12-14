"""
The Meshy jobs of the sunken monastery (plan item 24): the concept pictures of its modular kit and of its mini-boss,
the Drowned Abbot, then their 3D models (Image to 3D) and the abbot's skeleton (Rigging)

    python Projects/GraveCrown/Tools/monastery_meshy.py images            # every concept picture not made yet
    python Projects/GraveCrown/Tools/monastery_meshy.py abbot_parts       # the abbot's A-pose body and his censer alone
    (then rename drowned_abbot_censer.png to drowned_abbot_censer_flame.png and run the stage censer_no_flame: the
     first censer had a plume of fire above it, which Image to 3D would have made solid)
    python Projects/GraveCrown/Tools/monastery_meshy.py models [prefix]   # every 3D model not made yet
    python Projects/GraveCrown/Tools/monastery_meshy.py rig               # the abbot's skeleton

The pictures land in Tools/Blender/Concepts/ThirdGame/Variants/monastery_*.png and drowned_abbot*.png, the models in
Tools/Blender/Generated/GraveCrown/, every task in Tools/Blender/Generated/meshy_log.json (meshy_client writes it).
The key is read from MESHY_API_KEY only. Then:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/monastery_generator.py -- --out Projects/GraveCrown/res/Models/Props/monastery
    blender --background --factory-startup --python Projects/GraveCrown/Tools/drowned_abbot_generator.py -- --out Projects/GraveCrown/res/Models/Characters
"""

import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "Blender"))
import meshy_client  # noqa: E402

VARIANTS = os.path.join(ROOT, "Tools", "Blender", "Concepts", "ThirdGame", "Variants")
OUT = os.path.join(ROOT, "Tools", "Blender", "Generated", "GraveCrown")

# The look shared with the rest of the game (the undead rider's prompts): painterly, muted, the gods' church's cold
# violet-grey stone and rusted iron; the violet spectral fire is the only saturated color
STYLE = ("dark fantasy, painterly realistic concept art, NOT anime, muted desaturated colors, stylised but grounded, "
         "game asset model reference, single object only, isolated, centered, whole object visible, plain flat light grey "
         "background, even soft lighting, no text, no people")
STONE = ("cold violet-grey limestone ashlar blocks of a gothic church of cruel gods, worn and chipped, dark water stains, "
         "black-green algae and slime on the lower part, thin hanging dead waterweed")
KIT = "a modular level piece of a sunken flooded gothic monastery, "

# name: (prompt, aspect ratio)
IMAGES = {
    "monastery_wall_window": (KIT + "a straight rectangular wall section of " + STONE + ", twice as tall as it is wide, "
                              "with one tall narrow pointed gothic lancet window opening right through the wall in the "
                              "middle, broken black iron tracery and a few shards of violet stained glass in it, flat cut "
                              "left and right sides so sections join, a moulded plinth at the bottom, three-quarter view "
                              "showing the thickness of the wall. " + STYLE, "3:4"),
    "monastery_pillar": (KIT + "a single tall gothic clustered stone column (four round shafts bundled together) on a square "
                         "moulded base, with a carved capital of thorny leaves, " + STONE + ", a few cracks, a rusted iron "
                         "band with a broken chain hanging from it, three-quarter view. " + STYLE, "9:16"),
    "monastery_broken_arch": (KIT + "a ruined gothic doorway: two thick square stone piers and a tall pointed arch between "
                              "them, the arch broken - its right half collapsed, voussoir stones missing, a jagged gap at "
                              "the top, a few fallen blocks at the right pier's foot, " + STONE + ", the opening wide and "
                              "tall enough to walk through, three-quarter view. " + STYLE, "3:4"),
    "monastery_stair": (KIT + "a short wide flight of six worn stone steps rising from left to right in a solid block of "
                        + STONE + ", the step edges rounded and chipped by centuries, a dark wet tide line, flat vertical "
                        "sides, three-quarter view from the side so the steps and the side are both visible. " + STYLE, "4:3"),
    "monastery_floor": (KIT + "a square thick slab of a church floor seen from above at a steep angle: large cracked "
                        "violet-grey flagstones, some sunken and tilted, with several shallow dark puddles of still black "
                        "water in the hollows that reflect a little light, silt, black algae in the joints, square flat cut "
                        "edges so tiles join. " + STYLE, "1:1"),
    "monastery_altar": (KIT + "the high altar of the gods' church, a heavy rectangular block of carved violet-grey stone "
                        "on a two-step stone base, its front carved with a sun bound in chains, the carving glowing with faint "
                        "violet spectral light, rusted iron candle spikes with melted black wax on top, a rotten wet altar "
                        "cloth hanging off one side, rusted chains draped over it, algae and silt on the base, three-quarter "
                        "view. " + STYLE, "4:3"),
    "monastery_pew": (KIT + "a long broken waterlogged wooden church pew, the dark rotten wood black and soaked, the backrest "
                      "split and one end sunk into a heap of grey silt and fallen stone blocks, carved gothic end panels, "
                      "three-quarter view. " + STYLE, "4:3"),
    "monastery_rubble": (KIT + "a low pile of rubble from a collapsed gothic vault: broken violet-grey ashlar blocks, a "
                         "fallen carved rib of the vault, shattered roof slates, a rotten beam, silt and a dark puddle, "
                         "wider than tall, three-quarter view. " + STYLE, "4:3"),
    "monastery_censer": (KIT + "a large hanging bronze church censer: an ornate pierced bronze sphere like a cage with gothic "
                         "openings, violet spectral flame and smoke glowing inside, hanging from a long vertical rusted iron "
                         "chain with a hook ring at the very top, the chain straight and vertical, tarnished green-black "
                         "bronze, front view. " + STYLE, "9:16"),
    "monastery_bell": (KIT + "a large cracked bronze church bell hanging from a heavy rusted iron yoke and a short vertical "
                       "iron chain with a ring at the top, the bronze tarnished green-black with gold glints, gothic "
                       "lettering of the gods around its waist, a crack up its side, front view. " + STYLE, "3:4"),
}

ABBOT = ("The Drowned Abbot, a monastery mini-boss of a dark fantasy souls-like game: a towering bloated drowned corpse of "
         "an abbot of the cruel gods' church, very tall and heavy, a swollen belly and thick arms, waterlogged pale grey-blue "
         "skin with faint violet spectral light glowing in the veins beneath it, a sunken face with milky eyes and a slack "
         "jaw, a tall rotten bishop's mitre sagging and torn, its tarnished gold trim hanging loose, sodden heavy dark "
         "vestments: a long black and faded violet chasuble embroidered with a tarnished gold sun bound in chains, split at "
         "the front and the sides into long dripping panels, dark breeches and bare swollen feet beneath, waterweed, "
         "barnacles and rusted holy medallions on chains hanging from the neck, a rusted iron band on one wrist. "
         "Holding in the right hand a heavy bronze censer on a long rusted chain as a flail, the pierced bronze ball "
         "glowing with violet spectral fire inside. ")
CHARACTER = ("dark fantasy, painterly realistic concept art, NOT anime, muted colors, game character model reference "
             "sheet, single character, full body, plain flat light grey background, even soft lighting, no text, front view")
IMAGES["drowned_abbot_v1"] = (ABBOT + CHARACTER, "3:4")
IMAGES["drowned_abbot_v2"] = (ABBOT + "Hunched forward under his weight, the mitre tall. " + CHARACTER, "3:4")

# The picked concept (set after looking at both)
ABBOT_PICK = "drowned_abbot_v1"
ABBOT_BODY = ("Keep exactly the same character, same bloated drowned body, mitre, vestments, embroidery, materials and "
              "colors, but standing upright in a neutral A-pose: arms held straight down and out at 30 degrees from the "
              "body, the hands open with spread fingers and completely EMPTY, holding nothing: remove the censer and its "
              "chain. Legs apart and straight, both feet visible, the vestment's panels hanging between and beside the legs "
              "without covering the hands. " + CHARACTER)
ABBOT_CENSER = ("The heavy bronze censer on its chain from this picture. Show ONLY this object alone, nothing else, no "
                "character, no hands: the chain hanging straight down from an iron handle ring at the very top, the pierced "
                "bronze ball at the bottom, centered, full object visible from the ring to the bottom of the ball, front "
                "view, same materials and colors, violet fire glowing inside the ball, plain light grey background.")

CENSER_NO_FLAME = ("The exact same censer and chain, same shape, materials and colors, but with NO flames and NO smoke "
                   "outside it: only a soft violet glow visible through the pierced holes of the bronze ball. The chain "
                   "hangs perfectly straight and vertical. Plain light grey background, nothing else.")

# name: (picture, A-pose, rig height in meters or None, faces)
MODELS = {
    "monastery_wall_window": ("monastery_wall_window.png", False, None, 8000),
    "monastery_pillar":      ("monastery_pillar.png", False, None, 5000),
    "monastery_broken_arch": ("monastery_broken_arch.png", False, None, 8000),
    "monastery_stair":       ("monastery_stair.png", False, None, 5000),
    "monastery_floor":       ("monastery_floor.png", False, None, 6000),
    "monastery_altar":       ("monastery_altar.png", False, None, 6000),
    "monastery_pew":         ("monastery_pew.png", False, None, 5000),
    "monastery_rubble":      ("monastery_rubble.png", False, None, 5000),
    "monastery_censer":      ("monastery_censer.png", False, None, 4000),
    "monastery_bell":        ("monastery_bell.png", False, None, 4000),
    "drowned_abbot":         ("drowned_abbot_body.png", True, 2.4, 30000),
    "weapon_abbot_censer":   ("drowned_abbot_censer.png", False, None, 6000),
}


def make_image(name):
    path = os.path.join(VARIANTS, name + ".png")
    if os.path.isfile(path):
        return name, "kept"
    prompt, aspect = IMAGES[name]
    try:
        meshy_client.make_image(prompt, path, aspect_ratio=aspect)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def edit(name, prompt):
    path = os.path.join(VARIANTS, name + ".png")
    if os.path.isfile(path):
        return name, "kept"
    try:
        meshy_client.edit_image(os.path.join(VARIANTS, ABBOT_PICK + ".png"), prompt, path)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def make_model(name, picture, is_apose, rig_height, faces):
    model = os.path.join(OUT, name + ".glb")
    try:
        if not os.path.isfile(model):
            meshy_client.make_model(os.path.join(VARIANTS, picture), model, "a-pose" if is_apose else None, faces)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def rig():
    sys.path.insert(0, HERE)
    import models_meshy
    model = os.path.join(OUT, "drowned_abbot.glb")
    rigged = os.path.join(OUT, "drowned_abbot_rigged.glb")
    if not os.path.isfile(rigged):
        meshy_client.rig_model(models_meshy.task_id_of(model), MODELS["drowned_abbot"][2], rigged)
    return "drowned_abbot", "ok"


def run(jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for name, result in pool.map(lambda job: job[0](*job[1:]), jobs):
            print(name, result, flush=True)


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "images"
    prefix = sys.argv[2] if len(sys.argv) > 2 else ""
    if stage == "images":
        run([(make_image, name) for name in IMAGES if name.startswith(prefix)])
    elif stage == "abbot_parts":
        run([(edit, "drowned_abbot_body", ABBOT_BODY), (edit, "drowned_abbot_censer", ABBOT_CENSER)])
    elif stage == "censer_no_flame":
        path = os.path.join(VARIANTS, "drowned_abbot_censer.png")
        if not os.path.isfile(path):
            meshy_client.edit_image(os.path.join(VARIANTS, "drowned_abbot_censer_flame.png"), CENSER_NO_FLAME, path)
    elif stage == "models":
        run([(make_model, name) + job for name, job in MODELS.items() if name.startswith(prefix)])
    elif stage == "rig":
        print(*rig())
    print(meshy_client.balance())


if __name__ == "__main__":
    main()
