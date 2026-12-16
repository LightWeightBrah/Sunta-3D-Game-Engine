#pragma once

#include <string>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// Grass, flowers, stones: thousands of copies of a small model scattered over an area and drawn in one call
//
// How to use it: Add Component > Foliage on an entity in the middle of the area. 'modelName' is a model without bones
// (a tuft of grass made of crossed cards with an alpha texture: transparent pixels are cut out); 'count' copies are
// scattered over the 'areaSizeX' x 'areaSizeZ' rectangle around the entity, each turned at random, between 'minScale'
// and 'maxScale' big, standing on a Terrain where there is one. A 'densityMask' (a grey picture over the area: white =
// full, black = none, rows from -Z to +Z) keeps them off roads and out of camps. The wind sways their tops ('sway'
// meters at the top of a 1 m model, 'swaySpeed'); past 'drawDistance' meters from the camera they shrink away (no
// popping). 'tint' colors them, 'tintVariation' 0..1 makes some darker or lighter
struct FoliageComponent
{
	static constexpr float MaxArea     = 4000.0f;
	static constexpr int   MaxCount    = 200000;
	static constexpr float MaxDistance = 500.0f;

	std::string modelName;
	int         count = 2000;
	float       areaSizeX = 50.0f;
	float       areaSizeZ = 50.0f;
	std::string densityMask;
	float       minScale = 0.7f;
	float       maxScale = 1.3f;
	float       sway      = 0.08f;
	float       swaySpeed = 1.6f;
	float       drawDistance = 60.0f;
	glm::vec3   tint = glm::vec3(1.0f);
	float       tintVariation = 0.25f;
	int         seed = 1;

	// ========== The field look (stylized grass, see AIContext/autonomy/GRASS_STUDY.md) ==========
	// Lit as the ground under it (its normal straight up: a field reads as one mass, not thousands of cards), taking
	// the shadows of the sun, colored from 'rootColor' at the ground (the ground's own color: no seam) to 'tipColor'
	// at the top, the card's picture only 'pictureInfluence' of it. Big patches of 'patchColor' over the world
	// ('patchSize' meters), a few 'accentColor' copies ('accentChance' of them, taller). The wind runs in waves
	// across the field towards 'windAngle' (degrees from +X), 'windWaveSize' meters apart at 'windWaveSpeed' m/s;
	// 'swayFrameRate' > 0 steps the sway at that many pictures a second (each copy at its own moment: hand drawn
	// animation, never all at once). Characters part it within 'pushRadius' meters
	bool        isFieldLook      = false;
	glm::vec3   rootColor        = glm::vec3(0.35f, 0.32f, 0.27f);
	glm::vec3   tipColor         = glm::vec3(0.62f, 0.55f, 0.38f);
	float       pictureInfluence = 0.3f;
	glm::vec3   patchColor       = glm::vec3(0.5f, 0.42f, 0.3f);
	float       patchSize        = 9.0f;
	float       patchStrength    = 0.5f;
	glm::vec3   accentColor      = glm::vec3(0.78f, 0.7f, 0.5f);
	float       accentChance     = 0.06f;
	float       windAngle        = 30.0f;
	float       windWaveSize     = 10.0f;
	float       windWaveSpeed    = 3.0f;
	float       swayFrameRate    = 0.0f;
	float       pushRadius       = 0.9f;
	// Mown by blades swept low through it (FoliageSystem::Cut): cut down to 'cutHeight' of its height, growing back
	// over 'regrowSeconds'; 'cutEffect' (an effect's name, see EffectSystem) bursts where fresh grass is cut
	float       cutHeight        = 0.3f;
	float       regrowSeconds    = 60.0f;
	std::string cutEffect;
	// How tall the model is (meters, at size 1): where its root ends and its tip is, for the colors
	float       bladeHeight      = 0.6f;

	// ========== Filled while the game plays, not saved with the scene ==========

	// Every copy: its place (xyz) and size (w), its turn (x, radians), its tint factor (y), its sway phase (z)
	std::vector<glm::vec4> places;
	std::vector<glm::vec4> extras;
	bool isScattered = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<FoliageComponent>("Foliage", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(FoliageComponent, modelName, PropertyDataType::String),
				ADD_PROPERTY_RANGED(FoliageComponent, count, PropertyDataType::Int, 0, MaxCount),
				ADD_PROPERTY_RANGED(FoliageComponent, areaSizeX, PropertyDataType::Float, 1.0f, MaxArea),
				ADD_PROPERTY_RANGED(FoliageComponent, areaSizeZ, PropertyDataType::Float, 1.0f, MaxArea),
				ADD_PROPERTY(FoliageComponent, densityMask, PropertyDataType::String),
				ADD_PROPERTY_RANGED(FoliageComponent, minScale, PropertyDataType::Float, 0.01f, 20.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, maxScale, PropertyDataType::Float, 0.01f, 20.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, sway, PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, swaySpeed, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, drawDistance, PropertyDataType::Float, 1.0f, MaxDistance),
				ADD_PROPERTY(FoliageComponent, tint, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(FoliageComponent, tintVariation, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(FoliageComponent, seed, PropertyDataType::Int),
				ADD_PROPERTY(FoliageComponent, isFieldLook, PropertyDataType::Bool),
				ADD_PROPERTY(FoliageComponent, rootColor, PropertyDataType::Color),
				ADD_PROPERTY(FoliageComponent, tipColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(FoliageComponent, pictureInfluence, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(FoliageComponent, patchColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(FoliageComponent, patchSize, PropertyDataType::Float, 0.5f, 200.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, patchStrength, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(FoliageComponent, accentColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(FoliageComponent, accentChance, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, windAngle, PropertyDataType::Float, -360.0f, 360.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, windWaveSize, PropertyDataType::Float, 0.5f, 200.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, windWaveSpeed, PropertyDataType::Float, 0.0f, 50.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, swayFrameRate, PropertyDataType::Float, 0.0f, 60.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, pushRadius, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, cutHeight, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(FoliageComponent, regrowSeconds, PropertyDataType::Float, 0.0f, 3600.0f),
				ADD_PROPERTY(FoliageComponent, cutEffect, PropertyDataType::String),
				ADD_PROPERTY_RANGED(FoliageComponent, bladeHeight, PropertyDataType::Float, 0.01f, 10.0f)
			});
	}
};

}
