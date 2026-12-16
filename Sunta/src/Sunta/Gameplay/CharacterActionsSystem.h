#pragma once

#include <glm/glm.hpp>

#include <string>

namespace Sunta
{

class EntityManager;

// Starts, plays and ends the rolls and attacks of every entity with a CharacterActionsComponent
class CharacterActionsSystem
{
public:
	// Call once per frame AFTER the Character Controller (it reads the held direction) and BEFORE physics (it sets the speed)
	// 'canUseMouse' is false while the mouse belongs to the editor, so clicking a window doesn't swing the sword
	// 'deltaTime' is the game's frame time (an attack turns towards its target during its wind-up)
	static void Update(EntityManager& entityManager, bool canUseMouse, float deltaTime);

	// Started by the Health: the character staggers (interrupting what it does), or dies and never acts again
	// 'isHeavyBlow': the hit came from a heavy attack or a leap (the heavy hit reaction plays, when there is one)
	static void PlayHitReaction(EntityManager& entityManager, unsigned int entityID, bool isHeavyBlow = false);

	// Thrown back 'meters' along the ground away along 'direction' (see knockbackAnimation). False when it can't be (dead,
	// in a special move)
	// (keepsFacing: it is carried on the way it faces and blends in as usual, not turned to face the blow - a mount
	// balking under its deflected rider: turned to the blow, the horse flipped 180 degrees in one frame)
	static bool PlayKnockback(EntityManager& entityManager, unsigned int entityID, const glm::vec3& direction, float meters,
		bool mayKnockDown = false, bool keepsFacing = false);
	// Drinking from a flask or using any item: the animation plays once on the upper body, the character walks slowly.
	// False when the character is busy (attacking, rolling, staggering) or has no such animation
	static bool UseItem(EntityManager& entityManager, unsigned int entityID, const std::string& animationName);

	// Casting a spell (see SpellCasterComponent): the animation plays once on the whole body, the character turns after
	// its target until 'releaseAt' of it. False when the character is busy, out of stamina or has no such animation.
	// 'isForced': whatever the character does now is cut short and no stamina is needed (a staged moment of a script)
	static bool Cast(EntityManager& entityManager, unsigned int entityID, const std::string& animationName, float releaseAt,
		bool isForced = false);

	static void PlayDeath(EntityManager& entityManager, unsigned int entityID);

	// Started by a hit: taken on the shield (the character stays behind it), or the attacker's own attack was parried
	// (a long stagger, the next hit it takes is a riposte)
	static void PlayBlockImpact(EntityManager& entityManager, unsigned int entityID);
	static void PlayParried(EntityManager& entityManager, unsigned int entityID);

	// Plays any animation of the character once (a roar, a taunt), interrupting what it does. It can't be cut short and
	// hits don't stagger it. False when the character has no such animation (or is dead)
	static bool PlaySpecial(EntityManager& entityManager, unsigned int entityID, const std::string& animationName);

	// A light attack with this animation (its Attack Move, if any, gives the hit window): a swing from the saddle,
	// a scripted blow. 'fromBone': it plays on the body from that bone up only (the legs keep what they do); empty =
	// the whole body. Only a character free to act, with the stamina for it. False otherwise
	static bool Attack(EntityManager& entityManager, unsigned int entityID, const std::string& animationName,
		const std::string& fromBone = "");
	// The next blow of a chain (a weapon skill, a change of weapon form swung as a blow): it cuts the attack playing now
	// short once that one may be cut (its Attack Move's 'cancelFrom'), with no stamina of its own. False before that
	// moment, when the character isn't attacking on its whole body, or has no such animation
	static bool ChainAttack(EntityManager& entityManager, unsigned int entityID, const std::string& animationName);

	// The character's model was swapped (a new Animator): what it is doing starts again on the new body, so an action
	// played once ends with its animation instead of waiting forever for one the new Animator never plays
	static void RestartAction(EntityManager& entityManager, unsigned int entityID);

	// Started by a bonfire: the character kneels (moving, rolling and attacking do nothing) until StandUp,
	// which plays the animation of getting up (or just ends the rest when there is none)
	static void PlayRest(EntityManager& entityManager, unsigned int entityID);
	static void StandUp(EntityManager& entityManager, unsigned int entityID);

	// Back to no action at all (a character brought back to life): walking and its animations take over again
	static void Reset(EntityManager& entityManager, unsigned int entityID);

	// Adds Character Actions and picks the animations by their names when the Model is already loaded
	static void AddWithRequiredComponents(EntityManager& entityManager, unsigned int entityID);

	// Call when the game starts: explains in the log why a character would not roll or attack
	static void ReportProblemsBeforePlay(EntityManager& entityManager);
};

}
