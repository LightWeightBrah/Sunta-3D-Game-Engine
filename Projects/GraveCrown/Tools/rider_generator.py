"""
Generates the undead rider of the plains (QA 2026-12-14: "no rider on a skeleton horse"): a gaunt lancer of the gods'
church in rusted plate, a tattered hood over his helm crowned with broken iron thorns, a long glaive. He rides the
skeleton horse (beasts_generator.py) and fights on foot when thrown from it.

Kept apart from characters_generator.py (other work edits it at the same time) but made by the very same machinery:
characters_generator is imported for its moves (the great sword pack, the saddle clips of the king) and the rider goes
through enemies_generator.make_enemy like every enemy there. When the two meet, his Enemy(...) below moves into
characters_generator.CHARACTERS as it is.

    blender --background --factory-startup --python Projects/GraveCrown/Tools/rider_generator.py -- --out Projects/GraveCrown/res/Models/Characters
    (--preview <folder>, --preview-actions Idle,Ride_Gallop,..., --hands <folder>)

Where it comes from (Tools/Blender/Generated/meshy_log.json): Concepts/ThirdGame/Variants/undead_rider_v1.png (Meshy
Text to Image), undead_rider_body.png (the same knight in an A-pose, hands empty) -> Image to 3D -> Rigging
(Generated/GraveCrown/undead_rider.glb, undead_rider_rigged.glb); undead_rider_glaive.png -> weapon_rider_glaive.glb
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import characters_generator  # noqa: E402  (sets up the GraveCrown folders, the knights' cloth bones, root motion)
from characters_generator import KING, RIDING, WARDEN  # noqa: E402
import enemies_generator  # noqa: E402
from enemies_generator import Enemy, Weapon  # noqa: E402

# On foot: the Chain Warden's two-handed great sword moves (no polearm clips are in the project's free packs; a glaive
# held in both hands swings through them as a great blade does). In the saddle: the king's riding clips (Mesh2Motion,
# CC0), the glaive in the right fist, the left hand on the reins. Not yet his cuts from the saddle: the king's are keyed
# by keyed_moves.saddle_cut, which needs the king's own skeleton (its Spine_Low; this Meshy rig has Spine02) - until it
# learns this rig the rider has no Ride_Attack_L/R
SADDLE = tuple(name for name in RIDING if not name.startswith("Ride_Attack"))
RIDER = dict(WARDEN)
RIDER.update({name: KING[name] for name in SADDLE})

# The glaive (weapon_rider_glaive.glb, made upright, the blade at the top): 2.3 m end to end; the right fist a little
# under the middle of the shaft (the left one closes a fist below it in the two-handed moves)
GLAIVE_LENGTH = 2.3
GLAIVE_GRIP = 0.42

UNDEAD_RIDER = Enemy("undead_rider_rigged.glb", "UndeadRider", "undead_rider", 1.95, RIDER,
                     Weapon("weapon_rider_glaive.glb", "undead_rider_glaive", GLAIVE_LENGTH, GLAIVE_GRIP),
                     is_left_fist=True, is_two_handed=True, one_hand_actions=SADDLE,
                     brightness=1.35)


def main():
    arguments = enemies_generator.parse_arguments()
    enemies_generator.make_enemy(UNDEAD_RIDER, arguments)
    print("UNDEAD_RIDER_DONE")


if __name__ == "__main__":
    main()
