#pragma once

#include <cstddef>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Turns an entity into a character that walks and runs, no script needed
//
// How to use it: in the editor choose Add Component > Character Controller
// It also adds the Physics Body and the Box Collider a character needs
// After pressing Play the character moves with W A S D (relative to where the camera looks)
// and runs while Left Shift is held. A quick tap of Left Shift is a dodge (see Character Actions), as in Dark Souls
//
// Every number below shows up in the Inspector, so the feel of the character is tuned there
//
// A script (or an enemy) can drive the character instead of the keyboard:
// turn 'isPlayerControlled' off, then write 'moveDirection' and 'wantsToRun' every frame
struct CharacterControllerComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxSpeed        = 20.0f;
	static constexpr float MaxAcceleration = 100.0f;
	static constexpr float MaxTurnSpeed    = 2000.0f;
	static constexpr float MaxFacingOffset = 180.0f;

	// Speeds are in meters per second
	float walkSpeed = 2.0f;
	float runSpeed  = 5.0f;
	// Above 0 the player can crouch (Left Ctrl turns it on and off): a slow, quiet walk that enemies notice less (see
	// EnemyComponent::noticeSeconds). Running, a roll or an attack stands the character up
	float crouchSpeed = 0.0f;
	// Above 0: just after an action lets go of the character (a roll, a dodge, a blow) it turns back the way it wants
	// to face slowly at first, at full speed after this many seconds (no whip round to a foe in a few frames). 0: at once
	float releaseTurnSeconds = 0.0f;

	// How quickly the character reaches its full speed and how quickly it stops
	// A high value feels light and snappy, a low value feels heavy
	float acceleration = 30.0f;

	// How quickly the character turns to face the direction it moves in (degrees per second)
	float turnSpeed = 720.0f;

	// More than 0: it steers like a running beast (a horse), not a man - it goes the way it faces (no sliding sideways)
	// and turns no tighter than a circle of this radius, in meters (at walking speed or more)
	float turnRadius = 0.0f;

	// Not every 3D model looks along the -Z axis, which the engine treats as "forward"
	// If the model walks sideways or backwards, set this to the angle that turns it the right way (e.g. 180)
	float facingOffsetDegrees = 0.0f;

	// On: reads the keyboard. Off: a script decides where the character goes
	bool isPlayerControlled = true;

	// Locked on to a target, the character keeps facing it as it walks (stepping aside and back). Off: it turns to where
	// it walks and faces the target only when it stands - a four-legged beast has no steps aside, it circles its prey
	bool facesTargetWhileWalking = true;

	// Where the character wants to go, in the world (the height is ignored)
	// The length is how much of the full speed is used: 0 = stand still, 1 = full speed
	// Filled from the keyboard when 'isPlayerControlled' is on. Not saved with the scene
	glm::vec3 moveDirection = glm::vec3(0.0f);

	// Run instead of walk. Filled from the keyboard when 'isPlayerControlled' is on. Not saved with the scene
	bool wantsToRun = false;

	// Crouched now (see 'crouchSpeed'). Not saved with the scene
	bool isCrouching = false;
	// The fastest it may turn now, degrees a second (an unaware enemy turning to look is slow); 0 = 'turnSpeed'.
	// Not saved with the scene
	float turnSpeedLimit = 0.0f;
	// The crouch key is held now, and an attack was pressed with it (then it was the heavy attack's key, not a crouch).
	// Not saved with the scene
	bool isCrouchKeyHeld      = false;
	bool wasCrouchKeyCombined = false;

	// How long Left Shift has been held now, and whether it was tapped (let go quickly) this frame. Not saved with the scene
	float runKeyHeldSeconds = 0.0f;
	bool  wasDodgeTapped    = false;

	// On while a roll or an attack (Character Actions) moves and turns the character. The keys are still read,
	// so the next action knows the held direction, but walking and turning wait. Not saved with the scene
	bool isDrivenByAction = false;

	// The player's keys switched off for a cutscene (switched back on when it ends)
	bool isHeldByCutscene = false;

	// In the saddle of a mount (see MountComponent): the keys steer the mount, the rider's own actions wait
	bool isRiding = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<CharacterControllerComponent>("Character Controller", EngineAssets::Icons::Skeleton,
			{
				ADD_PROPERTY_RANGED(CharacterControllerComponent, walkSpeed,           PropertyDataType::Float, 0.0f, MaxSpeed),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, runSpeed,            PropertyDataType::Float, 0.0f, MaxSpeed),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, crouchSpeed,         PropertyDataType::Float, 0.0f, MaxSpeed),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, acceleration,        PropertyDataType::Float, 0.0f, MaxAcceleration),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, turnSpeed,           PropertyDataType::Float, 0.0f, MaxTurnSpeed),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, turnRadius,          PropertyDataType::Float, 0.0f, 50.0f),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, facingOffsetDegrees, PropertyDataType::Float, -MaxFacingOffset, MaxFacingOffset),
				ADD_PROPERTY(CharacterControllerComponent, isPlayerControlled, PropertyDataType::Bool),
				ADD_PROPERTY(CharacterControllerComponent, facesTargetWhileWalking, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(CharacterControllerComponent, releaseTurnSeconds, PropertyDataType::Float, 0.0f, 2.0f)
			});
	}
};

}
