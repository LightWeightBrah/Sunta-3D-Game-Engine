#pragma once

#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;

// Riding (see MountComponent): mounting and dismounting with E, steering the ridden mount, the rider in the saddle
class MountSystem
{
public:
	// Call when the game starts: nobody rides
	static void PrepareForPlay(EntityManager& entityManager);

	// Before the character controllers: E near a mount, the keys steer the one ridden, the attack button swings from
	// its saddle ('canUseMouse': the game owns the mouse), and a galloping mount tramples enemies
	static void Update(EntityManager& entityManager, float deltaTime, const glm::vec3& cameraForward, bool canUseMouse);

	// After the physics, before the animations: the rider sits in the saddle where the mount is now
	static void PlaceRiders(EntityManager& entityManager, float deltaTime);

	// The player rides something now (scripts, the HUD)
	static bool IsRiding(EntityManager& entityManager, unsigned int riderID);

	// A prompt of the world ("Kneel at the grave [E]") is not shown to a rider: in the saddle the key gets off (the
	// visual review of 2026-12-15 saw it flash by at a gallop) - true while riding, for any prompt but getting off
	static bool HidesPrompt(EntityManager& entityManager, unsigned int riderID, const std::string& prompt);

	// Gets off at once (a script: a cutscene, a fall, a blow that throws the rider)
	static void Dismount(EntityManager& entityManager, unsigned int mountID);

	// A mount the game plays: its rider swings now, to the side the player is on (an enemy's charge past the player)
	static void StrikeFromSaddle(EntityManager& entityManager, unsigned int mountID);

	// A rider the game plays had its blow deflected: its mount balks - thrown on 'deflectBalkMeters' the way it goes,
	// playing its own knockback animation (a horse rears), its flank open meanwhile
	static void OnRiderDeflected(EntityManager& entityManager, unsigned int riderID);
};

}
