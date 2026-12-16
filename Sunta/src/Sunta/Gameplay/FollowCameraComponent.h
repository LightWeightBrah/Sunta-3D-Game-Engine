#pragma once

#include <cstddef>
#include <unordered_map>
#include <vector>
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A camera that circles around the player and follows it, no script needed
//
// How to use it: in the editor choose Add Component > Follow Camera on the entity that has the Camera component
// (it adds the Camera component when it is missing). The player is the entity with a Character Controller that is player controlled
// After pressing Play press TAB to give the mouse to the game: the mouse turns the camera around the player
// Walls between the player and the camera push the camera closer, so the player is never hidden behind a wall
//
// With a Lock On on the player the camera turns on its own to the locked enemy, so the player and the enemy are both in view
// It starts behind the player, the way the player faces; the Transform of the camera entity gives how far down it looks
// After a cutscene it goes on from where the cutscene's camera was, looking the same way (FollowCameraSystem::TakeOverFrom)
//
// Every number below shows up in the Inspector, so the feel of the camera is tuned there
struct FollowCameraComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxDistance        = 20.0f;
	static constexpr float MaxPivotHeight     = 5.0f;
	static constexpr float MaxSensitivity     = 1.0f;
	static constexpr float MaxPitchLimit      = 85.0f;
	static constexpr float MaxSideDegrees     = 75.0f;
	static constexpr float MaxSharpness       = 50.0f;
	static constexpr float MaxShoulderOffset  = 2.0f;
	static constexpr float MaxViewOffset      = 45.0f;
	static constexpr float MaxShakeDegrees    = 15.0f;
	static constexpr float MaxShakeFrequency  = 60.0f;

	// How far behind the player the camera is (meters)
	float distance = 4.0f;

	// The camera circles around a point above the position of the player: the height of that point (the shoulders, the head)
	float pivotHeight = 1.6f;

	// Moves the camera to the side of the player (meters, positive = to the right, negative = to the left)
	// A small number gives the "over the shoulder" view, where the player is not hiding the middle of the screen
	float shoulderOffset = 0.0f;

	// Turns the view of the camera without moving the camera, which moves the player on the screen (degrees)
	// Yaw: a positive number turns the view to the left, so the player moves to the right of the screen
	// Pitch: a positive number looks further down, so the player moves up on the screen
	float viewYawOffsetDegrees   = 0.0f;
	float viewPitchOffsetDegrees = 0.0f;

	// Degrees the camera turns for every pixel the mouse moves
	float mouseSensitivity = 0.15f;

	// On: moving the mouse up looks down
	bool invertY = false;

	// How far down and up the camera can look (degrees). A positive number looks down at the player, a negative one looks up
	float minPitchDegrees = -15.0f;
	float maxPitchDegrees = 60.0f;

	// How quickly the camera catches up with the player (higher = tighter, lower = floatier)
	float followSharpness = 15.0f;

	// While locked on: how far down the camera looks (degrees) and how quickly it turns to the enemy
	float lockOnPitchDegrees = 15.0f;
	float lockOnSharpness    = 6.0f;

	// While locked on: how far the camera swings around the player off the line to the enemy (degrees). 0 = straight
	// behind the player, so an enemy as big as the player close in front of him (a fist fight) is hidden behind his back;
	// 30-40 shows them side by side. Positive: the enemy is seen to the right of the player, negative: to the left.
	// The keys still move the player towards and around the enemy, not along the camera's view
	float lockOnSideDegrees = 0.0f;

	// Shaking when a heavy blow lands (see FollowCameraSystem::Shake): how far the view turns at the strongest shake (degrees),
	// how quickly it trembles (times per second) and how much of the shake fades every second (1 = a full shake lasts a second)
	float shakeDegrees          = 3.0f;
	float shakeFrequency        = 22.0f;
	float shakeFadePerSecond    = 1.8f;

	// While the player climbs (see ClimbSystem): the camera draws back by 'climbExtraDistance' meters, may look up as far
	// as 'climbMinPitchDegrees' (to see the holds above him), and once the mouse has rested 'climbRecenterSeconds' it
	// turns on its own behind him, to the wall he holds, looking down 'climbPitchDegrees' ('climbSharpness': how quickly).
	// 0 seconds: it never turns on its own
	float climbExtraDistance   = 1.5f;
	float climbMinPitchDegrees = -40.0f;
	float climbPitchDegrees    = 8.0f;
	float climbRecenterSeconds = 1.2f;
	float climbSharpness       = 2.5f;

	// How the camera deals with what stands around the player. The defaults are the plain camera; a game turns on what
	// it wants (Grave Crown turns on all of them):
	// 'maxRise': meters it may rise over something low behind the player (a heap of rubble) instead of coming in
	// 'charactersBlockView': a character between the lens and the player pushes the camera in like a wall (off: it
	//   is looked past, see 'fadeBodiesBeforeLens')
	// 'fadeBodiesBeforeLens': a character or a swinging thing in front of the lens is drawn see-through, fading in and out
	// 'hidePlayerWithin': pushed nearer than this to the player (meters) the player isn't drawn (0: always drawn)
	// 'frameTallTargets': a locked-on foe taller than a man draws the camera back and up, to frame it whole
	// 'avoidWalls': pinned by a wall or a column it swings round the player to more room, rises over his head when
	//   very close, and keeps off a wall beside it
	// 'startBehindPlayer': the first frame it is behind the player, the way he faces (off: turned as the camera entity is)
	// 'glideFromCutscenes': after a cutscene it flies on from the cutscene camera's last view (off: it goes on as it was)
	float maxRise             = 4.0f;
	bool  charactersBlockView = true;
	bool  fadeBodiesBeforeLens = false;
	float hidePlayerWithin    = 0.0f;
	bool  frameTallTargets    = false;
	bool  avoidWalls          = false;
	bool  startBehindPlayer   = false;
	bool  glideFromCutscenes  = false;

	// Working values of the camera. Not saved with the scene
	bool      isInitialized   = false;
	float     yawDegrees      = 0.0f;
	float     pitchDegrees    = 0.0f;
	float     currentDistance = 0.0f; // 'distance', or less while a wall pushes the camera
	float     currentRise     = 0.0f; // meters the camera rose over something low behind the player (a heap of rubble)
	float     wantedRise      = 0.0f; // the rise chosen last frame (it lets go of it only once the view is clearly free)
	float     freeSeconds     = 0.0f; // how long the view out to a farther distance has been free (it moves out only after a moment)
	float     pitchDistance   = 0.0f; // 'currentDistance' smoothed: how much a rise tilts the view down (no jump when pushed in)
	glm::vec3 pivot           = glm::vec3(0.0f);
	float     shakeTrauma     = 0.0f; // 0..1, the shake is its square (small shakes stay subtle, big ones are wild)
	float     shakeSeconds    = 0.0f; // runs on while shaking, the noise of the shake follows it
	float     punchInLeft     = 0.0f; // seconds the camera still stays drawn in (see FollowCameraSystem::PunchIn)
	float     punchInAmount   = 0.0f; // the part of 'distance' it comes in by
	// Flying on from where a cutscene's camera was (see FollowCameraSystem::TakeOverFrom): seconds still left of it,
	// how long it takes in all, and the view it comes from
	float     tallPull        = 0.0f; // meters drawn back (and a third of it up) to frame a tall locked-on foe whole
	float     closeRise       = 0.0f; // meters it rose over the player's head because it was pushed in very close
	float     climbBlend      = 0.0f; // 0..1, eased in while the player climbs (the climbing camera, see climbExtraDistance)
	float     mouseRestSeconds = 0.0f; // how long the mouse hasn't turned the camera
	std::vector<unsigned int> hiddenModels; // the player's models it hides while it is right at him
	std::unordered_map<unsigned int, float> seeThroughBodies; // characters between it and the player: how faded each is
	float     handOffLeft     = 0.0f;
	float     handOffSeconds  = 0.0f;
	glm::vec3 handOffPosition = glm::vec3(0.0f);
	glm::quat handOffRotation = glm::quat(1.0f, 0.0f, 0.0f, 0.0f);

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<FollowCameraComponent>("Follow Camera", EngineAssets::Icons::Transform,
			{
				ADD_PROPERTY_RANGED(FollowCameraComponent, distance,           PropertyDataType::Float, 0.5f,  MaxDistance),
				ADD_PROPERTY_RANGED(FollowCameraComponent, pivotHeight,        PropertyDataType::Float, 0.0f,  MaxPivotHeight),
				ADD_PROPERTY_RANGED(FollowCameraComponent, shoulderOffset,     PropertyDataType::Float, -MaxShoulderOffset, MaxShoulderOffset),
				ADD_PROPERTY_RANGED(FollowCameraComponent, viewYawOffsetDegrees,   PropertyDataType::Float, -MaxViewOffset, MaxViewOffset),
				ADD_PROPERTY_RANGED(FollowCameraComponent, viewPitchOffsetDegrees, PropertyDataType::Float, -MaxViewOffset, MaxViewOffset),
				ADD_PROPERTY_RANGED(FollowCameraComponent, mouseSensitivity,   PropertyDataType::Float, 0.01f, MaxSensitivity),
				ADD_PROPERTY(FollowCameraComponent, invertY, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(FollowCameraComponent, minPitchDegrees,    PropertyDataType::Float, -MaxPitchLimit, MaxPitchLimit),
				ADD_PROPERTY_RANGED(FollowCameraComponent, maxPitchDegrees,    PropertyDataType::Float, -MaxPitchLimit, MaxPitchLimit),
				ADD_PROPERTY_RANGED(FollowCameraComponent, followSharpness,    PropertyDataType::Float, 1.0f,  MaxSharpness),
				ADD_PROPERTY_RANGED(FollowCameraComponent, lockOnPitchDegrees, PropertyDataType::Float, -MaxPitchLimit, MaxPitchLimit),
				ADD_PROPERTY_RANGED(FollowCameraComponent, lockOnSharpness,    PropertyDataType::Float, 1.0f,  MaxSharpness),
				ADD_PROPERTY_RANGED(FollowCameraComponent, lockOnSideDegrees,  PropertyDataType::Float, -MaxSideDegrees, MaxSideDegrees),
				ADD_PROPERTY_RANGED(FollowCameraComponent, shakeDegrees,       PropertyDataType::Float, 0.0f,  MaxShakeDegrees),
				ADD_PROPERTY_RANGED(FollowCameraComponent, shakeFrequency,     PropertyDataType::Float, 1.0f,  MaxShakeFrequency),
				ADD_PROPERTY_RANGED(FollowCameraComponent, shakeFadePerSecond, PropertyDataType::Float, 0.1f,  10.0f),
				ADD_PROPERTY_RANGED(FollowCameraComponent, climbExtraDistance,   PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FollowCameraComponent, climbMinPitchDegrees, PropertyDataType::Float, -MaxPitchLimit, MaxPitchLimit),
				ADD_PROPERTY_RANGED(FollowCameraComponent, climbPitchDegrees,    PropertyDataType::Float, -MaxPitchLimit, MaxPitchLimit),
				ADD_PROPERTY_RANGED(FollowCameraComponent, climbRecenterSeconds, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(FollowCameraComponent, climbSharpness,       PropertyDataType::Float, 0.1f, MaxSharpness),
				ADD_PROPERTY_RANGED(FollowCameraComponent, maxRise,          PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY(FollowCameraComponent, charactersBlockView, PropertyDataType::Bool),
				ADD_PROPERTY(FollowCameraComponent, fadeBodiesBeforeLens, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(FollowCameraComponent, hidePlayerWithin, PropertyDataType::Float, 0.0f, 3.0f),
				ADD_PROPERTY(FollowCameraComponent, frameTallTargets,    PropertyDataType::Bool),
				ADD_PROPERTY(FollowCameraComponent, avoidWalls,          PropertyDataType::Bool),
				ADD_PROPERTY(FollowCameraComponent, startBehindPlayer,   PropertyDataType::Bool),
				ADD_PROPERTY(FollowCameraComponent, glideFromCutscenes,  PropertyDataType::Bool)
			});
	}
};

}
