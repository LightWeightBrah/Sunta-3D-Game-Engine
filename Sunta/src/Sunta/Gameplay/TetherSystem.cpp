#include "Core/SuntaPreCompiled.h"
#include "TetherSystem.h"

#include <glm/gtc/quaternion.hpp>
#include <glm/gtx/quaternion.hpp>

#include "CharacterActionsSystem.h"
#include "ClimbableComponent.h"
#include "ClimbSystem.h"
#include "CombatSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "LockOnSystem.h"
#include "MountSystem.h"
#include "StaminaSystem.h"
#include "TetherComponent.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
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
// The pull gathers speed over this long after its delay, and slows over its last stretch: speed <= what is left / this
constexpr float PullRampSeconds = 0.1f;
constexpr float PullEaseSeconds = 0.1f;
// A heavy foe nearer than this past the stop distance: the thrower just steps in, no leap
constexpr float LeastLeapMeters = 0.8f;
// The pull animation is paced no slower or faster than this
constexpr float SlowestPace = 0.5f;
constexpr float FastestPace = 3.0f;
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

// A foe more than this above or below the thrower is not hooked (the god on a giant's back, 20 m over the king, was
// hooked from the ground below it: the reach is measured across the ground)
constexpr float MostHeightApart = 3.0f;

bool IsLevelWith(const TransformComponent& thrower, const TransformComponent& target)
{
	return std::abs(target.position.y - thrower.position.y) <= MostHeightApart;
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
		if (target && IsLivingEnemy(entityManager, lockOn->targetEntityID) && IsLevelWith(*thrower, *target)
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
		if (!transform || !IsLivingEnemy(entityManager, enemyID) || !IsLevelWith(*thrower, *transform))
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

// A zip ends when the feet are this near where they hang from the anchor (meters), or after this long whatever happens
constexpr float ZipArrivedMeters = 0.15f;
constexpr float ZipMostSeconds   = 4.0f;
// An anchor nearer than this is grabbed by hand, not zipped to
constexpr float ZipLeastMeters   = 2.5f;

// A climbable anchor ahead within the anchor reach (the nearest), and where the thrower's feet are now
bool TryChooseAnchor(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether, unsigned int& outAnchorID)
{
	const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	if (!thrower)
		return false;
	const glm::vec3 facing = GetFacing(*thrower);
	float nearest = tether.anchorReach;
	bool  found   = false;
	for (ClimbableComponent& climbable : entityManager.GetAllComponents<ClimbableComponent>())
	{
		if (!climbable.isEnabled || !climbable.isTetherAnchor)
			continue;
		const unsigned int climbableID = entityManager.GetEntityIDForComponent(climbable);
		float u = 0.0f, v = 0.0f;
		glm::vec3 hands, feet;
		if (!ClimbSystem::TryGetNearestHold(entityManager, climbableID, thrower->position, u, v, hands, feet))
			continue;
		const float distance = glm::length(feet - thrower->position);
		const glm::vec3 apart = KeepOnlyHorizontalPart(hands - thrower->position);
		const float across = glm::length(apart);
		if (distance < ZipLeastMeters || distance > nearest || (across > 0.5f && glm::dot(apart / across, facing) < AheadCosine))
			continue;
		nearest     = distance;
		outAnchorID = climbableID;
		found       = true;
	}
	return found;
}

// Where the tether goes to: the hooked foe's aim point, or the anchor's hold where the hands will be
bool TryGetTargetPoint(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether, glm::vec3& outPoint)
{
	if (!tether.isZip)
		return LockOnSystem::TryGetAimPointOf(entityManager, tether.targetID, outPoint);
	const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	float u = 0.0f, v = 0.0f;
	glm::vec3 feet;
	return thrower && ClimbSystem::TryGetNearestHold(entityManager, tether.targetID, thrower->position, u, v, outPoint, feet);
}

bool CanThrow(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(throwerID);
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(throwerID);
	return tether.phase == TetherComponent::Phase::Idle && tether.cooldownLeft <= 0.0f && !(health && health->isDead)
	    && !(actions && actions->IsBusy()) && !MountSystem::IsRiding(entityManager, throwerID) && !ClimbSystem::IsClimbing(throwerID);
}

bool WantsToThrow(EntityManager& entityManager, unsigned int throwerID)
{
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(throwerID);
	return controller && controller->isPlayerControlled && !controller->isHeldByCutscene && InputBindings::IsKeyDown(ThrowKey);
}

float GetStopDistance(const TetherComponent& tether)
{
	return tether.pullsThrower && tether.heavyStopDistance > 0.0f ? tether.heavyStopDistance : tether.stopDistance;
}

// How far the pull will carry: from here to the stop distance
float GetPullLength(EntityManager& entityManager, unsigned int throwerID, const TetherComponent& tether)
{
	const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	const TransformComponent* target  = entityManager.GetComponent<TransformComponent>(tether.targetID);
	if (!thrower || !target)
		return 0.0f;
	return glm::length(KeepOnlyHorizontalPart(target->position - thrower->position)) - GetStopDistance(tether);
}

bool HasModelAnimation(EntityManager& entityManager, unsigned int entityID, const std::string& name)
{
	const ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID);
	return model && model->modelData && model->modelData->animations.find(name) != model->modelData->animations.end();
}

// The foe hooked turns to the thrower at once (the chain jerks it round)
void FaceThrower(EntityManager& entityManager, unsigned int throwerID, unsigned int targetID)
{
	const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	TransformComponent*       target  = entityManager.GetComponent<TransformComponent>(targetID);
	if (!thrower || !target)
		return;
	const glm::vec3 to = KeepOnlyHorizontalPart(thrower->position - target->position);
	if (glm::length(to) < 0.01f)
		return;
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(targetID);
	target->rotation.y = glm::degrees(std::atan2(-to.x, -to.z)) + (controller ? controller->facingOffsetDegrees : 0.0f);
	target->rotationQuaternion = glm::quat(glm::radians(target->rotation));
	target->isDirty = true;
}

// Winding up the throw, the thrower turns to the target at its turning speed
void TurnToTarget(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, float deltaTime)
{
	TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	if (!tether.isTurning || !thrower)
		return;
	const float off = GameplayMath::WrapDegrees(tether.turnYaw - thrower->rotation.y);
	const float step = tether.turnDegreesPerSecond * deltaTime;
	thrower->rotation.y = std::abs(off) <= step ? tether.turnYaw : thrower->rotation.y + glm::sign(off) * step;
	if (std::abs(off) <= step)
		tether.isTurning = false;
	thrower->rotationQuaternion = glm::quat(glm::radians(thrower->rotation));
	thrower->isDirty = true;
}

void Start(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, unsigned int targetID, bool isZip = false)
{
	tether.phase        = tether.releaseSeconds > 0.0f ? TetherComponent::Phase::Winding : TetherComponent::Phase::Flying;
	tether.targetID     = targetID;
	tether.isZip        = isZip;
	tether.isPacingPull = false;
	tether.isTurning    = false;
	tether.phaseSeconds = 0.0f;
	tether.cooldownLeft = tether.cooldownSeconds;

	const PhysicsBodyComponent* targetBody = entityManager.GetComponent<PhysicsBodyComponent>(targetID);
	tether.pullsThrower = !targetBody || targetBody->isKinematic || targetBody->mass >= tether.heavyMass;

	// The thrower turns to it at once (the throw goes where it looks)
	TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	glm::vec3 targetPoint;
	if (thrower && TryGetTargetPoint(entityManager, throwerID, tether, targetPoint))
	{
		const glm::vec3 to = KeepOnlyHorizontalPart(targetPoint - thrower->position);
		if (glm::length(to) > 0.01f)
		{
			const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(throwerID);
			const float offset = controller ? controller->facingOffsetDegrees : 0.0f;
			const float yaw = glm::degrees(std::atan2(-to.x, -to.z)) + offset;
			// (turned in one frame, an unlocked throw snapped the body round up to 60 degrees - the chain's review, round 1)
			if (tether.turnDegreesPerSecond > 0.0f && tether.releaseSeconds > 0.0f)
			{
				tether.turnYaw   = yaw;
				tether.isTurning = true;
			}
			else
			{
				thrower->rotation.y = yaw;
				thrower->rotationQuaternion = glm::quat(glm::radians(thrower->rotation));
				thrower->isDirty = true;
			}
		}
	}

	if (!tether.throwAnimation.empty())
		CharacterActionsSystem::UseItem(entityManager, throwerID, tether.throwAnimation);
	SUNTA_ENGINE_LOG_INFO("Tether: '{0}' throws at '{1}'{2}", GetEntityName(entityManager, throwerID), GetEntityName(entityManager, targetID),
		isZip ? " (an anchor: pulled up to hang on it)" : tether.pullsThrower ? " (too heavy: pulled to it)" : "");
}

void Hook(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether)
{
	tether.phase        = TetherComponent::Phase::Pulling;
	tether.phaseSeconds = 0.0f;

	tether.isTurning    = false;

	if (tether.isZip)
	{
		// (through the air: no gravity, no walking while pulled; the climb takes him over at the hold)
		if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(throwerID))
		{
			tether.zipWasKinematic = body->isKinematic;
			body->isKinematic      = true;
			body->velocity         = glm::vec3(0.0f);
		}
		if (!tether.pullAnimation.empty())
			CharacterActionsSystem::PlaySpecial(entityManager, throwerID, tether.pullAnimation);
		glm::vec3 point;
		if (!tether.hookEffect.empty() && TryGetTargetPoint(entityManager, throwerID, tether, point))
			ParticleSystem::BurstAt(entityManager, tether.hookEffect, point, HookBurst);
		return;
	}

	if (!tether.pullsThrower)
	{
		// (dragged in a backwards flinch, a knight skated upright on planted feet - round 1; it faces the thrower, as its
		// yanked clip pitches it along its own forward)
		FaceThrower(entityManager, throwerID, tether.targetID);
		if (tether.pulledAnimation.empty() || !HasModelAnimation(entityManager, tether.targetID, tether.pulledAnimation)
		    || !CharacterActionsSystem::PlaySpecial(entityManager, tether.targetID, tether.pulledAnimation))
			CharacterActionsSystem::PlayHitReaction(entityManager, tether.targetID, true);
	}
	else if (!tether.pullAnimation.empty() && GetPullLength(entityManager, throwerID, tether) >= LeastLeapMeters)
		CharacterActionsSystem::PlaySpecial(entityManager, throwerID, tether.pullAnimation);
	if (tether.postureDamage > 0.0f)
		CombatSystem::FillPosture(entityManager, tether.targetID, tether.postureDamage);

	glm::vec3 point;
	if (!tether.hookEffect.empty() && LockOnSystem::TryGetAimPointOf(entityManager, tether.targetID, point))
		ParticleSystem::BurstAt(entityManager, tether.hookEffect, point, HookBurst);
}

// The pull animation plays at its own speed again
void ReleasePace(EntityManager& entityManager, TetherComponent& tether, unsigned int throwerID)
{
	if (!tether.isPacingPull)
		return;
	tether.isPacingPull = false;
	if (AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(throwerID))
		animator->animator.SetPlaybackSpeed(1.0f);
}

// Pulled along the chain, the dragged one's animation (the thrower's leap, a foe's being yanked) is paced so its feet
// touch down as the pull arrives (stopped dead while the clip's flight ran on, he hung still in the air 0.3-0.45 s -
// the chain's review, round 1)
void PacePullClip(EntityManager& entityManager, TetherComponent& tether, unsigned int draggedID, float secondsLeft)
{
	const std::string& animationName = tether.pullsThrower ? tether.pullAnimation : tether.pulledAnimation;
	const float landAt = tether.pullsThrower ? tether.pullLandAt : tether.pulledLandAt;
	if (animationName.empty() || landAt <= 0.0f)
		return;
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(draggedID);
	AnimatorComponent* animator = entityManager.GetComponent<AnimatorComponent>(draggedID);
	const ModelComponent* model = entityManager.GetComponent<ModelComponent>(draggedID);
	if (!actions || !animator || !model || !model->modelData || actions->currentAction != CharacterAction::Special
	    || actions->specialAnimation != animationName)
		return;
	auto found = model->modelData->animations.find(animationName);
	if (found == model->modelData->animations.end())
		return;
	const float ticksPerSecond = found->second.GetTicksPerSecond() != 0.0f ? found->second.GetTicksPerSecond() : 25.0f;
	const float clipSeconds = found->second.GetDuration() / ticksPerSecond;
	const float left = (landAt - animator->animator.GetProgress()) * clipSeconds;
	const float pace = left <= 0.0f ? 0.0f : glm::clamp(left / glm::max(secondsLeft, 0.01f), SlowestPace, FastestPace);
	animator->animator.SetPlaybackSpeed(pace);
	tether.isPacingPull = true;
}

void Stop(EntityManager& entityManager, TetherComponent& tether, unsigned int draggedID)
{
	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(draggedID))
	{
		body->velocity.x = 0.0f;
		body->velocity.z = 0.0f;
	}
	ReleasePace(entityManager, tether, draggedID);
	tether.isTurning = false;
	tether.phase = TetherComponent::Phase::Idle;
}

// The zip is over: the body is his own again (and he hangs on the anchor when he reached it)
void EndZip(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, bool hasArrived)
{
	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(throwerID))
	{
		body->isKinematic = tether.zipWasKinematic;
		body->velocity    = glm::vec3(0.0f);
	}
	ReleasePace(entityManager, tether, throwerID);
	tether.isTurning = false;
	tether.isZip     = false;
	tether.phase     = TetherComponent::Phase::Idle;
	if (hasArrived)
	{
		const TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
		float u = 0.0f, v = 0.0f;
		glm::vec3 hands, feet;
		if (thrower && ClimbSystem::TryGetNearestHold(entityManager, tether.targetID, thrower->position, u, v, hands, feet))
			ClimbSystem::Grab(entityManager, throwerID, tether.targetID, u, v);
	}
}

// Pulled through the air to where his feet will hang from the anchor's hold (read again every frame: the anchor
// may move, on a giant's belt), then he grabs it
void Zip(EntityManager& entityManager, unsigned int throwerID, TetherComponent& tether, float deltaTime)
{
	TransformComponent* thrower = entityManager.GetComponent<TransformComponent>(throwerID);
	const ClimbableComponent* anchor = entityManager.GetComponent<ClimbableComponent>(tether.targetID);
	float u = 0.0f, v = 0.0f;
	glm::vec3 hands, feet;
	if (!thrower || !anchor || !anchor->isEnabled
	    || !ClimbSystem::TryGetNearestHold(entityManager, tether.targetID, thrower->position, u, v, hands, feet))
	{
		EndZip(entityManager, throwerID, tether, false);
		return;
	}

	const glm::vec3 to = feet - thrower->position;
	const float distance = glm::length(to);
	if (distance <= ZipArrivedMeters || tether.phaseSeconds >= ZipMostSeconds)
	{
		EndZip(entityManager, throwerID, tether, true);
		return;
	}
	// (it waits for the push-off and gathers speed, and eases in the last stretch, as the pull to a foe does)
	const float gathered = glm::clamp((tether.phaseSeconds - tether.pullDelaySeconds) / PullRampSeconds, 0.0f, 1.0f);
	const float speed = glm::min(tether.zipSpeed * gathered, distance / PullEaseSeconds);
	thrower->position += to / distance * glm::min(speed * deltaTime, distance);
	thrower->isDirty = true;
	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(throwerID))
		body->velocity = glm::vec3(0.0f);

	const float waitLeft = glm::max(tether.pullDelaySeconds + PullRampSeconds * 0.5f - tether.phaseSeconds, 0.0f);
	PacePullClip(entityManager, tether, throwerID, waitLeft + distance / tether.zipSpeed + PullEaseSeconds);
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
		ReleasePace(entityManager, tether, draggedID);
		tether.phase = TetherComponent::Phase::Idle;
		return;
	}

	const glm::vec3 to = KeepOnlyHorizontalPart(anchor->position - dragged->position);
	const float distance = glm::length(to);
	const float stopDistance = GetStopDistance(tether);
	// (the pull slows to a stop the last stretch, so it never quite reaches the stop distance: within a few cm is there)
	if (distance <= stopDistance + ArrivedMargin || tether.phaseSeconds >= tether.maxPullSeconds)
	{
		Stop(entityManager, tether, draggedID);
		return;
	}

	// (it waits for the push-off, then gathers speed: at full speed on the clip's first frame, he slid 1.5 m on his feet
	// in a standing stride - round 1; and it eases in at the end instead of stopping dead)
	const float gathered = glm::clamp((tether.phaseSeconds - tether.pullDelaySeconds) / PullRampSeconds, 0.0f, 1.0f);
	const float left = distance - stopDistance;
	const float speed = glm::min(tether.pullSpeed * gathered, left / PullEaseSeconds);
	const glm::vec3 velocity = to / distance * speed;
	body->velocity.x = velocity.x;
	body->velocity.z = velocity.z;
	body->isSleeping = false;

	const float waitLeft = glm::max(tether.pullDelaySeconds + PullRampSeconds * 0.5f - tether.phaseSeconds, 0.0f);
	PacePullClip(entityManager, tether, draggedID, waitLeft + left / tether.pullSpeed + PullEaseSeconds);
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
	                && TryGetTargetPoint(entityManager, throwerID, tether, targetPoint);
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
		if (WantsToThrow(entityManager, throwerID) && CanThrow(entityManager, throwerID, tether))
		{
			const bool isFoe = TryChooseTarget(entityManager, throwerID, tether, targetID);
			if ((isFoe || TryChooseAnchor(entityManager, throwerID, tether, targetID))
			    && StaminaSystem::TrySpend(entityManager, throwerID, tether.staminaCost))
				Start(entityManager, throwerID, tether, targetID, !isFoe);
		}
	}
	else if (tether.isZip)
	{
		if (tether.phase == TetherComponent::Phase::Winding && tether.phaseSeconds >= tether.releaseSeconds)
		{
			tether.phase        = TetherComponent::Phase::Flying;
			tether.phaseSeconds = 0.0f;
		}
		else if (tether.phase == TetherComponent::Phase::Flying && tether.phaseSeconds >= tether.flightSeconds)
			Hook(entityManager, throwerID, tether);
		else if (tether.phase == TetherComponent::Phase::Pulling)
			Zip(entityManager, throwerID, tether, deltaTime);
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

	if (tether.phase == TetherComponent::Phase::Winding || tether.phase == TetherComponent::Phase::Flying)
		TurnToTarget(entityManager, throwerID, tether, deltaTime);
	PlaceChain(entityManager, throwerID, tether);
}

}

void TetherSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (TetherComponent& tether : entityManager.GetAllComponents<TetherComponent>())
	{
		tether.phase          = TetherComponent::Phase::Idle;
		tether.cooldownLeft   = 0.0f;
		tether.isZip          = false;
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

bool TetherSystem::IsZipping(EntityManager& entityManager, unsigned int throwerID)
{
	const TetherComponent* tether = entityManager.GetComponent<TetherComponent>(throwerID);
	return tether && tether->isZip && tether->phase == TetherComponent::Phase::Pulling;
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
