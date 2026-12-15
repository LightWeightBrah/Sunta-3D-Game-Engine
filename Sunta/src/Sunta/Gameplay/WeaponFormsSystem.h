#pragma once

namespace Sunta
{

class EntityManager;

// Weapons that change form and their special moves (see WeaponFormsComponent): T changes the form, Z uses a skill
class WeaponFormsSystem
{
public:
	// Call when the game starts: every weapon in its first form, the attacks of the Character Actions remembered
	static void PrepareForPlay(EntityManager& entityManager);

	// Call BEFORE the Character Actions: the next blow of a skill must start before a remembered light attack would
	static void Update(EntityManager& entityManager, float deltaTime);

	// A script: change to the next unlocked form / use a skill (-1: the current form's chosen one). False when it can't now
	static bool Transform(EntityManager& entityManager, unsigned int entityID);
	static bool UseSkill(EntityManager& entityManager, unsigned int entityID, int skill = -1);

	// Whether a form / a skill of the entity's Weapon Forms is unlocked (its item carried; a skill also needs its form)
	static bool IsFormUnlocked(EntityManager& entityManager, unsigned int entityID, int form);
	static bool IsSkillUnlocked(EntityManager& entityManager, unsigned int entityID, int skill);

	// The skill Z uses in its form: choose an unlocked one; which one a form uses now (-1: none)
	static bool ChooseSkill(EntityManager& entityManager, unsigned int entityID, int skill);
	static int  ChosenSkill(EntityManager& entityManager, unsigned int entityID, int form);
};

}
