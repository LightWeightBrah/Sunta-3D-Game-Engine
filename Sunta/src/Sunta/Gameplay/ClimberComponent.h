#pragma once

#include <string>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// The player can grab Climbables (E) and climb them (see ClimbSystem): W/S up and down, A/D aside, over the top edge,
// Space hops to the next hold in the held direction (or lets go with none held), Ctrl lets go, the attack button strikes
// from the hold. Moving on a hold costs stamina; a shake of what he holds on to drains it, and with none left he falls
//
// How to use it: Add Component > Climber on the player, with the names of his climbing animations. What he holds (his
// children on the bone 'stowFromBone': the weapon in his hand) is carried on 'stowBone' while he climbs, back in the
// hand for a blow
struct ClimberComponent
{
	static constexpr float MostSeconds = 10.0f;

	std::string hangAnimation        = "Climb_Hang";
	std::string upAnimation          = "Climb_Up";
	std::string downAnimation        = "Climb_Down";
	std::string shimmyLeftAnimation  = "Climb_Shimmy_Left";
	std::string shimmyRightAnimation = "Climb_Shimmy_Right";
	std::string overAnimation        = "Climb_Over";
	std::string hopAnimation         = "Climb_Hop";
	std::string ropeHangAnimation    = "Rope_Hang";
	std::string ropeUpAnimation      = "Rope_Climb";
	std::string attackAnimation      = "Climb_Stab";

	float overSeconds = 1.6f;
	float hopSeconds  = 0.8f;
	float hopReach    = 4.0f; // meters to the next hold
	float hopHeight   = 0.35f;

	float staminaPerMeter     = 4.0f;
	float hopStamina          = 15.0f;
	float shakeDrainPerSecond = 22.0f;
	float letGoPush           = 1.5f; // meters a second away from the surface when he lets go

	std::string stowFromBone      = "Weapon_R";
	std::string stowBone          = "Chest";
	glm::vec3   stowPosition      = glm::vec3(0.0f, 0.0f, 0.25f);
	glm::vec3   stowRotation      = glm::vec3(0.0f, 0.0f, 160.0f);

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<ClimberComponent>("Climber", EngineAssets::Icons::Transform,
			{
				ADD_PROPERTY(ClimberComponent, hangAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, upAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, downAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, shimmyLeftAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, shimmyRightAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, overAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, hopAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, ropeHangAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, ropeUpAnimation, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, attackAnimation, PropertyDataType::String),
				ADD_PROPERTY_RANGED(ClimberComponent, overSeconds, PropertyDataType::Float, 0.0f, MostSeconds),
				ADD_PROPERTY_RANGED(ClimberComponent, hopSeconds, PropertyDataType::Float, 0.0f, MostSeconds),
				ADD_PROPERTY_RANGED(ClimberComponent, hopReach, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY_RANGED(ClimberComponent, hopHeight, PropertyDataType::Float, 0.0f, 5.0f),
				ADD_PROPERTY_RANGED(ClimberComponent, staminaPerMeter, PropertyDataType::Float, 0.0f, 100.0f),
				ADD_PROPERTY_RANGED(ClimberComponent, hopStamina, PropertyDataType::Float, 0.0f, 200.0f),
				ADD_PROPERTY_RANGED(ClimberComponent, shakeDrainPerSecond, PropertyDataType::Float, 0.0f, 500.0f),
				ADD_PROPERTY_RANGED(ClimberComponent, letGoPush, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY(ClimberComponent, stowFromBone, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, stowBone, PropertyDataType::String),
				ADD_PROPERTY(ClimberComponent, stowPosition, PropertyDataType::Float3),
				ADD_PROPERTY(ClimberComponent, stowRotation, PropertyDataType::Float3)
			});
	}
};

}
