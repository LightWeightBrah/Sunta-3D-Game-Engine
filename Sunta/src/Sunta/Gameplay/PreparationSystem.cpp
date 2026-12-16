#include "Core/SuntaPreCompiled.h"
#include "PreparationSystem.h"

#include <cmath>
#include <glm/glm.hpp>

#include "BossComponent.h"
#include "BreakableComponent.h"
#include "CharacterControllerSystem.h"
#include "CutsceneSystem.h"
#include "EnemyHealthBarComponent.h"
#include "HealthComponent.h"
#include "HUDSystem.h"
#include "PickupSystem.h"
#include "PreparationComponent.h"
#include "WrathComponent.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"

namespace Sunta
{

namespace
{

// The share of the Breakables with this name that lie broken (0 when there is none)
float BrokenShare(EntityManager& entityManager, const std::string& name)
{
	int count  = 0;
	int broken = 0;
	for (BreakableComponent& breakable : entityManager.GetAllComponents<BreakableComponent>())
	{
		const TagComponent* tag = entityManager.GetComponent<TagComponent>(entityManager.GetEntityIDForComponent(breakable));
		if (!tag || tag->name != name)
			continue;
		++count;
		if (breakable.isBroken)
			++broken;
	}
	return count > 0 ? (float)broken / (float)count : 0.0f;
}

float StepProgress(EntityManager& entityManager, unsigned int playerID, const PreparationStep& step)
{
	float progress = 1.0f;
	bool  hasCondition = false;
	if (!step.itemId.empty())
	{
		hasCondition = true;
		if (playerID == 0 || PickupSystem::CountItem(entityManager, playerID, step.itemId) <= 0)
			progress = 0.0f;
	}
	if (!step.brokenEntity.empty())
	{
		hasCondition = true;
		progress = glm::min(progress, BrokenShare(entityManager, step.brokenEntity));
	}
	return hasCondition ? progress : 0.0f;
}

// The fight has begun: the boss loses part of its health, the player's wrath fills a part
void GiveBonus(EntityManager& entityManager, unsigned int bossID, unsigned int playerID, const PreparationComponent& preparation)
{
	if (preparation.readiness <= 0.0f)
		return;

	if (HealthComponent* health = entityManager.GetComponent<HealthComponent>(bossID); health && !health->isDead)
		health->currentHealth = glm::min(health->currentHealth, health->maxHealth * (1.0f - preparation.healthCutAtFull * preparation.readiness));

	if (WrathComponent* wrath = playerID ? entityManager.GetComponent<WrathComponent>(playerID) : nullptr)
		wrath->currentWrath = glm::max(wrath->currentWrath, wrath->maxWrath * preparation.wrathAtFull * preparation.readiness);

	if (!preparation.startNote.empty())
		HUDSystem::ShowNote(entityManager, PreparationSystem::Fill(preparation.startNote, "percent", (int)std::round(preparation.readiness * 100.0f)));
}

}

void PreparationSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (PreparationComponent& preparation : entityManager.GetAllComponents<PreparationComponent>())
	{
		preparation.readiness  = 0.0f;
		preparation.hasApplied = false;
		for (PreparationStep& step : preparation.steps)
			step.progress = 0.0f;
	}
}

void PreparationSystem::Update(EntityManager& entityManager)
{
	unsigned int playerID = 0;
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		playerID = 0;
	const bool isCutscene = CutsceneSystem::IsPlaying(entityManager);

	for (PreparationComponent& preparation : entityManager.GetAllComponents<PreparationComponent>())
	{
		const unsigned int bossID = entityManager.GetEntityIDForComponent(preparation);

		float weights = 0.0f;
		float done    = 0.0f;
		for (PreparationStep& step : preparation.steps)
		{
			step.progress = StepProgress(entityManager, playerID, step);
			weights += glm::max(step.weight, 0.0f);
			done    += glm::max(step.weight, 0.0f) * step.progress;
		}
		preparation.readiness = weights > 0.0f ? glm::clamp(done / weights, 0.0f, 1.0f) : 0.0f;

		// The bonus once per attempt: when the boss is awake and its cutscene is over (not under the letterbox)
		const BossComponent* boss = entityManager.GetComponent<BossComponent>(bossID);
		if (!boss || !boss->isAwake)
			preparation.hasApplied = false;
		else if (!preparation.hasApplied && !isCutscene)
		{
			preparation.hasApplied = true;
			GiveBonus(entityManager, bossID, playerID, preparation);
		}
	}
}

std::string PreparationSystem::NameOf(EntityManager& entityManager, const PreparationComponent& preparation)
{
	if (!preparation.displayName.empty())
		return preparation.displayName;
	const unsigned int bossID = entityManager.GetEntityIDForComponent(preparation);
	if (const EnemyHealthBarComponent* bar = entityManager.GetComponent<EnemyHealthBarComponent>(bossID); bar && !bar->displayName.empty())
		return bar->displayName;
	const TagComponent* tag = entityManager.GetComponent<TagComponent>(bossID);
	return tag ? tag->name : std::string();
}

bool PreparationSystem::IsBossDefeated(EntityManager& entityManager, const PreparationComponent& preparation)
{
	const unsigned int bossID = entityManager.GetEntityIDForComponent(preparation);
	const BossComponent* boss = entityManager.GetComponent<BossComponent>(bossID);
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(bossID);
	return (boss && boss->isDefeated) || (health && health->isDead);
}

std::string PreparationSystem::Fill(std::string text, const std::string& key, int value)
{
	const std::string token = "{" + key + "}";
	for (size_t at = text.find(token); at != std::string::npos; at = text.find(token, at))
	{
		const std::string number = std::to_string(value);
		text.replace(at, token.size(), number);
		at += number.size();
	}
	return text;
}

}
