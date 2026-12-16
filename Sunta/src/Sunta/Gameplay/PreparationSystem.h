#pragma once

#include <string>

namespace Sunta
{

class EntityManager;
struct PreparationComponent;

// Counts how ready the player is for each boss and gives the bonus when its fight starts (see PreparationComponent)
class PreparationSystem
{
public:
	// Call when the game starts: nothing given yet
	static void PrepareForPlay(EntityManager& entityManager);

	// Call every game frame after the bosses: the steps' progress, the readiness, and the bonus of a fight just begun
	static void Update(EntityManager& entityManager);

	// The name shown for a boss's preparation (its own, or the boss's health bar name)
	static std::string NameOf(EntityManager& entityManager, const PreparationComponent& preparation);

	// The boss of this preparation has fallen
	static bool IsBossDefeated(EntityManager& entityManager, const PreparationComponent& preparation);

	// 'text' with every {key} replaced by the value
	static std::string Fill(std::string text, const std::string& key, int value);
};

}
