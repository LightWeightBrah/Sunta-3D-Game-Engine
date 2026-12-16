#pragma once

#include <string>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Marks a fight leaves on the ground and that stay for a while (blood, ichor, ash, scorch): a splash thrown the way
// the blow went where a body is hit, and a pool under a body that falls. Proof that something happened here
// (AIContext/autonomy/VISUAL_ALIVE_STUDY.md #4)
//
// How to use it: Add Component > Ground Marks on an entity of its own (its place doesn't matter) and give its name as
// 'hitMark' of the Health of everything that should leave these marks. A splash is 'size' meters across (give or take
// 'sizeRandomness'), stretched 'stretch' times along the blow and thrown up to 'throwDistance' meters ahead of the
// body; a pool is 'poolSize' across. A mark lasts 'lifetimeSeconds' and fades away over the last 'fadeSeconds'; at most
// 'maxMarks' at once (the oldest goes first)
//
// Footprints: give its name as 'footprintMark' of a Character Sounds: each step on the terrain (soft ground, not a
// floor) leaves a print of a boot 'footprintSize' meters long where the foot came down (AIContext/autonomy/
// VISUAL_ALIVE_STUDY.md #6). For prints, set this component's lifetime short (they are many)
struct GroundMarksComponent
{
	static constexpr int   MostMarks = 512;
	static constexpr float MostSize  = 10.0f;

	glm::vec3 color           = glm::vec3(0.17f, 0.025f, 0.03f);
	// The middle of a mark (thicker, drier): a color of its own
	glm::vec3 innerColor      = glm::vec3(0.09f, 0.012f, 0.018f);
	float     size            = 0.8f;
	float     sizeRandomness  = 0.35f;
	float     stretch         = 1.6f;
	float     throwDistance   = 0.9f;
	float     poolSize        = 1.8f;
	// A splash grows to its size over this long (the liquid spreads), a pool over 'poolGrowSeconds'
	float     growSeconds     = 0.15f;
	float     poolGrowSeconds = 2.5f;
	float     lifetimeSeconds = 90.0f;
	float     fadeSeconds     = 10.0f;
	int       maxMarks        = 128;
	float     footprintSize   = 0.32f;
	// The prints are of hooves, not boots (round, a notch at the heel)
	bool      isHoof          = false;

	// ========== Filled while the game plays, not saved with the scene ==========

	struct Mark
	{
		glm::vec3 position = glm::vec3(0.0f);
		glm::vec3 normal   = glm::vec3(0.0f, 1.0f, 0.0f);
		float     yaw      = 0.0f;   // the way it was thrown (radians, about the world's up)
		float     size     = 1.0f;
		float     stretch  = 1.0f;
		float     seed     = 0.0f;
		float     age      = 0.0f;
		int       kind     = 0;      // 0 a splash, 1 a pool, 2 a footprint of a boot, 3 of a hoof
	};
	std::vector<Mark> marks;
	int               nextMark = 0;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<GroundMarksComponent>("Ground Marks", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(GroundMarksComponent, color, PropertyDataType::Color),
				ADD_PROPERTY(GroundMarksComponent, innerColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(GroundMarksComponent, size, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY_RANGED(GroundMarksComponent, sizeRandomness, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, stretch, PropertyDataType::Float, 1.0f, 4.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, throwDistance, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY_RANGED(GroundMarksComponent, poolSize, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY_RANGED(GroundMarksComponent, growSeconds, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, poolGrowSeconds, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, footprintSize, PropertyDataType::Float, 0.0f, 3.0f),
				ADD_PROPERTY(GroundMarksComponent, isHoof, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(GroundMarksComponent, lifetimeSeconds, PropertyDataType::Float, 1.0f, 3600.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, fadeSeconds, PropertyDataType::Float, 0.0f, 600.0f),
				ADD_PROPERTY_RANGED(GroundMarksComponent, maxMarks, PropertyDataType::Int, 0, MostMarks)
			});
	}
};

}
