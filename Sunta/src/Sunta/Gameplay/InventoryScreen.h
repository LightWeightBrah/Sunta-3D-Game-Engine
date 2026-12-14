#pragma once

#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;

// The player's inventory: I opens it (the game's time stops, its sounds go on), I or Escape closes it.
// On the left everything picked up, in the order it was found (W/S choose); on the right the chosen thing - a book's
// title and all its words, and Enter reads it aloud again or stops the reading (Narration)
// Needs an Inventory component on the player (picking anything up adds one)
class InventoryScreen
{
public:
	// Call once per frame while the game plays, after the pause menu: I, and the screen's keys while it is open.
	// It doesn't open over a cutscene, a rest at a bonfire or a dead player
	static void Update(EntityManager& entityManager);

	static bool IsOpen() { return isOpen; }

	// Draws it over the game (after the HUD), in the game's area
	static void Draw(EntityManager& entityManager, const glm::vec2& areaTopLeft, const glm::vec2& areaSize);

	// When the game starts or stops: closed
	static void Reset();

private:
	static inline bool isOpen   = false;
	static inline int  selected = 0;
};

}
