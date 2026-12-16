#pragma once

namespace Sunta
{

class EntityManager;

// Carries the characters standing on Moving Surfaces (see MovingSurfaceComponent)
class MovingSurfaceSystem
{
public:
	// Call when the game starts: no surface remembers where it was
	static void PrepareForPlay(EntityManager& entityManager);

	// After the transforms of the frame (the surfaces on bones are where the animation put them now): moves each
	// character standing on a surface as the surface moved since the last frame, and updates his place (and his
	// children's: the sword in his hand) at once, so he is drawn where he stands
	static void Carry(EntityManager& entityManager, float deltaTime);

	// The surface the character stood on in the last Carry (0: none) - for scripts and the test bot
	static unsigned int CarriedBy(unsigned int characterID);
};

}
