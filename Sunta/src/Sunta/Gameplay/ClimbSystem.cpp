#include "Core/SuntaPreCompiled.h"
#include "ClimbSystem.h"

#include <unordered_map>

#include <glm/gtc/quaternion.hpp>

#include "CharacterActionsComponent.h"
#include "CharacterActionsSystem.h"
#include "CharacterAnimationComponent.h"
#include "CharacterControllerComponent.h"
#include "CharacterControllerSystem.h"
#include "ClimbableComponent.h"
#include "ClimberComponent.h"
#include "CombatLog.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "HUDSystem.h"
#include "HealthComponent.h"
#include "StaminaSystem.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Scene/EntityHierarchy.h"

namespace Sunta
{

using namespace GameplayMath;

namespace
{

constexpr int GrabKey    = SUNTA_KEY_E;
constexpr int HopKey     = SUNTA_KEY_SPACE;
constexpr int LetGoKey   = SUNTA_KEY_LEFT_CONTROL;

// After letting go he can't grab again for a while (a shaken-off climber caught at once by mashing the grab key
// slid down the shaking hold and never fell)
constexpr float RegrabAfterLetGo  = 0.4f;
constexpr float RegrabAfterShaken = 1.2f;
constexpr int AttackButton = SUNTA_MOUSE_BUTTON_LEFT;

// A press on the keys shorter than this is no wish to go that way
constexpr float SmallestIntent = 0.1f;
// Facing the surface at least this much (cosine): he grabs what is before him, not behind his back
constexpr float LeastFacing = 0.2f;
// The climb over carries him up over the first OverRiseShare of it and in over the top from OverStepFrom on
// (smoothstep each; the climb-over clip is keyed against this carry)
constexpr float OverRiseShare = 0.6f;
constexpr float OverStepFrom  = 0.4f;

enum class Phase
{
	Hanging,
	Hopping,
	Over
};

struct Stowed
{
	unsigned int entityID = 0;
	std::string  boneName;
	glm::vec3    position = glm::vec3(0.0f);
	glm::quat    rotation = glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
};

struct ClimbState
{
	Phase        phase       = Phase::Hanging;
	unsigned int climbableID = 0;
	float        u = 0.0f, v = 0.0f;
	float        timer = 0.0f;

	// A hop: from where to where
	unsigned int fromID = 0;
	float        fromU = 0.0f, fromV = 0.0f;

	float shakeLeft = 0.0f;

	bool        wasKinematic = false;
	bool        wasTrigger   = false;
	std::string savedIdle;
	std::string savedLockedOnIdle;

	std::vector<Stowed> stowed;
	bool                isStowed = false;
};

std::unordered_map<unsigned int, ClimbState> climbers;
// Seconds left before a climber who let go may grab again
std::unordered_map<unsigned int, float> regrabBlocks;

// The surface's own axes in the world (without its scale)
struct SurfaceFrame
{
	glm::vec3 origin = glm::vec3(0.0f);
	glm::vec3 right  = glm::vec3(1.0f, 0.0f, 0.0f);
	glm::vec3 up     = glm::vec3(0.0f, 1.0f, 0.0f);
	glm::vec3 out    = glm::vec3(0.0f, 0.0f, 1.0f);
};

bool TryGetFrame(EntityManager& entityManager, unsigned int entityID, SurfaceFrame& outFrame)
{
	const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
	if (!world)
		return false;
	const glm::mat4& matrix = world->matrix;
	outFrame.origin = glm::vec3(matrix[3]);
	outFrame.right  = glm::normalize(glm::vec3(matrix[0]));
	glm::vec3 up    = glm::vec3(matrix[1]);
	up             -= outFrame.right * glm::dot(up, outFrame.right);
	outFrame.up     = glm::normalize(up);
	outFrame.out    = glm::cross(outFrame.right, outFrame.up);
	return true;
}

glm::vec3 PointOn(const SurfaceFrame& frame, float u, float v, const glm::vec3& offset)
{
	return frame.origin + frame.right * (u + offset.x) + frame.up * (v + offset.y) + frame.out * offset.z;
}

// Where the climber's feet are while his hands hold (u, v) of this climbable
bool TryGetFeet(EntityManager& entityManager, unsigned int climbableID, float u, float v, glm::vec3& outFeet, glm::vec3* outOut = nullptr)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(climbableID);
	SurfaceFrame frame;
	if (!climbable || !TryGetFrame(entityManager, climbableID, frame))
		return false;
	outFeet = PointOn(frame, u, v, climbable->hangOffset);
	if (outOut)
		*outOut = frame.out;
	return true;
}

// The hold of this climbable nearest to where the feet are (u, v), and how far the feet are from hanging there
float NearestHold(EntityManager& entityManager, unsigned int climbableID, const glm::vec3& feet, float& outU, float& outV)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(climbableID);
	SurfaceFrame frame;
	if (!climbable || !TryGetFrame(entityManager, climbableID, frame))
		return 1e9f;
	const glm::vec3 apart = feet - frame.origin;
	outU = climbable->isRope ? 0.0f : glm::clamp(glm::dot(apart, frame.right) - climbable->hangOffset.x, -climbable->halfWidth, climbable->halfWidth);
	outV = glm::clamp(glm::dot(apart, frame.up) - climbable->hangOffset.y, -climbable->halfHeight, climbable->halfHeight);
	return glm::length(feet - PointOn(frame, outU, outV, climbable->hangOffset));
}

glm::quat FacingInto(const glm::vec3& out, const glm::quat& otherwise)
{
	const glm::vec3 into = KeepOnlyHorizontalPart(-out);
	if (glm::length(into) < 1e-3f)
		return otherwise;
	const glm::vec3 forward = glm::normalize(into);
	// (the character looks along his -Z)
	return glm::angleAxis(std::atan2(-forward.x, -forward.z), WorldUp);
}

float KeyAxis(int positiveKey, int negativeKey)
{
	return (InputBindings::IsKeyPressed(positiveKey) ? 1.0f : 0.0f) - (InputBindings::IsKeyPressed(negativeKey) ? 1.0f : 0.0f);
}

// ========== Carrying the weapon on the back ==========

void Stow(EntityManager& entityManager, unsigned int climberID, const ClimberComponent& climber, ClimbState& state)
{
	if (state.isStowed || climber.stowFromBone.empty() || climber.stowBone.empty())
		return;
	state.stowed.clear();
	for (ParentComponent& parent : entityManager.GetAllComponents<ParentComponent>())
	{
		const unsigned int childID = entityManager.GetEntityIDForComponent(parent);
		TransformComponent* transform = entityManager.GetComponent<TransformComponent>(childID);
		if (parent.parentID != climberID || parent.boneName != climber.stowFromBone || !transform)
			continue;
		state.stowed.push_back({ childID, parent.boneName, transform->position, transform->rotationQuaternion });
		parent.boneName = climber.stowBone;
		transform->position           = climber.stowPosition;
		transform->rotationQuaternion = glm::quat(glm::radians(climber.stowRotation));
		transform->SyncEulerFromQuaternion();
		transform->isDirty = true;
	}
	state.isStowed = true;
}

void Unstow(EntityManager& entityManager, ClimbState& state)
{
	if (!state.isStowed)
		return;
	for (const Stowed& stowed : state.stowed)
	{
		ParentComponent*    parent    = entityManager.GetComponent<ParentComponent>(stowed.entityID);
		TransformComponent* transform = entityManager.GetComponent<TransformComponent>(stowed.entityID);
		if (!parent || !transform)
			continue;
		parent->boneName              = stowed.boneName;
		transform->position           = stowed.position;
		transform->rotationQuaternion = stowed.rotation;
		transform->SyncEulerFromQuaternion();
		transform->isDirty = true;
	}
	state.stowed.clear();
	state.isStowed = false;
}

// ========== Getting on and off ==========

void SetClip(EntityManager& entityManager, unsigned int climberID, const std::string& clip)
{
	CharacterAnimationComponent* animation = entityManager.GetComponent<CharacterAnimationComponent>(climberID);
	if (!animation || clip.empty())
		return;
	animation->idleAnimation         = clip;
	animation->lockedOnIdleAnimation = clip;
}

void Attach(EntityManager& entityManager, unsigned int climberID, unsigned int climbableID, float u, float v)
{
	ClimberComponent* climber = entityManager.GetComponent<ClimberComponent>(climberID);
	if (!climber)
		return;
	ClimbState state;
	state.climbableID = climbableID;
	state.u = u;
	state.v = v;

	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(climberID))
	{
		state.wasKinematic = body->isKinematic;
		body->isKinematic  = true;
		body->velocity     = glm::vec3(0.0f);
	}
	if (BoxColliderComponent* collider = entityManager.GetComponent<BoxColliderComponent>(climberID))
	{
		state.wasTrigger    = collider->isTrigger;
		collider->isTrigger = true;
	}
	if (CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(climberID))
	{
		// (pinned to something, as a rider to his saddle: no walking, no actions of his own keys)
		controller->isRiding      = true;
		controller->isCrouching   = false;
		controller->moveDirection = glm::vec3(0.0f);
		controller->wantsToRun    = false;
	}
	if (CharacterAnimationComponent* animation = entityManager.GetComponent<CharacterAnimationComponent>(climberID))
	{
		state.savedIdle         = animation->idleAnimation;
		state.savedLockedOnIdle = animation->lockedOnIdleAnimation;
	}
	CharacterActionsSystem::Reset(entityManager, climberID);
	Stow(entityManager, climberID, *climber, state);
	climbers[climberID] = state;
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(climbableID);
	SetClip(entityManager, climberID, climbable && climbable->isRope ? climber->ropeHangAnimation : climber->hangAnimation);
	SUNTA_ENGINE_LOG_INFO("Climb: '{0}' grabs '{1}'", GetEntityName(entityManager, climberID), GetEntityName(entityManager, climbableID));
	CombatLog::Event("climb,grab " + GetEntityName(entityManager, climbableID));
}

// Off the hold: 'push' meters a second away from the surface (0: he stands where he is put)
void Detach(EntityManager& entityManager, unsigned int climberID, float push)
{
	const auto found = climbers.find(climberID);
	if (found == climbers.end())
		return;
	ClimbState state = found->second;
	climbers.erase(found);
	regrabBlocks[climberID] = state.shakeLeft > 0.0f ? RegrabAfterShaken : RegrabAfterLetGo;

	glm::vec3 out = glm::vec3(0.0f);
	glm::vec3 feet;
	TryGetFeet(entityManager, state.climbableID, state.u, state.v, feet, &out);

	if (PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(climberID))
	{
		body->isKinematic = state.wasKinematic;
		body->velocity    = KeepOnlyHorizontalPart(out) * push;
	}
	if (BoxColliderComponent* collider = entityManager.GetComponent<BoxColliderComponent>(climberID))
		collider->isTrigger = state.wasTrigger;
	if (CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(climberID))
		controller->isRiding = false;
	if (CharacterAnimationComponent* animation = entityManager.GetComponent<CharacterAnimationComponent>(climberID))
	{
		animation->idleAnimation         = state.savedIdle;
		animation->lockedOnIdleAnimation = state.savedLockedOnIdle;
	}
	CharacterActionsSystem::Reset(entityManager, climberID);
	Unstow(entityManager, state);
	SUNTA_ENGINE_LOG_INFO("Climb: '{0}' lets go of '{1}'", GetEntityName(entityManager, climberID), GetEntityName(entityManager, state.climbableID));
	CombatLog::Event("climb,let go " + GetEntityName(entityManager, state.climbableID));
}

// ========== On the hold ==========

// The climbable a hop goes to in this direction (its link that way), and the hold on it nearest to his hands
bool TryStartHop(EntityManager& entityManager, unsigned int climberID, const ClimberComponent& climber, ClimbState& state,
	float side, float up)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(state.climbableID);
	if (!climbable)
		return false;
	const std::string& link = std::abs(up) >= std::abs(side) ? (up > 0.0f ? climbable->linkUp : climbable->linkDown)
	                                                           : (side > 0.0f ? climbable->linkRight : climbable->linkLeft);
	unsigned int targetID = 0;
	const ClimbableComponent* target = nullptr;
	if (link.empty() || !TryFindEntityByName(entityManager, link, targetID)
	    || !(target = entityManager.GetComponent<ClimbableComponent>(targetID)) || !target->isEnabled)
		return false;

	glm::vec3 feet;
	if (!TryGetFeet(entityManager, state.climbableID, state.u, state.v, feet))
		return false;
	float u = 0.0f, v = 0.0f;
	if (NearestHold(entityManager, targetID, feet, u, v) > climber.hopReach)
		return false;
	if (!StaminaSystem::TrySpend(entityManager, climberID, climber.hopStamina))
		return false;

	state.fromID = state.climbableID;
	state.fromU  = state.u;
	state.fromV  = state.v;
	state.climbableID = targetID;
	state.u = u;
	state.v = v;
	state.phase = Phase::Hopping;
	state.timer = 0.0f;
	CombatLog::Event("climb,hop to " + link);
	SetClip(entityManager, climberID, climber.hopAnimation);
	return true;
}

void UpdateHanging(EntityManager& entityManager, unsigned int climberID, const ClimberComponent& climber, ClimbState& state,
	float deltaTime, bool canUseMouse)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(state.climbableID);
	if (!climbable || !climbable->isEnabled)
	{
		Detach(entityManager, climberID, 0.0f);
		return;
	}

	// A blow from the hold: the weapon back in the hand for it, on the back again after
	const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(climberID);
	if (actions && actions->IsBusy())
		return;
	if (!state.isStowed)
		Stow(entityManager, climberID, climber, state);
	if (canUseMouse && InputBindings::IsMouseButtonDown(AttackButton) && !climber.attackAnimation.empty())
	{
		Unstow(entityManager, state);
		if (!CharacterActionsSystem::Attack(entityManager, climberID, climber.attackAnimation))
			Stow(entityManager, climberID, climber, state);
		return;
	}

	if (InputBindings::IsKeyDown(LetGoKey))
	{
		// (the same key crouches when tapped on the ground: this press is used up here)
		if (CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(climberID))
		{
			controller->isCrouchKeyHeld      = true;
			controller->wasCrouchKeyCombined = true;
		}
		Detach(entityManager, climberID, climber.letGoPush);
		return;
	}

	const float up   = KeyAxis(SUNTA_KEY_W, SUNTA_KEY_S);
	const float side = climbable->isRope ? 0.0f : KeyAxis(SUNTA_KEY_D, SUNTA_KEY_A);
	if (InputBindings::IsKeyDown(HopKey))
	{
		const bool hasDirection = std::abs(up) > SmallestIntent || std::abs(side) > SmallestIntent;
		if (!hasDirection || (up < 0.0f && std::abs(side) < SmallestIntent))
			Detach(entityManager, climberID, climber.letGoPush);
		else
			TryStartHop(entityManager, climberID, climber, state, side, up);
		return;
	}

	// The shake of what he holds on to: holding on costs stamina, and with none left he falls
	if (state.shakeLeft > 0.0f)
	{
		state.shakeLeft -= deltaTime;
		if (!StaminaSystem::TrySpend(entityManager, climberID, climber.shakeDrainPerSecond * deltaTime))
		{
			Detach(entityManager, climberID, climber.letGoPush);
			return;
		}
	}

	float du = side * climbable->shimmySpeed * deltaTime;
	float dv = up * climbable->climbSpeed * deltaTime;

	// Rungs: with no way up or down held he settles onto the nearest one (free: the stamina is for the way climbed)
	bool isSettling = false;
	if (climbable->holdSpacing > 0.0f && !climbable->isRope && std::abs(up) <= SmallestIntent)
	{
		const float spacing = climbable->holdSpacing;
		float rung = climbable->holdOffset + std::round((state.v - climbable->holdOffset) / spacing) * spacing;
		if (rung > climbable->halfHeight)
			rung -= spacing;
		if (rung < -climbable->halfHeight)
			rung += spacing;
		const float gap = rung - state.v;
		if (std::abs(gap) > 0.002f && std::abs(rung) <= climbable->halfHeight)
		{
			dv         = glm::clamp(gap, -climbable->climbSpeed * deltaTime, climbable->climbSpeed * deltaTime);
			isSettling = true;
		}
	}

	// Past an edge: the next hold that way, over the top, or the edge stops him
	if (state.v + dv > climbable->halfHeight && up > SmallestIntent)
	{
		if (!climbable->linkUp.empty() && TryStartHop(entityManager, climberID, climber, state, 0.0f, 1.0f))
			return;
		if (climbable->canClimbOver)
		{
			state.v     = climbable->halfHeight;
			state.phase = Phase::Over;
			state.timer = 0.0f;
			CombatLog::Event("climb,over " + GetEntityName(entityManager, state.climbableID));
			SetClip(entityManager, climberID, climber.overAnimation);
			return;
		}
	}
	if (state.v + dv < -climbable->halfHeight && up < -SmallestIntent && !climbable->linkDown.empty()
	    && TryStartHop(entityManager, climberID, climber, state, 0.0f, -1.0f))
		return;
	if (std::abs(state.u + du) > climbable->halfWidth && std::abs(side) > SmallestIntent
	    && !(side > 0.0f ? climbable->linkRight : climbable->linkLeft).empty()
	    && TryStartHop(entityManager, climberID, climber, state, side, 0.0f))
		return;

	// Stamina only for the way really climbed (pushing against a closed edge costs nothing, so it refills)
	const float newU = glm::clamp(state.u + du, -climbable->halfWidth, climbable->halfWidth);
	const float newV = glm::clamp(state.v + dv, -climbable->halfHeight, climbable->halfHeight);
	du = newU - state.u;
	dv = newV - state.v;
	const float step = std::sqrt(du * du + (isSettling ? 0.0f : dv * dv));
	if (step <= 1e-6f && isSettling)
		state.v = newV;
	else if (step > 1e-6f && StaminaSystem::TrySpend(entityManager, climberID, climber.staminaPerMeter * step))
	{
		state.u = newU;
		state.v = newV;
	}
	else
		du = dv = 0.0f;

	const std::string* clip = &climber.hangAnimation;
	if (climbable->isRope)
		clip = std::abs(dv) > 0.0f ? &climber.ropeUpAnimation : &climber.ropeHangAnimation;
	else if (std::abs(dv) >= std::abs(du) && dv != 0.0f)
		clip = dv > 0.0f ? &climber.upAnimation : &climber.downAnimation;
	else if (du != 0.0f)
		clip = du > 0.0f ? &climber.shimmyRightAnimation : &climber.shimmyLeftAnimation;
	SetClip(entityManager, climberID, *clip);
}

bool CanGrab(EntityManager& entityManager, unsigned int climberID)
{
	const CharacterActionsComponent*    actions    = entityManager.GetComponent<CharacterActionsComponent>(climberID);
	const HealthComponent*              health     = entityManager.GetComponent<HealthComponent>(climberID);
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(climberID);
	return !(actions && actions->IsBusy()) && !(health && health->isDead)
	       && !(controller && (controller->isRiding || controller->isHeldByCutscene));
}

bool IsUnder(EntityManager& entityManager, unsigned int entityID, unsigned int ancestorID)
{
	unsigned int current = entityID;
	for (int depth = 0; depth < 64; depth++)
	{
		if (current == ancestorID)
			return true;
		unsigned int parentID = 0;
		if (!EntityHierarchy::TryGetParent(entityManager, current, parentID))
			return false;
		current = parentID;
	}
	return false;
}

}

void ClimbSystem::PrepareForPlay(EntityManager& entityManager)
{
	(void)entityManager;
	climbers.clear();
	regrabBlocks.clear();
}

void ClimbSystem::Update(EntityManager& entityManager, float deltaTime, bool canUseMouse)
{
	for (ClimberComponent& climber : entityManager.GetAllComponents<ClimberComponent>())
	{
		const unsigned int climberID = entityManager.GetEntityIDForComponent(climber);
		const auto blocked = regrabBlocks.find(climberID);
		if (blocked != regrabBlocks.end() && (blocked->second -= deltaTime) <= 0.0f)
			regrabBlocks.erase(blocked);
		const auto found = climbers.find(climberID);
		if (found != climbers.end())
		{
			ClimbState& state = found->second;
			const HealthComponent* health = entityManager.GetComponent<HealthComponent>(climberID);
			if (health && health->isDead)
			{
				Detach(entityManager, climberID, 0.0f);
				continue;
			}
			switch (state.phase)
			{
			case Phase::Hanging:
				UpdateHanging(entityManager, climberID, climber, state, deltaTime, canUseMouse);
				break;
			case Phase::Hopping:
				state.timer += deltaTime;
				if (state.timer >= climber.hopSeconds)
				{
					state.phase = Phase::Hanging;
					SetClip(entityManager, climberID, climber.hangAnimation);
				}
				break;
			case Phase::Over:
				state.timer += deltaTime;
				if (state.timer >= climber.overSeconds)
				{
					// (placed on the top by PlaceClimbers this frame: he stands there)
					state.timer = climber.overSeconds;
					PlaceClimbers(entityManager);
					Detach(entityManager, climberID, 0.0f);
				}
				break;
			}
			continue;
		}

		const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(climberID);
		const WorldMatrixComponent*         placed     = entityManager.GetComponent<WorldMatrixComponent>(climberID);
		const TransformComponent*           transform  = entityManager.GetComponent<TransformComponent>(climberID);
		if (!controller || !controller->isPlayerControlled || !placed || !transform || !CanGrab(entityManager, climberID)
		    || regrabBlocks.count(climberID) != 0)
			continue;

		// The nearest hold before him within reach
		const glm::vec3 feet    = glm::vec3(placed->matrix[3]);
		const glm::vec3 forward = GetHorizontalDirectionOrDefault(transform->rotationQuaternion * glm::vec3(0.0f, 0.0f, -1.0f));
		unsigned int bestID = 0;
		float bestU = 0.0f, bestV = 0.0f, bestDistance = 0.0f;
		for (ClimbableComponent& climbable : entityManager.GetAllComponents<ClimbableComponent>())
		{
			const unsigned int climbableID = entityManager.GetEntityIDForComponent(climbable);
			SurfaceFrame frame;
			if (!climbable.isEnabled || !TryGetFrame(entityManager, climbableID, frame))
				continue;
			const glm::vec3 into = KeepOnlyHorizontalPart(-frame.out);
			if (glm::length(into) > 1e-3f && glm::dot(glm::normalize(into), forward) < LeastFacing)
				continue;
			float u = 0.0f, v = 0.0f;
			const float distance = NearestHold(entityManager, climbableID, feet, u, v);
			if (distance <= climbable.grabReach && (bestID == 0 || distance < bestDistance))
			{
				bestID = climbableID;
				bestU = u;
				bestV = v;
				bestDistance = distance;
			}
		}
		if (bestID == 0)
			continue;
		HUDSystem::ShowPrompt(entityManager, entityManager.GetComponent<ClimbableComponent>(bestID)->grabPrompt);
		if (InputBindings::IsKeyDown(GrabKey))
			Attach(entityManager, climberID, bestID, bestU, bestV);
	}
}

void ClimbSystem::PlaceClimbers(EntityManager& entityManager)
{
	for (auto& [climberID, state] : climbers)
	{
		TransformComponent*     transform = entityManager.GetComponent<TransformComponent>(climberID);
		const ClimberComponent* climber   = entityManager.GetComponent<ClimberComponent>(climberID);
		if (!transform || !climber)
			continue;

		glm::vec3 feet, out;
		if (!TryGetFeet(entityManager, state.climbableID, state.u, state.v, feet, &out))
			continue;

		if (state.phase == Phase::Hopping)
		{
			glm::vec3 from, fromOut;
			if (TryGetFeet(entityManager, state.fromID, state.fromU, state.fromV, from, &fromOut))
			{
				const float t = glm::clamp(state.timer / std::max(climber->hopSeconds, 1e-3f), 0.0f, 1.0f);
				const float eased = t * t * (3.0f - 2.0f * t);
				feet = glm::mix(from, feet, eased) + WorldUp * (climber->hopHeight * std::sin(t * glm::pi<float>()));
				out  = glm::normalize(glm::mix(fromOut, out, eased) + glm::vec3(0.0f, 0.0f, 1e-4f));
			}
		}
		else if (state.phase == Phase::Over)
		{
			const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(state.climbableID);
			SurfaceFrame frame;
			if (climbable && TryGetFrame(entityManager, state.climbableID, frame))
			{
				const glm::vec3 top = PointOn(frame, state.u, climbable->halfHeight, climbable->overStandOffset);
				const float t    = glm::clamp(state.timer / std::max(climber->overSeconds, 1e-3f), 0.0f, 1.0f);
				const float rise = glm::smoothstep(0.0f, OverRiseShare, t);
				const float step = glm::smoothstep(OverStepFrom, 1.0f, t);
				const glm::vec3 apart = top - feet;
				const float upward = glm::dot(apart, frame.up);
				feet += frame.up * (upward * rise) + (apart - frame.up * upward) * step;
			}
		}

		transform->position           = feet;
		transform->rotationQuaternion = FacingInto(out, transform->rotationQuaternion);
		transform->SyncEulerFromQuaternion();
		transform->isDirty = true;
		EntityHierarchy::UpdateWorldMatricesOf(entityManager, climberID);
	}
}

bool ClimbSystem::IsClimbing(unsigned int climberID)
{
	return climbers.count(climberID) != 0;
}

std::string ClimbSystem::GetClimbable(EntityManager& entityManager, unsigned int climberID)
{
	const auto found = climbers.find(climberID);
	return found != climbers.end() ? GetEntityName(entityManager, found->second.climbableID) : std::string();
}

void ClimbSystem::Shake(EntityManager& entityManager, unsigned int entityID, float seconds)
{
	for (auto& [climberID, state] : climbers)
		if (IsUnder(entityManager, state.climbableID, entityID))
			state.shakeLeft = std::max(state.shakeLeft, seconds);
}

bool ClimbSystem::TryGetNearestHold(EntityManager& entityManager, unsigned int climbableID, const glm::vec3& feet, float& outU, float& outV,
	glm::vec3& outHands, glm::vec3& outFeet)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(climbableID);
	SurfaceFrame frame;
	if (!climbable || !TryGetFrame(entityManager, climbableID, frame))
		return false;
	NearestHold(entityManager, climbableID, feet, outU, outV);
	outHands = PointOn(frame, outU, outV, glm::vec3(0.0f));
	outFeet  = PointOn(frame, outU, outV, climbable->hangOffset);
	return true;
}

bool ClimbSystem::Grab(EntityManager& entityManager, unsigned int climberID, unsigned int climbableID, float u, float v)
{
	const ClimbableComponent* climbable = entityManager.GetComponent<ClimbableComponent>(climbableID);
	if (!climbable || !entityManager.GetComponent<ClimberComponent>(climberID))
		return false;
	if (IsClimbing(climberID))
		Detach(entityManager, climberID, 0.0f);
	Attach(entityManager, climberID, climbableID, climbable->isRope ? 0.0f : glm::clamp(u, -climbable->halfWidth, climbable->halfWidth),
		glm::clamp(v, -climbable->halfHeight, climbable->halfHeight));
	return true;
}

void ClimbSystem::LetGo(EntityManager& entityManager, unsigned int climberID)
{
	Detach(entityManager, climberID, 0.0f);
}

}
