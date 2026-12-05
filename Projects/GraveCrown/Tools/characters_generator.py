"""
Generates the characters of Grave Crown from their rigged Meshy models (Tools/Blender/Generated/GraveCrown), with their
weapons and Mixamo animations retargeted onto them - the same machinery as Scrap Souls' enemies (enemies_generator.py)

Run from the repository root:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/characters_generator.py -- --out Projects/GraveCrown/res/Models/Characters
    (--only grave_king, --preview <folder>, --hands <folder> for close-ups of the fists)
    then: python Projects/GraveCrown/Tools/glow_maps.py   (the glowing parts of the textures)

Where they come from: the A-pose concepts in Tools/Blender/Concepts/ThirdGame/Variants (picked by the user), Meshy Image
to 3D and Rigging (all in Tools/Blender/Generated/meshy_log.json). Mixamo animation packs are downloaded by hand into
Tools/Blender/Mixamo (not in the repository: their license allows only the characters with the motion baked in)
"""

import dataclasses
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Tools", "Blender"))
sys.path.insert(0, BLENDER)

import enemies_generator  # noqa: E402
import finish_character  # noqa: E402
from enemies_generator import Enemy, Weapon, TWO_HANDED, ONE_HANDED  # noqa: E402
import motion_retarget  # noqa: E402
import root_motion  # noqa: E402
from motion_retarget import MotionClip  # noqa: E402

# The models of this game live in their own folder
enemies_generator.ENEMIES_FOLDER = os.path.join(BLENDER, "Generated", "GraveCrown")
# The blows, rolls and dodges carry the character by root motion (root_motion.py: <name>_root.json beside each model)
root_motion.ENABLED = True

GREAT_SWORD = "Mixamo/GreatSword/great sword "

# The dead king: Mixamo's Auto-Rigger rigged him (2026-11-27; Meshy's rig twisted his shoulders and wrists in every
# blow), and every clip is Mixamo's own for that skeleton - the Great Sword Pack's moves, a roll and a dodge, the bonfire
# and the flask - exported for it (Tools/Blender/Mixamo/GraveKing/, not in the repository). A block is the great sword
# held across (no shield: the posture takes the blows), the parry a short beat of it


def king(name, first_frame=None, last_frame=None, **settings):
    """A clip Mixamo exported for the king's own skeleton"""
    return MotionClip("Mixamo/GraveKing/{}.fbx".format(name), first_frame, last_frame, rig=motion_retarget.MIXAMO_NATIVE, **settings)


KING = {
    "Idle":           king("GS_Idle"),
    "Walk":           king("GS_Walk"),
    "Run":            king("GS_Run"),
    "Walk_Back":      king("GS_Walk_Back"),
    "Strafe_Left":    king("GS_Strafe_Left"),
    "Strafe_Right":   king("GS_Strafe_Right"),
    # Only blows that never whirl round (the pack's power slash, combo, high spin and jump attack turn the body 360-730
    # degrees: taken out by clip_finish.unspin, the arms swung through motions nobody made and the user found every
    # blow "strange"). The light combo opens with the first two cuts of one two-handed combo (blade speed peaks at
    # its frames ~18 and ~40), each its own clip
    # (an independent review: the combo's cuts, cut out of one long combo, ended with both arms over the head and
    # the trunk turned 90 degrees away - each now a whole cut of the great sword pack that ends back in guard, facing
    # the enemy: the diagonal cut from above, then the level sweep; moveset_lab: no blade in the body, the left fist
    # on the grip)
    # (the user, 2026-12-04: the heavy chop reads well, every light cut "very strange" - slash (4) hid its cut and
    # ended with the blade behind the shoulder, "attack" never cut in front of him: the light combo is made like the
    # heavy, short clean cuts in front of him from guard back to guard - the diagonal cut down across the body, then
    # the chop, quicker than the heavy's)
    # (the user, 2026-12-04 evening: attacking with the left button "he starts to levitate a little" - slash.fbx opens
    # with a hop, a knee high and both feet off the ground: the stable outward cut, a diagonal cut from guard with the
    # feet planted; no blow lifts the hips above the stance any more: hips_rise_limit)
    "Attack_Light_1": king("new/StableOutward", speed=1.15, hips_rise_limit=0.03),
    "Attack_Light_2": king("GS_Downward_Slash", speed=1.3, hips_rise_limit=0.03),
    # (the combo's third cut swings his shoulders round ~240 degrees, the pack's GS_Hilt is a pommel jab, not a
    # cut: the low sweeping cut, quicker than the heavy follow-up that also uses it)
    "Attack_Light_3": king("GS_Low_Slash", speed=1.1, hips_rise_limit=0.03),
    # (the fourth review: the power slash "ends raised, a pose, not an impact" - the heavy and the riposte chop down
    # into the ground in front of him)
    "Attack_Heavy":   king("GS_Downward_Slash", speed=0.8, hips_rise_limit=0.03),
    # (the third review, 2026-12-04: "slash (3)" is the very motion Mixamo exported as GS_Low_Slash - the light combo's
    # third cut again: the pack's raised cut down across the body; the running blow a leap into a chop, not the heavy)
    # (the heavy follow-up a wide level swing with the feet planted, not slash.fbx's hop; the running blow - Shift with
    # the left button, which "doesn't fit at all", the user, 2026-12-04: a leap with the sword over the head - a lunging
    # thrust carried by the run)
    "Attack_Heavy_2": king("new/HeavySwing", speed=1.0, hips_rise_limit=0.03),
    "Attack_Running": king("new/ThrustSlash", speed=1.15, hips_rise_limit=0.03),
    # (the fourth review: the riposte was the heavy chop again - a thrust through the staggered foe, the left hand
    # off the grip as it drives the blade in)
    "Riposte":        king("new/ThrustSlash"),
    "Roll":           king("Roll", 4, 36, speed=1.1),
    # (the review of the moves in a fight, 2026-12-04: 2.2 s and 4 m, standing still a while before and after a
    # skipping hop - its push-off and landing only, quicker)
    "Backstep":       king("Dodge_Back", 12, 62, speed=1.6),
    # The guard is his own stance with the blade brought across the front of the chest (the pack's block crouched
    # deep and side-on with the blade over the head: in the game he turned his back to the enemy, and the parry,
    # the first frames of raising that guard, showed nothing - the user found both "very strange", 2026-12-02): the
    # block holds it, a blow taken on it knocks the trunk back, the parry snaps the blade across and back
    "Block":          king("GS_Idle", 0, 30),
    "Block_Impact":   king("GS_Idle", 0, 20),
    "Parry":          king("GS_Idle", 0, 12),
    "Hit":            king("GS_Unblocked_Impact"),
    "Parried":        king("GS_Head_Impact", speed=0.6),
    "Death":          king("Death_Forward"),
    "Rest":           king("Campfire", 50, 110, speed=1.2),
    "Stand_Up":       king("Campfire", 188, 238, speed=1.3),
    "Drink":          king("Drinking", 60, 180, speed=1.6),
    "Taunt":          king("GS_Power_Up"),
    # In the saddle (Mesh2Motion's riding clips, CC0; baked by bake_mount_clips.py): the sword in the right fist, the
    # left hand on the reins
    "Ride_Idle":      MotionClip("Mesh2Motion/human/Mount_Idle.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Idle"),
    "Ride_Walk":      MotionClip("Mesh2Motion/human/Mount_Walk.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Walk"),
    "Ride_Gallop":    MotionClip("Mesh2Motion/human/Mount_Gallop.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Gallop"),
}
RIDING = ("Ride_Idle", "Ride_Walk", "Ride_Gallop")

# The Chain Warden, the gods' hand at the edge of the plains: the horned black knight (the rider's model, on foot), half a
# head taller than the king, with the boss's great sword cuts; he guards (Sekiro) and answers with a great spinning blow
WARDEN = dict(TWO_HANDED)
WARDEN.update({
    # (an independent review, 2026-12-02: his block turned side-on with bowed legs, his hit was a still crouch - the
    # pack's "impact" barely moves -, his light cuts and heavy were one and the same slash, the second light cut a squat
    # held to the end: the steady high guard, a real flinch, and four different cuts)
    # (the third review, 2026-12-04: the pack's guard stood side-on, the blade level over the horns, and a blow on it
    # showed nothing: his own stance with the blade across the chest, knocked back by a blow)
    "Block":          dataclasses.replace(TWO_HANDED["Idle"], first_frame=0, last_frame=30),
    "Block_Impact":   dataclasses.replace(TWO_HANDED["Idle"], first_frame=0, last_frame=20),
    "Hit":            MotionClip(GREAT_SWORD + "impact (2).fbx", speed=1.15),
    # (1.8 s, a long walk on after the cut - the second review in a fight: quicker)
    "Attack_Light_1": MotionClip(GREAT_SWORD + "slash (4).fbx", speed=1.3),
    "Attack_Light_3": MotionClip(GREAT_SWORD + "slash (3).fbx", speed=0.9),
    "Attack_Heavy_2": MotionClip(GREAT_SWORD + "high spin attack.fbx", speed=0.9),
    "Taunt":          MotionClip(GREAT_SWORD + "power up.fbx"),
    "Attack_Light_2": MotionClip(GREAT_SWORD + "attack.fbx"),
    # (the pack's "slash (2)" whirls him round 363 degrees: a heavy chop that stays facing the player)
    "Attack_Heavy":   MotionClip(GREAT_SWORD + "slash.fbx", speed=0.7),
})

# The obsidian golem (an optional giant on the plains): Mixamo's mutant moves - a heavy breathing idle, a lumbering walk,
# punches, a swipe, a jump that crashes down (his perilous blow), a roar, a fall
MUTANT = "Mixamo/Brawl/Mutant "
GOLEM = {
    "Idle":           MotionClip(MUTANT + "Breathing Idle.fbx"),
    "Walk":           MotionClip(MUTANT + "Walking.fbx"),
    "Run":            MotionClip(MUTANT + "Run.fbx"),
    "Walk_Back":      MotionClip(MUTANT + "Walking.fbx"),
    "Strafe_Left":    MotionClip(MUTANT + "Walking.fbx"),
    "Strafe_Right":   MotionClip(MUTANT + "Walking.fbx"),
    "Attack_Light_1": MotionClip(MUTANT + "Punch.fbx"),
    "Attack_Light_2": MotionClip(MUTANT + "Swiping.fbx"),
    "Attack_Heavy":   MotionClip(MUTANT + "Jump Attack.fbx"),
    "Taunt":          MotionClip(MUTANT + "Roaring.fbx"),
    # (the great sword pack's "impact" is a still crouch: its flinch)
    "Hit":            MotionClip(GREAT_SWORD + "impact (2).fbx"),
    "Parried":        MotionClip(GREAT_SWORD + "impact (3).fbx", speed=0.6),
    "Death":          MotionClip(MUTANT + "Dying.fbx"),
}

# The enemies' own moves (2026-11-27; before they had the Scrap Souls knight's and cultist's): Mixamo clips exported on
# the king's rig (Tools/Blender/Mixamo/GraveEnemies/), retargeted like his
def grave_enemy(name, first_frame=None, last_frame=None, **settings):
    return MotionClip("Mixamo/GraveEnemies/{}.fbx".format(name), first_frame, last_frame, rig=motion_retarget.MIXAMO_NATIVE, **settings)


# The hollow knight: a dead man still walking in his armor - the zombie's shamble, idle sway and stumbles (Mixamo's
# Scary Zombie Pack), his blows wild swipes of the sword and a one-handed combo; the knight's block and parry stay
def sword_motion(name, first_frame=None, last_frame=None, **settings):
    """A one-handed sword clip of Mesh2Motion's human base set (CC0, made facing ahead for games)"""
    return MotionClip(enemies_generator.QUATERNIUS_BASE, first_frame, last_frame, rig=motion_retarget.QUATERNIUS,
                      action=name, **settings)


HOLLOW = dict(ONE_HANDED)
HOLLOW.update({
    # (it walks, runs and steps aside as the knight does: the zombie pack's limp hunched it over and raised the sword
    # halfway through a step - the user found the first enemies "walk strangely", 2026-12-02; the great sword pack's
    # steps aside face ahead, "strafe" goes left, "strafe (2)" right)
    "Strafe_Left":    MotionClip(GREAT_SWORD + "strafe.fbx"),
    "Strafe_Right":   MotionClip(GREAT_SWORD + "strafe (2).fbx"),
    # Its fighting is Mesh2Motion's one-handed sword set (2026-12-04): the user still found the enemy knights' moves
    # "badly broken" - the third review: the knight pack's stance stood side-on (every blow, hit and stagger turned
    # in from it, the sword held out sideways at the hip), the guard crouched with the sword level over the head, a
    # blow on it showed nothing. These stand facing the foe: the guard stance, two cuts of a combo, a lunging thrust,
    # the block
    "Idle":           sword_motion("Idle_Sword"),
    # (each cut is a clip of 11-13 frames ending with the blade raised, its recovery another: played on after it -
    # the fourth review saw the knight freeze in a lunge with the sword cocked behind its head)
    "Attack_Light_1": sword_motion("Sword_Regular_A"),
    # (the review in a fight: the recovery hopped, knee pulled up, the hips 0.28 m over the stance - kept down)
    "Recover_1":      sword_motion("Sword_Regular_A_Rec", hips_rise_limit=0.0),
    "Attack_Light_2": sword_motion("Sword_Regular_B"),
    "Recover_2":      sword_motion("Sword_Regular_B_Rec", hips_rise_limit=0.0),
    # (the set's third cut spins the body round: the sword-and-shield pack's lunging overhead cut, the review's "OK")
    "Attack_Light_3": MotionClip("Mixamo/ProSwordShield/sword and shield attack (4).fbx"),
    "Attack_Heavy":   sword_motion("Sword_Attack", speed=0.85),
    # (the guard is up over its frames 6-18: the block holds that, slowly; the parry raises it quickly and is eased
    # back into the stance)
    "Block":          sword_motion("Sword_Block", 8, 18, speed=0.5),
    "Block_Impact":   sword_motion("Sword_Block", 8, 18),
    "Parry":          sword_motion("Sword_Block", 0, 14, speed=1.4),
    # (the review in a fight: the zombie pack's hit lasted 2 s, turned the body side-on with the arms flung wide and
    # held it - a short flinch facing the blow; the long stumble stays for a broken guard)
    "Hit":            sword_motion("Hit_Chest"),
    "Parried":        grave_enemy("HK_Stumble", speed=0.8),
    "Death":          grave_enemy("HK_Death"),
    "Taunt":          grave_enemy("HK_Scream"),
})

# The gods' cultist: a sweep of the hand and an upward sweep for its blows, the slam into the ground, a spell thrown
# forward
# Walking, standing, taking a hit and falling for the casters (Mesh2Motion's human base set, CC0): the magic pack's
# walks, runs and idle stand side-on like a fencer (an independent review, 2026-12-02: "side-on to the enemy, the
# staff through the face"; turned, they would step across the way they move), and its death somersaults backwards
def base_motion(name, **settings):
    return MotionClip(enemies_generator.QUATERNIUS_BASE, rig=motion_retarget.QUATERNIUS, action=name, **settings)


CASTER_MOVES = {
    "Idle":           base_motion("Idle_A"),
    "Walk":           base_motion("Walk_Formal"),
    "Run":            base_motion("Jog"),
    # (the third review: the casters backed away and stepped right side-on - the formal walk played backwards, the
    # step left mirrored - and the base set's hits barely move, its knock-back falls and rolls: the magic pack's large
    # flinch, turned to face ahead)
    "Walk_Back":      base_motion("Walk_Formal"),
    "Hit":            MotionClip(enemies_generator.MAGIC + "Standing React Large From Front.fbx"),
    "Death":          base_motion("Death_D"),
    "Attack_Light_3": MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Attack 05.fbx"),
}
COURT_CASTER = dict(enemies_generator.CULTIST)
COURT_CASTER.update(CASTER_MOVES)

# The court knights standing guard along the crypt's hall (the user, 2026-12-04: they "stand strangely" - the sword
# set's guard stance is a wide hunched crouch, for a fight): standing calmly upright, the sword lowered in the hand
COURT_KNIGHT = dict(HOLLOW)
COURT_KNIGHT["Stand_Guard"] = base_motion("Idle_A")

GODS_CULTIST = dict(enemies_generator.CULTIST)
GODS_CULTIST.update({
    "Idle":           grave_enemy("GC_Idle"),
    "Walk":           grave_enemy("GC_Walk"),
    "Run":            grave_enemy("GC_Run"),
    # (its own steps aside walked side-on: the magic pack's step left, as the lich's, mirrored for the right)
    # (the review in a fight: the sweep took 2.2 s with a deep squat - quicker)
    "Attack_Light_1": grave_enemy("GC_Sweep", speed=1.6),
    "Attack_Light_2": grave_enemy("GC_Upward", speed=1.4),
    "Attack_Light_3": grave_enemy("GC_Sweep", speed=1.2),
    # (an independent review, 2026-12-02: its slam folded it onto one knee, head down - "a death, not an attack" - and
    # its spell was a copy of the staff sweep: the magic pack's arms raised and brought down into a lunge, and both
    # hands thrown forward)
    # (the review in a fight: a 1.5 s crouch before it, 3.1 s in all - quicker)
    "Attack_Heavy":   MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Area Attack 02.fbx", speed=1.4),
    "Cast_Spell":     MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Attack 03.fbx"),
    "Parried":        grave_enemy("GC_Hit_Large", speed=0.8),
})
GODS_CULTIST.update(CASTER_MOVES)

# Where the fist holds the great sword's model (a part of its length from the pommel's end; measured on
# weapon_greatsword_upright.glb: the pommel's knob 0-0.057, the grip 0.057-0.24, the guard 0.245-0.3). Before 0.1: the
# right fist low on the grip and the left one on the knob, the sword held by its end. Two hands: the right fist under
# the guard, the left one a fist lower, both on the grip's middle; one hand: the fist on the grip's middle
TWO_HAND_GRIP = 0.18
ONE_HAND_GRIP = 0.15

CHARACTERS = [
    Enemy("player.glb", "GraveKing", "grave_king", 2.05, KING,
          Weapon("weapon_greatsword_upright.glb", "grave_greatsword", 1.75, TWO_HAND_GRIP),
          is_left_fist=True, is_two_handed=True, brightness=0.9, one_hand_actions=RIDING, cape=True, skirt=True, cloth_bones=True,
          mixamo_skin="Mixamo/GraveKing/King_Skin_Idle.fbx"),

    # The hollow knight of the gods: a long sword of the same forge as the king's (the great sword's model, shorter)
    Enemy("enemy_knight_rigged.glb", "HollowKnight", "hollow_knight", 1.95, HOLLOW,
          Weapon("weapon_greatsword_upright.glb", "hollow_knight_sword", 1.15, ONE_HAND_GRIP), brightness=1.5),
    # The masked cultist of the gods: a staff upright in the left hand (Scrap Souls' ash cultist staff), spells from the right
    Enemy("enemy_cultist_b_rigged.glb", "GodsCultist", "gods_cultist", 1.85, GODS_CULTIST,
          Weapon("../Enemies/cultist_staff.glb", "gods_cultist_staff", 1.85, 0.42), is_staff_in_left=True, brightness=1.7),
    # The court in the crypt (they stand by the throne; the lich reads the books found in the world aloud): the magic
    # pack's calm idle; the lich keeps a staff in its left hand, the butler's staff is never shown (its hands rest)
    Enemy("court_lich_rigged.glb", "CourtLich", "court_lich", 1.95, COURT_CASTER,
          Weapon("../Enemies/cultist_staff.glb", "court_lich_staff", 1.9, 0.42), is_staff_in_left=True, brightness=1.6),
    Enemy("court_butler_rigged.glb", "CourtButler", "court_butler", 1.85, COURT_CASTER,
          Weapon("../Enemies/cultist_staff.glb", "court_butler_cane", 1.0, 0.5), is_staff_in_left=True, brightness=1.5),
    Enemy("enemy_rider_rigged.glb", "ChainWarden", "chain_warden", 2.55, WARDEN,
          Weapon("weapon_greatsword_upright.glb", "chain_warden_blade", 2.0, TWO_HAND_GRIP), is_left_fist=True, is_two_handed=True),
    # (no weapon: a sliver in the fist stands for it - the scene hangs only a hitbox on the hand)
    Enemy("enemy_golem_rigged.glb", "ObsidianGolem", "obsidian_golem", 3.3, GOLEM,
          Weapon("weapon_greatsword_upright.glb", "golem_fist", 0.2, 0.5), brightness=1.0),
    # A knight of the dead king's court, violet flame in the helm: fights at his side when called
    Enemy("court_knight_rigged.glb", "CourtKnight", "court_knight", 1.95, COURT_KNIGHT,
          Weapon("weapon_greatsword_upright.glb", "court_knight_sword", 1.2, ONE_HAND_GRIP), brightness=1.5),
    # (made here, it is found before the older Models/Enemies/CourtKnight: the hollow knight's moves - the review
    # found the old one standing turned 90 degrees from its walk, and a parry that never moved)
]


# Every Meshy rig of this game: its head end lies a centimeter from the head (the head tipped forward in every clip),
# and some spines start just above the hips - straightened before the animations go on
# (an independent review, 2026-12-02: the cultist, the lich and the hollow knight stood, walked and took hits side-on -
# Mixamo's fighting stances - facing their foe with a shoulder and snapping round into every blow)
# (not the guard: the block, the blow taken on it and the parry follow one another and must stand alike)
SIDE_ON = ("Idle", "Walk", "Walk_Back", "Run", "Strafe_Left", "Strafe_Right", "Hit", "Parried", "Backstep")
GUARD = ("Block", "Block_Impact", "Parry")
CASTER_BLOWS = ("Attack_Light_1", "Attack_Light_2", "Attack_Light_3", "Attack_Heavy", "Cast_Spell", "Hit")
for _character in CHARACTERS:
    if _character.name in ("gods_cultist", "court_lich", "court_butler"):
        _character.turn_ahead = SIDE_ON
        # (the third review: the magic pack's blows start and end side-on - every spell snapped round from the Idle)
        _character.reverse = ("Walk_Back",)
        _character.mirror = {"Strafe_Right": "Strafe_Left"}
        _character.face_ahead = CASTER_BLOWS
        # (the fourth review: the magic pack's blows start and end in its fencer's stance, the Idle stands square)
        _character.settle = {name: (0.2, 0.25) for name in CASTER_BLOWS + ("Parried",)}
        # (its third blow strikes at once: eased in only briefly, not to damp the strike)
        _character.settle["Attack_Light_3"] = (0.05, 0.25)
    if _character.name in ("hollow_knight", "court_knight"):
        # (the fourth review: the lunging third cut stood side-on throughout)
        _character.turn_ahead = SIDE_ON + ("Attack_Light_3",)
        _character.append = {"Attack_Light_1": "Recover_1", "Attack_Light_2": "Recover_2"}
        # (the fourth review: the flinch and the stagger started with the sword held out sideways, off the stance)
        _character.settle = {"Attack_Light_1": (0.15, 0.2), "Attack_Light_2": (0.15, 0.2), "Attack_Light_3": (0.2, 0.25),
                             "Parry": (0.0, 0.4), "Hit": (0.2, 0.25), "Parried": (0.15, 0.25)}
    if _character.name == "chain_warden":
        _character.across = GUARD
        _character.across_keys = {"Parry": [(0.0, 0.0), (0.3, 1.0), (0.65, 1.0), (1.0, 0.0)]}
for _character in CHARACTERS:
    # (the second review: the warden's cuts and the golem's punch and swipe turned their backs to the player mid-blow;
    # the warden's great spinning blow is meant to spin)
    if _character.name == "chain_warden":
        _character.unspin = ("Attack_Light_1", "Attack_Light_2", "Attack_Light_3", "Attack_Heavy")
        _character.recoil = {"Block_Impact": (-24.0, 0.1, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0)))}
        # (the fourth review: the great spinning blow ended turned away - it still spins, eased back into his guard;
        # easing its start damped the spin's strike)
        _character.settle = {"Attack_Heavy_2": (0.0, 0.3)}
    if _character.name in ("hollow_knight", "court_knight"):
        # (Mesh2Motion's cuts turn the body with the swing and back: each starts and ends facing the foe)
        _character.face_ahead = ("Attack_Light_1", "Attack_Light_2", "Attack_Heavy")
        _character.recoil = {"Block_Impact": (-32.0, 0.12, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0)))}
        # (the user, 2026-12-04 evening: the knights have capes of their own, swung with the legs as if part of the
        # body - they hang on bones the engine swings, as the king's: build_scene's spring bones)
        _character.cape = True
        _character.cloth_bones = True
    if _character.name == "court_knight":
        # (the user: the knights of the crypt "stand so unnaturally" - an honour guard: the sword planted point down
        # before him, the fist on its grip, as the king kneels at the grave shrine)
        _character.across = ("Stand_Guard",)
        # (blade (0, 0.2, -1) came out 30 degrees forward, the point off the floor: aimed a little back it stands upright)
        _character.across_settings = {"Stand_Guard": dict(ahead=0.3, aside=0.0, rise=-0.35, blade=(0.0, -0.3, -1.0))}
    if _character.name == "obsidian_golem":
        _character.unspin = ("Attack_Light_1", "Attack_Light_2")
        # (the third review: its walk back was the walk forward - the mutant pack has no other: played backwards)
        _character.reverse = ("Walk_Back",)
        # (the fourth review: its flinch and stagger start upright, arms crossed, off its hunched stance)
        _character.settle = {"Hit": (0.2, 0.25), "Parried": (0.2, 0.25)}
for _character in CHARACTERS:
    _character.straight_spine = True
    # (brighter textures went pink and pale under the game's violet light and painted grade)
    _character.brightness = min(_character.brightness, 1.2)


# The king made again (2026-12-02): his model generated in parts (Meshy Smart Topology: the body, the cape, the
# tabard and the plates apart) and rigged by rig_parts.py on his Mixamo skeleton (the joints in the limbs' middle,
# the cape on three chains, the plates rigid, the weapon bone fitted into the fist), saved with its Idle as
# Generated/GraveCrown/grave_king_parts_rigged.glb. Every clip is finished by clip_finish.py: attacks retimed like
# Sekiro's (a kept wind-up, a short strike, a quick recovery), the weapon wrist bent at most 72 degrees, the blade kept
# out of the body (in every clip), the spins of the blows taken out, the left fist on the haft (sliding along it, the shoulder coming forward where the arm is short).
# The measures of every clip go into GraveKing/grave_king_clips.json
# (a quicker return to guard: an independent review found the recoveries "a slow, upright return to idle")
# (gentler than anim_polish's defaults: a long hit-stop froze the pose, a compressed strike jerked)
ATTACK_TIMING = {"wind_scale": 0.9, "strike_scale": 0.85, "hold": 1, "recovery_scale": 0.75}
# (the third review: the heavy's wind-up read twice over, its strike "held at mid-height" - a shorter wind-up, a faster
# strike, and the trunk bending into it: lean; the block "a plank held sideways" - now across the front of the chest)
HEAVY_TIMING = {"Attack_Heavy": {"wind_scale": 0.75, "strike_scale": 0.7, "hold": 2}}
KING_FINISHED = finish_character.FinishedCharacter(
    model="Tools/Blender/Generated/GraveCrown/grave_king_parts_rigged.glb",
    folder="GraveKing", name="grave_king", clips=KING,
    weapon="Projects/GraveCrown/res/Models/Characters/GraveKing/grave_greatsword.gltf",
    # (not the combo: retiming finds one strike, and the combo has three)
    polished={name: dict(ATTACK_TIMING, **HEAVY_TIMING.get(name, {})) for name in KING if name.startswith("Attack") or name == "Riposte"},
    one_hand=RIDING + ("Drink", "Death", "Riposte", "Attack_Running"), in_guard=("Roll", "Backstep"), brightness=0.9,
    # (bone heat gave the left fist other weights than the right one: it tore at the fingers in every clip)
    mirror_hand="_R",
    # (the fists side by side on the grip: a hand's width apart, as a long sword is held)
    spacing=0.10,
    # (no clip whirls round any more: nothing is unspun; the weapon wrist only kept from its worst bends)
    wrist_most=115.0,
    # (the combo's cuts turn him 75 and 160 degrees: each cut starts and ends facing the enemy, the swing between stays)
    # (the diagonal cut's wind-up turns his back to the enemy: it starts and ends facing ahead)
    face_ahead=("Attack_Light_1", "Attack_Light_3", "Attack_Heavy_2", "Attack_Running"),
    # (and its turn held within ~75 degrees in the middle: no whole turns to take out, the arms keep their swing)
    # (the fourth review: the dodge back turned him side-on mid-hop - held within ~55 degrees of ahead)
    unspin=("Attack_Light_1", "Attack_Light_3", "Attack_Heavy_2", "Attack_Running", "Backstep"),
    # (the third review: rising from the grave shrine ended with the sword in one fist across his hips - eased into
    # his guard over the last 40%)
    # (the fourth review: the light cuts ended cocked, the blade level behind his shoulder, and snapped into guard -
    # their recoveries eased into it over the last 30%)
    settle={"Stand_Up": 0.5, "Attack_Light_1": 0.3, "Attack_Light_2": 0.3, "Attack_Light_3": 0.3},
    lean=("Attack_Heavy",),
    across=("Block", "Block_Impact", "Parry", "Rest", "Stand_Up"),
    # (the fourth review: kneeling at the grave shrine the blade lay across his knees, through the thigh - planted
    # point down before him, both fists on the grip; rising, he pulls it up out of the ground into his own motion)
    # (the user, 2026-12-04 evening: blocking "twists his hand strangely" - the blade across towards the left shoulder
    # turned the wrist round: the blade nearly upright before his face, the grip lower, as the stance already holds it)
    across_settings={"Block": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Block_Impact": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Parry": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Rest": dict(ahead=0.32, aside=0.0, rise=-0.22, blade=(0.0, 0.25, -1.0)),
                     "Stand_Up": dict(ahead=0.32, aside=0.0, rise=-0.22, blade=(0.0, 0.25, -1.0))},
    # (the fourth review: the parry held the block's pose for half the clip - a snap across and back)
    across_keys={"Parry": [(0.0, 0.0), (0.25, 1.0), (0.4, 1.0), (0.75, 0.0), (1.0, 0.0)],
                 # (the user: rising, the sword arm swung oddly - the clip's one-handed sweep of the blade through
                 # the legs: the grip stays planted until he is half up, then eases straight into his guard)
                 # (the user, 2026-12-04 evening: at the end of rising "the sword changes position quickly" - eased
                 # into his guard over 60% of the rise, not the last quarter)
                 "Stand_Up": [(0.0, 1.0), (0.3, 1.0), (0.9, 0.0), (1.0, 0.0)]},
    recoil={"Block_Impact": (-16.0, 0.07, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0))),
            "Parry": (6.0, 0.04, ((0.0, 0.0), (0.25, 1.0), (0.4, 1.0), (0.75, 0.0), (1.0, 0.0)))})


def main():
    arguments = enemies_generator.parse_arguments()
    for character in CHARACTERS:
        if not arguments.only or arguments.only == character.name:
            if character.name == KING_FINISHED.name:
                # the sword exported again with its grip where the fist holds it (before, only the body was made
                # again, and the sword kept the grip it was first exported with: held just above the pommel)
                enemies_generator.clear_scene()
                enemies_generator.load_weapon(character.right_hand, os.path.join(os.path.abspath(arguments.out), KING_FINISHED.folder),
                                              KING_FINISHED.brightness)
                enemies_generator.clear_scene()
                finish_character.make(KING_FINISHED, os.path.abspath(arguments.out))
                continue
            enemies_generator.make_enemy(character, arguments)
    print("GRAVE_CROWN_CHARACTERS_DONE")


if __name__ == "__main__":
    main()
