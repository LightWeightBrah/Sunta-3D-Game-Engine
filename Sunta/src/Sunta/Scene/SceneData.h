#pragma once
#include <glm/glm.hpp>

#include "Sunta/Renderer/LightingCommon.h"

namespace Sunta
{
	
class LightSource;
	
	
struct DirectionalLightData
{
	glm::vec3	direction			= glm::vec3(0.0f);
	
	LightColor	color;
};

struct PointLightData
{
	glm::vec3	position			= glm::vec3(0.0f);

	LightColor	color;
	Attenuation attenuation;
};

struct SpotlightData
{
	glm::vec3	position			= glm::vec3(0.0f);
	glm::vec3	spotlightDirection	= glm::vec3(0.0f);

	float		innercutOffAngle	= 12.5f;
	float		outerCutOffAngle	= 17.5f;

	LightColor	color;
	Attenuation attenuation;
};

struct SceneData
{
	glm::mat4 viewMatrix;
	glm::mat4 projectionMatrix;
	glm::vec3 cameraPosition;

	// Usually we only have 1 directional light (sun), but let's keep it flexible for the user
	std::vector<DirectionalLightData>	directionalLights;
	std::vector<PointLightData>			pointLights;
	std::vector<SpotlightData>			spotlights;

	// Distance fog (from the scene's Environment): far things fade into 'fogColor'. Density 0 = no fog
	glm::vec3 fogColor   = glm::vec3(0.0f);
	float     fogDensity = 0.0f;

	// The shadows of the first directional light (filled by ShadowRenderer when its shadow map was drawn this frame)
	bool      hasShadows         = false;
	glm::mat4 lightSpaceMatrix   = glm::mat4(1.0f);
	float     shadowStrength     = 0.0f;
	float     shadowNormalOffset = 0.0f;
	int       shadowSoftness     = 1;

	// Cloud shadows (see EnvironmentComponent::cloudShadow): how much, a cloud's size (m), the drift (m/s on x, z),
	// and the clock that moves them
	glm::vec4 cloudShadow        = glm::vec4(0.0f, 40.0f, 0.0f, 0.0f);
	float     cloudTime          = 0.0f;
	// Texture detail (see EnvironmentComponent::textureBlur): mip levels softer, how much of the small shapes stay, and
	// the distance from the camera within which things are seen through (nearCameraFade)
	glm::vec3 textureDetail      = glm::vec3(0.0f, 1.0f, 0.0f);
};

}