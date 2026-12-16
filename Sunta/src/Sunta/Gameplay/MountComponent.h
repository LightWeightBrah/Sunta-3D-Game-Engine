#pragma once

#include <string>

#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A mount the player can ride (a horse, a beast of burden, a war wolf): the open-world way to travel
//
// How to use it: Add Component > Mount on a character that has a Character Controller (turn its 'isPlayerControlled'
// off: the mount moves only when ridden), a Model with its gaits and a Character Animation (idle / walk / run are the
// mount's stand, walk and gallop). Next to it the player sees 'mountPrompt' and mounts with E; while riding W A S D
// steer it (relative to the camera), Left Shift gallops, E again dismounts beside it
// The rider sits 'seatOffset' meters from the mount's feet (in the mount's own space: +Y up, -Z its front), turned
// with it, and plays 'riderIdleAnimation' / 'riderWalkAnimation' / 'riderRunAnimation' by the mount's speed. Its own
// keys and attacks wait until it dismounts. The camera pivot rises by 'cameraRise' and the camera stands
// 'cameraPullBack' meters farther while riding
// 'seatBone' (a bone of the mount's back, e.g. "spine_3"): the rider rides its motion - the back rising and falling
// with each stride, 'seatBoneFollow' of it (its slow drift is left out: only the bob of the gait carries over)
// Fighting from the saddle: the attack button swings 'riderAttackLeftAnimation' or 'riderAttackRightAnimation' (its
// weapon hits as on foot), to the side of the nearest enemy within 'attackSideReach' meters (the right side when none
// is). Galloping at 'trampleFromSpeed' m/s or more (0 = never) the mount runs enemies down: an enemy within
// 'trampleReach' meters ahead of its chest and 'trampleHalfWidth' to a side takes 'trampleDamage' and is thrown
// 'trampleKnockback' meters (knocked down), once in 'trampleCooldown' seconds
// An enemy on horseback: 'riderEntity' names a character that sits in this mount's saddle from the start. The mount
// is then the enemy (its Enemy AI moves it, its Health is the pair's); each time it starts an attack, the rider swings
// its 'riderAttackLeft/RightAnimation' to the side the player is on (its weapon's Hitbox hurts as on foot). When the
// mount dies the rider falls off and dies with it
struct MountComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxDistance = 10.0f;
	static constexpr float MaxRise     = 5.0f;

	glm::vec3 seatOffset = glm::vec3(0.0f, 1.2f, 0.1f);
	std::string seatBone;
	float seatBoneFollow = 1.0f;

	float mountDistance = 2.6f;

	std::string mountPrompt    = "Mount   [E]";
	std::string dismountPrompt = "Dismount   [E]";

	std::string riderIdleAnimation = "Ride_Idle";
	std::string riderWalkAnimation = "Ride_Walk";
	std::string riderRunAnimation  = "Ride_Gallop";

	// Above this speed (m/s) the rider plays the gallop
	float runAnimationFromSpeed = 4.5f;

	std::string riderAttackLeftAnimation  = "Ride_Attack_L";
	std::string riderAttackRightAnimation = "Ride_Attack_R";
	float       attackSideReach = 4.0f;
	// The swing plays on the rider from this bone up (the hips and legs keep the gait's seat); empty = the whole body
	std::string riderAttackFromBone;
	// An enemy rider killed with its mount stays in the saddle and plays this (thrown from it as the mount falls; the
	// clip carries the body to the ground); empty: it is put down beside the mount and plays its own death
	std::string riderDeathAnimation;
	// The same thrown off the mount's other (right) flank: of the two, the one away from the player is played (always
	// thrown off the left, the rider landed through a king standing on that side - the horseman's review, round 2)
	std::string riderDeathRightAnimation;
	// An enemy rider's blow deflected by the player: the mount balks, carried on this many meters as it stops (its
	// knockback animation - a horse rears); a fair opening on a rider who otherwise only ever passes by. 0: never
	float deflectBalkMeters = 0.0f;

	std::string riderEntity;

	float trampleFromSpeed = 0.0f;
	float trampleDamage    = 40.0f;
	float trampleKnockback = 3.0f;
	float trampleReach     = 1.8f;
	float trampleHalfWidth = 0.7f;
	float trampleCooldown  = 1.5f;

	float cameraRise = 1.1f;
	// ...and the camera stands this much farther back (the mount fills the view)
	float cameraPullBack = 2.5f;

	// ========== Filled while the game plays, not saved with the scene ==========

	bool         isRidden = false;
	unsigned int riderID  = 0;
	// Ridden by a character the game plays (riderEntity), and the mount's attack its rider last swung at
	bool         isRiddenByAI = false;
	// The mount fell with its rider still on it (riderDeathAnimation): the rider follows the seat bone all the way down
	bool         hasRiderFallen = false;
	unsigned int lastMountAttackNumber = 0;

	// The seat bone's average place (in the mount's own space): what its bob is measured from
	glm::vec3 seatBoneAverage = glm::vec3(0.0f);
	bool      hasSeatBoneAverage = false;

	// What the rider had before it mounted, given back when it dismounts
	std::string savedIdleAnimation;
	std::string savedLockedOnIdleAnimation;
	bool        wasRiderKinematic = false;
	bool        wasRiderTrigger   = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<MountComponent>("Mount", EngineAssets::Icons::Skeleton,
			{
				ADD_PROPERTY(MountComponent, seatOffset, PropertyDataType::Float3),
				ADD_PROPERTY(MountComponent, seatBone,   PropertyDataType::String),
				ADD_PROPERTY_RANGED(MountComponent, seatBoneFollow, PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(MountComponent, mountDistance, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY(MountComponent, mountPrompt,        PropertyDataType::String),
				ADD_PROPERTY(MountComponent, dismountPrompt,     PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderIdleAnimation, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderWalkAnimation, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderRunAnimation,  PropertyDataType::String),
				ADD_PROPERTY_RANGED(MountComponent, runAnimationFromSpeed, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY(MountComponent, riderAttackLeftAnimation,  PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderAttackRightAnimation, PropertyDataType::String),
				ADD_PROPERTY_RANGED(MountComponent, attackSideReach,  PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY(MountComponent, riderEntity, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderAttackFromBone, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderDeathAnimation, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, riderDeathRightAnimation, PropertyDataType::String),
				ADD_PROPERTY(MountComponent, deflectBalkMeters, PropertyDataType::Float),
				ADD_PROPERTY_RANGED(MountComponent, trampleFromSpeed, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY_RANGED(MountComponent, trampleDamage,    PropertyDataType::Float, 0.0f, 500.0f),
				ADD_PROPERTY_RANGED(MountComponent, trampleKnockback, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MountComponent, trampleReach,     PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MountComponent, trampleHalfWidth, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(MountComponent, trampleCooldown,  PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(MountComponent, cameraRise,            PropertyDataType::Float, 0.0f, MaxRise),
				ADD_PROPERTY_RANGED(MountComponent, cameraPullBack,        PropertyDataType::Float, 0.0f, MaxDistance)
			});
	}
};

}
