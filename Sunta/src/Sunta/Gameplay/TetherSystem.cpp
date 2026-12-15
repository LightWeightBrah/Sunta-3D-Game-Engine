#include "Core/SuntaPreCompiled.h"
#include "TetherSystem.h"

#include <glm/gtc/quaternion.hpp>
#include <glm/gtx/quaternion.hpp>

#include "CharacterActionsSystem.h"
#include "CombatSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "LockOnSystem.h"
#include "MountSystem.h"
#include "StaminaSystem.h"
#include "TetherComponent.h"
#include "Core/InputManager.h"
#include "Core/KeyCodes.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Effects/ParticleSystem.h"
#include "Scene/EntityHierarchy.h"

namespace Sunta
{

namespace
{

using namespace GameplayMath;

constexpr int ThrowKey = SUNTA_KEY_C;
// An enemy ahead: within this angle of where the thrower faces (cosine of 60 degrees)
constexpr float AheadCosine = 0.5f;
// Where the chain leaves from when the hand bone can't be found: this high above the thrower's feet
constexpr float FallbackHandHeight = 1.3f;
// A pull ends this close to its stop distance (meters)
constexpr float ArrivedMargin = 0.1f;
// Particles burst where it hooks
constexpr int HookBurst = 40;

bool IsLivingEnemy(EntityManager& entityManager, unsigned int entityID)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(entityID);
	return entityManager.GetComponent<EnemyComponent>(entityID) && health && !health->isDead;
}

glm::vec3 GetFacing(const TransformComponent& transform)
{
	return GetHorizontalDirectionOrDefault(transform.rotationQuaternion * glm::vec3(0.0f, 0.0f, -1.0f));
}

float HorizontalDistance(const glm::vec3& a, const glm::vec3& b)
{
	return glm::length(KeepOnlyHorizontalPart(b - a));
}

// The locked-on enemy, otherwise the nearest one ahead within reach
bool TryChooseTarget(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether, unsigned int& outTargetID)
{
	const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	if (!thrower)
		return false;

	if (const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(throwerID); lockOn && lockOn->hasTarget)
	{
		const TransformComponent* target = entityManager.GetComponent<TransformComponent>(lockOn->targetEntityID);
		if (target && IsLivingEnemy(entityManager, lockOn->targetEntityID)
		    && HorizontalDistance(thrower->position, target->position) <= tether.reach)
		{
			outTargetID = lockOn->targetEntityID;
			return true;
		}
	}

	const glm::vec3 facing = GetFacing(*thrower);
	float nearest = tether.reach;
	bool  found   = false;
	for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
	{
		const unsigned int enemyID = entityManager.GetEntityIDForComponent(enemy);
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(enemyID);
		if (!transform || !IsLivingEnemy(entityManager, enemyID))
			continue;
		const glm::vec3 apart = KeepOnlyHorizontalPart(transform->position - thrower->position);
		const float distance = glm::length(apart);
		if (distance < 0.01f || distance > nearest || glm::dot(apart / distance, facing) < AheadCosine)
			continue;
		nearest     = distance;
		outTargetID = enemyID;
		found       = true;
	}
	return found;
}

bool CanThrow(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(throwerID);
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(throwerID);
	return tether.phase == TetherComponent::Phase::Idle && tether.cooldownLeft <= 0.0f && !(health && health->isDead)
	    && !(actions && actions->IsBusy()) && !MountSystem::IsRiding(entityManager, throwerID);
}

bool WantsToThrow(EntityManager& entityManager, unsigned int throwerID)
{
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(throwerID);
	return controller && controller->isPlayerControlled && !controller->isHeldByCutscene && InputManager::IsKeyDown(ThrowKey);
}

void Start(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, unsigned int targetID)
{
	tether.phase        = tether.releaseSeconds > 0.0f ? TetherComponent::Phase::Winding : TetherComponent::Phase::Flying;
	tether.targetID     = targetID;
	tether.isHoldingPull = false;
	tether.phaseSeconds = 0.0f;
	tether.cooldownLeft = tether.cooldownSeconds;

	const PhysicsBodyComponent* targetBody = entityManager.GetComponent<PhysicsBodyComponent>(targetID);
	tether.pullsThrower = !targetBody || targetBody->isKinematic || targetBody->mass >= tether.heavyMass;

	// The thrower turns to it at once (the throw goes where it looks)
	TransformComponent*       thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	const TransformComponent* target  = entityManager.GetComponent<TransformComponent>(targetID);
	if (thrower && target)
	{
		const glm::vec3 to = KeepOnlyHorizontalPart(target->position - thrower->position);
		if (glm::length(to) > 0.01f)
		{
			const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(throwerID);
			const float offset = controller ? controller->facingOffsetDegrees : 0.0f;
			thrower->rotation.y = glm::degrees(std::atan2(-to.x, -to.z)) + offset;
			thrower->rotationQuaternion = glm::quat(glm::radians(thrower->rotation));
			thrower->isDirty = true;
		}
	}

	if (!tether.throwAnimation.empty())
		CharacterActionsSystem::UseItem(entityManager, throwerID, tether.throwAnimation);
	SUNTA_ENGINE_LOG_INFO("Tether: '{0}' throws at '{1}'{2}", GetEntityName(entityManager, throwerID), GetEntityName(entityManager, targetID),
		tether.pullsThrower ? " (too heavy: pulled to it)" : "");
}

void Hook(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether)
{
	tether.phase        = TetherComponent::Phase::Pulling;
	tether.phaseSeconds = 0.0f;

	if (!tether.pullsThrower)
		CharacterActionsSystem::PlayHitReaction(entityManager, tether.targetID, true);
	else if (!tether.pullAnimation.empty())
		CharacterActionsSystem::PlaySpecial(entityManager, throwerID, tether.pullAnimation);
	if (tether.postureDamage > 0.0f)
		CombatSystem::FillPosture(entityManager, tether.targetID, tether.postureDamage);

	glm::vec3 point;
	if (!tether.hookEffect.empty() && LockOnSystem::TryGetAimPointOf(entityManager, tether.targetID, point))
		ParticleSystem::BurstAt(entityManager, tether.hookEffect, point, HookBurst);
}

// The pull animation held in its flight pose (see pullHoldAt) plays on
void ReleaseHeldPull(EntityManager& entityManager, TetherComponent& tether, unsigned int throwerID)
{
	if (!tether.isHoldingPull)
		return;
	tether.isHoldingPull = false;
	if (AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(throwerID))
		animator->animator.SetPlaybackSpeed(1.0f);
}

// Pulled along the chain, the thrower's pull animation stops in its flight pose until the pull ends
void HoldPullPose(EntityManager& entityManager, TetherComponent& tether, unsigned int throwerID)
{
	if (tether.isHoldingPull || !tether.pullsThrower || tether.pullAnimation.empty() || tether.pullHoldAt <= 0.0f)
		return;
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(throwerID);
	AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(throwerID);
	if (!actions || !animator || actions->currentAction != CharacterAction::Special || actions->specialAnimation != tether.pullAnimation)
		return;
	if (animator->animator.GetProgress() >= tether.pullHoldAt)
	{
		animator->animator.SetPlaybackSpeed(0.0f);
		tether.isHoldingPull = true;
	}
}

void Stop(EntityManager& entityManager, TetherComponent& tether, unsigned int draggedID)
{
	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(draggedID))
	{
		body->velocity.x = 0.0f;
		body->velocity.z = 0.0f;
	}
	if (tether.pullsThrower)
		ReleaseHeldPull(entityManager, tether, draggedID);
	tether.phase = TetherComponent::Phase::Idle;
}

// Pulls the dragged body along the ground at the pull speed (the physics still keeps it out of walls)
void Pull(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether)
{
	const unsigned int draggedID = tether.pullsThrower ? throwerID : tether.targetID;
	const unsigned int anchorID  = tether.pullsThrower ? tether.targetID : throwerID;
	const TransformComponent* dragged = entityManager.GetComponent<TransformComponent>(draggedID);
	const TransformComponent* anchor  = entityManager.GetComponent<TransformComponent>(anchorID);
	PhysicsBodyComponent*     body    = entityManager.GetComponent<PhysicsBodyComponent>(draggedID);
	if (!dragged || !anchor || !body)
	{
		ReleaseHeldPull(entityManager, tether, throwerID);
		tether.phase = TetherComponent::Phase::Idle;
		return;
	}

	const glm::vec3 to = KeepOnlyHorizontalPart(anchor->position - dragged->position);
	const float distance = glm::length(to);
	// (the pull slows to a stop the last stretch, so it never quite reaches the stop distance: within a few cm is there)
	if (distance <= tether.stopDistance + ArrivedMargin || tether.phaseSeconds >= tether.maxPullSeconds)
	{
		Stop(entityManager, tether, draggedID);
		return;
	}

	const glm::vec3 velocity = to / distance * glm::min(tether.pullSpeed, (distance - tether.stopDistance) / 0.05f);
	body->velocity.x = velocity.x;
	body->velocity.z = velocity.z;
	body->isSleeping = false;
	HoldPullPose(entityManager, tether, throwerID);
}

// The chain from the hand to where it reached (its model stretched along its +Y), hidden while no tether is out
void PlaceChain(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether)
{
	if (!tether.hasChainEntity)
		return;
	ModelComponent*     model     = entityManager.GetComponent<ModelComponent>(tether.chainEntityID);
	TransformComponent* transform = entityManager.GetComponent<TransformComponent>(tether.chainEntityID);
	if (!model || !transform)
		return;

	glm::vec3 targetPoint;
	const bool isOut = tether.phase != TetherComponent::Phase::Idle && tether.phase != TetherComponent::Phase::Winding
	                && LockOnSystem::TryGetAimPointOf(entityManager, tether.targetID, targetPoint);
	model->isVisible = isOut;
	if (!isOut)
		return;

	glm::vec3 hand;
	glm::mat4 bone;
	if (EntityHierarchy::TryGetBoneWorldTransform(entityManager, throwerID, tether.handBone, bone))
		hand = glm::vec3(bone[3]);
	else if (const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID))
		hand = thrower->position + glm::vec3(0.0f, FallbackHandHeight, 0.0f);
	else
		return;

	const float reached = tether.phase == TetherComponent::Phase::Flying && tether.flightSeconds > 0.0f
		? glm::clamp(tether.phaseSeconds / tether.flightSeconds, 0.0f, 1.0f) : 1.0f;
	const glm::vec3 end = glm::mix(hand, targetPoint, reached);
	const glm::vec3 along = end - hand;
	const float length = glm::length(along);
	if (length < 0.01f)
	{
		model->isVisible = false;
		return;
	}

	transform->position           = hand;
	transform->rotationQuaternion = glm::rotation(glm::vec3(0.0f, 1.0f, 0.0f), along / length);
	transform->SyncEulerFromQuaternion();
	transform->scale              = glm::vec3(1.0f, length, 1.0f);
	transform->isDirty            = true;
}

void UpdateTether(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, float deltaTime)
{
	tether.cooldownLeft = glm::max(tether.cooldownLeft - deltaTime, 0.0f);
	tether.phaseSeconds += deltaTime;

	if (tether.phase == TetherComponent::Phase::Idle)
	{
		unsigned int targetID = 0;
		if (WantsToThrow(entityManager, throwerID) && CanThrow(entityManager, throwerID, tether)
		    && TryChooseTarget(entityManager, throwerID, tether, targetID)
		    && StaminaSystem::TrySpend(entityManager, throwerID, tether.staminaCost))
			Start(entityManager, throwerID, tether, targetID);
	}
	else if (!IsLivingEnemy(entityManager, tether.targetID))
		Stop(entityManager, tether, tether.pullsThrower ? throwerID : tether.targetID);
	else if (tether.phase == TetherComponent::Phase::Winding && tether.phaseSeconds >= tether.releaseSeconds)
	{
		tether.phase        = TetherComponent::Phase::Flying;
		tether.phaseSeconds = 0.0f;
	}
	else if (tether.phase == TetherComponent::Phase::Flying && tether.phaseSeconds >= tether.flightSeconds)
		Hook(entityManager, throwerID, tether);
	else if (tether.phase == TetherComponent::Phase::Pulling)
		Pull(entityManager, throwerID, tether);

	PlaceChain(entityManager, throwerID, tether);
}

}

void TetherSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (TetherComponent& tether : entityManager.GetAllComponents<TetherComponent>())
	{
		tether.phase          = TetherComponent::Phase::Idle;
		tether.cooldownLeft   = 0.0f;
		tether.hasChainEntity = !tether.chainEntity.empty() && TryFindEntityByName(entityManager, tether.chainEntity, tether.chainEntityID);
		if (tether.hasChainEntity)
			if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(tether.chainEntityID))
				model->isVisible = false;
	}
}

void TetherSystem::Update(EntityManager& entityManager, float deltaTime)
{
	for (TetherComponent& tether : entityManager.GetAllComponents<TetherComponent>())
		UpdateTether(entityManager, entityManager.GetEntityIDForComponent(tether), tether, deltaTime);
}

bool TetherSystem::Throw(EntityManager& entityManager, unsigned int throwerID, unsigned int targetID)
{
	TetherComponent* tether = entityManager.GetComponent<TetherComponent>(throwerID);
	if (!tether || !CanThrow(entityManager, throwerID, *tether) || !IsLivingEnemy(entityManager, targetID))
		return false;
	Start(entityManager, throwerID, *tether, targetID);
	return true;
}

}
