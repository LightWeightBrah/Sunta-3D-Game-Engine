#pragma once

#include <string>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

// The look of the whole scene: the sky around it, the fog in it, and how the picture is put on the screen (HDR, bloom)
//
// How to use it: Add Component > Environment on one entity of the scene (e.g. the Moonlight); a second one is ignored
// 'skyboxFolder' is a folder with six pictures of the sky: right, left, top, bottom, front and back (.jpg or .png),
// e.g. @game/Skyboxes/AshenNight (Tools/Skybox/panorama_to_cubemap.py makes them from a panorama). Empty = no sky
// 'skyBrightness' darkens or brightens it. With 'isFogEnabled' far things fade into 'fogColor': 'fogDensity' 0.03
// is a light haze (half the color at about 28 m), 0.08 a thick fog (half at about 10 m)
// A script can change it during the game: this.environment.fogDensity = 0.1 (the fog thickens when the boss wakes up)
struct EnvironmentComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxSkyBrightness = 5.0f;
	static constexpr float MaxFogDensity    = 0.5f;
	static constexpr float MaxExposure       = 4.0f;
	static constexpr float MaxBloomThreshold = 5.0f;
	static constexpr float MaxBloomIntensity = 3.0f;
	static constexpr int   MaxPixelSize      = 16;

	std::string skyboxFolder;
	float       skyBrightness = 1.0f;

	bool      isFogEnabled = true;
	glm::vec3 fogColor     = glm::vec3(0.08f, 0.075f, 0.075f);
	float     fogDensity   = 0.03f;

	// Cloud shadows: soft patches of shade drifting over the land with the wind, dimming the sun ('cloudShadow' how
	// much, 0 = none; 'cloudSize' meters across a cloud; 'cloudSpeed' m/s towards 'cloudAngle' degrees from +X)
	float     cloudShadow  = 0.0f;
	float     cloudSize    = 40.0f;
	float     cloudSpeed   = 2.5f;
	float     cloudAngle   = 35.0f;
	// The one wind (see Wind): towards 'windAngle' degrees from +X at 'windStrength' m/s (0 = still air), 'windGusts'
	// 0..1 of it coming and going. Capes and particles take it by their own 'windResponse'; under the terrain it is still
	float     windAngle    = 30.0f;
	float     windStrength = 0.0f;
	float     windGusts    = 0.6f;
	// Texture detail (for a pixel art look, where fine texture detail crawls as the camera turns): 'textureBlur'
	// mip levels softer than the screen needs (0 = sharp), 'textureDetail' how much of the texture's small shapes
	// stay against its local average color (1 = all, 0.5 = half the contrast: calm surfaces, big shapes)
	float     textureBlur   = 0.0f;
	float     textureDetail = 1.0f;
	// Things nearer the camera than this (meters, 0 = off) are left out in a fine pattern, more the nearer: a wall or a
	// pole the camera comes up against is seen through instead of filling the screen with a flat blur
	float     nearCameraFade = 0.0f;

	// HDR (see PostProcessing): the scene keeps lights brighter than white and is tone mapped onto the screen
	// 'exposure' brightens or darkens the whole picture. Bloom: what is brighter than 'bloomThreshold' glows around
	// itself, 'bloomIntensity' strong, 'bloomBlurPasses' wide. Without an Environment the defaults below are used
	bool  isPostProcessingEnabled = true;
	float exposure                = 0.8f;
	bool  isBloomEnabled          = true;
	float bloomThreshold          = 0.7f;
	float bloomIntensity          = 1.2f;
	int   bloomBlurPasses         = 6;

	// How hard the player's blows (given and taken) kick the picture: an impact frame (see PostProcessing::Kick)
	// of the blow's camera shake times this. 0: never
	float hitImpactFrame          = 0.0f;

	// Pixel art made of 3D (the look of games drawn in low resolution with few colors): every 'pixelSize' x
	// 'pixelSize' screen pixels show one pixel of the picture (1 = off); 'paletteLevels' colors per channel
	// (0 = off), mixed in a fixed pattern ('ditherStrength' 0..1, the checkered blend of old games where two colors
	// meet); 'outlineStrength' 0..1 darkens the edges of things against what is behind them (from the depth),
	// 'outlineColor' is that dark ink
	int       pixelSize       = 1;
	// The picture's height in big pixels (0 = off, 'pixelSize' as it is): the size of a big pixel follows the window
	// (360: 2 screen pixels at 720p, 3 at 1080p, 4 at 1440p), so the look is the same on every screen
	int       pixelLines      = 0;

	int GetPixelSize(float screenHeight) const
	{
		if (pixelLines <= 0 || pixelSize <= 1 || screenHeight <= 0.0f)
			return pixelSize;
		return glm::max(2, (int)std::lround(screenHeight / (float)pixelLines));
	}
	int       paletteLevels   = 0;
	float     ditherStrength  = 0.5f;
	float     outlineStrength = 0.0f;
	glm::vec3 outlineColor    = glm::vec3(0.05f, 0.04f, 0.06f);
	// The palette's color ramps (pixelSize > 1 and paletteLevels > 1: 'paletteLevels' steps of lightness): the darker
	// steps turn their hue towards 'shadowHue', the lighter towards 'lightHue' (degrees of OKLab hue: 290 violet,
	// 80 warm yellow), 'hueShift' 0..1 how far; 'cleanLines' keeps the outlines one pixel thick (no corners of L's),
	// 'removeOrphans' drops lone pixels of a color unlike all their neighbours
	float     hueShift        = 0.0f;
	float     shadowHue       = 290.0f;
	float     lightHue        = 80.0f;
	bool      cleanLines      = true;
	bool      removeOrphans   = true;
	// The camera held on the grid of the big pixels (t3ssel8r): it moves in whole pixels as seen this far away
	// (meters; the follow camera's distance), the picture then slid by the rest - what stands still stays still
	// instead of its edges and colors crawling as the camera follows the player. 0 = off
	float     pixelSnapDistance = 0.0f;
	// How firmly a big pixel keeps its color from the last frame (0..1 of a palette step): a color that wavers on the
	// border of two steps of its ramp as the camera moves stays on the step it had, instead of flickering between
	// them (the surface seen in the last frame at the same place in the world). 0 = off
	float     paletteHysteresis = 0.35f;
	// How much of a big pixel's color (before the palette) comes from where that point of the world was last frame
	// (0..0.9): as the camera turns round the player, the picture slides by parts of a big pixel and the edges of
	// shapes step to and fro between two pixels; carried over, they glide. Held to the colors of the pixel now (what
	// moved away leaves no ghost). 0 = off
	float     paletteTemporal = 0.0f;

	// A painted look (the picture as an oil painting: flat strokes of color with sharp edges between them, which
	// hides how simple the models and their textures are): 'paintRadius' is the size of a stroke in screen pixels
	// (a Kuwahara filter; 0 = off). The grade of the colors: 'saturation' (1 = as lit), 'contrast' (1 = as lit),
	// 'colorTint' multiplies the picture (a warm gold of an evening), 'vignette' 0..1 darkens its corners
	int       paintRadius     = 0;
	float     saturation      = 1.0f;
	float     contrast        = 1.0f;
	glm::vec3 colorTint       = glm::vec3(1.0f);
	float     vignette        = 0.0f;

	// The finish of a full resolution picture (pixelSize 1, no paint): 'antiAliasing' smooths the stairs of edges
	// (FXAA), 'ambientOcclusion' 0..2 darkens creases and the ground under things (from the depth, within
	// 'occlusionRadius' meters), 'lightShafts' 0..2 the rays of the shadow light (the sun, the moon) through gaps in
	// what stands before the sky, 'sharpen' 0..1 crisper textures, 'filmGrain' 0..1 a fine moving grain
	bool      antiAliasing     = false;
	float     ambientOcclusion = 0.0f;
	float     occlusionRadius  = 0.6f;
	float     lightShafts      = 0.0f;
	float     sharpen          = 0.0f;
	float     filmGrain        = 0.0f;

	// The game's own screen shader (a .shader of the game, by its name; see ResourceLoader::LoadShadersFromDirectory):
	// it draws the finished picture on the screen in place of the engine's Composite.shader (start from a copy of it).
	// It is given 'scene' (the HDR picture), 'bloom' and 'hasBloom', 'sceneDepth', 'exposure', 'time' (seconds) and
	// every number above by the same names. Empty: the engine's own. Not used with the pixel art look
	std::string screenShader;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<EnvironmentComponent>("Environment", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(EnvironmentComponent, skyboxFolder, PropertyDataType::String),
				ADD_PROPERTY_RANGED(EnvironmentComponent, skyBrightness, PropertyDataType::Float, 0.0f, MaxSkyBrightness),
				ADD_PROPERTY(EnvironmentComponent, isFogEnabled, PropertyDataType::Bool),
				ADD_PROPERTY(EnvironmentComponent, fogColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(EnvironmentComponent, fogDensity, PropertyDataType::Float, 0.0f, MaxFogDensity),
				ADD_PROPERTY_RANGED(EnvironmentComponent, cloudShadow, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, cloudSize, PropertyDataType::Float, 1.0f, 1000.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, cloudSpeed, PropertyDataType::Float, 0.0f, 100.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, cloudAngle, PropertyDataType::Float, -360.0f, 360.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, windAngle, PropertyDataType::Float, -360.0f, 360.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, windStrength, PropertyDataType::Float, 0.0f, 50.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, windGusts, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, textureBlur, PropertyDataType::Float, 0.0f, 4.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, textureDetail, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, nearCameraFade, PropertyDataType::Float, 0.0f, 5.0f),
				ADD_PROPERTY(EnvironmentComponent, isPostProcessingEnabled, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(EnvironmentComponent, exposure, PropertyDataType::Float, 0.0f, MaxExposure),
				ADD_PROPERTY(EnvironmentComponent, isBloomEnabled, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(EnvironmentComponent, bloomThreshold, PropertyDataType::Float, 0.0f, MaxBloomThreshold),
				ADD_PROPERTY_RANGED(EnvironmentComponent, bloomIntensity, PropertyDataType::Float, 0.0f, MaxBloomIntensity),
				ADD_PROPERTY(EnvironmentComponent, bloomBlurPasses, PropertyDataType::Int),
				ADD_PROPERTY_RANGED(EnvironmentComponent, hitImpactFrame, PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, pixelSize, PropertyDataType::Int, 1, MaxPixelSize),
				ADD_PROPERTY_RANGED(EnvironmentComponent, pixelLines, PropertyDataType::Int, 0, 2160),
				ADD_PROPERTY_RANGED(EnvironmentComponent, paletteLevels, PropertyDataType::Int, 0, 64),
				ADD_PROPERTY_RANGED(EnvironmentComponent, ditherStrength, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, outlineStrength, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(EnvironmentComponent, outlineColor, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(EnvironmentComponent, hueShift, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, shadowHue, PropertyDataType::Float, 0.0f, 360.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, lightHue, PropertyDataType::Float, 0.0f, 360.0f),
				ADD_PROPERTY(EnvironmentComponent, cleanLines, PropertyDataType::Bool),
				ADD_PROPERTY(EnvironmentComponent, removeOrphans, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(EnvironmentComponent, pixelSnapDistance, PropertyDataType::Float, 0.0f, 100.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, paletteHysteresis, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, paletteTemporal, PropertyDataType::Float, 0.0f, 0.9f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, paintRadius, PropertyDataType::Int, 0, 8),
				ADD_PROPERTY_RANGED(EnvironmentComponent, saturation, PropertyDataType::Float, 0.0f, 3.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, contrast, PropertyDataType::Float, 0.0f, 3.0f),
				ADD_PROPERTY(EnvironmentComponent, colorTint, PropertyDataType::Color),
				ADD_PROPERTY_RANGED(EnvironmentComponent, vignette, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(EnvironmentComponent, antiAliasing, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(EnvironmentComponent, ambientOcclusion, PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, occlusionRadius, PropertyDataType::Float, 0.05f, 4.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, lightShafts, PropertyDataType::Float, 0.0f, 2.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, sharpen, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnvironmentComponent, filmGrain, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(EnvironmentComponent, screenShader, PropertyDataType::String)
			});
	}
};

}
