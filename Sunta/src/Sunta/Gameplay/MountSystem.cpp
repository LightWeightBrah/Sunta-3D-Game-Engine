#include "Core/SuntaPreCompiled.h"
#include "MountSystem.h"

#include <glm/gtc/quaternion.hpp>

#include "CharacterActionsSystem.h"
#include "CombatSystem.h"
#include "EnemyComponent.h"
#include "CharacterControllerSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "HUDSystem.h"
#include "MountComponent.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Scene/EntityHierarchy.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"

namespace Sunta
{

namespace
{

using namespace GameplayMath;

constexpr int MountKey = SUNTA_KEY_E;
constexpr int GallopKey = SUNTA_KEY_LEFT_SHIFT;
constexpr int AttackButton = SUNTA_MOUSE_BUTTON_LEFT;
// The rider gets off this far to the mount's side
constexpr float DismountSideMeters = 1.3f;
// The seat bone's average place follows it over about this long (a stride is shorter: its bob stays)
constexpr float SeatAverageSeconds = 0.8f;
// The bob carried over is never more than this (a mount's clip that moves its whole body)
constexpr float MostSeatBobMeters = 0.25f;

float KeyAxis(int positiveKey, int negativeKey)
{
	return (InputBindings::IsKeyPressed(positiveKey) ? 1.0f : 0.0f) - (InputBindings::IsKeyPressed(negativeKey) ? 1.0f : 0.0f);
}

// W away from the camera, D to its right (as the player's own walking)
glm::vec3 ReadSteering(const glm::vec3& cameraForward)
{
	const glm::vec3 forward = GetHorizontalDirectionOrDefault(cameraForward);
	const glm::vec3 right   = glm::cross(forward, WorldUp);
	glm::vec3 direction = forward * KeyAxis(SUNTA_KEY_W, SUNTA_KEY_S) + right * KeyAxis(SUNTA_KEY_D, SUNTA_KEY_A);
	const float length = glm::length(direction);
	return length > 1.0f ? direction / length : direction;
}

FollowCameraComponent* FindFollowCamera(EntityManager& entityManager)
{
	for (FollowCameraComponent& camera : entityManager.GetAllComponents<FollowCameraComponent>())
		return &camera;
	return nullptr;
}

bool CanMount(EntityManager& entityManager, unsigned int riderID)
{
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(riderID);
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(riderID);
	return !(actions && actions->IsBusy()) && !(health && health->isDead);
}

void Mount(EntityManager& entityManager, MountComponent& mount, unsigned int mountID, unsigned int riderID)
{
	PhysicsBodyComponent*         body       = entityManager.GetComponent<PhysicsBodyComponent>(riderID);
	BoxColliderComponent*         collider   = entityManager.GetComponent<BoxColliderComponent>(riderID);
	CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(riderID);
	CharacterAnimationComponent*  animation  = entityManager.GetComponent<CharacterAnimationComponent>(riderID);

	mount.isRidden = true;
	mount.hasSeatBoneAverage = false;
	mount.riderID  = riderID;
	if (body)
	{
		mount.wasRiderKinematic = body->isKinematic;
		body->isKinematic = true;
		body->velocity    = glm::vec3(0.0f);
	}
	if (collider)
	{
		mount.wasRiderTrigger = collider->isTrigger;
		collider->isTrigger   = true;
	}
	if (controller)
	{
		controller->isRiding      = true;
		controller->moveDirection = glm::vec3(0.0f);
		controller->wantsToRun    = false;
	}
	if (animation)
	{
		mount.savedIdleAnimation         = animation->idleAnimation;
		mount.savedLockedOnIdleAnimation = animation->lockedOnIdleAnimation;
	}
	CharacterActionsSystem::Reset(entityManager, riderID);
	mount.isRiddenByAI = !(controller && controller->isPlayerControlled);
	if (FollowCameraComponent* camera = FindFollowCamera(entityManager); camera && !mount.isRiddenByAI)
	{
		camera->pivotHeight += mount.cameraRise;
		camera->distance    += mount.cameraPullBack;
	}

	SUNTA_ENGINE_LOG_INFO("Mount: '{0}' rides '{1}'", GetEntityName(entityManager, riderID), GetEntityName(entityManager, mountID));
}

// ========== Fighting from the saddle ==========

// The enemies a mount ran down lately (each can be trampled again once its time is up): enemy -> seconds left
std::unordered_map<unsigned int, float>& GetTrampled()
{
	static std::unordered_map<unsigned int, float> trampled;
	return trampled;
}

bool IsLivingEnemy(EntityManager& entityManager, unsigned int entityID)
{
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(entityID);
	return entityManager.GetComponent<EnemyComponent>(entityID) && health && !health->isDead;
}

// The swing to the side of the enemy nearest to where the mount will be when the blow lands, SwingLeadSeconds from
// now (the right side when none is near): at a gallop the foe the rider passes is still metres ahead at the press -
// by the nearest one now the cut always fell to the right (the review of the saddle cuts, round 2)
constexpr float SwingLeadSeconds = 0.45f;
const std::string& ChooseSaddleSwing(EntityManager& entityManager, const MountComponent& mount, const TransformComponent& beast,
	const glm::vec3& mountVelocity)
{
	const glm::vec3 right = beast.rotationQuaternion * glm::vec3(1.0f, 0.0f, 0.0f);
	const glm::vec3 there = beast.position + KeepOnlyHorizontalPart(mountVelocity) * SwingLeadSeconds;
	float nearest = mount.attackSideReach;
	float side    = 1.0f;
	for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
	{
		const unsigned int enemyID = entityManager.GetEntityIDForComponent(enemy);
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(enemyID);
		if (!transform || !IsLivingEnemy(entityManager, enemyID))
			continue;
		const glm::vec3 apart = KeepOnlyHorizontalPart(transform->position - there);
		const float distance = glm::length(apart);
		if (distance < nearest)
		{
			nearest = distance;
			side    = glm::dot(apart, right);
		}
	}
	return side < 0.0f ? mount.riderAttackLeftAnimation : mount.riderAttackRightAnimation;
}

// A galloping mount runs down the enemies in front of its chest: hurt and thrown aside, knocked down
void Trample(EntityManager& entityManager, const MountComponent& mount, unsigned int mountID, const TransformComponent& beast, float speed)
{
	if (mount.trampleFromSpeed <= 0.0f || speed < mount.trampleFromSpeed)
		return;

	const glm::vec3 forward = GetHorizontalDirectionOrDefault(beast.rotationQuaternion * glm::vec3(0.0f, 0.0f, -1.0f));
	const glm::vec3 right   = glm::cross(forward, WorldUp);
	for (EnemyComponent& enemy : entityManager.GetAllComponents<EnemyComponent>())
	{
		const unsigned int enemyID = entityManager.GetEntityIDForComponent(enemy);
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(enemyID);
		if (enemyID == mountID || !transform || !IsLivingEnemy(entityManager, enemyID) || GetTrampled().count(enemyID))
			continue;

		const glm::vec3 apart = KeepOnlyHorizontalPart(transform->position - beast.position);
		const float ahead = glm::dot(apart, forward);
		const float aside = glm::dot(apart, right);
		if (ahead < 0.0f || ahead > mount.trampleReach || std::abs(aside) > mount.trampleHalfWidth)
			continue;

		GetTrampled()[enemyID] = mount.trampleCooldown;
		SUNTA_ENGINE_LOG_INFO("Mount: '{0}' tramples '{1}'", GetEntityName(entityManager, mountID), GetEntityName(entityManager, enemyID));
		// Thrown ahead and off to the side it stood on
		const glm::vec3 away = GetHorizontalDirectionOrDefault(forward + right * (aside < 0.0f ? -1.0f : 1.0f));
		if (CombatSystem::ApplyDamage(entityManager, enemyID, mount.trampleDamage, mount.riderID))
			CharacterActionsSystem::PlayKnockback(entityManager, enemyID, away, mount.trampleKnockback, true);
	}
}

// The side of the mount the player is on: the rider's swing goes there
const std::string& ChooseSwingAtPlayer(EntityManager& entityManager, const MountComponent& mount, const TransformComponent& beast)
{
	unsigned int playerID = 0;
	const TransformComponent* player = CharacterControllerSystem::TryFindPlayer(entityManager, playerID)
		? entityManager.GetComponent<TransformComponent>(playerID) : nullptr;
	const glm::vec3 right = beast.rotationQuaternion * glm::vec3(1.0f, 0.0f, 0.0f);
	const bool isLeft = player && glm::dot(player->position - beast.position, right) < 0.0f;
	return isLeft ? mount.riderAttackLeftAnimation : mount.riderAttackRightAnimation;
}

// The player stands off the mount's left side (by the way it faces)
bool IsPlayerOnLeftFlank(EntityManager& entityManager, unsigned int mountID, const TransformComponent& beast)
{
	unsigned int playerID = 0;
	const TransformComponent* player = CharacterControllerSystem::TryFindPlayer(entityManager, playerID)
		? entityManager.GetComponent<TransformComponent>(playerID) : nullptr;
	if (!player)
		return false;
	const CharacterControllerComponent* steering = entityManager.GetComponent<CharacterControllerComponent>(mountID);
	const glm::vec3 forward = GetDirectionFromYawAndPitch(beast.rotation.y - (steering ? steering->facingOffsetDegrees : 0.0f), 0.0f);
	const glm::vec3 right   = glm::cross(forward, glm::vec3(0.0f, 1.0f, 0.0f));
	return glm::dot(player->position - beast.position, right) < 0.0f;
}

// A mount the game plays, with its rider: the rider swings when the mount attacks, falls when it dies
void UpdateRiddenByAI(EntityManager& entityManager, MountComponent& mount, unsigned int mountID, const TransformComponent& beast)
{
	if (mount.hasRiderFallen)
		return;
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(mountID);
	if (health && health->isDead)
	{
		const unsigned int riderID = mount.riderID;
		CharacterActionsComponent* riderActions = entityManager.GetComponent<CharacterActionsComponent>(riderID);
		if (!mount.riderDeathAnimation.empty() && riderActions)
		{
			// (thrown from the saddle as the mount falls: the review of the horseman - put down beside it in one frame,
			// he died standing and the horse fell on him)
			mount.hasRiderFallen = true;
			riderActions->deathAnimation = IsPlayerOnLeftFlank(entityManager, mountID, beast) && !mount.riderDeathRightAnimation.empty()
				? mount.riderDeathRightAnimation : mount.riderDeathAnimation;
		}
		else
			MountSystem::Dismount(entityManager, mountID);
		CharacterActionsSystem::PlayDeath(entityManager, riderID);
		if (HealthComponent* riderHealth = entityManager.GetComponent<HealthComponent>(riderID))
			riderHealth->isDead = true;
		return;
	}

	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(mountID);
	if (actions && actions->IsAttacking() && actions->attackNumber != mount.lastMountAttackNumber)
	{
		mount.lastMountAttackNumber = actions->attackNumber;
		CharacterActionsSystem::Attack(entityManager, mount.riderID, ChooseSwingAtPlayer(entityManager, mount, beast), mount.riderAttackFromBone);
	}
}

void CountDownTrampled(float deltaTime)
{
	auto& trampled = GetTrampled();
	for (auto it = trampled.begin(); it != trampled.end();)
	{
		it->second -= deltaTime;
		it = it->second <= 0.0f ? trampled.erase(it) : std::next(it);
	}
}

}

void MountSystem::StrikeFromSaddle(EntityManager& entityManager, unsigned int mountID)
{
	MountComponent*           mount = entityManager.GetComponent<MountComponent>(mountID);
	const TransformComponent* beast = entityManager.GetComponent<TransformComponent>(mountID);
	if (!mount || !beast || !mount->isRidden || !mount->isRiddenByAI)
		return;
	CharacterActionsSystem::Attack(entityManager, mount->riderID, ChooseSwingAtPlayer(entityManager, *mount, *beast), mount->riderAttackFromBone);
}

void MountSystem::OnRiderDeflected(EntityManager& entityManager, unsigned int riderID)
{
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		if (!mount.isRidden || !mount.isRiddenByAI || mount.riderID != riderID || mount.deflectBalkMeters <= 0.0f)
			continue;
		const unsigned int mountID = entityManager.GetEntityIDForComponent(mount);
		const TransformComponent*   beast = entityManager.GetComponent<TransformComponent>(mountID);
		PhysicsBodyComponent* body  = entityManager.GetComponent<PhysicsBodyComponent>(mountID);
		if (!beast)
			continue;
		// (carried on the way it faces, rearing: turned to face its own going it flipped round and slid on backwards -
		// the horseman's review, round 2)
		const CharacterControllerComponent* steering = entityManager.GetComponent<CharacterControllerComponent>(mountID);
		const glm::vec3 facing = GetDirectionFromYawAndPitch(beast->rotation.y - (steering ? steering->facingOffsetDegrees : 0.0f), 0.0f);
		if (body)
			body->velocity = glm::vec3(0.0f, body->velocity.y, 0.0f);
		CharacterActionsSystem::PlayKnockback(entityManager, mountID, facing, mount.deflectBalkMeters, false, true);
	}
}

void MountSystem::Dismount(EntityManager& entityManager, unsigned int mountID)
{
	MountComponent* mount = entityManager.GetComponent<MountComponent>(mountID);
	if (!mount || !mount->isRidden)
		return;

	const unsigned int riderID = mount->riderID;
	PhysicsBodyComponent*         body       = entityManager.GetComponent<PhysicsBodyComponent>(riderID);
	BoxColliderComponent*         collider   = entityManager.GetComponent<BoxColliderComponent>(riderID);
	CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(riderID);
	CharacterAnimationComponent*  animation  = entityManager.GetComponent<CharacterAnimationComponent>(riderID);
	TransformComponent*           rider      = entityManager.GetComponent<TransformComponent>(riderID);
	const TransformComponent*     beast      = entityManager.GetComponent<TransformComponent>(mountID);

	if (rider && beast)
	{
		// Down on the left side, on the ground the mount stands on
		const glm::vec3 side = beast->rotationQuaternion * glm::vec3(-1.0f, 0.0f, 0.0f);
		rider->position   = beast->position + GetHorizontalDirectionOrDefault(side) * DismountSideMeters;
		rider->isDirty    = true;
	}
	if (body)
	{
		body->isKinematic = mount->wasRiderKinematic;
		body->velocity    = glm::vec3(0.0f);
	}
	if (collider)
		collider->isTrigger = mount->wasRiderTrigger;
	if (controller)
		controller->isRiding = false;
	// A swing from the saddle ends where it is (its whole-body clip sits on a horse that is gone)
	CharacterActionsSystem::Reset(entityManager, riderID);
	if (animation)
	{
		animation->idleAnimation         = mount->savedIdleAnimation;
		animation->lockedOnIdleAnimation = mount->savedLockedOnIdleAnimation;
	}
	if (CharacterControllerComponent* beastController = entityManager.GetComponent<CharacterControllerComponent>(mountID))
	{
		beastController->moveDirection = glm::vec3(0.0f);
		beastController->wantsToRun    = false;
	}
	if (FollowCameraComponent* camera = FindFollowCamera(entityManager); camera && !mount->isRiddenByAI)
	{
		camera->pivotHeight -= mount->cameraRise;
		camera->distance    -= mount->cameraPullBack;
	}

	mount->isRidden     = false;
	mount->isRiddenByAI = false;
	mount->riderID  = 0;
	SUNTA_ENGINE_LOG_INFO("Mount: '{0}' got off '{1}'", GetEntityName(entityManager, riderID), GetEntityName(entityManager, mountID));
}

void MountSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		mount.isRidden     = false;
		mount.isRiddenByAI = false;
		mount.hasRiderFallen = false;
		mount.riderID      = 0;
	}
	GetTrampled().clear();

	// The riders the scene put in the saddles from the start
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		unsigned int riderID = 0;
		if (!mount.riderEntity.empty() && TryFindEntityByName(entityManager, mount.riderEntity, riderID))
			Mount(entityManager, mount, entityManager.GetEntityIDForComponent(mount), riderID);
	}
}

void MountSystem::Update(EntityManager& entityManager, float deltaTime, const glm::vec3& cameraForward, bool canUseMouse)
{
	CountDownTrampled(deltaTime);
	unsigned int playerID = 0;
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		return;

	const TransformComponent* player = entityManager.GetComponent<TransformComponent>(playerID);
	if (!player)
		return;

	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		const unsigned int mountID = entityManager.GetEntityIDForComponent(mount);
		CharacterControllerComponent* steering = entityManager.GetComponent<CharacterControllerComponent>(mountID);
		const TransformComponent*     beast    = entityManager.GetComponent<TransformComponent>(mountID);
		if (!steering || !beast)
			continue;

		if (mount.isRidden)
		{
			if (mount.isRiddenByAI)
			{
				UpdateRiddenByAI(entityManager, mount, mountID, *beast);
				continue;
			}
			if (mount.riderID != playerID)
				continue;
			const HealthComponent* health = entityManager.GetComponent<HealthComponent>(playerID);
			if ((health && health->isDead) || InputBindings::IsKeyDown(MountKey))
			{
				Dismount(entityManager, mountID);
				continue;
			}
			HUDSystem::ShowPrompt(entityManager, mount.dismountPrompt);
			steering->moveDirection = ReadSteering(cameraForward);
			steering->wantsToRun    = InputBindings::IsKeyPressed(GallopKey);
			const PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(mountID);
			const glm::vec3 velocity = body ? body->velocity : glm::vec3(0.0f);
			if (canUseMouse && InputBindings::IsMouseButtonDown(AttackButton))
				CharacterActionsSystem::Attack(entityManager, playerID, ChooseSaddleSwing(entityManager, mount, *beast, velocity),
					mount.riderAttackFromBone);
			Trample(entityManager, mount, mountID, *beast, glm::length(KeepOnlyHorizontalPart(velocity)));
			continue;
		}

		// (a mount that died under its rider is no mount any more)
		if (const HealthComponent* beastHealth = entityManager.GetComponent<HealthComponent>(mountID); beastHealth && beastHealth->isDead)
			continue;

		const float distance = glm::length(KeepOnlyHorizontalPart(beast->position - player->position));
		if (distance > mount.mountDistance || !CanMount(entityManager, playerID) || IsRiding(entityManager, playerID))
			continue;

		HUDSystem::ShowPrompt(entityManager, mount.mountPrompt);
		if (InputBindings::IsKeyDown(MountKey))
			Mount(entityManager, mount, mountID, playerID);
	}
}

void MountSystem::PlaceRiders(EntityManager& entityManager, float deltaTime)
{
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		if (!mount.isRidden)
			continue;

		const unsigned int mountID = entityManager.GetEntityIDForComponent(mount);
		const TransformComponent*   beast = entityManager.GetComponent<TransformComponent>(mountID);
		TransformComponent*         rider = entityManager.GetComponent<TransformComponent>(mount.riderID);
		const PhysicsBodyComponent* body  = entityManager.GetComponent<PhysicsBodyComponent>(mountID);
		if (!beast || !rider)
			continue;

		rider->position           = beast->position + beast->rotationQuaternion * (mount.seatOffset * beast->scale);

		// Falling with the mount: the seat bone all the way down, no averaging, no limit
		glm::mat4 fallingSeat;
		if (mount.hasRiderFallen && mount.hasSeatBoneAverage
		    && EntityHierarchy::TryGetBoneWorldTransform(entityManager, mountID, mount.seatBone, fallingSeat))
		{
			const glm::vec3 local = glm::inverse(beast->rotationQuaternion) * (glm::vec3(fallingSeat[3]) - beast->position);
			rider->position += beast->rotationQuaternion * (local - mount.seatBoneAverage);
			rider->isDirty = true;
			continue;
		}

		// The rider rises and falls with the mount's back (its bone in the mount's own space, less its average place)
		glm::mat4 seat;
		if (!mount.seatBone.empty() && EntityHierarchy::TryGetBoneWorldTransform(entityManager, mountID, mount.seatBone, seat))
		{
			const glm::vec3 local = glm::inverse(beast->rotationQuaternion) * (glm::vec3(seat[3]) - beast->position);
			const float follow = 1.0f - std::exp(-std::max(deltaTime, 0.0f) / SeatAverageSeconds);
			mount.seatBoneAverage    = mount.hasSeatBoneAverage ? glm::mix(mount.seatBoneAverage, local, follow) : local;
			mount.hasSeatBoneAverage = true;
			glm::vec3 bob = (local - mount.seatBoneAverage) * mount.seatBoneFollow;
			if (glm::length(bob) > MostSeatBobMeters)
				bob = glm::normalize(bob) * MostSeatBobMeters;
			rider->position += beast->rotationQuaternion * bob;
		}
		rider->rotationQuaternion = beast->rotationQuaternion;
		rider->SyncEulerFromQuaternion();
		rider->isDirty = true;

		// The rider's idle is the gait of the mount (the rider itself stands still on its own body)
		if (CharacterAnimationComponent* animation = entityManager.GetComponent<CharacterAnimationComponent>(mount.riderID))
		{
			const float speed = body ? glm::length(KeepOnlyHorizontalPart(body->velocity)) : 0.0f;
			const std::string& gait = speed < 0.4f ? mount.riderIdleAnimation
			                        : speed < mount.runAnimationFromSpeed ? mount.riderWalkAnimation : mount.riderRunAnimation;
			animation->idleAnimation         = gait;
			animation->lockedOnIdleAnimation = gait;
		}
	}
}

bool MountSystem::IsRiding(EntityManager& entityManager, unsigned int riderID)
{
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
		if (mount.isRidden && mount.riderID == riderID)
			return true;
	return false;
}

bool MountSystem::HidesPrompt(EntityManager& entityManager, unsigned int riderID, const std::string& prompt)
{
	for (MountComponent& mount : entityManager.GetAllComponents<MountComponent>())
	{
		if (!mount.isRidden || mount.riderID != riderID)
			continue;
		return prompt != mount.dismountPrompt;
	}
	return false;
}

}
