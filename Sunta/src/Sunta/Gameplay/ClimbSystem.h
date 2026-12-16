#pragma once

#include <string>
#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;

// Climbing (see ClimbableComponent and ClimberComponent): grabbing a hold, moving on it, hopping to the next, climbing
// over the top, letting go - on surfaces that may move (on a bone of a walking giant: placed where the bone is now)
class ClimbSystem
{
public:
	// Call when the game starts: nobody climbs
	static void PrepareForPlay(EntityManager& entityManager);

	// Before the character controllers: E near a hold grabs it, the keys move the one climbing ('canUseMouse': the game
	// owns the mouse, the attack button strikes from the hold)
	static void Update(EntityManager& entityManager, float deltaTime, bool canUseMouse);

	// After the transforms (and the moving surfaces): each climber is placed on his hold where it is now
	static void PlaceClimbers(EntityManager& entityManager);

	// The climber holds on to something now (scripts, the HUD, other systems)
	static bool IsClimbing(unsigned int climberID);

	// The name of the hold he is on ("" when not climbing)
	static std::string GetClimbable(EntityManager& entityManager, unsigned int climberID);

	// Shakes everyone holding on to this entity or anything under it (a giant shaking its back): for 'seconds' their
	// grip drains their stamina, and with none left they fall
	static void Shake(EntityManager& entityManager, unsigned int entityID, float seconds);

	// Grabs the hold at once (scripts and the test bot): 'u' and 'v' from its middle, in meters
	static bool Grab(EntityManager& entityManager, unsigned int climberID, unsigned int climbableID, float u, float v);

	// The hold of this climbable nearest to these feet (u, v), where the hands hold it and where the feet hang from it
	// (false: it is not a climbable, or not placed yet)
	static bool TryGetNearestHold(EntityManager& entityManager, unsigned int climbableID, const glm::vec3& feet, float& outU, float& outV,
		glm::vec3& outHands, glm::vec3& outFeet);

	// Lets go (a script, a death): he falls from where he is
	static void LetGo(EntityManager& entityManager, unsigned int climberID);
};

}
