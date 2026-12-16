#pragma once

#include <string>
#include <vector>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// One thing a careful hero does before a boss fight: reads what is written of the boss, scouts its arena, breaks the
// idols that feed its strength. It is done when the player carries 'itemId' (a book, a scout's report) and/or when
// every Breakable entity named 'brokenEntity' lies broken (each broken one counts its share)
struct PreparationStep
{
	std::string label;
	// Where or how to do it, shown while it isn't done ("A cultist on the plains carries a letter about him")
	std::string hint;
	float       weight = 1.0f;
	std::string itemId;
	std::string brokenEntity;

	// ========== Filled while the game plays, not saved with the scene ==========

	// 0..1: how much of it is done
	float progress = 0.0f;
};

// How ready the player is for a boss (as the Cautious Hero, who prepares for every fight): its steps, the readiness
// they add up to (0..100%), and what that readiness gives when the fight starts - the boss starts with part of its
// health gone and the player with part of the Wrath bar full. The player can go in unprepared: the fight is harder
//
// How to use it: Add Component > Preparation on the boss (an entity with a Boss component); its steps are in the
// scene file ("steps": [{ "label", "hint", "weight", "item_id", "broken_entity" }]). The inventory screen gets a page
// ('pageTitle') listing every boss with a Preparation, its steps ticked or not, and what readiness gives
// When the boss wakes for a fight (its fog closes behind the player, after the cutscene) 'startNote' shows, with
// {percent} replaced by the readiness; the bonus is given again at every attempt
struct PreparationComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxHealthCut = 0.5f;

	// The name on the page; empty = the boss's health bar name
	std::string displayName;
	// A line about the boss on the page ("Guards the road east behind the fog")
	std::string description;
	std::vector<PreparationStep> steps;

	// At 100% readiness: the part of the boss's health gone when the fight starts (scaled down with the readiness)
	float healthCutAtFull = 0.2f;
	// At 100% readiness: the part of the player's Wrath bar full when the fight starts
	float wrathAtFull     = 0.5f;

	// The page's title in the inventory (the first Preparation's is used)
	std::string pageTitle  = "READINESS";
	// Shown when the fight starts with any readiness; {percent} is the readiness
	std::string startNote  = "Prepared {percent}%";
	// The line on the page about what readiness gives; {health} and {wrath} are percentages
	std::string bonusText  = "When the fight starts: {health}% of his health gone, {wrath}% of your wrath";
	std::string doneText   = "Fallen";

	// ========== Filled while the game plays, not saved with the scene ==========

	// 0..1, the steps' progress weighted
	float readiness  = 0.0f;
	// The bonus of this attempt was given (cleared when the boss rests again)
	bool  hasApplied = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<PreparationComponent>("Preparation", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(PreparationComponent, displayName, PropertyDataType::String),
				ADD_PROPERTY(PreparationComponent, description, PropertyDataType::String),
				ADD_PROPERTY_RANGED(PreparationComponent, healthCutAtFull, PropertyDataType::Float, 0.0f, MaxHealthCut),
				ADD_PROPERTY_RANGED(PreparationComponent, wrathAtFull, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(PreparationComponent, pageTitle, PropertyDataType::String),
				ADD_PROPERTY(PreparationComponent, startNote, PropertyDataType::String),
				ADD_PROPERTY(PreparationComponent, bonusText, PropertyDataType::String),
				ADD_PROPERTY(PreparationComponent, doneText, PropertyDataType::String)
			});
	}
};

}
