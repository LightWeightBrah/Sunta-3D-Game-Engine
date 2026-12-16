#pragma once

namespace Sunta
{

class EntityManager;

// The tether (see TetherComponent): C throws it, it hooks an enemy and pulls it in - or pulls the thrower to a heavy one
class TetherSystem
{
public:
	// Call when the game starts: no tether is out
	static void PrepareForPlay(EntityManager& entityManager);

	// After the character actions and controllers, before the physics (the pull sets the dragged body's speed)
	static void Update(EntityManager& entityManager, float deltaTime);

	// A script throws it at this enemy (false when it can't now)
	static bool Throw(EntityManager& entityManager, unsigned int throwerID, unsigned int targetID);

	// He is being pulled through the air to a climbable anchor (the camera frames it as climbing)
	static bool IsZipping(EntityManager& entityManager, unsigned int throwerID);
};

}
