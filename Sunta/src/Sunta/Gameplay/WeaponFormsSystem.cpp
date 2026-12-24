#include "Core/SuntaPreCompiled.h"
#include "WeaponFormsSystem.h"

#include "CharacterActionsSystem.h"
#include "EntityName.h"
#include "HUDSystem.h"
#include "MountSystem.h"
#include "PickupSystem.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Effects/ParticleSystem.h"

namespace Sunta
{

namespace
{

constexpr int TransformKey = SUNTA_KEY_T;
constexpr int SkillKey     = SUNTA_KEY_Z;

// A key pressed while the character is still busy is kept this long (it starts as soon as the character may act)
constexpr float PendingSeconds = 0.6f;
constexpr int   TransformBurst = 40;

bool IsUnlocked(EntityManager& entityManager, unsigned int entityID, const std::string& item)
{
	return item.empty() || PickupSystem::CountItem(entityManager, entityID, item) > 0;
}

bool FormUnlocked(EntityManager& entityManager, unsigned int entityID, const WeaponFormsComponent& weapon, int form)
{
	return form >= 0 && form < (int)weapon.forms.size() && IsUnlocked(entityManager, entityID, weapon.forms[form].unlockItem);
}

bool SkillUnlocked(EntityManager& entityManager, unsigned int entityID, const WeaponFormsComponent& weapon, int skill)
{
	return skill >= 0 && skill < (int)weapon.skills.size() && !weapon.skills[skill].animations.empty()
	    && IsUnlocked(entityManager, entityID, weapon.skills[skill].unlockItem)
	    && FormUnlocked(entityManager, entityID, weapon, weapon.skills[skill].form);
}

const std::string& Pick(const std::string& formName, const std::string& baseName)
{
	return formName.empty() ? baseName : formName;
}

void ApplyForm(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon, int form)
{
	if (form < 0 || form >= (int)weapon.forms.size())
		return;
	weapon.currentForm = form;
	const WeaponForm& next = weapon.forms[form];
	const WeaponForm& base = weapon.baseAttacks;

	if (CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID))
	{
		actions->lightAttack1Animation  = Pick(next.lightAttack1Animation,  base.lightAttack1Animation);
		actions->lightAttack2Animation  = Pick(next.lightAttack2Animation,  base.lightAttack2Animation);
		actions->lightAttack3Animation  = Pick(next.lightAttack3Animation,  base.lightAttack3Animation);
		actions->heavyAttackAnimation   = Pick(next.heavyAttackAnimation,   base.heavyAttackAnimation);
		actions->heavyAttack2Animation  = Pick(next.heavyAttack2Animation,  base.heavyAttack2Animation);
		actions->runningAttackAnimation = Pick(next.runningAttackAnimation, base.runningAttackAnimation);
		actions->dodgeAttackAnimation   = Pick(next.dodgeAttackAnimation,   base.dodgeAttackAnimation);
		actions->lightAttackStep = 0;
		actions->heavyAttackStep = 0;
	}

	// Only the weapon of this form is seen and hurts (two forms may share one weapon entity)
	for (const WeaponForm& each : weapon.forms)
	{
		unsigned int weaponID = 0;
		if (each.weaponEntity.empty() || !TryFindEntityByName(entityManager, each.weaponEntity, weaponID))
			continue;
		const bool isShown = each.weaponEntity == next.weaponEntity;
		if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(weaponID))
			model->isVisible = isShown;
		if (HitboxComponent* hitbox = entityManager.GetComponent<HitboxComponent>(weaponID))
			hitbox->isEnabled = isShown;
		if (WeaponTrailComponent* trail = entityManager.GetComponent<WeaponTrailComponent>(weaponID); trail && !isShown)
			trail->samples.clear();
	}
}

int NextUnlockedForm(EntityManager& entityManager, unsigned int entityID, const WeaponFormsComponent& weapon)
{
	const int count = (int)weapon.forms.size();
	for (int step = 1; step < count; step++)
	{
		const int form = (weapon.currentForm + step) % count;
		if (FormUnlocked(entityManager, entityID, weapon, form))
			return form;
	}
	return -1;
}

int ChooseSkill(EntityManager& entityManager, unsigned int entityID, const WeaponFormsComponent& weapon)
{
	const int chosen = weapon.currentForm >= 0 && weapon.currentForm < (int)weapon.chosenSkills.size() ? weapon.chosenSkills[weapon.currentForm] : -1;
	if (SkillUnlocked(entityManager, entityID, weapon, chosen) && weapon.skills[chosen].form == weapon.currentForm)
		return chosen;
	for (int skill = 0; skill < (int)weapon.skills.size(); skill++)
		if (weapon.skills[skill].form == weapon.currentForm && SkillUnlocked(entityManager, entityID, weapon, skill))
			return skill;
	return -1;
}

// The blow starts now: from nothing, or as the next of the attack playing (once that one may be cut short)
bool StartBlow(EntityManager& entityManager, unsigned int entityID, const std::string& animation)
{
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID);
	if (!actions || animation.empty())
		return false;
	if (!actions->IsBusy())
		return CharacterActionsSystem::Attack(entityManager, entityID, animation);
	return CharacterActionsSystem::ChainAttack(entityManager, entityID, animation);
}

WeaponTrailComponent* FindTrail(EntityManager& entityManager, const WeaponFormsComponent& weapon, unsigned int& outWeaponID)
{
	if (weapon.currentForm < 0 || weapon.currentForm >= (int)weapon.forms.size())
		return nullptr;
	if (!TryFindEntityByName(entityManager, weapon.forms[weapon.currentForm].weaponEntity, outWeaponID))
		return nullptr;
	return entityManager.GetComponent<WeaponTrailComponent>(outWeaponID);
}

void LightTrail(EntityManager& entityManager, WeaponFormsComponent& weapon, const WeaponSkill& skill)
{
	unsigned int weaponID = 0;
	WeaponTrailComponent* trail = FindTrail(entityManager, weapon, weaponID);
	if (!trail)
		return;
	if (!weapon.hasLitTrail)
	{
		weapon.savedTrailColor     = trail->color;
		weapon.savedTrailIntensity = trail->intensity;
		weapon.savedTrailLifetime  = trail->lifetimeSeconds;
	}
	weapon.hasLitTrail    = true;
	weapon.litTrailEntity = weaponID;
	trail->color           = skill.trailColor;
	trail->intensity       = skill.trailIntensity;
	trail->lifetimeSeconds = skill.trailLifetime;
}

void DimTrail(EntityManager& entityManager, WeaponFormsComponent& weapon)
{
	if (!weapon.hasLitTrail)
		return;
	if (WeaponTrailComponent* trail = entityManager.GetComponent<WeaponTrailComponent>(weapon.litTrailEntity))
	{
		trail->color           = weapon.savedTrailColor;
		trail->intensity       = weapon.savedTrailIntensity;
		trail->lifetimeSeconds = weapon.savedTrailLifetime;
	}
	weapon.hasLitTrail = false;
}

// Pays for the skill: wrath (nothing while the wrath burns) and stamina. False, and nothing paid, when short of either
bool PayForSkill(EntityManager& entityManager, unsigned int entityID, const WeaponSkill& skill)
{
	WrathComponent* wrath = entityManager.GetComponent<WrathComponent>(entityID);
	const bool isFree   = wrath && wrath->IsActive();
	const float wrathCost = isFree ? 0.0f : skill.wrathCost;
	if (wrathCost > 0.0f && (!wrath || wrath->currentWrath < wrathCost))
		return false;
	StaminaComponent* stamina = entityManager.GetComponent<StaminaComponent>(entityID);
	if (skill.staminaCost > 0.0f && stamina && stamina->currentStamina < skill.staminaCost)
		return false;

	if (wrath && wrathCost > 0.0f)
		wrath->currentWrath -= wrathCost;
	if (stamina && skill.staminaCost > 0.0f)
		stamina->currentStamina -= skill.staminaCost;
	return true;
}

bool TryStartTransform(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon)
{
	const int target = NextUnlockedForm(entityManager, entityID, weapon);
	if (target < 0 || weapon.isTransforming || weapon.activeSkill >= 0)
		return false;

	const std::string& animation = Pick(weapon.forms[target].transformAnimation, weapon.transformAnimation);
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID);
	if (!actions)
		return false;
	// No animation for it: the weapon changes in the hand at once, when the character is free
	if (animation.empty())
	{
		if (actions->IsBusy())
			return false;
		ApplyForm(entityManager, entityID, weapon, target);
		return true;
	}
	if (!StartBlow(entityManager, entityID, animation))
		return false;
	weapon.isTransforming  = true;
	weapon.transformTo     = target;
	weapon.transformAttack = actions->attackNumber;
	SUNTA_ENGINE_LOG_INFO("Weapon Forms: {0} changes to '{1}'", GetEntityName(entityManager, entityID), weapon.forms[target].displayName);
	return true;
}

bool TryStartSkill(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon, int skill, bool tellWhy)
{
	if (skill < 0)
		skill = ChooseSkill(entityManager, entityID, weapon);
	if (!SkillUnlocked(entityManager, entityID, weapon, skill) || weapon.skills[skill].form != weapon.currentForm
	    || weapon.isTransforming || weapon.activeSkill >= 0)
		return false;

	const WeaponSkill& chosen = weapon.skills[skill];
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID);
	if (!actions)
		return false;
	// (the price is checked before the blow, paid only once it really starts)
	WrathComponent* wrath = entityManager.GetComponent<WrathComponent>(entityID);
	const bool canPay = (wrath && wrath->IsActive()) || chosen.wrathCost <= 0.0f || (wrath && wrath->currentWrath >= chosen.wrathCost);
	if (!canPay)
	{
		if (tellWhy && !weapon.notEnoughText.empty())
			HUDSystem::ShowHint(entityManager, weapon.notEnoughText);
		return false;
	}
	if (!StartBlow(entityManager, entityID, chosen.animations.front()))
		return false;
	PayForSkill(entityManager, entityID, chosen);

	weapon.activeSkill     = skill;
	weapon.activeSkillBlow = 0;
	weapon.skillAttack     = actions->attackNumber;
	LightTrail(entityManager, weapon, chosen);
	SUNTA_ENGINE_LOG_INFO("Weapon Forms: {0} uses '{1}'", GetEntityName(entityManager, entityID), chosen.displayName);
	return true;
}

void UpdateTransform(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon)
{
	if (!weapon.isTransforming)
		return;
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID);
	// Cut short (a hit, a roll) before the weapon swapped: it stays as it was
	if (!actions || !actions->IsAttacking() || actions->attackNumber != weapon.transformAttack)
	{
		weapon.isTransforming = false;
		return;
	}
	if (actions->actionProgress < weapon.transformSwitchAt)
		return;

	ApplyForm(entityManager, entityID, weapon, weapon.transformTo);
	weapon.isTransforming = false;
	unsigned int weaponID = 0;
	if (!weapon.transformEffect.empty() && TryFindEntityByName(entityManager, weapon.forms[weapon.currentForm].weaponEntity, weaponID))
		if (const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(weaponID))
			ParticleSystem::BurstAt(entityManager, weapon.transformEffect, glm::vec3(world->matrix[3]), TransformBurst);
}

void UpdateSkill(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon)
{
	if (weapon.activeSkill < 0)
		return;
	CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID);
	const WeaponSkill& skill = weapon.skills[weapon.activeSkill];
	if (!actions || !actions->IsAttacking() || actions->attackNumber != weapon.skillAttack)
	{
		weapon.activeSkill = -1;
		DimTrail(entityManager, weapon);
		return;
	}
	const int next = weapon.activeSkillBlow + 1;
	if (next >= (int)skill.animations.size())
		return;
	// The chain goes on by itself: a light attack pressed meanwhile doesn't break it
	actions->queuedAction = CharacterAction::None;
	if (CharacterActionsSystem::ChainAttack(entityManager, entityID, skill.animations[next]))
	{
		weapon.activeSkillBlow = next;
		weapon.skillAttack     = actions->attackNumber;
	}
}

// A form or a skill whose item was just picked up: told once
void TellUnlocks(EntityManager& entityManager, unsigned int entityID, WeaponFormsComponent& weapon)
{
	weapon.formsKnown.resize(weapon.forms.size(), false);
	weapon.skillsKnown.resize(weapon.skills.size(), false);
	for (int form = 0; form < (int)weapon.forms.size(); form++)
	{
		const bool isUnlocked = FormUnlocked(entityManager, entityID, weapon, form);
		if (isUnlocked && !weapon.formsKnown[form] && !weapon.unlockedFormText.empty())
			HUDSystem::ShowNotification(entityManager, weapon.unlockedFormText + ": " + weapon.forms[form].displayName);
		weapon.formsKnown[form] = isUnlocked;
	}
	for (int skill = 0; skill < (int)weapon.skills.size(); skill++)
	{
		const bool isUnlocked = SkillUnlocked(entityManager, entityID, weapon, skill);
		if (isUnlocked && !weapon.skillsKnown[skill])
		{
			// (the new one is ready under Z at once)
			const int form = weapon.skills[skill].form;
			if (form >= 0 && form < (int)weapon.forms.size())
			{
				weapon.chosenSkills.resize(weapon.forms.size(), -1);
				weapon.chosenSkills[form] = skill;
			}
			if (!weapon.unlockedSkillText.empty())
				HUDSystem::ShowNotification(entityManager, weapon.unlockedSkillText + ": " + weapon.skills[skill].displayName);
		}
		weapon.skillsKnown[skill] = isUnlocked;
	}
}

bool CanUseKeys(EntityManager& entityManager, unsigned int entityID)
{
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(entityID);
	return controller && controller->isPlayerControlled && !controller->isHeldByCutscene && !MountSystem::IsRiding(entityManager, entityID);
}

}

void WeaponFormsSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (WeaponFormsComponent& weapon : entityManager.GetAllComponents<WeaponFormsComponent>())
	{
		const unsigned int entityID = entityManager.GetEntityIDForComponent(weapon);
		if (const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID); actions && !weapon.hasBaseAttacks)
		{
			weapon.baseAttacks.lightAttack1Animation  = actions->lightAttack1Animation;
			weapon.baseAttacks.lightAttack2Animation  = actions->lightAttack2Animation;
			weapon.baseAttacks.lightAttack3Animation  = actions->lightAttack3Animation;
			weapon.baseAttacks.heavyAttackAnimation   = actions->heavyAttackAnimation;
			weapon.baseAttacks.heavyAttack2Animation  = actions->heavyAttack2Animation;
			weapon.baseAttacks.runningAttackAnimation = actions->runningAttackAnimation;
			weapon.baseAttacks.dodgeAttackAnimation   = actions->dodgeAttackAnimation;
			weapon.hasBaseAttacks = true;
		}
		DimTrail(entityManager, weapon);
		weapon.isTransforming   = false;
		weapon.activeSkill      = -1;
		weapon.transformPending = 0.0f;
		weapon.skillPending     = 0.0f;
		ApplyForm(entityManager, entityID, weapon, 0);
		// (what is unlocked when the game starts is not news)
		weapon.formsKnown.assign(weapon.forms.size(), false);
		weapon.skillsKnown.assign(weapon.skills.size(), false);
		weapon.chosenSkills.assign(weapon.forms.size(), -1);
		for (int form = 0; form < (int)weapon.forms.size(); form++)
			weapon.formsKnown[form] = FormUnlocked(entityManager, entityID, weapon, form);
		for (int skill = 0; skill < (int)weapon.skills.size(); skill++)
			weapon.skillsKnown[skill] = SkillUnlocked(entityManager, entityID, weapon, skill);
	}
}

void WeaponFormsSystem::Update(EntityManager& entityManager, float deltaTime)
{
	for (WeaponFormsComponent& weapon : entityManager.GetAllComponents<WeaponFormsComponent>())
	{
		const unsigned int entityID = entityManager.GetEntityIDForComponent(weapon);
		if (weapon.forms.empty())
			continue;

		TellUnlocks(entityManager, entityID, weapon);
		UpdateTransform(entityManager, entityID, weapon);
		UpdateSkill(entityManager, entityID, weapon);

		if (CanUseKeys(entityManager, entityID))
		{
			if (InputBindings::IsKeyDown(TransformKey))
				weapon.transformPending = PendingSeconds;
			if (InputBindings::IsKeyDown(SkillKey))
			{
				// (said at once, not after the wait: a press with too little wrath is never kept)
				if (TryStartSkill(entityManager, entityID, weapon, -1, true))
					weapon.skillPending = 0.0f;
				else
					weapon.skillPending = PendingSeconds;
			}
		}

		if (weapon.transformPending > 0.0f)
		{
			weapon.transformPending -= deltaTime;
			if (TryStartTransform(entityManager, entityID, weapon))
				weapon.transformPending = 0.0f;
		}
		if (weapon.skillPending > 0.0f)
		{
			weapon.skillPending -= deltaTime;
			if (TryStartSkill(entityManager, entityID, weapon, -1, false))
				weapon.skillPending = 0.0f;
		}
	}
}

bool WeaponFormsSystem::Transform(EntityManager& entityManager, unsigned int entityID)
{
	WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	return weapon && TryStartTransform(entityManager, entityID, *weapon);
}

bool WeaponFormsSystem::UseSkill(EntityManager& entityManager, unsigned int entityID, int skill)
{
	WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	return weapon && TryStartSkill(entityManager, entityID, *weapon, skill, false);
}

bool WeaponFormsSystem::IsFormUnlocked(EntityManager& entityManager, unsigned int entityID, int form)
{
	const WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	return weapon && FormUnlocked(entityManager, entityID, *weapon, form);
}

bool WeaponFormsSystem::ChooseSkill(EntityManager& entityManager, unsigned int entityID, int skill)
{
	WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	if (!weapon || !SkillUnlocked(entityManager, entityID, *weapon, skill))
		return false;
	weapon->chosenSkills.resize(weapon->forms.size(), -1);
	const int form = weapon->skills[skill].form;
	if (form < 0 || form >= (int)weapon->forms.size())
		return false;
	weapon->chosenSkills[form] = skill;
	return true;
}

int WeaponFormsSystem::ChosenSkill(EntityManager& entityManager, unsigned int entityID, int form)
{
	WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	if (!weapon || form < 0 || form >= (int)weapon->forms.size())
		return -1;
	const int saved = form < (int)weapon->chosenSkills.size() ? weapon->chosenSkills[form] : -1;
	if (SkillUnlocked(entityManager, entityID, *weapon, saved) && weapon->skills[saved].form == form)
		return saved;
	for (int skill = 0; skill < (int)weapon->skills.size(); skill++)
		if (weapon->skills[skill].form == form && SkillUnlocked(entityManager, entityID, *weapon, skill))
			return skill;
	return -1;
}

bool WeaponFormsSystem::IsSkillUnlocked(EntityManager& entityManager, unsigned int entityID, int skill)
{
	const WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(entityID);
	return weapon && SkillUnlocked(entityManager, entityID, *weapon, skill);
}

}
