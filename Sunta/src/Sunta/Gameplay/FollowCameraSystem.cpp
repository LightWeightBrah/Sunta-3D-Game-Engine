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
#include "ClimbSystem.h"
#include "TetherSystem.h"
#include "EntityName.h"
#include "GameplayMath.h"
#include "LockOnSystem.h"
#include "SightBlockers.h"
#include "Core/Log.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Physics/CollisionShapes.h"
#include "Physics/Raycast.h"
#include "Scene/EntityHierarchy.h"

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
constexpr float RayRadius              = 0.35f; // the view is tested along 5 lines this far apart: a thin edge is no flicker
                                                // (0.2: swinging round past a column the lens grazed it, a frame of stone)
constexpr float RiseLetGoFrom          = 0.9f;  // a rise is kept until the view is this free without it
constexpr float PunchInSharpness        = 9.0f; // how quickly the camera glides in for a finisher

// Something low behind the player (a heap of rubble, a low wall) would push the camera into the player's head: it rises
// over it instead, looking down at the player, when rising one of these heights clears most of the view. It goes up
// quickly and comes down slowly
// (high heaps of rubble: 2.4 m left it at the neck; above 2.4 m it looked down from above at the player by a throne or a
// wall, the user, 2026-12-04: "it shouldn't change like that, just stay as it normally is" - the camera comes in instead)
// (the heights tried; 'maxRise' limits them: 4 m for the high heaps of rubble of one game, 2.4 m in another)
constexpr float RiseSteps[]          = { 0.6f, 1.2f, 1.8f, 2.4f, 3.2f, 4.0f };
constexpr float RiseIsWorthFrom      = 0.75f; // pushed in to less than this part of the distance: try rising
constexpr float RiseClearsFrom       = 0.9f;  // rising helps when the view is then this free
constexpr float RiseBetterBy         = 1.5f;  // ...or, when nothing clears it, when it frees this much more of it
constexpr float RiseUpSharpness      = 7.0f;
constexpr float RiseDownSharpness    = 2.5f;

// Pushed in very close (a column or a wall right behind the player): the camera rises over his head, looking down
// on him, the closer the higher; closer still the player (and what he holds) is hidden, as souls-likes do, instead of
// the inside of his helmet filling the screen (the review, 2026-12-05: 0.4 m from the king beside a column)
constexpr float CloseFromDistance   = 1.2f;  // nearer than this (meters from the pivot) it starts to rise
constexpr float CloseRise           = 0.55f; // how high over the pivot at the nearest
constexpr float CloseRiseSharpness  = 10.0f;
// (nearer than FollowCameraComponent::hidePlayerWithin the player isn't drawn: 1 m in Grave Crown, 0.8 m: his cape filled the view)
// ...and pushed in to less than a part of its distance (a wall or a column behind him: 2.7 m along a wall it showed
// half a screen of smeared stone, the review 2026-12-07) it swings round him to more room: the turns it tries
// (degrees, the nearest first), how much more room makes one worth it, how quickly it turns
constexpr float SwingWhenPinnedBelow = 0.6f;
constexpr float SwingSteps[]        = { 30.0f, 60.0f, 90.0f };
constexpr float SwingBetterBy       = 1.6f;
constexpr float SwingSharpness      = 3.0f;
constexpr float SwingAtLeastBetterBy = 0.15f; // (or, a turn that frees it all, by at least this much)
// Nor does the camera slide flat along a wall beside it: it keeps this far off one to its sides (meters)
constexpr float SideClearance       = 0.35f;
// ...and with less room than this beside it (meters; looking flat along a wall, half the view is the wall's stone) it
// swings round the player toward the open room as well
constexpr float SideRoomWanted      = 2.0f;  // (1.2: a third of the view was still the wall)

// After a cutscene (TakeOverFrom) the camera keeps its view's tilt only within these (degrees, positive looks down)
// (30: a skip in a crane shot began play 3.9 m up looking steeply down on the player)
constexpr float HandOffLowestPitch  = 10.0f;
constexpr float HandOffHighestPitch = 18.0f;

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
	bool                     isClimbing = false; // the player holds on to a wall, a ledge or a rope (ClimbSystem)
};

// ========== Where the camera looks ==========

// The limits are kept the right way round, even when someone types a minimum above the maximum
// (while the player climbs it may look up farther, eased in with the climb: see climbMinPitchDegrees)
float GetClampedPitch(const FollowCameraComponent& follow, float pitch)
{
	const float lowestUsual = glm::min(follow.minPitchDegrees, follow.maxPitchDegrees);
	const float lowest  = glm::mix(lowestUsual, glm::min(lowestUsual, follow.climbMinPitchDegrees), follow.climbBlend);
	const float highest = glm::max(follow.minPitchDegrees, follow.maxPitchDegrees);

	return glm::clamp(pitch, lowest, highest);
}

// The first frame: the camera starts right at the player, behind him, looking the way he faces; the entity's place in
// the editor gives only how far down it looks (a camera placed looking the other way started in front of the player,
// and the first key walked him towards it)
void StartFromCurrentView(const FrameInfo& frame, FollowCameraComponent& follow, const TransformComponent& cameraTransform, const glm::vec3& pivot)
{
	const glm::vec3 forward = glm::normalize(cameraTransform.rotationQuaternion) * DefaultForward;

	float facingYaw = GetYawToFace(forward);
	const TransformComponent* player = follow.startBehindPlayer ? frame.entityManager.GetComponent<TransformComponent>(frame.playerEntityID) : nullptr;
	if (player)
	{
		const CharacterControllerComponent* controller = frame.entityManager.GetComponent<CharacterControllerComponent>(frame.playerEntityID);
		facingYaw = player->rotation.y - (controller ? controller->facingOffsetDegrees : 0.0f);
	}

	// The offsets of the view are not part of where the camera is turned to, so they are taken off
	follow.yawDegrees      = WrapDegrees(facingYaw - follow.viewYawOffsetDegrees);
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

// Climbing: once the mouse rests, behind him and turned to the wall he holds (he faces into it), looking a little down,
// so the holds around him are in view; turning the mouse takes over at once
void TurnTowardsClimbedWall(const FrameInfo& frame, FollowCameraComponent& follow)
{
	if (follow.climbRecenterSeconds <= 0.0f || follow.mouseRestSeconds < follow.climbRecenterSeconds)
		return;
	const TransformComponent* player = frame.entityManager.GetComponent<TransformComponent>(frame.playerEntityID);
	if (!player)
		return;
	const CharacterControllerComponent* controller = frame.entityManager.GetComponent<CharacterControllerComponent>(frame.playerEntityID);
	const float facingYaw = player->rotation.y - (controller ? controller->facingOffsetDegrees : 0.0f);
	follow.yawDegrees   = SmoothAngle(follow.yawDegrees, WrapDegrees(facingYaw - follow.viewYawOffsetDegrees), follow.climbSharpness, frame.deltaTime);
	follow.pitchDegrees = SmoothValue(follow.pitchDegrees, GetClampedPitch(follow, follow.climbPitchDegrees), follow.climbSharpness, frame.deltaTime);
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
	auto isSeeThrough = [&frame, &follow](unsigned int entityID)
	{
		const BoxColliderComponent* collider = frame.entityManager.GetComponent<BoxColliderComponent>(entityID);
		// (and a trigger is nothing to see past)
		// (nor does any character: by the throne the camera rose over the court's butler and looked down on the king's
		// head, the user, 2026-12-04 - a body in front of the lens is seen through, as in souls-likes)
		// (but once it has closed behind him the camera stays in the arena: from out in the fog the view was its mist,
		// blotches over the fight - the review 2026-12-11; fighting by the gate, the camera swings to the room instead)
		const FogGateComponent* fog = frame.entityManager.GetComponent<FogGateComponent>(entityID);
		if (fog)
			return !(fog->isClosed && fog->crossingSeconds < 0.0f);
		const bool isCharacter = frame.entityManager.GetComponent<CharacterControllerComponent>(entityID)
		                      || frame.entityManager.GetComponent<CharacterActionsComponent>(entityID);
		return (collider && (!collider->blocksCamera || collider->isTrigger)) || (isCharacter && !follow.charactersBlockView);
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
		if (rise > follow.maxRise + 0.01f)
			break;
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

// Very close to the player: up over his head (not through a ceiling), see CloseFromDistance
void UpdateCloseRise(const FrameInfo& frame, FollowCameraComponent& follow)
{
	const float closeness = glm::clamp(1.0f - follow.currentDistance / CloseFromDistance, 0.0f, 1.0f);
	float wanted = closeness * CloseRise;
	if (wanted > 0.0f)
	{
		Ray up;
		up.origin    = follow.pivot;
		up.direction = WorldUp;
		RaycastHit hit;
		if (Physics::Raycast(frame.entityManager, up, wanted + WallMargin, SightBlockingLayers, frame.playerEntityID, hit)
		    && hit.distance >= StartsInsideDistance)
			wanted = glm::max(hit.distance - WallMargin, 0.0f);
	}
	follow.closeRise = SmoothValue(follow.closeRise, wanted, CloseRiseSharpness, frame.deltaTime);
}

// Pinned close to the player (a column or a wall right behind him), the camera swings round him to the side with
// the most room - turning more each frame it stays pinned, as souls-likes do
// How much room the camera has to its sides at 'position' (looking back at the pivot): the nearest wall left or
// right of it, up to 'SideRoomWanted'
float GetSideRoom(const FrameInfo& frame, const FollowCameraComponent& follow, const glm::vec3& position)
{
	const glm::vec3 back = position - follow.pivot;
	if (glm::length(glm::vec2(back.x, back.z)) < SmallestUsableLength)
		return SideRoomWanted;
	const glm::vec3 side = glm::normalize(glm::cross(glm::normalize(glm::vec3(back.x, 0.0f, back.z)), WorldUp));
	float room = SideRoomWanted;
	for (float sign : { -1.0f, 1.0f })
	{
		Ray ray;
		ray.origin    = position;
		ray.direction = side * sign;
		RaycastHit hit;
		if (Physics::Raycast(frame.entityManager, ray, SideRoomWanted, SightBlockingLayers, frame.playerEntityID, hit))
		{
			const BoxColliderComponent* collider = frame.entityManager.GetComponent<BoxColliderComponent>(hit.entityID);
			if (collider && collider->blocksCamera && !collider->isTrigger)
				room = glm::min(room, hit.distance);
		}
	}
	return room;
}

void SwingTowardsRoom(const FrameInfo& frame, FollowCameraComponent& follow)
{
	if (follow.distance < SmallestUsableLength)
		return;

	// (how good a view from 'yaw' is, 0 to 1: free behind the player, and not flat along a wall beside the camera)
	auto roomAt = [&frame, &follow](float yaw)
	{
		const glm::vec3 offset = GetCameraOffset(follow, GetDirectionFromYawAndPitch(yaw, follow.pitchDegrees));
		const float free = GetFreeDistance(frame, follow, offset);
		const glm::vec3 position = follow.pivot + offset * (free / follow.distance);
		const float behind = free / (follow.distance * SwingWhenPinnedBelow);
		return glm::min(glm::min(behind, GetSideRoom(frame, follow, position) / SideRoomWanted), 1.0f);
	};
	const float room = roomAt(follow.yawDegrees);
	if (room >= 1.0f)
		return;

	float bestYaw  = follow.yawDegrees;
	float bestRoom = room;
	for (float step : SwingSteps)
	{
		for (float side : { -1.0f, 1.0f })
		{
			const float yaw       = WrapDegrees(follow.yawDegrees + side * step);
			const float roomThere = roomAt(yaw);
			if (roomThere >= glm::min(bestRoom * SwingBetterBy, 1.0f) && roomThere > bestRoom + SwingAtLeastBetterBy)
			{
				bestRoom = roomThere;
				bestYaw  = yaw;
			}
		}
		if (bestYaw != follow.yawDegrees)
			break;
	}
	follow.yawDegrees = SmoothAngle(follow.yawDegrees, bestYaw, SwingSharpness, frame.deltaTime);
}

// The player and everything on him (his sword) hidden while the camera is right at him, shown again after
void SetModelsShown(EntityManager& entityManager, unsigned int entityID, bool isShown, std::vector<unsigned int>& hidden)
{
	if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID); model && !isShown && model->isVisible)
	{
		model->isVisible = false;
		hidden.push_back(entityID);
	}
	for (unsigned int childID : EntityHierarchy::GetChildren(entityManager, entityID))
		SetModelsShown(entityManager, childID, isShown, hidden);
}

void ShowPlayer(const FrameInfo& frame, FollowCameraComponent& follow, bool isShown)
{
	if (isShown == follow.hiddenModels.empty())
		return;
	if (!isShown)
	{
		SetModelsShown(frame.entityManager, frame.playerEntityID, false, follow.hiddenModels);
		return;
	}
	for (unsigned int entityID : follow.hiddenModels)
	{
		if (ModelComponent* model = frame.entityManager.GetComponent<ModelComponent>(entityID))
			model->isVisible = true;
	}
	follow.hiddenModels.clear();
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
			// (but never through the wall it glides from: on a quick turn past a column the glide lagged into the stone)
			follow.currentDistance = glm::min(SmoothValue(follow.currentDistance, freeDistance, DistanceInSharpness, deltaTime),
			                                  freeDistance + WallMargin * 0.8f);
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
	const float rise        = follow.currentRise + follow.closeRise;
	// (close in, the rise over the head tilts the view as from a little farther: from 0.4 m it looked at the floor)
	const float riseDegrees = glm::degrees(std::atan2(follow.currentRise, glm::max(follow.pitchDistance, SmallestUsableLength))
	                                     + std::atan2(follow.closeRise, glm::max(follow.pitchDistance, CloseFromDistance)));
	const glm::vec3 viewDirection = GetViewDirection(follow, glm::vec2(shakeDegrees.x, shakeDegrees.y + riseDegrees));

	cameraTransform.position           = follow.pivot + cameraOffset * shrink + WorldUp * rise;
	cameraTransform.rotationQuaternion = glm::angleAxis(glm::radians(shakeDegrees.z), viewDirection) * MakeRotationLookingAlong(viewDirection);

	// The Inspector shows the angles, so they follow the quaternion
	cameraTransform.SyncEulerFromQuaternion();
	cameraTransform.isDirty = true;
}

// A wall just beside the camera (it looks along it): moved off it sideways, so the lens isn't in the stone's face
void KeepOffSideWalls(const FrameInfo& frame, const FollowCameraComponent& follow, TransformComponent& cameraTransform)
{
	const glm::vec3 back = cameraTransform.position - follow.pivot;
	if (glm::length(glm::vec2(back.x, back.z)) < SmallestUsableLength)
		return;
	const glm::vec3 side = glm::normalize(glm::cross(glm::normalize(glm::vec3(back.x, 0.0f, back.z)), WorldUp));
	glm::vec3 push(0.0f);
	for (float sign : { -1.0f, 1.0f })
	{
		Ray ray;
		ray.origin    = cameraTransform.position;
		ray.direction = side * sign;
		RaycastHit hit;
		if (Physics::Raycast(frame.entityManager, ray, SideClearance, SightBlockingLayers, frame.playerEntityID, hit)
		    && hit.distance > StartsInsideDistance)
		{
			const BoxColliderComponent* collider = frame.entityManager.GetComponent<BoxColliderComponent>(hit.entityID);
			if (collider && collider->blocksCamera && !collider->isTrigger)
				push -= ray.direction * (SideClearance - hit.distance);
		}
	}
	if (glm::length(push) <= 0.0f)
		return;
	cameraTransform.position += push;
	cameraTransform.isDirty = true;
}

void UpdateCamera(const FrameInfo& frame, FollowCameraComponent& follow, TransformComponent& cameraTransform)
{
	const glm::vec3 wantedPivot = frame.playerPosition + WorldUp * follow.pivotHeight;

	if (!follow.isInitialized)
		StartFromCurrentView(frame, follow, cameraTransform, wantedPivot);
	else
		follow.pivot = SmoothPoint(follow.pivot, wantedPivot, follow.followSharpness, frame.deltaTime);

	// While locked on, the mouse switches enemies, so it doesn't turn the camera
	if (frame.lockedTargetAimPoint)
		TurnTowardsLockedTarget(follow, *frame.lockedTargetAimPoint, frame.deltaTime);
	else
	{
		TurnWithMouse(follow, frame.lookDelta);
		follow.mouseRestSeconds = glm::length(frame.lookDelta) < 0.5f ? follow.mouseRestSeconds + frame.deltaTime : 0.0f;
		if (frame.isClimbing)
			TurnTowardsClimbedWall(frame, follow);
		// (pinned against a column or a wall it swings round to where there is room, unless the mouse turns it)
		if (glm::length(frame.lookDelta) < 0.5f)
			if (follow.avoidWalls)
				SwingTowardsRoom(frame, follow);
	}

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
	if (follow.avoidWalls)
		UpdateCloseRise(frame, follow);
	else
		follow.closeRise = 0.0f;
	ShowPlayer(frame, follow, follow.currentDistance >= follow.hidePlayerWithin);
	PlaceCamera(cameraTransform, follow, cameraOffset, UpdateShake(follow, frame.deltaTime));
	if (follow.avoidWalls)
		KeepOffSideWalls(frame, follow, cameraTransform);

	// Just after a cutscene: flying on from its last view (eased), instead of a jump
	if (follow.handOffLeft > 0.0f && follow.handOffSeconds > 0.0f)
	{
		follow.handOffLeft = glm::max(follow.handOffLeft - frame.deltaTime, 0.0f);
		const float linear = 1.0f - follow.handOffLeft / follow.handOffSeconds;
		const float blend  = linear * linear * (3.0f - 2.0f * linear);
		cameraTransform.position           = glm::mix(follow.handOffPosition, cameraTransform.position, blend);
		cameraTransform.rotationQuaternion = glm::slerp(follow.handOffRotation, cameraTransform.rotationQuaternion, blend);
		cameraTransform.SyncEulerFromQuaternion();
		cameraTransform.isDirty = true;
	}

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

namespace
{

// ========== Bodies in front of the lens ==========

// A character standing between the camera and the player (a golem filling the view) is seen through in a fine pattern,
// fading in and out, so the player is never lost behind it (the QA re-check, 2026-12-14)
constexpr float SeeThroughAmount   = 0.7f;   // the share of its pixels left out
constexpr float SeeThroughSpeed    = 4.0f;   // per second
constexpr float BodyRadiusMargin   = 0.25f;  // meters beyond its collider
constexpr float TallFromMeters     = 2.1f;   // a locked-on foe taller than this is framed whole...
constexpr float TallPullPerMeter   = 2.5f;   // ...drawn back this much per meter it is taller
constexpr float MostTallPull       = 3.0f;
constexpr float TallPullRise       = 0.3f;   // and up by this part of it
constexpr float TallPullSharpness  = 2.5f;   // eased in and out over about a second
constexpr float ClimbBlendSharpness = 3.0f;  // the climbing camera eased in and out over about a second
constexpr float NeverFadeWithin    = 2.5f;   // meters from the player: a body this close is never faded
constexpr float PlayerEndMargin    = 0.6f;   // a body right at the player (the one he fights) is not in front of the lens

void SetScreenDoor(EntityManager& entityManager, unsigned int entityID, float amount)
{
	if (ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID))
		model->screenDoor = amount;
	for (unsigned int childID : EntityHierarchy::GetChildren(entityManager, entityID))
		SetScreenDoor(entityManager, childID, amount);
}

float DistanceFromSegment(const glm::vec3& point, const glm::vec3& from, const glm::vec3& to, float& outAlong)
{
	const glm::vec3 line = to - from;
	const float lengthSquared = glm::dot(line, line);
	outAlong = lengthSquared > 0.0f ? glm::clamp(glm::dot(point - from, line) / lengthSquared, 0.0f, 1.0f) : 0.0f;
	return glm::length(point - (from + line * outAlong));
}

// How far to draw back for a locked-on foe of this height (its collider's), nothing for one a man's size
float GetTallPull(EntityManager& entityManager, unsigned int targetID)
{
	const BoxColliderComponent* box       = entityManager.GetComponent<BoxColliderComponent>(targetID);
	const TransformComponent*   transform = entityManager.GetComponent<TransformComponent>(targetID);
	if (!box || !transform)
		return 0.0f;
	const float height = box->halfExtents.y * 2.0f * transform->scale.y;
	return glm::clamp((height - TallFromMeters) * TallPullPerMeter, 0.0f, MostTallPull);
}

bool IsBetweenLensAndPlayer(EntityManager& entityManager, unsigned int entityID, const glm::vec3& camera, const glm::vec3& pivot)
{
	const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID);
	if (!transform)
		return false;
	// A body close to the player, or in the middle of a blow, is the fight itself: it is never faded (the review of the
	// horseman: a rider passing 1 m beside the king was 70% faded as his cut landed)
	if (glm::length(KeepOnlyHorizontalPart(transform->position - pivot)) < NeverFadeWithin)
		return false;
	if (const CharacterActionsComponent* actions = entityManager.GetComponent<CharacterActionsComponent>(entityID); actions && actions->IsAttacking())
		return false;

	glm::vec3 halfExtents(0.4f, 1.0f, 0.4f);
	glm::vec3 center = transform->position + glm::vec3(0.0f, 1.0f, 0.0f);
	if (const BoxColliderComponent* box = entityManager.GetComponent<BoxColliderComponent>(entityID))
	{
		halfExtents = box->halfExtents * transform->scale;
		center = transform->position + transform->rotationQuaternion * (box->localOffset * transform->scale);
	}
	// (its own box, turned as it is: by its longest side a 2.3 m horse counted as 2.8 m wide)
	const glm::vec3 right   = transform->rotationQuaternion * glm::vec3(1.0f, 0.0f, 0.0f);
	const glm::vec3 forward = transform->rotationQuaternion * glm::vec3(0.0f, 0.0f, 1.0f);
	const float length = glm::length(pivot - camera);
	// (along its height: the lens line may pass its head or its knees)
	for (float height = -halfExtents.y; height <= halfExtents.y; height += 0.5f)
	{
		const glm::vec3 point = center + glm::vec3(0.0f, height, 0.0f);
		float along = 0.0f;
		DistanceFromSegment(point, camera, pivot, along);
		const glm::vec3 off = camera + (pivot - camera) * along - point;
		const bool isInside = std::abs(glm::dot(off, right)) < halfExtents.x + BodyRadiusMargin
			&& std::abs(glm::dot(off, forward)) < halfExtents.z + BodyRadiusMargin;
		if (isInside && along * length < length - PlayerEndMargin)
			return true;
	}
	return false;
}

// How high a standing thing seen through (fadeBeforeCameraRadius, its origin at its foot) is taken to reach (meters)
constexpr float StandingReach = 3.5f;
// ...and seen through as well when it stands this near the lens, wherever it is in the picture: a pole at the edge of
// the screen filled a sixth of it, near black, while its banner (on the line to the king) was seen through - it read as
// broken (the visual review R2, N4)
constexpr float NearLensDistance = 2.0f;

// A swinging thing (ModelComponent::fadeBeforeCameraRadius) near the line from the lens to the player (the monastery QA:
// a censer swung through the lens)
bool IsSwingingBeforeLens(EntityManager& entityManager, unsigned int entityID, const glm::vec3& camera, const glm::vec3& pivot)
{
	const ModelComponent* model = entityManager.GetComponent<ModelComponent>(entityID);
	if (!model || model->fadeBeforeCameraRadius <= 0.0f)
		return false;
	const WorldMatrixComponent* world = entityManager.GetComponent<WorldMatrixComponent>(entityID);
	const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID);
	if (!world && !transform)
		return false;
	glm::vec3 position = world ? glm::vec3(world->matrix[3]) : transform->position;
	// A thing standing on the ground below the line (a pole, a banner, a brazier: its origin at its foot) reaches up
	// through it: measured across the ground only (the camp's banner pole stood 3 s between the lens and the king in a
	// fight - the visual review of 2026-12-15)
	const float lineBottom = glm::min(camera.y, pivot.y);
	if (position.y < lineBottom)
		position.y = glm::clamp(lineBottom, position.y, position.y + StandingReach);
	if (glm::length(position - camera) < NearLensDistance)
		return true;
	float along = 0.0f;
	const float length = glm::length(pivot - camera);
	return DistanceFromSegment(position, camera, pivot, along) < model->fadeBeforeCameraRadius && along * length < length - PlayerEndMargin;
}

bool IsSeenThrough(EntityManager& entityManager, unsigned int entityID, const glm::vec3& camera, const glm::vec3& pivot)
{
	if (entityManager.GetComponent<CharacterControllerComponent>(entityID))
		return IsBetweenLensAndPlayer(entityManager, entityID, camera, pivot);
	return IsSwingingBeforeLens(entityManager, entityID, camera, pivot);
}

void UpdateSeeThroughBodies(const FrameInfo& frame, FollowCameraComponent& follow, const glm::vec3& cameraPosition)
{
	for (const ModelComponent& model : frame.entityManager.GetAllComponents<ModelComponent>())
	{
		if (model.fadeBeforeCameraRadius <= 0.0f)
			continue;
		const unsigned int entityID = frame.entityManager.GetEntityIDForComponent(model);
		if (IsSwingingBeforeLens(frame.entityManager, entityID, cameraPosition, follow.pivot))
			follow.seeThroughBodies.try_emplace(entityID, 0.0f);
	}
	for (const CharacterControllerComponent& character : frame.entityManager.GetAllComponents<CharacterControllerComponent>())
	{
		const unsigned int entityID = frame.entityManager.GetEntityIDForComponent(character);
		if (entityID != frame.playerEntityID && IsBetweenLensAndPlayer(frame.entityManager, entityID, cameraPosition, follow.pivot))
			follow.seeThroughBodies.try_emplace(entityID, 0.0f);
	}
	for (auto it = follow.seeThroughBodies.begin(); it != follow.seeThroughBodies.end(); )
	{
		const bool isInFront = IsSeenThrough(frame.entityManager, it->first, cameraPosition, follow.pivot);
		const float wanted = isInFront ? SeeThroughAmount : 0.0f;
		const float step = SeeThroughSpeed * frame.deltaTime;
		it->second = glm::clamp(it->second + glm::clamp(wanted - it->second, -step, step), 0.0f, SeeThroughAmount);
		if (frame.entityManager.GetComponent<TransformComponent>(it->first))
			SetScreenDoor(frame.entityManager, it->first, it->second);
		it = (!isInFront && it->second <= 0.0f) ? follow.seeThroughBodies.erase(it) : std::next(it);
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

	FrameInfo frame = { entityManager, playerEntityID, playerTransform->position, std::nullopt, lookDelta, deltaTime,
	                    ClimbSystem::IsClimbing(playerEntityID) || TetherSystem::IsZipping(entityManager, playerEntityID) };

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

		// A tall foe locked on to is framed whole: the camera draws back and up by how much taller than a man it is (the
		// QA of the monastery: at sword range the king's back hid most of the 2.4 m abbot)
		follow.tallPull = glm::mix(follow.tallPull, frame.lockedTargetAimPoint && follow.frameTallTargets ? GetTallPull(entityManager, lockOn->targetEntityID) : 0.0f,
		                           1.0f - std::exp(-TallPullSharpness * deltaTime));
		// Climbing: drawn back (eased in and out), so the wall around him is seen, not only his back
		follow.climbBlend = glm::mix(follow.climbBlend, frame.isClimbing ? 1.0f : 0.0f, 1.0f - std::exp(-ClimbBlendSharpness * deltaTime));
		const float climbPull = follow.climbBlend * follow.climbExtraDistance;
		follow.distance    += follow.tallPull + climbPull;
		follow.pivotHeight += follow.tallPull * TallPullRise;
		UpdateCamera(frame, follow, *cameraTransform);
		follow.distance    -= follow.tallPull + climbPull;
		follow.pivotHeight -= follow.tallPull * TallPullRise;
		if (follow.fadeBodiesBeforeLens || !follow.seeThroughBodies.empty())
			UpdateSeeThroughBodies(frame, follow, cameraTransform->position);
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

void FollowCameraSystem::TakeOverFrom(EntityManager& entityManager, const glm::vec3& position, const glm::quat& rotation, float seconds)
{
	const glm::vec3 forward = glm::normalize(rotation) * DefaultForward;
	float yaw = GetYawToFace(forward);
	bool  isSwungRound = false;

	// A last view that looks the player in the face (a scene skipped during a shot from the front) would leave the
	// camera in front of him: it swings round behind him instead, the way he faces
	unsigned int playerEntityID = 0;
	if (CharacterControllerSystem::TryFindPlayer(entityManager, playerEntityID))
	{
		const TransformComponent* player = entityManager.GetComponent<TransformComponent>(playerEntityID);
		const CharacterControllerComponent* controller = entityManager.GetComponent<CharacterControllerComponent>(playerEntityID);
		if (player)
		{
			const float facingYaw = player->rotation.y - (controller ? controller->facingOffsetDegrees : 0.0f);
			if (std::abs(WrapDegrees(yaw - facingYaw)) > 90.0f)
			{
				yaw = facingYaw;
				isSwungRound = true;
			}
		}
	}

	for (FollowCameraComponent& follow : entityManager.GetAllComponents<FollowCameraComponent>())
	{
		if (!follow.glideFromCutscenes)
			continue;
		// (looking the same way: the offsets of the view are taken off, as when it starts)
		follow.yawDegrees      = WrapDegrees(yaw - follow.viewYawOffsetDegrees);
		// (only a gentle tilt is taken over: a low shot looking up at a hero left the game looking at the ceiling)
		const float pitch = GetClampedPitch(follow, GetPitchOf(forward) - follow.viewPitchOffsetDegrees);
		follow.pitchDegrees    = glm::clamp(pitch, HandOffLowestPitch, HandOffHighestPitch);
		follow.handOffPosition = position;
		follow.handOffRotation = rotation;
		// (swung round to the other side it cuts, under the cutscene's black: flying round it went through the player)
		follow.handOffSeconds  = isSwungRound ? 0.0f : glm::max(seconds, 0.0f);
		follow.handOffLeft     = follow.handOffSeconds;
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
