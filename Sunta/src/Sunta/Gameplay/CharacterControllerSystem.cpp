#include "Core/SuntaPreCompiled.h"
#include <unordered_map>
#include "CharacterControllerSystem.h"

#include <glm/glm.hpp>

#include "CharacterActionsComponent.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "LockOnSystem.h"
#include "StaminaSystem.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Physics/PhysicsSystem.h"

namespace Sunta
{

namespace
{

using namespace GameplayMath;

// ========== Keys of the player ==========

constexpr int MoveForwardKey  = SUNTA_KEY_W;
constexpr int MoveBackwardKey = SUNTA_KEY_S;
constexpr int MoveLeftKey     = SUNTA_KEY_A;
constexpr int MoveRightKey    = SUNTA_KEY_D;
constexpr int RunAndDodgeKey  = SUNTA_KEY_LEFT_SHIFT;
constexpr int CrouchKey       = SUNTA_KEY_LEFT_CONTROL;

// Holding the key longer than this runs, a shorter press is a tap that dodges (as in Dark Souls)
constexpr float RunAfterHoldingSeconds = 0.2f;

// ========== Numbers used below ==========

// A weak push on a stick should not make the character spin on the spot, so turning starts above this
constexpr float SmallestMoveToTurn = 0.1f;

// The body given to a new character (about the size and weight of a person, standing on the entity position)
constexpr float CharacterMass = 80.0f;
const glm::vec3 CharacterColliderHalfExtents = glm::vec3(0.3f, 0.9f, 0.3f);
const glm::vec3 CharacterColliderOffset      = glm::vec3(0.0f, CharacterColliderHalfExtents.y, 0.0f);

// ========== Small helpers ==========

// A vector longer than 1 is shortened to 1, a shorter one stays as it is (so a gentle push means a slow walk)
glm::vec3 LimitLengthToOne(const glm::vec3& vector)
{
	return glm::length(vector) > 1.0f ? glm::normalize(vector) : vector;
}

// Moves 'current' towards 'target' by at most 'maxStep' (and never past it)
glm::vec3 MoveTowards(const glm::vec3& current, const glm::vec3& target, float maxStep)
{
	const glm::vec3 difference = target - current;
	const float distance = glm::length(difference);

	if (distance <= maxStep || distance < SmallestUsableLength)
		return target;

	return current + difference / distance * maxStep;
}

// ========== Player input ==========

// +1 when only the positive key is held, -1 when only the negative one, 0 when none or both
float GetKeyAxis(int positiveKey, int negativeKey)
{
	float axis = 0.0f;

	if (InputBindings::IsKeyPressed(positiveKey)) axis += 1.0f;
	if (InputBindings::IsKeyPressed(negativeKey)) axis -= 1.0f;

	return axis;
}

// W is "away from the camera", D is "to the right of the camera"
glm::vec3 ReadPlayerMoveDirection(const glm::vec3& cameraForward)
{
	const glm::vec3 forward = GetHorizontalDirectionOrDefault(cameraForward);
	const glm::vec3 right   = glm::cross(forward, WorldUp);

	const float forwardAmount = GetKeyAxis(MoveForwardKey, MoveBackwardKey);
	const float rightAmount   = GetKeyAxis(MoveRightKey,   MoveLeftKey);

	// Holding two keys at once (W and D) would be faster than one, the limit prevents it
	return LimitLengthToOne(forward * forwardAmount + right * rightAmount);
}

// The dodge happens when a short press is let go, so a press that turns out long becomes running instead
void ReadRunAndDodgeKey(CharacterControllerComponent& controller, float deltaTime)
{
	const bool isHeld        = InputBindings::IsKeyPressed(RunAndDodgeKey);
	const bool wasHeldBefore = controller.runKeyHeldSeconds > 0.0f;

	controller.wasDodgeTapped    = !isHeld && wasHeldBefore && controller.runKeyHeldSeconds < RunAfterHoldingSeconds;
	controller.runKeyHeldSeconds = isHeld ? controller.runKeyHeldSeconds + deltaTime : 0.0f;
	controller.wantsToRun        = controller.runKeyHeldSeconds >= RunAfterHoldingSeconds;
}

void ReadPlayerInput(CharacterControllerComponent& controller, const glm::vec3& cameraForward, float deltaTime)
{
	controller.moveDirection = ReadPlayerMoveDirection(cameraForward);
	ReadRunAndDodgeKey(controller, deltaTime);
	// Crouching: on and off with a tap of its key (let go without an attack: held with the attack button it is the
	// heavy attack's key); running, a roll or an attack stands up
	const bool isCrouchKeyHeld = InputBindings::IsKeyPressed(CrouchKey);
	if (isCrouchKeyHeld && !controller.isCrouchKeyHeld)
		controller.wasCrouchKeyCombined = false;
	if (isCrouchKeyHeld && InputBindings::IsMouseButtonPressed(SUNTA_MOUSE_BUTTON_LEFT))
		controller.wasCrouchKeyCombined = true;
	if (!isCrouchKeyHeld && controller.isCrouchKeyHeld && !controller.wasCrouchKeyCombined && controller.crouchSpeed > 0.0f)
		controller.isCrouching = !controller.isCrouching;
	controller.isCrouchKeyHeld = isCrouchKeyHeld;
	if (controller.wantsToRun || controller.isDrivenByAction || controller.crouchSpeed <= 0.0f)
		controller.isCrouching = false;
}

// ========== Movement ==========

float GetTopSpeed(const CharacterControllerComponent& controller)
{
	if (controller.isCrouching && !controller.wantsToRun)
		return controller.crouchSpeed;
	return controller.wantsToRun ? controller.runSpeed : controller.walkSpeed;
}

glm::vec3 GetWantedHorizontalVelocity(const CharacterControllerComponent& controller)
{
	const glm::vec3 direction = LimitLengthToOne(KeepOnlyHorizontalPart(controller.moveDirection));

	return direction * GetTopSpeed(controller);
}

// One that turns to where it walks (facesTargetWhileWalking off) only creeps along until it faces its path: within
// 'FullSpeedWithin' degrees of it at full speed, from 'CreepBeyond' at 'CreepShare' of it (a wolf circling its prey
// walked 88 degrees off its own nose for half a second, a crab's walk - the review of the enemies' round 2)
constexpr float FullSpeedWithin = 30.0f;
constexpr float CreepBeyond     = 60.0f;
constexpr float CreepShare      = 0.2f;

float GetPathFacingShare(const TransformComponent& transform, const CharacterControllerComponent& controller)
{
	const glm::vec3 horizontalMove = KeepOnlyHorizontalPart(controller.moveDirection);
	if (controller.facesTargetWhileWalking || glm::length(horizontalMove) < SmallestMoveToTurn)
		return 1.0f;

	const float offPath = std::abs(WrapDegrees(GetYawToFace(horizontalMove) + controller.facingOffsetDegrees - transform.rotation.y));
	return glm::mix(1.0f, CreepShare, glm::smoothstep(FullSpeedWithin, CreepBeyond, offPath));
}

// Only the speed along the ground is set here. Falling (the speed up and down) stays in the hands of gravity
// A beast steering by its nose (turnRadius) eases off to this share of its speed while its path is far off it (a horse
// slows into a turn; it doesn't creep like a man turning on the spot)
constexpr float BeastTurnFullWithin = 30.0f;
constexpr float BeastTurnSlowBeyond = 100.0f;
constexpr float BeastTurnShare      = 0.45f;
// ...and all but stops to turn round to a path behind it (going on away from it, it walked into a stone - the review,
// round 3); standing, it turns at least this many degrees a second
constexpr float BeastTurnRoundFrom  = 110.0f;
constexpr float BeastTurnRoundShare = 0.12f;
constexpr float BeastSlowestTurn    = 70.0f;  // (50: a horse wheeling round at a walk took 2 s, and a king walking at it
                                              // closed 4 m meanwhile - the horseman's review, round 14)

glm::vec3 GetBeastVelocity(const TransformComponent& transform, const CharacterControllerComponent& controller)
{
	const glm::vec3 wanted = GetWantedHorizontalVelocity(controller);
	if (glm::length(wanted) < SmallestUsableLength)
		return glm::vec3(0.0f);
	const glm::vec3 nose   = GetDirectionFromYawAndPitch(transform.rotation.y - controller.facingOffsetDegrees, 0.0f);
	const float offPath    = std::abs(WrapDegrees(GetYawToFace(wanted) + controller.facingOffsetDegrees - transform.rotation.y));
	const float share = glm::mix(1.0f, BeastTurnShare, glm::smoothstep(BeastTurnFullWithin, BeastTurnSlowBeyond, offPath));
	return nose * glm::length(wanted) * glm::mix(share, BeastTurnRoundShare, glm::smoothstep(BeastTurnSlowBeyond, BeastTurnRoundFrom, offPath));
}

// A beast turns no tighter than its circle: degrees a second at this speed, as a share of its turn speed
float GetBeastTurnShare(const CharacterControllerComponent& controller, float speed)
{
	if (controller.turnRadius <= 0.0f || controller.turnSpeed <= 0.0f)
		return 1.0f;
	const float degreesPerSecond = glm::max(glm::degrees(speed / controller.turnRadius), BeastSlowestTurn);
	return glm::min(degreesPerSecond / controller.turnSpeed, 1.0f);
}

void MoveBody(PhysicsBodyComponent& body, const TransformComponent& transform, const CharacterControllerComponent& controller, float deltaTime)
{
	const glm::vec3 currentVelocity = KeepOnlyHorizontalPart(body.velocity);
	// (a horse steered like a man turned its body at 150 degrees a second while its speed followed slowly: it slid
	// sideways and then backwards through its turns, 121 degrees off its nose - the horseman's review, round 2)
	const glm::vec3 wantedVelocity  = controller.turnRadius > 0.0f ? GetBeastVelocity(transform, controller)
		: GetWantedHorizontalVelocity(controller) * GetPathFacingShare(transform, controller);
	const float maxSpeedChange      = controller.acceleration * deltaTime;

	glm::vec3 newVelocity = MoveTowards(currentVelocity, wantedVelocity, maxSpeedChange);
	// (a beast's going turns with its nose at once, only its speed changes slowly)
	if (controller.turnRadius > 0.0f && glm::length(wantedVelocity) > SmallestUsableLength)
	{
		const float speed = glm::length(currentVelocity);
		const float wantedSpeed = glm::length(wantedVelocity);
		newVelocity = (wantedVelocity / wantedSpeed) * (speed + glm::clamp(wantedSpeed - speed, -maxSpeedChange, maxSpeedChange));
	}

	body.velocity.x = newVelocity.x;
	body.velocity.z = newVelocity.z;

	// A sleeping body ignores its velocity, so a moving character must be awake
	if (newVelocity != glm::vec3(0.0f))
		PhysicsSystem::WakeUp(body);
}

// The character stays upright and only turns around the up axis
// Just after an action lets go of the character (a roll, a dodge, a blow), it turns back the way it wants to face no
// faster than this share of its turn speed, growing to all of it over ReleaseTurnSeconds: the king whipped 100 degrees
// back to his locked-on foe in 3 frames at the end of a roll (the second review of the moves in a fight)
// (how long: CharacterControllerComponent::releaseTurnSeconds, 0.6 in Grave Crown, 0 = at once)
// (0.45 / 0.15: at 0.3 / 0.25 he still turned 63-105 degrees to his foe in 4-6 frames after a roll - the review of
// the roll at a foe)
// (0.6 / 0.1, eased in twice over: at 0.45 / 0.15 the king still turned 80 degrees in 0.23 s after a roll - the review
// of the knights' blows and the roll)
constexpr float ReleaseTurnShare   = 0.1f;
std::unordered_map<unsigned int, float>& SecondsSinceAction()
{
	static std::unordered_map<unsigned int, float> seconds;
	return seconds;
}

float GetTurnShare(unsigned int entityID, float releaseTurnSeconds)
{
	auto found = SecondsSinceAction().find(entityID);
	if (releaseTurnSeconds <= 0.0f || found == SecondsSinceAction().end() || found->second >= releaseTurnSeconds)
		return 1.0f;
	const float eased = glm::smoothstep(0.0f, releaseTurnSeconds, found->second);
	return glm::mix(ReleaseTurnShare, 1.0f, eased * eased);
}

// Degrees a second per degree still to turn near the end of a turn, and the slowest it gets
constexpr float TurnSettleRate     = 10.0f;
constexpr float SlowestSettleSpeed = 90.0f;

void TurnTowards(TransformComponent& transform, const CharacterControllerComponent& controller, const glm::vec3& direction, float deltaTime)
{
	const float currentYaw = transform.rotation.y;
	const float wantedYaw  = GetYawToFace(direction) + controller.facingOffsetDegrees;

	const float yawLeftToTurn = WrapDegrees(wantedYaw - currentYaw);
	// The last degrees are turned more slowly, so a turn settles instead of stopping dead at full speed (the review of
	// the king turning back to his foe after a roll: 23 degrees in the last frame, then none)
	const float settleSpeed   = glm::max(std::abs(yawLeftToTurn) * TurnSettleRate, SlowestSettleSpeed);
	const float topSpeed      = controller.turnSpeedLimit > 0.0f ? glm::min(controller.turnSpeed, controller.turnSpeedLimit) : controller.turnSpeed;
	const float maxTurn       = glm::min(topSpeed, settleSpeed) * deltaTime;
	const float turn          = glm::clamp(yawLeftToTurn, -maxTurn, maxTurn);

	transform.rotation = glm::vec3(0.0f, WrapDegrees(currentYaw + turn), 0.0f);
	transform.SyncQuaternionFromEuler();
	transform.isDirty = true;
}

// Towards the way it walks
void TurnTowardsMoveDirection(TransformComponent& transform, const CharacterControllerComponent& controller, float deltaTime)
{
	const glm::vec3 horizontalMove = KeepOnlyHorizontalPart(controller.moveDirection);

	if (glm::length(horizontalMove) < SmallestMoveToTurn)
		return;

	TurnTowards(transform, controller, horizontalMove, deltaTime);
}

// Towards a point, even when standing still (the character locked on to an enemy walks around it and keeps facing it)
void TurnTowardsPoint(TransformComponent& transform, const CharacterControllerComponent& controller, const glm::vec3& point, float deltaTime)
{
	const glm::vec3 horizontalDirection = KeepOnlyHorizontalPart(point - transform.position);

	if (glm::length(horizontalDirection) < SmallestUsableLength)
		return;

	TurnTowards(transform, controller, horizontalDirection, deltaTime);
}

// The enemy the character is locked on to. While running the character faces the way it runs instead, so it can run away
// (and one that doesn't face its target while walking turns to where it walks: facesTargetWhileWalking)
bool TryGetPointToFace(EntityManager& entityManager, unsigned int entityID, const CharacterControllerComponent& controller, glm::vec3& outPoint)
{
	if (controller.wantsToRun)
		return false;
	if (!controller.facesTargetWhileWalking && glm::length(KeepOnlyHorizontalPart(controller.moveDirection)) > 0.05f)
		return false;

	const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(entityID);

	return lockOn && LockOnSystem::TryGetTargetAimPoint(entityManager, *lockOn, outPoint);
}

// ========== Adding the required parts ==========

void AddPhysicsBodyIfMissing(EntityManager& entityManager, unsigned int entityID)
{
	if (entityManager.GetComponent<PhysicsBodyComponent>(entityID))
		return;

	PhysicsBodyComponent& body = entityManager.AddComponent<PhysicsBodyComponent>(entityID);

	body.mass        = CharacterMass;
	body.restitution = 0.0f; // a character doesn't bounce
	body.friction    = 0.0f; // no friction, so the character doesn't stick to walls or slow down on the floor

	// The controller turns the character itself, physics must never tip it over
	body.freezeRotationX = true;
	body.freezeRotationY = true;
	body.freezeRotationZ = true;
}

void AddBoxColliderIfMissing(EntityManager& entityManager, unsigned int entityID)
{
	if (entityManager.GetComponent<BoxColliderComponent>(entityID))
		return;

	BoxColliderComponent& collider = entityManager.AddComponent<BoxColliderComponent>(entityID);

	collider.halfExtents = CharacterColliderHalfExtents;
	collider.localOffset = CharacterColliderOffset;
}

// Nobody stands on a character or hangs on its side: one that comes down on top of or next to another (a jump at
// a boss) slides off it along the ground
constexpr float SlideOffSpeed = 4.5f;

// How far over another character's top the feet still count as on it (meters)
constexpr float OnTopMargin = 0.2f;

// How high the feet must be over the other's to count as off the ground (meters)
constexpr float OffTheGround = 0.15f;

// To the corners of the box (it turns with the character)
float GetHorizontalRadius(const OBB& box)
{
	return glm::length(glm::vec2(box.halfExtents.x, box.halfExtents.z));
}

// The other character whose top the feet of 'entityID' are on, and the way off it along the ground
bool TryFindCharacterBelow(EntityManager& entityManager, unsigned int entityID, glm::vec3& outWayOff)
{
	const BoxColliderComponent* collider = entityManager.GetComponent<BoxColliderComponent>(entityID);
	if (!collider || collider->isTrigger)
		return false;

	const OBB&  box  = collider->worldOBB;
	const float feet = box.center.y - box.halfExtents.y;

	for (CharacterControllerComponent& other : entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		const unsigned int otherID = entityManager.GetEntityIDForComponent(other);
		const BoxColliderComponent* otherCollider = otherID != entityID ? entityManager.GetComponent<BoxColliderComponent>(otherID) : nullptr;
		if (!otherCollider || otherCollider->isTrigger)
			continue;

		const OBB&  otherBox = otherCollider->worldOBB;
		const float top      = otherBox.center.y + otherBox.halfExtents.y;

		// Off the ground next to it or on it (a body that stands beside it has its feet as low as its own): the boxes
		// turned to each other touch with their corners, and the solver would hold the falling body on its side
		const float bottom = otherBox.center.y - otherBox.halfExtents.y;
		if (feet < bottom + OffTheGround || feet > top + OnTopMargin)
			continue;

		glm::vec3 away = box.center - otherBox.center;
		away.y = 0.0f;
		const float distance = glm::length(away);
		if (distance >= GetHorizontalRadius(box) + GetHorizontalRadius(otherBox))
			continue;

		outWayOff = distance > 0.01f ? away / distance : glm::vec3(1.0f, 0.0f, 0.0f);
		return true;
	}
	return false;
}

// A character walking at a fighter stops short of him (as the blows do) instead of pushing his body into the other's
// armour: the part of the walk into him fades out over the last bit of the gap, the part round him stays (the review of
// the king's walk: locked on with W held he sank to 0.65 m between centres)
constexpr float WalkStopsShortOf = 0.45f;
constexpr float WalkSlowsFrom    = 0.4f;

// Locked on he stops there (he walks AT the foe); walking freely the part into him is turned round his side instead, so a
// walk past a foe flows round his body (the sixth review: with only the sideways part kept he stalled beside a knight on
// his path, treading on the spot)
// How far a body's box reaches along a horizontal direction from its centre (a long horse reaches far ahead, little
// to its side: as one circle as big as its length it shied 1.2 m away from a wolf it galloped past 1.8 m aside)
float ReachAlong(const BoxColliderComponent& box, const TransformComponent& transform, const glm::vec3& way)
{
	const glm::vec3 right   = transform.rotationQuaternion * glm::vec3(1.0f, 0.0f, 0.0f);
	const glm::vec3 forward = transform.rotationQuaternion * glm::vec3(0.0f, 0.0f, 1.0f);
	const float halfX = box.halfExtents.x * transform.scale.x;
	const float halfZ = box.halfExtents.z * transform.scale.z;
	// (never more than the old circle round its longest side: a square fighter's corner must not keep others farther off
	// than the reviewed walks were tuned to)
	return glm::min(std::abs(glm::dot(way, right)) * halfX + std::abs(glm::dot(way, forward)) * halfZ, glm::max(halfX, halfZ));
}

void KeepOffFighters(EntityManager& entityManager, unsigned int entityID, const TransformComponent& transform, PhysicsBodyComponent& body,
	bool goesRound, const CharacterControllerComponent* mount = nullptr)
{
	const BoxColliderComponent* ownBox = entityManager.GetComponent<BoxColliderComponent>(entityID);
	if (!ownBox || ownBox->isTrigger)
		return;
	const float speedAsked = glm::length(glm::vec2(body.velocity.x, body.velocity.z));

	for (CharacterActionsComponent& other : entityManager.GetAllComponents<CharacterActionsComponent>())
	{
		const unsigned int otherID = entityManager.GetEntityIDForComponent(other);
		if (otherID == entityID)
			continue;
		const BoxColliderComponent* box       = entityManager.GetComponent<BoxColliderComponent>(otherID);
		const TransformComponent*   otherSpot = entityManager.GetComponent<TransformComponent>(otherID);
		if (!box || !otherSpot || box->isTrigger)
			continue;

		const glm::vec3 toOther = KeepOnlyHorizontalPart(otherSpot->position - transform.position);
		const float distance = glm::length(toOther);
		if (distance < 1e-3f)
			continue;
		const glm::vec3 way = toOther / distance;
		const float radii = ReachAlong(*ownBox, transform, way) + ReachAlong(*box, *otherSpot, way);
		const float gap   = distance - radii;
		if (gap > WalkStopsShortOf + WalkSlowsFrom)
			continue;

		// Only a fighter in its path: one that the lane its body sweeps along its heading misses is passed by untouched
		// (the third review of the saddle cuts: a galloping horse braked and swerved 0.5-1.2 m off a wolf 1.1-2.1 m beside
		// its path, so the rider's cut never reached it)
		// (a mount's lane runs along its nose: pushed aside once, its velocity pointed at the king it passed on the
		// 1.15 m line, so it was pushed on, crabbed beside him and the rider's cut fell short - the horseman's round 15)
		const glm::vec3 flatVelocity = mount
			? GetDirectionFromYawAndPitch(transform.rotation.y - mount->facingOffsetDegrees, 0.0f) * glm::length(glm::vec2(body.velocity.x, body.velocity.z))
			: glm::vec3(body.velocity.x, 0.0f, body.velocity.z);
		if (glm::length(flatVelocity) > 1e-3f)
		{
			const glm::vec3 heading = flatVelocity / glm::length(flatVelocity);
			const glm::vec3 across  = glm::cross(heading, WorldUp);
			const float lane = ReachAlong(*ownBox, transform, across) + ReachAlong(*box, *otherSpot, across);
			if (std::abs(glm::dot(toOther, across)) > lane)
				continue;
		}

		const float into = glm::dot(glm::vec3(body.velocity.x, 0.0f, body.velocity.z), way);
		if (into <= 0.0f)
			continue;
		const float share = 1.0f - glm::smoothstep(WalkStopsShortOf, WalkStopsShortOf + WalkSlowsFrom, gap);
		glm::vec3 change = -way * (into * share);
		if (goesRound)
		{
			// Round the side he is already heading for (head-on: his right)
			glm::vec3 aside = glm::cross(way, WorldUp);
			const glm::vec3 flat(body.velocity.x, 0.0f, body.velocity.z);
			if (glm::dot(flat, aside) < -0.05f * glm::length(flat))
				aside = -aside;
			change += aside * (into * share);
		}
		body.velocity.x += change.x;
		body.velocity.z += change.z;
	}

	// Turned round a fighter he goes no faster than he was asked to (the seventh review: +37% while stepping aside)
	const float speedNow = glm::length(glm::vec2(body.velocity.x, body.velocity.z));
	if (speedNow > speedAsked && speedNow > 1e-4f)
	{
		body.velocity.x *= speedAsked / speedNow;
		body.velocity.z *= speedAsked / speedNow;
	}
}

void SlideOffCharacters(EntityManager& entityManager, unsigned int entityID, TransformComponent& transform, float deltaTime)
{
	glm::vec3 wayOff;
	if (TryFindCharacterBelow(entityManager, entityID, wayOff))
	{
		transform.position += wayOff * (SlideOffSpeed * deltaTime);
		transform.isDirty = true;
	}
}

}

bool CharacterControllerSystem::IsOnTopOfCharacter(EntityManager& entityManager, unsigned int entityID)
{
	glm::vec3 wayOff;
	return TryFindCharacterBelow(entityManager, entityID, wayOff);
}

void CharacterControllerSystem::Update(EntityManager& entityManager, float deltaTime, const glm::vec3& cameraForward)
{
	for (CharacterControllerComponent& controller : entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		const unsigned int entityID = entityManager.GetEntityIDForComponent(controller);

		TransformComponent*   transform = entityManager.GetComponent<TransformComponent>(entityID);
		PhysicsBodyComponent* body      = entityManager.GetComponent<PhysicsBodyComponent>(entityID);

		// The reason is reported once when the game starts (ReportProblemsBeforePlay), not every frame
		if (!transform || !body || body->isKinematic)
			continue;

		// Locked on, the keys move the player towards and around the enemy (as in souls-likes), whatever angle the
		// camera watches the fight from (see FollowCameraComponent::lockOnSideDegrees)
		if (controller.isPlayerControlled && !controller.isHeldByCutscene)
		{
			glm::vec3 lockedPoint;
			const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(entityID);
			const bool isLocked = lockOn && LockOnSystem::TryGetTargetAimPoint(entityManager, *lockOn, lockedPoint);
			const glm::vec3 toLocked = isLocked ? KeepOnlyHorizontalPart(lockedPoint - transform->position) : glm::vec3(0.0f);
			ReadPlayerInput(controller, glm::length(toLocked) > SmallestUsableLength ? toLocked : cameraForward, deltaTime);
		}

		// An empty stamina bar stops running (walking is free)
		if (controller.wantsToRun && !StaminaSystem::HasStaminaLeft(entityManager, entityID))
			controller.wantsToRun = false;

		SlideOffCharacters(entityManager, entityID, *transform, deltaTime);

		if (controller.isDrivenByAction)
		{
			SecondsSinceAction()[entityID] = 0.0f;
			continue;
		}
		if (auto since = SecondsSinceAction().find(entityID); since != SecondsSinceAction().end())
			since->second += deltaTime;

		MoveBody(*body, *transform, controller, deltaTime);
		// (the enemies too: knights fighting each other closed to 1.1 m and their bodies and capes passed into each other)
		glm::vec3 lockedPoint;
		// (a beast that turns in a circle goes round a fighter too: stopped dead against him, a charging horse stood on
		// the king's flank for a second - the horseman's review, round 12)
		KeepOffFighters(entityManager, entityID, *transform, *body,
			(controller.isPlayerControlled && !TryGetPointToFace(entityManager, entityID, controller, lockedPoint))
			|| controller.turnRadius > 0.0f, controller.turnRadius > 0.0f ? &controller : nullptr);

		const float turnSeconds = deltaTime * GetTurnShare(entityID, controller.releaseTurnSeconds) * GetBeastTurnShare(controller, glm::length(KeepOnlyHorizontalPart(body->velocity)));
		glm::vec3 pointToFace;
		if (TryGetPointToFace(entityManager, entityID, controller, pointToFace))
			TurnTowardsPoint(*transform, controller, pointToFace, turnSeconds);
		else
			TurnTowardsMoveDirection(*transform, controller, turnSeconds);
	}
}

bool CharacterControllerSystem::TryGetLockedPoint(EntityManager& entityManager, unsigned int entityID, glm::vec3& outPoint)
{
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(entityID);
	return controller && TryGetPointToFace(entityManager, entityID, *controller, outPoint);
}

bool CharacterControllerSystem::IsFacingLockedTarget(EntityManager& entityManager, unsigned int entityID)
{
	const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(entityID);

	glm::vec3 pointToFace;
	return controller && TryGetPointToFace(entityManager, entityID, *controller, pointToFace);
}

bool CharacterControllerSystem::TryFindPlayer(EntityManager& entityManager, unsigned int& outEntityID)
{
	for (CharacterControllerComponent& controller : entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		if (!controller.isPlayerControlled)
			continue;

		outEntityID = entityManager.GetEntityIDForComponent(controller);
		return true;
	}

	return false;
}

void CharacterControllerSystem::AddWithRequiredComponents(EntityManager& entityManager, unsigned int entityID)
{
	entityManager.AddComponent<CharacterControllerComponent>(entityID);

	AddPhysicsBodyIfMissing(entityManager, entityID);
	AddBoxColliderIfMissing(entityManager, entityID);
}

void CharacterControllerSystem::ReportProblemsBeforePlay(EntityManager& entityManager)
{
	for (CharacterControllerComponent& controller : entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		const unsigned int entityID = entityManager.GetEntityIDForComponent(controller);
		const std::string name      = GetEntityName(entityManager, entityID);

		const PhysicsBodyComponent* body = entityManager.GetComponent<PhysicsBodyComponent>(entityID);

		if (!body)
			SUNTA_ENGINE_LOG_ERROR("Character Controller on '{0}' needs a Physics Body component, the character will not move", name);
		else if (body->isKinematic)
			SUNTA_ENGINE_LOG_ERROR("Character Controller on '{0}': turn off 'isKinematic' on its Physics Body, the character will not move", name);

		if (!entityManager.GetComponent<BoxColliderComponent>(entityID))
			SUNTA_ENGINE_LOG_WARNING("Character Controller on '{0}' has no Box Collider, the character will fall through the floor", name);
	}
}

}
