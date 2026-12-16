#pragma once

#include <string>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A thing a blow breaks (a barrel, a crate, an urn, a jug): a weapon in its hit window touching its box shatters it -
// the model is gone, 'debrisCount' pieces of 'debrisModel' fly out away from the blow, tumble, bounce and stay on the
// ground (the world remembers the fight), with a burst of the effect 'effect' and the sound 'sound'. A world that
// answers every swing feels alive (AIContext/autonomy/VISUAL_ALIVE_STUDY.md #3)
//
// How to use it: Add Component > Breakable on an entity with a Model; set the box ('localOffset', 'halfExtents', in its
// own space and size) and the debris. Its Box Collider, if it has one, is taken away when it breaks
struct BreakableComponent
{
	static constexpr int MaxDebris = 24;

	glm::vec3   localOffset = glm::vec3(0.0f, 0.5f, 0.0f);
	glm::vec3   halfExtents = glm::vec3(0.4f, 0.5f, 0.4f);
	std::string debrisModel;
	int         debrisCount = 8;
	float       debrisSize  = 1.0f;
	float       debrisSpeed = 4.0f;
	std::string effect;
	std::string sound;
	float       soundVolume = 1.0f;

	// ========== Filled while the game plays, not saved with the scene ==========

	struct Piece
	{
		unsigned int entityID = 0;
		glm::vec3    velocity = glm::vec3(0.0f);
		glm::vec3    spin     = glm::vec3(0.0f); // radians a second around each axis
		bool         isResting = false;
	};
	bool               isBroken = false;
	float              groundY  = 0.0f;
	std::vector<Piece> pieces;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<BreakableComponent>("Breakable", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(BreakableComponent, localOffset, PropertyDataType::Float3),
				ADD_PROPERTY(BreakableComponent, halfExtents, PropertyDataType::Float3),
				ADD_PROPERTY(BreakableComponent, debrisModel, PropertyDataType::String),
				ADD_PROPERTY_RANGED(BreakableComponent, debrisCount, PropertyDataType::Int, 0, MaxDebris),
				ADD_PROPERTY_RANGED(BreakableComponent, debrisSize, PropertyDataType::Float, 0.01f, 10.0f),
				ADD_PROPERTY_RANGED(BreakableComponent, debrisSpeed, PropertyDataType::Float, 0.0f, 30.0f),
				ADD_PROPERTY(BreakableComponent, effect, PropertyDataType::String),
				ADD_PROPERTY(BreakableComponent, sound, PropertyDataType::String),
				ADD_PROPERTY_RANGED(BreakableComponent, soundVolume, PropertyDataType::Float, 0.0f, 4.0f)
			});
	}
};

}
