#pragma once

#include <string>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Something a character can hold on to and climb (see ClimberComponent): a wall of stones to grip, a ledge, a hanging
// chain or rope - also on something that moves (a child entity on a bone of a walking giant: it is climbed where the
// bone is now)
//
// How to use it: Add Component > Climbable on an entity whose +Z axis points out of the surface toward the climber
// (he faces into it, along -Z) and whose +Y is up the surface. The hold area is the rectangle 'halfWidth' (x) by
// 'halfHeight' (y) around the entity, in meters. A Rope ('isRope') is climbed only up and down its middle line
struct ClimbableComponent
{
	static constexpr float MostSize  = 100.0f;
	static constexpr float MostSpeed = 10.0f;

	bool  isEnabled  = true;  // off: nobody can grab it (a script turns it on when the way is open)
	bool  isRope     = false; // up and down only, on its middle line
	float halfWidth  = 1.0f;
	float halfHeight = 2.0f;

	// From the point the hands hold (on the surface) to the climber's feet, in the surface's own axes (meters:
	// x right, y up, z out of it): his feet hang under his hands and his body is off the surface
	// (the defaults fit the hanging clips: the hands 1.74 m over the feet, the wall 0.42 m before them)
	glm::vec3 hangOffset = glm::vec3(0.0f, -1.74f, 0.42f);

	float grabReach    = 1.6f; // the feet within this of where they would hang: the climber may grab it
	float climbSpeed   = 0.4f;  // meters a second up and down (the hands of the climbing loop stay on the hold)
	float shimmySpeed  = 0.32f; // and aside

	// Rungs: the holds are lines this far apart up the surface (meters; 0: he holds on anywhere). Stopped, the climber
	// settles onto the nearest one, so his hands rest on the handholds the scene puts there ('holdOffset': a rung's
	// height from the middle; the climbing loop then grips the rungs too when its stride is a multiple of the spacing)
	float holdSpacing = 0.0f;
	float holdOffset  = 0.0f;

	// Pushing up past the top edge: climbs over it and stands this far from the edge (meters, surface axes: z < 0 is
	// over the top, behind the face) - false: the top edge is only the end of the holds
	bool      canClimbOver = true;
	glm::vec3 overStandOffset = glm::vec3(0.0f, 0.0f, -0.5f);

	// The climbables reached by a hop over this one's edge (or with Space toward them): their entity names
	std::string linkUp;
	std::string linkDown;
	std::string linkLeft;
	std::string linkRight;

	std::string grabPrompt = "Grab [E]";

	// A tether (TetherComponent) may hook it: thrown at it (from up to the tether's 'anchorReach'), the thrower is
	// pulled along the chain to it and hangs on its hold nearest to him (a chain on a giant's belt reached from below)
	bool isTetherAnchor = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<ClimbableComponent>("Climbable", EngineAssets::Icons::BoxCollider,
			{
				ADD_PROPERTY(ClimbableComponent, isEnabled, PropertyDataType::Bool),
				ADD_PROPERTY(ClimbableComponent, isRope, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(ClimbableComponent, halfWidth, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY_RANGED(ClimbableComponent, halfHeight, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY(ClimbableComponent, hangOffset, PropertyDataType::Float3),
				ADD_PROPERTY_RANGED(ClimbableComponent, grabReach, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(ClimbableComponent, climbSpeed, PropertyDataType::Float, 0.0f, MostSpeed),
				ADD_PROPERTY_RANGED(ClimbableComponent, shimmySpeed, PropertyDataType::Float, 0.0f, MostSpeed),
				ADD_PROPERTY_RANGED(ClimbableComponent, holdSpacing, PropertyDataType::Float, 0.0f, MostSize),
				ADD_PROPERTY(ClimbableComponent, holdOffset, PropertyDataType::Float),
				ADD_PROPERTY(ClimbableComponent, canClimbOver, PropertyDataType::Bool),
				ADD_PROPERTY(ClimbableComponent, overStandOffset, PropertyDataType::Float3),
				ADD_PROPERTY(ClimbableComponent, linkUp, PropertyDataType::String),
				ADD_PROPERTY(ClimbableComponent, linkDown, PropertyDataType::String),
				ADD_PROPERTY(ClimbableComponent, linkLeft, PropertyDataType::String),
				ADD_PROPERTY(ClimbableComponent, linkRight, PropertyDataType::String),
				ADD_PROPERTY(ClimbableComponent, grabPrompt, PropertyDataType::String),
				ADD_PROPERTY(ClimbableComponent, isTetherAnchor, PropertyDataType::Bool)
			});
	}
};

}
