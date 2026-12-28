#pragma once

#include <glm/glm.hpp>

namespace Sunta
{
	class EntityManager;

	// Commands of an input script (see Core/InputPlayback.h) that need to know the game: a test can then reach and
	// fight an enemy that moves, instead of pressing keys blindly.
	//   lockon                  keep the player locked on to the nearest enemy (locks again when the lock is lost; a
	//                           target a script protects is left for another one, if there is one)
	//   unlock                  stop that and drop the lock
	//   approach DIST SECONDS   walk to the locked enemy until DIST meters from it, for SECONDS
	//   teleport X Y Z          put the player there (a test of a boss starts at its fog, not at the level's start)
	//   freeze / unfreeze       enemies stop thinking (a fixed target to compare blows) / think again
	//   fight SECONDS [DIST] [free]  lock on, stay DIST (default 1.1) meters from the enemy and attack whenever it is
	//                           in reach ("free": no lock, no walking - only the attacks)
	//   where                   write the player's place and target to the combat log (each change of target is too)
	//   place, enemyattack, calm, timescale, state, camera: for reviewing animations in a real fight
	// Every command with its full syntax: the comment at the top of Core/InputPlayback.cpp
	class TestBot
	{
	public:
		// Every frame of play while an input script plays, before the character controller
		static void Update(EntityManager& entityManager, float deltaTime);

		// The direction the player's keys go by: the picture's camera, but under "camera fly" and "camera orbit" the
		// game's own one (the player walks its way, not the film's)
		static glm::vec3 GetControlForward(const glm::vec3& cameraForward);

		// Every frame of play after the follow camera (before a cutscene's camera): the review camera ("camera") takes
		// the camera's place, and "state on" writes every character's frame to the combat log (the pose is final now)
		static void AfterFrame(EntityManager& entityManager, float deltaTime, bool isCutscene);
	};
}
