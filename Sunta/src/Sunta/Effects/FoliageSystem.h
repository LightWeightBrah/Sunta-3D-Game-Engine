#pragma once

#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;
struct SceneData;

// Scatters and draws the Foliage of a scene (see FoliageComponent)
class FoliageSystem
{
public:
	// Call when the game starts (after the terrain is ready): every Foliage scatters its copies once
	static void PrepareForPlay(EntityManager& entityManager);

	// Call every frame while the game plays (game time): cut grass grows back
	static void Update(float deltaTime);

	// A blade (or anything sharp) swept low through the grass at 'point': the copies within 'radius' meters whose
	// height reaches it are mown short ('cutHeight') and grow back over 'regrowSeconds'; the Foliage's 'cutEffect'
	// bursts where fresh grass was cut. False when no grass there was standing
	static bool Cut(EntityManager& entityManager, const glm::vec3& point, float radius);

	// Call after the solid things: the copies near the camera, swaying, drawn with the scene's light and fog
	static void Draw(EntityManager& entityManager, const SceneData& sceneData, float seconds);
};

}
