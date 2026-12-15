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
// the throw's arm swings forward). 'pullHoldAt': the pull animation stops at that part of it (0-1, its flight pose) while
// the pull lasts, and plays on (the landing) when it ends; 0: it just plays. 'hookEffect': an entity with a Particle Emitter, burst where it hooks
struct TetherComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxReach   = 40.0f;
	static constexpr float MaxSpeed   = 60.0f;
	static constexpr float MaxSeconds = 10.0f;

	float reach           = 12.0f;
	float flightSeconds   = 0.18f;
	float releaseSeconds  = 0.0f;
	float pullHoldAt      = 0.0f;
	float pullSpeed       = 16.0f;
	float stopDistance    = 1.7f;
	float maxPullSeconds  = 1.2f;
	float heavyMass       = 200.0f;
	float postureDamage   = 15.0f;
	float staminaCost     = 15.0f;
	float cooldownSeconds = 2.5f;

	std::string throwAnimation;
	std::string pullAnimation;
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
	bool         isHoldingPull  = false;

	bool IsBusy() const { return phase != Phase::Idle; }

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<TetherComponent>("Tether", EngineAssets::Icons::Skeleton,
			{
				ADD_PROPERTY_RANGED(TetherComponent, reach,           PropertyDataType::Float, 1.0f, MaxReach),
				ADD_PROPERTY_RANGED(TetherComponent, flightSeconds,   PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(TetherComponent, releaseSeconds,  PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pullHoldAt,      PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(TetherComponent, pullSpeed,       PropertyDataType::Float, 1.0f, MaxSpeed),
				ADD_PROPERTY_RANGED(TetherComponent, stopDistance,    PropertyDataType::Float, 0.5f, 10.0f),
				ADD_PROPERTY_RANGED(TetherComponent, maxPullSeconds,  PropertyDataType::Float, 0.1f, MaxSeconds),
				ADD_PROPERTY_RANGED(TetherComponent, heavyMass,       PropertyDataType::Float, 1.0f, 10000.0f),
				ADD_PROPERTY_RANGED(TetherComponent, postureDamage,   PropertyDataType::Float, 0.0f, 200.0f),
				ADD_PROPERTY_RANGED(TetherComponent, staminaCost,     PropertyDataType::Float, 0.0f, 200.0f),
				ADD_PROPERTY_RANGED(TetherComponent, cooldownSeconds, PropertyDataType::Float, 0.0f, MaxSeconds),
				ADD_PROPERTY(TetherComponent, throwAnimation, PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, pullAnimation,  PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, handBone,       PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, chainEntity,    PropertyDataType::String),
				ADD_PROPERTY(TetherComponent, hookEffect,     PropertyDataType::String)
			});
	}
};

}
