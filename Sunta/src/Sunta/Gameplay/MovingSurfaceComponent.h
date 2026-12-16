#pragma once

#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Ground that moves and carries who stands on it: a lift, a ship's deck, a plate on the back of a walking giant (a Box
// Collider on a bone of an animated model - see ParentComponent's boneName). The physics only pushes a character out of
// a box that moved into him; this moves him with it, as the box moved since the last frame (and turns him with its turn)
//
// How to use it: Add Component > Moving Surface on an entity with a Box Collider. A character (Character Controller
// with a non-kinematic Physics Body) is carried while his feet are on the box's top face - the face that looks most
// upward, tipped no more than 'walkableSlope' degrees - within 'stickMeters' above it
struct MovingSurfaceComponent
{
	static constexpr float MostStick = 2.0f;

	bool  carriesTurn   = true;  // the character turns with the surface's turn about the up axis
	float walkableSlope = 50.0f; // degrees from level: a steeper top face carries nobody
	float stickMeters   = 0.3f;  // the feet may be this far over the top face and still ride it

	// Runtime: where the surface was the frame before
	glm::mat4 previousWorld = glm::mat4(1.0f);
	bool      hasPrevious   = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<MovingSurfaceComponent>("Moving Surface", EngineAssets::Icons::BoxCollider,
			{
				ADD_PROPERTY(MovingSurfaceComponent, carriesTurn, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(MovingSurfaceComponent, walkableSlope, PropertyDataType::Float, 0.0f, 89.0f),
				ADD_PROPERTY_RANGED(MovingSurfaceComponent, stickMeters, PropertyDataType::Float, 0.0f, MostStick)
			});
	}
};

}
