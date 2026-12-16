#pragma once

#include <string>
#include <glm/glm.hpp>

namespace Sunta
{

class EntityManager;
struct SceneData;

// The marks on the ground of every Ground Marks component (see GroundMarksComponent): stamped by the combat, aged and
// faded while the game plays, drawn flat on the ground (on the terrain's slope) before the grass
class GroundMarksSystem
{
public:
	// Call when the game starts: no marks
	static void PrepareForPlay(EntityManager& entityManager);

	// Call every frame while the game plays (game time): the marks age and the old ones go
	static void Update(EntityManager& entityManager, float deltaTime);

	// A splash of the marks named 'marksName' for a body hit at 'point' standing on 'groundHeight', thrown along
	// 'direction'; or a pool under a body that fell there. False when there is no such Ground Marks
	static bool Splash(EntityManager& entityManager, const std::string& marksName, const glm::vec3& point, float groundHeight,
		const glm::vec3& direction);
	static bool Pool(EntityManager& entityManager, const std::string& marksName, const glm::vec3& point, float groundHeight);

	// A print of a foot that came down at 'foot' (world), its character standing on 'groundHeight' and facing
	// 'forward'; only on the terrain (soft ground). False when there is no such Ground Marks or no soft ground there
	static bool Print(EntityManager& entityManager, const std::string& marksName, const glm::vec3& foot, float groundHeight,
		const glm::vec3& forward);

	static void Draw(EntityManager& entityManager, const SceneData& sceneData);
};

}
