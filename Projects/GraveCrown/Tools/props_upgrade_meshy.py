"""
The Meshy jobs of the props-and-landmarks pass (2026-12-14): concept pictures (Meshy Text to Image) of colossal
landmarks for the ash plains' horizon, set dressing for the crypt, the throne room, the road and the arena, and
replacements of the weakest camp props (the tents and the church's standards); then their 3D models (Image to 3D,
PBR textures)

    python Projects/GraveCrown/Tools/props_upgrade_meshy.py images [prefix]   # every concept picture not made yet
    python Projects/GraveCrown/Tools/props_upgrade_meshy.py redo <name>      # a picture made again (the old one kept as _old)
    python Projects/GraveCrown/Tools/props_upgrade_meshy.py models [prefix]   # every 3D model not made yet

The pictures land in Tools/Blender/Concepts/ThirdGame/Variants/props_*.png, the models in
Tools/Blender/Generated/GraveCrown/props_*.glb, every task in Tools/Blender/Generated/meshy_log.json (meshy_client
writes it). The key is read from MESHY_API_KEY only. Then:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/props_upgrade_generator.py -- --out Projects/GraveCrown/res/Models/Props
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

# The look shared with the monastery kit and the characters: painterly, muted, the gods' church's cold violet-grey
# stone, rusted iron, worn cloth; the violet spectral fire is the only saturated color
STYLE = ("dark fantasy, painterly realistic concept art, NOT anime, muted desaturated colors, stylised but grounded, "
         "game asset model reference, single object only, isolated, centered, whole object visible, plain flat light grey "
         "background, even soft lighting, no text, no people")
STONE = "cold violet-grey weathered limestone, worn and chipped, dark streaks of grime, patches of grey ash and dead lichen"
IRON = "black rusted iron"
CHAIN_SUN = "the gods' sigil: a sun bound by chains"
VIOLET = "faint violet spectral fire"

# name: (prompt, aspect ratio, faces of the model)
ITEMS = {
    # ===== Landmarks: colossal set pieces seen from far across the plains =====
    "props_lm_god_statue": (
        "A colossal ruined statue of a cruel god, kneeling on one knee on a cracked square stone plinth, its head bowed, "
        "a blank expressionless face under a hood, both great hands resting on the pommel of a huge stone sword driven "
        "point-down into the plinth, one arm broken off at the elbow and lying at its knee, a deep crack through its "
        "chest, the robes carved in heavy folds, huge rusted iron chains wrapped around its shoulders and staked into the "
        "plinth, " + STONE + ", a monument forty meters tall, three-quarter view. " + STYLE, "3:4", 16000),
    "props_lm_titan_ribs": (
        "The colossal skeleton of a fallen titan half buried in grey ash: a huge curved spine lying along the ground with "
        "a row of enormous arching ribs rising out of the ash like the vaults of a ruined cathedral, the bones "
        "cracked, bleached and grey-yellow, broken rusted iron chains and great iron shackles still clamped around some "
        "ribs, a few ribs snapped, the far end of the spine sinking into the ground, wider than tall, three-quarter "
        "view from above. " + STYLE, "16:9", 16000),
    "props_lm_titan_skull": (
        "The colossal skull of a fallen titan half buried in grey ash, lying on its side, horned like a ram with one "
        "horn broken, the lower jaw separate and sunken in the ash, the bone cracked, bleached grey-yellow and "
        "weathered, a huge rusted iron chain still locked through the eye socket and running down into the ground, "
        "three-quarter view. " + STYLE, "4:3", 12000),
    "props_lm_cathedral": (
        "A dark gothic cathedral fortress of the cruel gods' church on a jagged black rock crag, seen from afar: one "
        "enormous spire and several lesser spires, flying buttresses, a great rose window glowing with " + VIOLET + ", "
        "black slate roofs, part of the nave collapsed, the crag's cliff sides steep, the whole silhouette tall and "
        "menacing, a castle-like curtain wall at its foot, " + STONE + ", three-quarter view. " + STYLE, "3:4", 16000),
    "props_lm_chain_pillar": (
        "A gigantic chain anchor of the gods: a massive square stone obelisk pillar bound with thick rusted iron bands, "
        "carved with " + CHAIN_SUN + ", a colossal rusted iron chain with links as big as a man running from a huge "
        "iron ring at the top of the pillar, the chain's last few links lying slack on the ground beside it, cracked "
        "earth at its foot, " + STONE + ", tall and narrow, three-quarter view. " + STYLE, "9:16", 12000),
    "props_lm_aqueduct": (
        "A ruined ancient stone aqueduct section: three tall round arches on thick square piers in a row, the water "
        "channel on top broken, the end arch collapsed with a jagged edge and fallen blocks, dead ivy hanging, "
        + STONE + ", much wider than tall, flat cut ends, side three-quarter view. " + STYLE, "16:9", 12000),
    "props_lm_dead_tree": (
        "A huge ancient dead tree, black and grey bark, a thick gnarled twisted trunk and a wide crown of bare crooked "
        "branches clawing at the sky, massive roots gripping a rock, a few rusted iron chains and a hanging rusted iron "
        "gibbet cage on one branch, no leaves at all, three-quarter view. " + STYLE, "3:4", 12000),
    "props_wd_siege_engine": (
        "A wrecked burnt wooden siege trebuchet of a lost war lying broken in grey ash: the great throwing arm snapped "
        "and leaning, the frame charred black and split, one wheel broken off, rusted iron fittings and bolts, torn "
        "frayed ropes, a few arrows stuck in the wood, wider than tall, three-quarter view. " + STYLE, "4:3", 10000),
    "props_wd_spear_field": (
        "A patch of an old battlefield: a cluster of broken spears and pikes stuck in a low mound of grey ash at "
        "different angles, several dented rusted kite shields impaled on them and leaning against them, a rusted "
        "helmet on the ground, a torn faded crimson pennant on one pike, wider than tall, three-quarter view. "
        + STYLE, "4:3", 8000),
    # ===== The crypt =====
    "props_cr_kneeling_knight": (
        "A stone statue of a kneeling knight of a dead king's court: the knight kneels on one knee with his head bowed, "
        "both gauntleted hands resting on the pommel of a long sword planted point-down before him, a full plate armour "
        "and a hooded cloak carved in stone, on a low rectangular stone plinth, " + STONE + ", soot-stained, three-quarter "
        "view. " + STYLE, "3:4", 8000),
    "props_cr_ossuary_wall": (
        "A gothic crypt ossuary wall niche: a shallow pointed-arch recess in a dark stone wall section, filled with rows "
        "of stacked human skulls and long bones neatly packed, a few melted candle stubs on a stone ledge in front, "
        "cobwebs in the corners, " + STONE + ", flat cut left and right sides and a flat back, front view. " + STYLE,
        "1:1", 9000),
    "props_cr_candle_cluster": (
        "A large cluster of many tall and short melted white church candles on the floor, thick puddles and drips of "
        "old wax piled up into a mound, the flames small and glowing warm orange, a few candles knocked over, an old "
        "iron candle stand among them, standing on nothing: NO floor, NO base plate, NO wooden board, the wax mound is the "
        "bottom, round footprint, three-quarter view from above. " + STYLE, "1:1", 6000),
    "props_cr_hanging_chains": (
        "Several heavy rusted iron chains hanging straight down from one iron ring at the very top, of different "
        "lengths, with a meat hook and a broken shackle at the ends of two of them, front view, the chains straight "
        "and vertical, plain light grey background. " + STYLE, "9:16", 5000),
    # ===== The throne room =====
    "props_tr_tapestry": (
        "A long tattered royal tapestry hanging from a black iron rod: deep faded crimson woven cloth with a tarnished "
        "gold border, a dark crown above a skull embroidered in tarnished gold and dull violet thread in the middle, "
        "the bottom edge torn and frayed into ragged tails, moth-eaten holes, front view, flat. " + STYLE, "9:16", 4000),
    "props_tr_chandelier_fallen": (
        "A huge round black iron gothic chandelier fallen and crashed on a stone floor, its ring of spikes bent and "
        "tilted, broken candle cups, old wax spilled, a length of rusted chain coiled beside it, a few cracked floor "
        "stones under it, three-quarter view from above. " + STYLE, "4:3", 8000),
    "props_tr_chandelier": (
        "A huge round black iron gothic chandelier of a dead king's throne hall hanging from a short chain: two rings "
        "of iron spikes with many melted white candles, crowned with iron points like a crown, the flames glowing "
        "violet, cobwebs, front view from slightly below. " + STYLE, "1:1", 8000),
    # ===== The road =====
    "props_rd_wayside_shrine": (
        "A small roadside shrine of the cruel gods' church: a narrow stone pillar with a little pointed gothic roof, a "
        "niche holding a small worn stone idol of a hooded god, " + CHAIN_SUN + " carved above it, melted candle "
        "stubs and dried flower offerings at its foot, a rusted chain hanging from it, " + STONE + ", three-quarter "
        "view. " + STYLE, "9:16", 6000),
    "props_rd_cairn": (
        "A tall cairn of stacked rough grey stones on a roadside, a crooked wooden stake on top with a torn faded "
        "grey-violet rag tied to it and an old animal skull hung on it, a few loose stones at its foot, three-quarter "
        "view. " + STYLE, "3:4", 5000),
    # ===== The arena =====
    "props_ar_chained_statue": (
        "A tall stone statue of a robed faceless priest of the cruel gods on a square plinth, its arms raised holding "
        "up a heavy rusted iron chain above its head, a carved halo of a sun bound by chains behind its head, "
        + STONE + ", cracked, soot-stained, three-quarter view. " + STYLE, "9:16", 9000),
    # ===== Replacements: the camps =====
    "props_camp_tent": (
        "A worn canvas A-frame tent of a war camp of the cruel gods' church: two crooked wooden poles and a ridge pole, "
        "the patched off-white canvas stained with ash and mud, the gods' sigil a dark faded sun in a ring of chain "
        "painted on its side, the front flaps tied open showing a dark inside with a bedroll, the back closed, guy "
        "ropes and wooden pegs at the corners, the hem frayed and torn, longer than wide, three-quarter view from the "
        "front. " + STYLE, "4:3", 6000),
    "props_camp_standard": (
        "A war standard of the cruel gods' church: a tall rusted black iron pole with a crossbar near the top and a "
        "spiked finial, a long tattered off-white cloth banner hanging from the crossbar, the sigil of a dark faded sun "
        "in a ring of chain painted on it, the bottom torn into ragged tails, the pole set in a small heap of stones, "
        "tall and narrow, front view. " + STYLE, "9:16", 5000),
}


def make_image(name):
    path = os.path.join(VARIANTS, name + ".png")
    if os.path.isfile(path):
        return name, "kept"
    prompt, aspect, _ = ITEMS[name]
    try:
        meshy_client.make_image(prompt, path, aspect_ratio=aspect)
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def make_model(name):
    model = os.path.join(OUT, name + ".glb")
    try:
        if not os.path.isfile(model):
            meshy_client.make_model(os.path.join(VARIANTS, name + ".png"), model, None, ITEMS[name][2])
        return name, "ok"
    except Exception as error:
        return name, "FAILED " + str(error)[:300]


def run(jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for name, result in pool.map(lambda job: job[0](*job[1:]), jobs):
            print(name, result, flush=True)


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "images"
    prefix = sys.argv[2] if len(sys.argv) > 2 else ""
    if stage == "images":
        run([(make_image, name) for name in ITEMS if name.startswith(prefix)])
    elif stage == "redo":
        path = os.path.join(VARIANTS, prefix + ".png")
        if os.path.isfile(path):
            os.replace(path, os.path.join(VARIANTS, prefix + "_old.png"))
        print(*make_image(prefix))
    elif stage == "models":
        run([(make_model, name) for name in ITEMS if name.startswith(prefix)])
    print(meshy_client.balance())


if __name__ == "__main__":
    main()
