#pragma once

#include <cstddef>
#include <string>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Marks an entity (an enemy, a boss) as something the player can lock on to
//
// How to use it: in the editor choose Add Component > Lock On Target on the enemy
// The player needs the Lock On component too (Add Component > Lock On), then Q locks on to the enemy in front of the camera
//
// A script turns 'isLockable' off when the enemy dies (or should not be targeted for another reason),
// the lock on it is dropped at once
struct LockOnTargetComponent
{
	// Limit of the slider in the Inspector
	static constexpr float MaxAimHeight = 5.0f;

	// Off: the enemy can't be locked on to, and a lock that already holds it is dropped
	bool isLockable = true;

	// Where the lock-on aims, as a height above the position of the entity (the chest of a person, the middle of a big boss)
	float aimHeight = 1.2f;

	// A bone of its Model to aim at instead (e.g. "Chest"): the aim follows the body when an animation lifts it off the
	// ground (a boss leaping, whose entity stays below on the floor). Empty or missing = 'aimHeight'
	std::string aimBone;

	// A lock on it holds out to this many meters at least (0: the locker's own reach): a mount wheeling wide between its
	// charges, whose far end passed the usual reach and broke the lock
	float keepLockDistance = 0.0f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<LockOnTargetComponent>("Lock On Target", EngineAssets::Icons::CharacterTarget,
			{
				ADD_PROPERTY(LockOnTargetComponent, isLockable, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(LockOnTargetComponent, aimHeight, PropertyDataType::Float, 0.0f, MaxAimHeight),
				ADD_PROPERTY(LockOnTargetComponent, aimBone, PropertyDataType::String),
				ADD_PROPERTY_RANGED(LockOnTargetComponent, keepLockDistance, PropertyDataType::Float, 0.0f, 100.0f)
			});
	}
};

}
