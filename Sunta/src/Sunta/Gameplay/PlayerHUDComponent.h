#pragma once

#include <deque>
#include <map>
#include <string>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// What the player sees on the screen about itself: the health and stamina bars in the top left corner,
// a dot on the locked-on enemy, and the death message when it dies (the Dark Souls style HUD)
//
// How to use it: Add Component > Player HUD on the player (the Souls Player has it). It reads the Health, Stamina and Lock On
// of the same entity. The bars grow with the maximum health and stamina, as in Dark Souls
struct PlayerHUDComponent
{
	// Runtime-only cooldowns for abilities implemented by game scripts, keyed by logical input.
	struct Ability
	{
		std::string name;
		float remaining;
		float duration;
	};
	std::map<int, Ability> abilities;

	// Limit of the sliders in the Inspector
	static constexpr float MaxPixelsPerPoint = 20.0f;

	// How long the bars are: pixels for one point of health / stamina
	float pixelsPerHealthPoint  = 3.0f;
	float pixelsPerStaminaPoint = 2.6f;

	bool showLockOnMarker = true;

	std::string deathMessage = "YOU DIED";

	// How the HUD looks: a style file of the game with the pictures of the bars, the boss bar and the corners
	// (e.g. @game/UI/HUD/hud_style.json, see HUDStyle.h). Empty: simple flat bars
	std::string style;

	// ========== Filled while the game plays, not saved with the scene ==========

	// The pale part of the health bar: the health just lost, shrinking slowly after the hit
	float trailingHealth = 0.0f;

	float secondsSinceDeath = 0.0f;

	// What the player can do right here (e.g. "Rest at the bonfire [E]"), shown at the bottom. Set every frame, cleared after drawing
	std::string promptText;

	// A big message in the middle that fades away (e.g. "BONFIRE LIT"). Messages that come while the screen belongs to
	// something else (a cutscene, a boss's fall and its victory banner) wait here and are shown one by one after it
	std::string notificationText;
	float notificationSecondsLeft = 0.0f;
	std::deque<std::string> heldNotifications;
	// Notes (one small line, see HUDSystem::ShowNote) that came while the screen was busy: shown after it, still as notes
	std::deque<std::string> heldNotes;
	// Lessons (a tutorial's hints) wait longer: also while a menu is open (resting at a bonfire), a text is read, or another
	// message shows. They come one by one once the player is free again
	std::deque<std::string> heldHints;
	// How long the screen has been free of them (a held message waits a moment more: it came while the banner still
	// faded out)
	float freeScreenSeconds = 0.0f;
	// The message showing is a lesson (it is taken back and shown again later if the player gets busy), and how long
	// since a prompt was last shown (a lesson waits while the player is offered something: "Kneel [E]")
	bool  isNotificationHint = false;
	// ...or a note of the fight (HUDSystem::ShowNote): drawn as a lesson, but kept on the screen through the fight
	bool  isNotificationNote = false;
	float secondsSincePrompt = 10.0f;

	// A book or a letter read aloud (see PickupComponent): its title and words on a panel while it is read
	std::string readingTitle;
	std::string readingText;
	float readingSecondsLeft = 0.0f;

	// The banner of a won boss fight across the screen (as the death message, in gold): it waits until no cutscene
	// plays (the boss's fall is seen first), then fades in, stays and fades away
	std::string victoryText;
	float victoryWaitLeft = 0.0f;
	float victorySeconds  = -1.0f;   // since it showed, -1 = not showing

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<PlayerHUDComponent>("Player HUD", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY_RANGED(PlayerHUDComponent, pixelsPerHealthPoint,  PropertyDataType::Float, 0.0f, MaxPixelsPerPoint),
				ADD_PROPERTY_RANGED(PlayerHUDComponent, pixelsPerStaminaPoint, PropertyDataType::Float, 0.0f, MaxPixelsPerPoint),
				ADD_PROPERTY(PlayerHUDComponent, showLockOnMarker, PropertyDataType::Bool),
				ADD_PROPERTY(PlayerHUDComponent, deathMessage,     PropertyDataType::String),
				ADD_PROPERTY(PlayerHUDComponent, style,            PropertyDataType::String)
			});
	}
};

}
