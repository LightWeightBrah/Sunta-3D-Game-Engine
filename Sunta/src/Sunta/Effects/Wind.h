#pragma once

#include <cmath>
#include <glm/glm.hpp>

#include "Gameplay/TerrainSystem.h"

namespace Sunta
{

class EntityManager;

// The one wind of the scene (the Environment's windAngle, windStrength, windGusts): what moves capes, smoke and
// embers together, so they read as weather, not as separate effects (AIContext/autonomy/VISUAL_ALIVE_STUDY.md #1).
// Set once a frame by the scene; read by the spring bones ('windResponse') and the particles ('windResponse').
// Places under the terrain (a crypt under the hills) are sheltered: see Scene, which gives each one its own wind
class Wind
{
public:
	// The wind now: blowing towards 'angleDegrees' (from +X, on the ground) at 'strength' m/s, rising and falling
	// in gusts ('gusts' 0..1: how much of it comes and goes) over the game's 'seconds'
	static void Set(float angleDegrees, float strength, float gusts, float seconds)
	{
		const float radians = glm::radians(angleDegrees);
		// Two slow waves and a quicker one: gusts that never repeat the same way
		const float wave = 0.5f + 0.5f * (0.55f * std::sin(seconds * 0.37f) + 0.3f * std::sin(seconds * 0.91f + 1.7f)
			+ 0.15f * std::sin(seconds * 2.3f + 0.4f));
		const float now = strength * (1.0f - glm::clamp(gusts, 0.0f, 1.0f) * (1.0f - wave));
		current = glm::vec3(std::cos(radians), 0.0f, std::sin(radians)) * now;
		clock   = seconds;
		full    = strength;
	}

	// How strong the wind is at a place now against its full strength (0 calm or sheltered .. 1 the top of a gust)
	static float GustAt(EntityManager& entityManager, const glm::vec3& place)
	{
		return full > 0.0f ? glm::clamp(glm::length(At(entityManager, place)) / full, 0.0f, 1.0f) : 0.0f;
	}

	// The game's seconds of the last Set (the beat of things waving in it)
	static float Seconds() { return clock; }

	static glm::vec3 Current() { return current; }

	// Whether a place is under the terrain (more than 1.5 m of it overhead)
	static bool IsSheltered(EntityManager& entityManager, const glm::vec3& place)
	{
		float ground = 0.0f;
		return TerrainSystem::TryGetHeight(entityManager, place.x, place.z, ground) && ground > place.y + 1.5f;
	}

	// The wind at a place: none under the terrain (more than 1.5 m of it overhead: a crypt, a cave)
	static glm::vec3 At(EntityManager& entityManager, const glm::vec3& place)
	{
		if (glm::dot(current, current) <= 0.0f)
			return current;
		float ground = 0.0f;
		if (TerrainSystem::TryGetHeight(entityManager, place.x, place.z, ground) && ground > place.y + 1.5f)
			return glm::vec3(0.0f);
		return current;
	}

private:
	static inline glm::vec3 current = glm::vec3(0.0f);
	static inline float     clock   = 0.0f;
	static inline float     full    = 0.0f;
};

}
