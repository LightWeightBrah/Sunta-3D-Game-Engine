#pragma once

#include <string>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// A flock of birds (crows on a battlefield, pigeons on a square) that lives on its own and flees from the player: they
// sit pecking at the ground around the entity, burst up and away when someone comes near (closer still when walking
// quietly, farther when running, riding or fighting near them), circle high over the place and land again once it is
// quiet. A world where things react without being asked feels alive (AIContext/autonomy/VISUAL_ALIVE_STUDY.md #2)
//
// How to use it: Add Component > Flock on an entity on the ground; 'modelName' is a small model without bones facing
// +Z whose wings are the vertices farther than 'wingRoot' meters from its middle (they fold on the ground and beat in
// the air). 'count' birds sit within 'areaRadius' meters. A character within 'fleeDistance' (or 'alarmDistance' when
// it runs or fights) startles them; they fly 'flySpeed' m/s up to 'circleHeight' meters, circle 'circleRadius' wide,
// and come back after 'returnSeconds' when nobody is within 'alarmDistance'
struct FlockComponent
{
	static constexpr int   MaxCount    = 64;
	static constexpr float MaxDistance = 100.0f;

	std::string modelName;
	int         count         = 8;
	float       areaRadius    = 2.5f;
	float       size          = 1.0f;
	glm::vec3   tint          = glm::vec3(1.0f);
	float       wingRoot      = 0.045f;
	float       fleeDistance  = 5.0f;
	float       alarmDistance = 11.0f;
	float       flySpeed      = 7.0f;
	float       circleHeight  = 9.0f;
	float       circleRadius  = 9.0f;
	float       returnSeconds = 14.0f;
	int         seed          = 1;
	// Creatures of the ground instead (rats in a crypt, frogs at a pool, lizards on a wall's foot): startled, they run
	// 'flySpeed' m/s along the floor away from the fright, zigzagging, and vanish into their holes after
	// 'hideSeconds'; once it is quiet they come back out at the edge of 'areaRadius' and scurry home
	bool        isGround      = false;
	float       hideSeconds   = 1.2f;

	// ========== Filled while the game plays, not saved with the scene ==========

	struct Bird
	{
		glm::vec3 home      = glm::vec3(0.0f); // where it sits
		glm::vec3 position  = glm::vec3(0.0f);
		glm::vec3 velocity  = glm::vec3(0.0f);
		float     yaw       = 0.0f;  // radians, 0 = facing +Z
		float     flight    = 0.0f;  // 0 = sitting (wings folded), 1 = flying
		float     delay     = 0.0f;  // seconds before it reacts to the flock's alarm (they don't all leave together)
		float     angle     = 0.0f;  // its place on the circle in the air
		float     peck      = 0.0f;  // seconds to the next hop or peck
		float     hop       = 0.0f;  // the hop or peck now playing (seconds left)
		float     phase     = 0.0f;
		bool      isHidden  = false; // a creature of the ground gone into its hole
	};
	enum class State { Sitting, Fleeing, Landing };

	std::vector<Bird> birds;
	State state       = State::Sitting;
	float stateTime   = 0.0f;
	glm::vec3 fleeFrom = glm::vec3(0.0f);
	bool  isScattered = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<FlockComponent>("Flock", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(FlockComponent, modelName, PropertyDataType::String),
				ADD_PROPERTY_RANGED(FlockComponent, count, PropertyDataType::Int, 0, MaxCount),
				ADD_PROPERTY_RANGED(FlockComponent, areaRadius, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FlockComponent, size, PropertyDataType::Float, 0.01f, 20.0f),
				ADD_PROPERTY(FlockComponent, tint, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(FlockComponent, wingRoot, PropertyDataType::Float, 0.0f, 5.0f),
				ADD_PROPERTY_RANGED(FlockComponent, fleeDistance, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FlockComponent, alarmDistance, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FlockComponent, flySpeed, PropertyDataType::Float, 0.1f, 50.0f),
				ADD_PROPERTY_RANGED(FlockComponent, circleHeight, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FlockComponent, circleRadius, PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(FlockComponent, returnSeconds, PropertyDataType::Float, 0.0f, 600.0f),
				ADD_PROPERTY(FlockComponent, seed, PropertyDataType::Int),
				ADD_PROPERTY(FlockComponent, isGround, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(FlockComponent, hideSeconds, PropertyDataType::Float, 0.0f, 30.0f)
			});
	}
};

}
