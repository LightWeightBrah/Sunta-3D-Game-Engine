#pragma once

#include <string>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// One shape of a weapon that changes (a sword that splits into a whip, a cane that becomes a blade): which weapon
// entity is shown, and the attacks the character swings with it. An empty animation keeps the one the Character
// Actions had when the game started (the first form usually leaves them all empty)
struct WeaponForm
{
	std::string displayName;
	// A line or two about it, shown on the weapon page of the inventory once it is unlocked
	std::string description;
	// The child entity (a weapon with a Model, a Hitbox and maybe a Weapon Trail) shown in this form; the weapons of
	// the other forms are hidden and can't hurt
	std::string weaponEntity;
	std::string lightAttack1Animation;
	std::string lightAttack2Animation;
	std::string lightAttack3Animation;
	std::string heavyAttackAnimation;
	std::string heavyAttack2Animation;
	std::string runningAttackAnimation;
	std::string dodgeAttackAnimation;
	// Changing into this form plays this animation (a blow of its own, with an Attack Move for its hit window);
	// empty: the component's 'transformAnimation'
	std::string transformAnimation;
	// The item (its id in the Inventory) that unlocks this form; empty: from the start
	std::string unlockItem;
};

// A special move of a form (the sword skills of Sword Art Online, the weapon arts of Elden Ring): a chain of blows
// played with one press, each its own animation (with its own Attack Move: damage, hit window), the blade's trail
// burning in 'trailColor' meanwhile. It costs wrath (see WrathComponent) and/or stamina
struct WeaponSkill
{
	std::string displayName;
	// A line or two about it, shown on the weapon page of the inventory once it is unlocked
	std::string description;
	// The form it belongs to (an index into 'forms')
	int form = 0;
	// The blows, in order: each starts as the one before may be cut short (its Attack Move's 'cancelFrom')
	std::vector<std::string> animations;
	float wrathCost   = 30.0f;
	float staminaCost = 0.0f;
	glm::vec3 trailColor     = glm::vec3(1.0f, 0.7f, 0.3f);
	float     trailIntensity = 2.0f;
	float     trailLifetime  = 0.25f;
	// The item that unlocks it; empty: from the start
	std::string unlockItem;
};

// A weapon with several forms and special moves, all optional for a game
//
// How to use it: Add Component > Weapon Forms on the player (with Character Actions; Wrath for the skills' cost,
// Inventory for the unlocks). Fill 'forms' and 'skills' in the scene file. In play: T changes to the next unlocked
// form (the transform is a blow: pressed during an attack it comes as the next blow of the combo), Z uses the skill of
// the current form (the first unlocked one; a script may pick another). A script reads this.weaponForms.current
struct WeaponFormsComponent
{
	std::vector<WeaponForm>  forms;
	std::vector<WeaponSkill> skills;

	// The animation of a change of form when the form has none, and the moment of it (0..1) the weapon swaps
	std::string transformAnimation;
	float       transformSwitchAt = 0.45f;

	// What the HUD says when a skill is used without the wrath for it (empty: nothing), and when something unlocks
	std::string notEnoughText = "Not enough wrath";
	std::string unlockedFormText  = "New weapon form";
	std::string unlockedSkillText = "New skill";
	// The weapon page of the inventory: its title (empty: no page), what it calls a form and a skill, and what stands
	// for the name and the words of something not unlocked yet
	std::string pageTitle   = "WEAPON";
	std::string formLabel   = "Form";
	std::string skillLabel  = "Skill";
	std::string lockedName  = "???";
	std::string lockedText  = "Not yet unlocked.";
	// A Particle Emitter of the scene burst at the weapon as the form changes (empty: none)
	std::string transformEffect;

	// ========== Filled while the game plays, not saved with the scene ==========

	int currentForm = 0;
	// The skill chosen for Z in each form, by form (-1 or missing: the first unlocked one of the form). A skill just
	// unlocked is chosen for its form; the weapon page of the inventory chooses another (Enter)
	std::vector<int> chosenSkills;

	// The transform playing now (the attack number of its blow), the form it goes to, and whether it swapped already
	bool         isTransforming      = false;
	unsigned int transformAttack     = 0;
	int          transformTo         = 0;
	// A key pressed while the character couldn't act yet: tried again every frame for this long (seconds)
	float        transformPending    = 0.0f;
	float        skillPending        = 0.0f;

	// The skill playing now: which, which of its blows, the attack number of that blow
	int          activeSkill      = -1;
	int          activeSkillBlow  = 0;
	unsigned int skillAttack      = 0;

	// The attacks of the Character Actions as they were when the game started (the forms with empty names keep these)
	bool          hasBaseAttacks = false;
	WeaponForm    baseAttacks;

	// What was unlocked already (so a new unlock is told once)
	std::vector<bool> formsKnown;
	std::vector<bool> skillsKnown;

	// The trail of the weapon as it was before a skill lit it
	unsigned int litTrailEntity = 0;
	bool         hasLitTrail    = false;
	glm::vec3    savedTrailColor     = glm::vec3(1.0f);
	float        savedTrailIntensity = 1.0f;
	float        savedTrailLifetime  = 0.16f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<WeaponFormsComponent>("Weapon Forms", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(WeaponFormsComponent, transformAnimation, PropertyDataType::String),
				ADD_PROPERTY_RANGED(WeaponFormsComponent, transformSwitchAt, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(WeaponFormsComponent, notEnoughText, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, unlockedFormText, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, unlockedSkillText, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, transformEffect, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, pageTitle, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, formLabel, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, skillLabel, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, lockedName, PropertyDataType::String),
				ADD_PROPERTY(WeaponFormsComponent, lockedText, PropertyDataType::String)
			});
	}
};

}
