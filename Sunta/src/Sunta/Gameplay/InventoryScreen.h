#pragma once

#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;
struct WeaponFormsComponent;

// The player's inventory: I opens it (the game's time stops, its sounds go on), I or Escape closes it.
// On the left everything picked up, in the order it was found (W/S choose); on the right the chosen thing - a book's
// title and all its words, and Enter reads it aloud again or stops the reading (Narration)
// Needs an Inventory component on the player (picking anything up adds one)
// A player with Weapon Forms also has a weapon page (A/D turn the pages): every form and its skills, the ones not
// unlocked yet shown as the component's 'lockedName'; the chosen one's words on the right
// With bosses that have a Preparation there is a readiness page too: every such boss, how ready the player is for
// it, its steps ticked or not (with where to do the rest) and what the readiness gives when the fight starts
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
	static void DrawWeaponPage(EntityManager& entityManager, unsigned int playerID, const WeaponFormsComponent& weapon,
		const glm::vec2& listTopLeft, const glm::vec2& listSize, const glm::vec2& pageTopLeft, const glm::vec2& pageSize, float unit);

	static void DrawPreparationPage(EntityManager& entityManager, const glm::vec2& listTopLeft, const glm::vec2& listSize,
		const glm::vec2& pageTopLeft, const glm::vec2& pageSize, float unit);

	static inline bool isOpen         = false;
	static inline int  selected       = 0;
	// 0: the things carried, 1: the weapon page, 2: the readiness page
	static inline int  page           = 0;
	static inline int  selectedWeapon = 0;
	static inline int  selectedBoss   = 0;
};

}
