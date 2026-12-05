#include "Core/SuntaPreCompiled.h"
#include "FollowCameraSystem.h"
#include "CharacterActionsComponent.h"
#include "CharacterControllerComponent.h"
#include "TerrainSystem.h"

#include <cmath>
#include <optional>
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>

#include "CharacterControllerSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "LockOnSystem.h"
#include "SightBlockers.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Physics/CollisionShapes.h"
#include "Physics/Raycast.h"

namespace Sunta
{

namespace
{

using namespace GameplayMath;

// ========== Numbers used below ==========

// A camera pushed by a wall stays this far from it, so the wall is not cut open by the near plane of the camera
constexpr float WallMargin = 0.25f;

// A camera pushed by a wall never comes closer to the player than this
constexpr float MinDistanceFromPivot = 0.4f;
// A hit nearer than this is a collider the pivot is inside of (see GetFreeDistance)
constexpr float StartsInsideDistance = 0.05f;
// How many see-through colliders one look past the player may go through
constexpr int   MostPassedThrough    = 8;

// How quickly the camera moves back out after a wall stopped pushing it
constexpr float DistanceReturnSharpness = 4.0f; // (6: after a wall it shot back out at 0.4 m a frame)
// (in the crypt, 2026-12-04, the user: by the throne and the court the camera "glitched, changing quickly and strangely" -
// every frame a thin edge was hit or missed, the camera jumped in and slid out, and the rise tilted the view by the
// jumped-in distance: 13 to 75 degrees in a frame)
constexpr float SnapInBelow            = 0.8f;  // pushed in to less than this part of where it is: in at once (never hidden)
constexpr float DistanceInSharpness    = 25.0f; // ...otherwise it glides in quickly
constexpr float FreeBeforeMovingOut    = 0.15f; // seconds the view must stay free before the camera moves back out
constexpr float PitchDistanceSharpness = 8.0f;
constexpr float RayRadius              = 0.2f;  // the view is tested along 5 lines this far apart: a thin edge is no flicker
constexpr float RiseLetGoFrom          = 0.9f;  // a rise is kept until the view is this free without it
constexpr float PunchInSharpness        = 9.0f; // how quickly the camera glides in for a finisher

// Something low behind the player (a heap of rubble, a low wall) would push the camera into the player's head: it rises
// over it instead, looking down at the player, when rising one of these heights clears most of the view. It goes up
// quickly and comes down slowly
// (high heaps of rubble: 2.4 m left it at the neck; above 2.4 m it looked down from above at the player by a throne or a
// wall, the user, 2026-12-04: "it shouldn't change like that, just stay as it normally is" - the camera comes in instead)
constexpr float RiseSteps[]          = { 0.6f, 1.2f, 1.8f, 2.4f };
constexpr float RiseIsWorthFrom      = 0.75f; // pushed in to less than this part of the distance: try rising
constexpr float RiseClearsFrom       = 0.9f;  // rising helps when the view is then this free
constexpr float RiseBetterBy         = 1.5f;  // ...or, when nothing clears it, when it frees this much more of it
constexpr float RiseUpSharpness      = 7.0f;
constexpr float RiseDownSharpness    = 2.5f;

// The view never looks straight up or down, there the "up" of the camera has no meaning
constexpr float MaxViewPitchDegrees = 89.0f;

// What every camera needs to know about the current frame
struct FrameInfo
{
	EntityManager&           entityManager;
	unsigned int             playerEntityID;
	glm::vec3                playerPosition;
	std::optional<glm::vec3> lockedTargetAimPoint; // the enemy the player is locked on to, if any
	glm::vec2                lookDelta;
	float                    deltaTime;
};

// ========== Where the camera looks ==========

// The limits are kept the right way round, even when someone types a minimum above the maximum
float GetClampedPitch(const FollowCameraComponent& follow, float pitch)
{
	const float lowest  = glm::min(follow.minPitchDegrees, follow.maxPitchDegrees);
	const float highest = glm::max(follow.minPitchDegrees, follow.maxPitchDegrees);

	return glm::clamp(pitch, lowest, highest);
}

// The first frame: the camera looks the way its entity was placed in the editor, and starts right at the player
void StartFromCurrentView(FollowCameraComponent& follow, const TransformComponent& cameraTransform, const glm::vec3& pivot)
{
	const glm::vec3 forward = glm::normalize(cameraTransform.rotationQuaternion) * DefaultForward;

	// The offsets of the view are not part of where the camera is turned to, so they are taken off
	follow.yawDegrees      = WrapDegrees(GetYawToFace(forward) - follow.viewYawOffsetDegrees);
	follow.pitchDegrees    = GetClampedPitch(follow, GetPitchOf(forward) - follow.viewPitchOffsetDegrees);
	follow.currentDistance = follow.distance;
	follow.pivot           = pivot;
	follow.isInitialized   = true;
}

void TurnWithMouse(FollowCameraComponent& follow, const glm::vec2& lookDelta)
{
	// The mouse moved up gives a positive delta, and looking up is a smaller pitch
	const float pitchDirection = follow.invertY ? 1.0f : -1.0f;

	const float yaw   = follow.yawDegrees   - lookDelta.x * follow.mouseSensitivity;
	const float pitch = follow.pitchDegrees + lookDelta.y * follow.mouseSensitivity * pitchDirection;

	follow.yawDegrees   = WrapDegrees(yaw);
	follow.pitchDegrees = GetClampedPitch(follow, pitch);
}

// Behind the player, looking at the locked enemy over the player's shoulder
void TurnTowardsLockedTarget(FollowCameraComponent& follow, const glm::vec3& targetAimPoint, float deltaTime)
{
	const glm::vec3 horizontalToTarget = KeepOnlyHorizontalPart(targetAimPoint - follow.pivot);

	// An enemy right above or below the player has no side to turn to
	if (glm::length(horizontalToTarget) < SmallestUsableLength)
		return;

	// (swung around the player by lockOnSideDegrees: the enemy is seen beside him, not behind his back)
	const float wantedYaw   = WrapDegrees(GetYawToFace(horizontalToTarget) + follow.lockOnSideDegrees);
	const float wantedPitch = GetClampedPitch(follow, follow.lockOnPitchDegrees);

	follow.yawDegrees   = SmoothAngle(follow.yawDegrees,   wantedYaw,   follow.lockOnSharpness, deltaTime);
	follow.pitchDegrees = SmoothValue(follow.pitchDegrees, wantedPitch, follow.lockOnSharpness, deltaTime);
}

// ========== Walls ==========

// Where the camera wants to be, as a step away from the pivot (behind the player, and to the side with a shoulder offset)
glm::vec3 GetCameraOffset(const FollowCameraComponent& follow, const glm::vec3& forward)
{
	const glm::vec3 right = glm::cross(GetHorizontalDirectionOrDefault(forward), WorldUp);

	return right * follow.shoulderOffset - forward * follow.distance;
}

// How far from the pivot the camera can be without a wall in between, as a part of 'follow.distance'
// (the camera moves along the line from the pivot to 'cameraOffset', and the offset shrinks with it)
float GetFreeDistanceAlong(const FrameInfo& frame, const FollowCameraComponent& follow, const glm::vec3& cameraOffset,
	const glm::vec3& originOffset)
{
	const float wantedLength = glm::length(cameraOffset);

	if (wantedLength < SmallestUsableLength)
		return follow.distance;

	Ray ray;
	ray.origin    = follow.pivot + originOffset;
	ray.direction = cameraOffset / wantedLength;

	// The player is ignored: the pivot is inside its collider. So is the fog of a boss arena: it is a wall for the
	// player, not for the camera (fighting just inside the gate, the camera would come up behind the player's head),
	// and so are colliders that don't block the camera (unseen walls at the edge of an arena): up to two of them
	auto isSeeThrough = [&frame](unsigned int entityID)
	{
		const BoxColliderComponent* collider = frame.entityManager.GetComponent<BoxColliderComponent>(entityID);
		// (and a trigger is nothing to see past)
		// (nor does any character: by the throne the camera rose over the court's butler and looked down on the king's
		// head, the user, 2026-12-04 - a body in front of the lens is seen through, as in souls-likes)
		return frame.entityManager.GetComponent<FogGateComponent>(entityID) || (collider && (!collider->blocksCamera || collider->isTrigger))
			|| frame.entityManager.GetComponent<CharacterControllerComponent>(entityID) || frame.entityManager.GetComponent<CharacterActionsComponent>(entityID);
	};
	const float reach = wantedLength + WallMargin;
	// (and so is what the pivot itself is inside: the player standing on a heap of rubble has its collider around his
	// head, every ray "hit" it at once and the camera sat at his neck)
	auto isPassedThrough = [&isSeeThrough](const RaycastHit& hit) { return hit.distance < StartsInsideDistance || isSeeThrough(hit.entityID); };
	// (any number of them in a row, up to a few: in a corner of an arena two unseen walls overlap a heap of rubble)
	RaycastHit hit;
	std::vector<unsigned int> ignored = { frame.playerEntityID };
	for (int passed = 0; ; ++passed)
	{
		if (!Physics::Raycast(frame.entityManager, ray, reach, SightBlockingLayers, ignored, hit))
			return follow.distance;
		if (passed >= MostPassedThrough || !isPassedThrough(hit))
			break;
		ignored.push_back(hit.entityID);
	}

	const float freeLength = glm::clamp(hit.distance - WallMargin, MinDistanceFromPivot, wantedLength);

	return follow.distance * freeLength / wantedLength;
}

// The same along five parallel lines (the middle one and four around it): the nearest wall of them - a thick line, so
// the corner of a throne or a thin column is either in the way or not, not every other frame
float GetFreeDistance(const FrameInfo& frame, const FollowCameraComponent& follow, const glm::vec3& cameraOffset)
{
	float freeDistance = GetFreeDistanceAlong(frame, follow, cameraOffset, glm::vec3(0.0f));
	const float length = glm::length(cameraOffset);
	if (length < SmallestUsableLength)
		return freeDistance;

	const glm::vec3 along = cameraOffset / length;
	glm::vec3 side = glm::cross(along, WorldUp);
	side = glm::length(side) > SmallestUsableLength ? glm::normalize(side) : glm::vec3(1.0f, 0.0f, 0.0f);
	const glm::vec3 up = glm::normalize(glm::cross(side, along));
	for (const glm::vec3& offset : { side, -side, up, -up })
		freeDistance = glm::min(freeDistance, GetFreeDistanceAlong(frame, follow, cameraOffset, offset * RayRadius));

	return freeDistance;
}

// How high the camera should rise over something low behind the player (0: not at all), and how far it may be then
float ChooseRise(const FrameInfo& frame, const FollowCameraComponent& follow, const glm::vec3& cameraOffset, float freeDistance,
	float& outFreeDistance)
{
	outFreeDistance = freeDistance;
	// (once risen it stays up until the view is clearly free: at the edge it pumped up and down every few frames)
	const float worthFrom = follow.wantedRise > 0.0f ? RiseLetGoFrom : RiseIsWorthFrom;
	if (follow.distance < SmallestUsableLength || freeDistance >= follow.distance * worthFrom)
		return 0.0f;

	// (when no height clears the view, the one that frees it most - backed into a corner between heaps of rubble the
	// camera stayed at the player's neck)
	float bestRise = 0.0f;
	float bestFree = freeDistance;
	for (float rise : RiseSteps)
	{
		// (nothing above the player's head either: a ceiling or an arch)
		Ray up;
		up.origin    = follow.pivot;
		up.direction = WorldUp;
		RaycastHit hit;
		// (what the pivot is inside of is no ceiling: standing in the box of a heap of rubble the camera never rose)
		if (Physics::Raycast(frame.entityManager, up, rise + WallMargin, SightBlockingLayers, frame.playerEntityID, hit)
		    && hit.distance >= StartsInsideDistance)
			break;

		const float raisedFree = GetFreeDistance(frame, follow, cameraOffset + WorldUp * rise);
		if (raisedFree >= follow.distance * RiseClearsFrom)
		{
			outFreeDistance = raisedFree;
			return rise;
		}
		if (raisedFree > bestFree * RiseBetterBy)
		{
			bestFree = raisedFree;
			bestRise = rise;
		}
	}
	outFreeDistance = bestFree;
	return bestRise;
}

void UpdateRise(FollowCameraComponent& follow, float wantedRise, float deltaTime)
{
	const float sharpness = wantedRise > follow.currentRise ? RiseUpSharpness : RiseDownSharpness;
	follow.currentRise = SmoothValue(follow.currentRise, wantedRise, sharpness, deltaTime);
}

// A wall pushes the camera in at once (the player must never be hidden), the camera moves back out smoothly
void UpdateDistance(FollowCameraComponent& follow, float freeDistance, float deltaTime)
{
	// Drawn in for a big moment: it glides to the nearer distance (a wall still pushes at once)
	if (follow.punchInLeft > 0.0f)
	{
		follow.punchInLeft -= deltaTime;
		const float wanted = glm::min(freeDistance, follow.distance * (1.0f - follow.punchInAmount));
		if (freeDistance < follow.currentDistance)
			follow.currentDistance = freeDistance;
		else
			follow.currentDistance = SmoothValue(follow.currentDistance, wanted, PunchInSharpness, deltaTime);
		return;
	}

	if (freeDistance < follow.currentDistance)
	{
		follow.freeSeconds = 0.0f;
		// (far in at once: the player is never hidden; a little in, a quick glide)
		if (freeDistance < follow.currentDistance * SnapInBelow)
			follow.currentDistance = freeDistance;
		else
			follow.currentDistance = SmoothValue(follow.currentDistance, freeDistance, DistanceInSharpness, deltaTime);
		return;
	}
	// Out only when the view has stayed free for a moment (a thin edge passing by doesn't pull it back and forth)
	follow.freeSeconds += deltaTime;
	if (follow.freeSeconds >= FreeBeforeMovingOut)
		follow.currentDistance = SmoothValue(follow.currentDistance, freeDistance, DistanceReturnSharpness, deltaTime);
}

// ========== Looking along a direction ==========

// The rotation of an entity that looks along 'forward' (its -Z axis) with +Y up
glm::quat MakeRotationLookingAlong(const glm::vec3& forward)
{
	const glm::vec3 right = glm::normalize(glm::cross(forward, WorldUp));
	const glm::vec3 up    = glm::cross(right, forward);

	return glm::quat_cast(glm::mat3(right, up, -forward));
}

// The view of the camera: where it is turned to, plus the offsets that move the player around the screen (and the shake)
glm::vec3 GetViewDirection(const FollowCameraComponent& follow, const glm::vec2& shakeDegrees = glm::vec2(0.0f))
{
	const float yaw   = follow.yawDegrees + follow.viewYawOffsetDegrees + shakeDegrees.x;
	const float pitch = glm::clamp(follow.pitchDegrees + follow.viewPitchOffsetDegrees + shakeDegrees.y, -MaxViewPitchDegrees, MaxViewPitchDegrees);

	return GetDirectionFromYawAndPitch(yaw, pitch);
}

// ========== Shaking ==========

// A smooth wobble between -1 and 1: waves of unrelated speeds added up, so it never repeats visibly
float Wobble(float seconds, float frequency, float seed)
{
	const float t = seconds * frequency;
	return (std::sin(t + seed) + 0.6f * std::sin(t * 2.13f + seed * 3.1f) + 0.3f * std::sin(t * 4.37f + seed * 7.7f)) / 1.9f;
}

// How far the shake turns the view now (degrees: yaw, pitch, roll). The shake fades away by itself
glm::vec3 UpdateShake(FollowCameraComponent& follow, float deltaTime)
{
	if (follow.shakeTrauma <= 0.0f)
		return glm::vec3(0.0f);

	follow.shakeSeconds += deltaTime;
	const float strength = follow.shakeTrauma * follow.shakeTrauma * follow.shakeDegrees;
	follow.shakeTrauma   = glm::max(follow.shakeTrauma - follow.shakeFadePerSecond * deltaTime, 0.0f);

	return strength * glm::vec3(Wobble(follow.shakeSeconds, follow.shakeFrequency, 0.0f),
	                            Wobble(follow.shakeSeconds, follow.shakeFrequency, 11.0f),
	                            0.5f * Wobble(follow.shakeSeconds, follow.shakeFrequency, 23.0f));
}

// ========== Placing the camera ==========

// How far above a terrain's ground the camera stays (meters)
constexpr float CameraAboveGround = 0.5f;

void PlaceCamera(TransformComponent& cameraTransform, const FollowCameraComponent& follow, const glm::vec3& cameraOffset,
	const glm::vec3& shakeDegrees)
{
	// 'currentDistance' is shorter than 'distance' while a wall pushes the camera, the whole offset shrinks with it
	const float shrink = follow.distance > SmallestUsableLength ? follow.currentDistance / follow.distance : 1.0f;

	// (risen over something, it looks down at the pivot as much more as it rose)
	// (by the smoothed distance: pushed in at once, it tilted 13 to 75 degrees in a frame)
	const float riseDegrees = glm::degrees(std::atan2(follow.currentRise, glm::max(follow.pitchDistance, SmallestUsableLength)));
	const glm::vec3 viewDirection = GetViewDirection(follow, glm::vec2(shakeDegrees.x, shakeDegrees.y + riseDegrees));

	cameraTransform.position           = follow.pivot + cameraOffset * shrink + WorldUp * follow.currentRise;
	cameraTransform.rotationQuaternion = glm::angleAxis(glm::radians(shakeDegrees.z), viewDirection) * MakeRotationLookingAlong(viewDirection);

	// The Inspector shows the angles, so they follow the quaternion
	cameraTransform.SyncEulerFromQuaternion();
	cameraTransform.isDirty = true;
}

void UpdateCamera(const FrameInfo& frame, FollowCameraComponent& follow, TransformComponent& cameraTransform)
{
	const glm::vec3 wantedPivot = frame.playerPosition + WorldUp * follow.pivotHeight;

	if (!follow.isInitialized)
		StartFromCurrentView(follow, cameraTransform, wantedPivot);
	else
		follow.pivot = SmoothPoint(follow.pivot, wantedPivot, follow.followSharpness, frame.deltaTime);

	// While locked on, the mouse switches enemies, so it doesn't turn the camera
	if (frame.lockedTargetAimPoint)
		TurnTowardsLockedTarget(follow, *frame.lockedTargetAimPoint, frame.deltaTime);
	else
		TurnWithMouse(follow, frame.lookDelta);

	const glm::vec3 orbitDirection = GetDirectionFromYawAndPitch(follow.yawDegrees, follow.pitchDegrees);
	const glm::vec3 cameraOffset   = GetCameraOffset(follow, orbitDirection);

	float freeDistance = GetFreeDistance(frame, follow, cameraOffset);
	const float rise = ChooseRise(frame, follow, cameraOffset, freeDistance, freeDistance);
	follow.wantedRise = rise;
	UpdateRise(follow, rise, frame.deltaTime);
	// (while it rises the old pushed-in distance holds, so it doesn't swing out before it is up)
	if (follow.currentRise > rise * 0.6f || rise <= 0.0f)
		UpdateDistance(follow, freeDistance, frame.deltaTime);
	else
		UpdateDistance(follow, glm::min(freeDistance, GetFreeDistance(frame, follow, cameraOffset + WorldUp * follow.currentRise)), frame.deltaTime);
	follow.pitchDistance = follow.pitchDistance > 0.0f
		? SmoothValue(follow.pitchDistance, follow.currentDistance, PitchDistanceSharpness, frame.deltaTime) : follow.currentDistance;
	PlaceCamera(cameraTransform, follow, cameraOffset, UpdateShake(follow, frame.deltaTime));

	// Over the hills of a terrain the camera stays above the ground (walls push it in, ground lifts it up) and
	// looks at the pivot from there
	float ground = 0.0f;
	if (TerrainSystem::TryGetHeight(frame.entityManager, cameraTransform.position.x, cameraTransform.position.z, ground)
	    && cameraTransform.position.y < ground + CameraAboveGround)
	{
		cameraTransform.position.y = ground + CameraAboveGround;
		const glm::vec3 toPivot = follow.pivot - cameraTransform.position;
		if (glm::length(toPivot) > SmallestUsableLength)
		{
			cameraTransform.rotationQuaternion = MakeRotationLookingAlong(glm::normalize(toPivot));
			cameraTransform.SyncEulerFromQuaternion();
		}
		cameraTransform.isDirty = true;
	}
}

}

void FollowCameraSystem::Update(EntityManager& entityManager, float deltaTime, const glm::vec2& lookDelta)
{
	unsigned int playerEntityID = 0;

	// The reason is reported once when the game starts (ReportProblemsBeforePlay), not every frame
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerEntityID))
		return;

	const TransformComponent* playerTransform = entityManager.GetComponent<TransformComponent>(playerEntityID);
	if (!playerTransform)
		return;

	FrameInfo frame = { entityManager, playerEntityID, playerTransform->position, std::nullopt, lookDelta, deltaTime };

	glm::vec3 lockedTargetAimPoint;
	const LockOnComponent* lockOn = entityManager.GetComponent<LockOnComponent>(playerEntityID);

	if (lockOn && LockOnSystem::TryGetTargetAimPoint(entityManager, *lockOn, lockedTargetAimPoint))
		frame.lockedTargetAimPoint = lockedTargetAimPoint;

	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
	{
		const unsigned int cameraEntityID = entityManager.GetEntityIDForComponent(follow);

		// The camera moves its own entity, so on the player it would push the player around (reported at the start of the game)
		if (cameraEntityID == playerEntityID)
			continue;

		TransformComponent* cameraTransform = entityManager.GetComponent<TransformComponent>(cameraEntityID);
		if (!cameraTransform)
			continue;

		UpdateCamera(frame, follow, *cameraTransform);
	}
}

void FollowCameraSystem::PunchIn(EntityManager& entityManager, float amount, float seconds)
{
	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
	{
		follow.punchInAmount = glm::clamp(amount, 0.0f, 0.9f);
		follow.punchInLeft   = seconds;
	}
}

void FollowCameraSystem::Shake(EntityManager& entityManager, float strength)
{
	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
		follow.shakeTrauma = glm::clamp(follow.shakeTrauma + strength, 0.0f, 1.0f);
}

void FollowCameraSystem::ShakeFrom(EntityManager& entityManager, float strength, const glm::vec3& worldPosition, float radius)
{
	unsigned int playerEntityID = 0;
	if (radius <= 0.0f || !CharacterControllerSystem::TryFindPlayer(entityManager, playerEntityID))
		return;

	const TransformComponent* player = entityManager.GetComponent<TransformComponent>(playerEntityID);
	if (!player)
		return;

	const float closeness = 1.0f - glm::length(player->position - worldPosition) / radius;
	if (closeness > 0.0f)
		Shake(entityManager, strength * closeness);
}

void FollowCameraSystem::AddWithRequiredComponents(EntityManager& entityManager, unsigned int entityID)
{
	entityManager.AddComponent<FollowCameraComponent>(entityID);

	if (!entityManager.GetComponent<CameraComponent>(entityID))
		entityManager.AddComponent<CameraComponent>(entityID);
}

void FollowCameraSystem::ReportProblemsBeforePlay(EntityManager& entityManager)
{
	bool hasFollowCamera = false;

	unsigned int playerEntityID = 0;
	const bool   hasPlayer      = CharacterControllerSystem::TryFindPlayer(entityManager, playerEntityID);

	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
	{
		hasFollowCamera = true;

		const unsigned int entityID = entityManager.GetEntityIDForComponent(follow);
		const std::string  name     = GetEntityName(entityManager, entityID);

		const CameraComponent* camera = entityManager.GetComponent<CameraComponent>(entityID);

		if (hasPlayer && entityID == playerEntityID)
			SUNTA_ENGINE_LOG_ERROR("Follow Camera on '{0}' is on the player itself: it would move the player. Put it on a separate entity with a Camera component", name);
		else if (!camera)
			SUNTA_ENGINE_LOG_ERROR("Follow Camera on '{0}' needs a Camera component, the game will not be drawn from it", name);
		else if (!camera->isActive)
			SUNTA_ENGINE_LOG_WARNING("Follow Camera on '{0}': its Camera component is not active, the game will not be drawn from it", name);
	}

	if (hasFollowCamera && !hasPlayer)
		SUNTA_ENGINE_LOG_ERROR("Follow Camera has nothing to follow: no entity has a Character Controller with 'isPlayerControlled' turned on");
}

}
