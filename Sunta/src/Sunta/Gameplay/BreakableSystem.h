#pragma once

#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;
struct OBB;

// Breaks the Breakables a weapon touches and moves their pieces (see BreakableComponent)
class BreakableSystem
{
public:
	// Call when the game starts: everything whole again, the pieces of the last play gone
	static void PrepareForPlay(EntityManager& entityManager);

	// Called by the combat for every weapon in its hit window: breaks what its box touches; 'from' is where the blow
	// comes from (the attacker), the pieces fly away from it
	static void HitBy(EntityManager& entityManager, const OBB& weaponBox, const glm::vec3& from);

	// Call every game frame: the pieces fly, tumble, bounce and come to rest
	static void Update(EntityManager& entityManager, float deltaTime);
};

}
