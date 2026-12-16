#pragma once

#include <string>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A tether (a chain on the wrist, a whip, a grappling hook): C throws it at the locked-on enemy (or the nearest one
// ahead within 'reach' meters). It flies for 'flightSeconds', hooks the enemy (it reels, its posture fills by
// 'postureDamage') and pulls it at 'pullSpeed' m/s until it is 'stopDistance' meters away. An enemy whose body
// weighs 'heavyMass' or more can't be moved: the thrower is pulled to it instead. Once in 'cooldownSeconds'
//
// How to use it: Add Component > Tether on the player (with Character Actions). 'throwAnimation' plays on the
// upper body as it is thrown (nothing when empty or missing); 'pullAnimation' plays on the whole body while the thrower
// is pulled to a foe too heavy to move (a leap along the chain; empty: he slides on his feet). 'chainEntity': the name of an entity with a Model whose
// mesh is 1 m long along its +Y from its origin - it is stretched from the 'handBone' to the target while the tether
// flies and pulls, hidden otherwise. 'releaseSeconds': the chain leaves the hand that long after the throw starts (when
// the throw's arm swings forward; the thrower turns to the target at 'turnDegreesPerSecond' meanwhile, 0: at once).
// 'pullLandAt': the part of the pull animation (0-1) where the feet touch down: it is played faster or slower so that
// comes as the pull ends (0: it just plays). 'pullDelaySeconds': the pull waits that long after the hook (the leap's
// push-off), then gathers speed. 'heavyStopDistance': a pull to a heavy foe ends this far from it (0: 'stopDistance').
// 'pulledAnimation': played by a foe dragged in, if it has it (else it reels as from a heavy blow); paced so its
// part 'pulledLandAt' (its feet catching it) comes as the pull arrives. 'hookEffect': an entity with a Particle Emitter, burst where it hooks
struct TetherComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxReach   = 40.0f;
	static constexpr float MaxSpeed   = 60.0f;
	static constexpr float MaxSeconds = 10.0f;

	float reach           = 12.0f;
	float flightSeconds   = 0.18f;
	float releaseSeconds  = 0.0f;
	float pullLandAt      = 0.0f;
	float pulledLandAt    = 0.0f;
	float pullDelaySeconds = 0.0f;
	float heavyStopDistance = 0.0f;
	float turnDegreesPerSecond = 0.0f;
	float pullSpeed       = 16.0f;
	float stopDistance    = 1.7f;
	float maxPullSeconds  = 1.2f;
	float heavyMass       = 200.0f;
	float postureDamage   = 15.0f;
	float staminaCost     = 15.0f;
	float cooldownSeconds = 2.5f;

	// Climbable anchors (ClimbableComponent::isTetherAnchor): thrown at one ahead within 'anchorReach' meters (when no
	// enemy is to be hooked), he is pulled along the chain at 'zipSpeed' m/s, through the air, and hangs on its hold
	float anchorReach = 25.0f;
	float zipSpeed    = 12.0f;

	std::string throwAnimation;
	std::string pullAnimation;
	std::string pulledAnimation;
	std::string handBone = "Hand_L";
	std::string chainEntity;
	std::string hookEffect;

	// ========== Filled while the game plays, not saved with the scene ==========

	enum class Phase { Idle, Winding, Flying, Pulling };
	Phase        phase         = Phase::Idle;
	unsigned int targetID      = 0;
	bool         pullsThrower  = false;
	float        phaseSeconds  = 0.0f;
	float        cooldownLeft  = 0.0f;
	unsigned int chainEntityID = 0;
	bool         hasChainEntity = false;
	bool         isPacingPull   = false;
	bool         isTurning      = false;
	float        turnYaw        = 0.0f;
	bool         isZip          = false; // hooked to a climbable anchor: he is pulled to hang on it
	bool         zipWasKinematic = false;

	bool IsBusy() const { return phase != Phase::Idle; }

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<TetherComponent>("Tether", EngineAssets::Icons::Skeleton,
			{
				ADD_PROPERTY_RANGED(TetherComponent, reach,           PropertyDataType::Float, 1.0f, MaxReach),
				ADD_PROPERTY_RANGED(TetherComponent, flightSeconds,   PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(TetherComponent, releaseSeconds,  PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pullLandAt,      PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pulledLandAt,    PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pullDelaySeconds, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(TetherComponent, heavyStopDistance, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(TetherComponent, turnDegreesPerSecond, PropertyDataType::Float, 0.0f, 3600.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pullSpeed,       PropertyDataType::Float, 1.0f, MaxSpeed),
				ADD_PROPERTY_RANGED(TetherComponent, stopDistance,    PropertyDataType::Float, 0.5f, 10.0f),
				ADD_PROPERTY_RANGED(TetherComponent, maxPullSeconds,  PropertyDataType::Float, 0.1f, MaxSeconds),
				ADD_PROPERTY_RANGED(TetherComponent, heavyMass,       PropertyDataType::Float, 1.0f, 10000.0f),
				ADD_PROPERTY_RANGED(TetherComponent, postureDamage,   PropertyDataType::Float, 0.0f, 200.0f),
				ADD_PROPERTY_RANGED(TetherComponent, staminaCost,     PropertyDataType::Float, 0.0f, 200.0f),
				ADD_PROPERTY_RANGED(TetherComponent, cooldownSeconds, PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY_RANGED(TetherComponent, anchorReach,     PropertyDataType::Float, 1.0f, 100.0f),
				ADD_PROPERTY_RANGED(TetherComponent, zipSpeed,        PropertyDataType::Float, 1.0f, MaxSpeed),
				ADD_PROPERTY(TetherComponent, throwAnimation, PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, pullAnimation,  PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, pulledAnimation, PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, handBone,       PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, chainEntity,    PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, hookEffect,     PropertyDataType::String)
			});
	}
};

}
