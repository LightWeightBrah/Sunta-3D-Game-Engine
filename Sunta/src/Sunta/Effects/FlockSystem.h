#pragma once

namespace Sunta
{

class EntityManager;
struct SceneData;

// Lives and draws the Flocks of a scene (see FlockComponent)
class FlockSystem
{
public:
	// Call when the game starts: every flock sits down at its place
	static void PrepareForPlay(EntityManager& entityManager);

	// Call every game frame: the birds peck, take fright, fly, circle and land
	static void Update(EntityManager& entityManager, float deltaTime);

	// Call after the solid things: every bird, its wings folded or beating
	static void Draw(EntityManager& entityManager, const SceneData& sceneData, float seconds);
};

}
