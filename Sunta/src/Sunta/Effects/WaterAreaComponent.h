#pragma once

#include <string>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Shallow water to wade through (a flooded hall, a ford, a marsh): a character's step in it splashes - the effect
// 'stepEffect' (an Effect Shape ring on the water and/or a Particle Emitter of drops, see EffectSystem) where the foot
// went in, and 'stepSound' instead of its own footstep (AIContext/autonomy/VISUAL_ALIVE_STUDY.md #13)
//
// How to use it: Add Component > Water Area on an entity at the water's surface; the area reaches 'halfWidth' (x) and
// 'halfLength' (z) around it, in the entity's own measure (it turns and scales with it). A foot counts as in the water while it is below
// the surface and the character's feet are no more than 'depth' meters under it
struct WaterAreaComponent
{
	float       halfWidth       = 2.0f;
	float       halfLength      = 2.0f;
	float       depth           = 1.2f;
	std::string stepEffect;
	int         stepEffectCount = 14;
	std::string stepSound;
	float       stepVolume      = 0.8f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<WaterAreaComponent>("Water Area", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY_RANGED(WaterAreaComponent, halfWidth, PropertyDataType::Float, 0.0f, 500.0f),
				ADD_PROPERTY_RANGED(WaterAreaComponent, halfLength, PropertyDataType::Float, 0.0f, 500.0f),
				ADD_PROPERTY_RANGED(WaterAreaComponent, depth, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY(WaterAreaComponent, stepEffect, PropertyDataType::String),
				ADD_PROPERTY_RANGED(WaterAreaComponent, stepEffectCount, PropertyDataType::Int, 0, 200),
				ADD_PROPERTY(WaterAreaComponent, stepSound, PropertyDataType::String),
				ADD_PROPERTY_RANGED(WaterAreaComponent, stepVolume, PropertyDataType::Float, 0.0f, 2.0f)
			});
	}
};

}
