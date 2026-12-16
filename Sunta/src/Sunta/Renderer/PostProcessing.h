#pragma once

#include <glm/glm.hpp>

#include <memory>

namespace Sunta
{

class Framebuffer;
class Shader;
class VertexArray;

// How the finished picture of the scene is turned into what the screen shows (see EnvironmentComponent)
struct PostProcessSettings
{
	// How bright the picture is before tone mapping: 1 = as lit, more = brighter
	float exposure = 0.8f;

	// The glow around bright things (fire, embers, glowing armor): what is brighter than 'bloomThreshold' spreads
	// around itself, added 'bloomIntensity' strong. More 'bloomBlurPasses' = a wider glow
	bool  isBloomEnabled  = true;
	float bloomThreshold  = 0.7f;
	float bloomIntensity  = 1.2f;
	int   bloomBlurPasses = 6;

	// Pixel art (see EnvironmentComponent): the size of one pixel of the picture, colors per channel, the dither,
	// the outlines; 'depthFromProjection' = the camera projection's [2][2] and [3][2], to turn depth into meters
	int       pixelSize           = 1;
	int       paletteLevels       = 0;
	float     ditherStrength      = 0.5f;
	float     outlineStrength     = 0.0f;
	glm::vec3 outlineColor        = glm::vec3(0.0f);
	float     outlineFog          = 0.0f; // the scene's fog density: the outlines fade with distance as the fog thickens
	glm::vec2 depthFromProjection = glm::vec2(-1.0f, -0.2f);
	// The palette's color ramps (PixelArt.shader): how far darker steps turn towards 'shadowHue' and lighter ones
	// towards 'lightHue' (OKLab hue, degrees); one pixel lines without the corners of their L's; lone pixels removed
	float     hueShift            = 0.0f;
	float     shadowHue           = 290.0f;
	float     lightHue            = 80.0f;
	bool      cleanLines          = true;
	bool      removeOrphans       = true;
	// How far the picture slides on the screen (in big pixels): the rest of the camera's step after it was held on
	// the pixel grid (see EnvironmentComponent::pixelSnapDistance)
	glm::vec2 pixelShift          = glm::vec2(0.0f);
	// The palette's memory of the last frame (see EnvironmentComponent::paletteHysteresis) and the camera's
	// projection * view of this frame, to find where each pixel was then
	float     paletteHysteresis   = 0.0f;
	float     paletteTemporal     = 0.0f; // (see EnvironmentComponent::paletteTemporal)
	glm::mat4 viewProjection      = glm::mat4(1.0f);

	// The painted look and the grade of the colors (see EnvironmentComponent)
	int       paintRadius = 0;
	float     saturation  = 1.0f;
	float     contrast    = 1.0f;
	glm::vec3 colorTint   = glm::vec3(1.0f);
	float     vignette    = 0.0f;

	// The finish of a full resolution picture (see EnvironmentComponent); 'pixelsPerMeter' = how many screen pixels
	// one meter is at one meter from the camera (the ambient occlusion's reach), 'lightOnScreen' = where the shadow
	// light is on the screen (0..1) and in 'z' how much it faces the camera (0: behind it, no shafts)
	bool      antiAliasing     = false;
	float     ambientOcclusion = 0.0f;
	float     occlusionRadius  = 0.6f;
	float     pixelsPerMeter   = 1000.0f;
	float     lightShafts      = 0.0f;
	glm::vec3 lightOnScreen    = glm::vec3(0.5f, 0.5f, 0.0f);
	glm::vec3 lightShaftColor  = glm::vec3(1.0f);
	float     sharpen          = 0.0f;
	float     filmGrain        = 0.0f;

	// The game's own screen shader in place of Composite.shader (see EnvironmentComponent::screenShader), or none
	std::shared_ptr<Shader> screenShader;
};

// HDR and bloom (see learnopengl.com: HDR, Bloom)
//
// Between Begin and End the scene is drawn into a framebuffer of floating point colors, so a light brighter than white
// (a fire up close, the boss's glowing cracks) keeps how bright it really is instead of being cut at 1. End then:
//  1. bright pass: keeps only what is brighter than the threshold, in a picture of a quarter of the size
//  2. blur: blurs that picture with a Gaussian blur, horizontally and vertically in turns (two framebuffers in turns)
//  3. composite: the scene + the blurred glow, multiplied by the exposure and tone mapped (ACES) back into 0..1,
//     drawn over the whole screen, where the HUD then goes on top
class PostProcessing
{
public:
	// Starts drawing the scene into the HDR framebuffer of this size. False when it can't be made (draw as before)
	static bool Begin(int width, int height, float clearR, float clearG, float clearB);

	// Puts the finished picture on the screen (the framebuffer used before Begin)
	static void End(const PostProcessSettings& settings);

	// See-through things (crystal, ice): between Begin and End, copies what is drawn so far, so they can show it
	// through themselves, bent (see Lit.shader, CalculateCrystal). False when there is nothing to copy from
	static bool CopySceneForSeeThrough();
	// Binds that copy to a texture slot; its size in pixels
	static void BindSceneCopy(unsigned int slot);

	// Glowing streaks (Weapon Trail) in pixel art: between BeginGlow and EndGlow they are drawn into a picture of their
	// own instead of the scene, kept out of the palette and the ink, and laid over the finished pixels in a ramp of their
	// own - white-hot where the streak is strong, its own color, then a dither of it (a gleam that tapers, not a flat
	// board of one palette color). The glow picture has no depth: 'depthSlot' gets the scene's depth, to hide the streaks
	// behind walls in their shader. False without pixel art (or no scene being drawn): draw them into the scene as before
	static bool BeginGlow(unsigned int depthSlot);
	static void EndGlow();
	// True between a successful copy and the end of the scene
	static bool HasSceneCopy() { return hasSceneCopy; }
	static glm::vec2 GetSceneCopySize();

	// An impact frame: for a blink the picture is blurred out from its middle, its colors split at the edges and its
	// contrast punched up (the way fighting games and action films sell a heavy blow). 'strength' 0..1, fading
	// over 'seconds' of real time; a stronger kick replaces a weaker one still fading
	static void Kick(float strength, float seconds = 0.3f);

	// A blow in the game kicks the picture by its camera shake times this (the scene's Environment sets it; 0: never)
	static void KickFromHit(float cameraShake);
	static inline float hitKickPerShake = 0.0f;
	// Developer builds (F4): the first pixel look instead of PixelArt.shader - the full picture read in blocks of 4,
	// 16 levels a channel, ink from the depth (Composite.shader) - to compare the two
	static inline bool  isClassicPixelLook = false;

private:
	static inline std::shared_ptr<Framebuffer> sceneTarget;
	static inline std::shared_ptr<Framebuffer> sceneCopy;
	static inline bool isDrawingScene = false;
	static inline bool hasSceneCopy   = false;
	static inline std::shared_ptr<Framebuffer> bloomTargets[2];
	// The glowing streaks of this frame (BeginGlow); 'isPixelArtFrame': the last frame was drawn as pixel art
	static inline std::shared_ptr<Framebuffer> glowTarget;
	static inline bool hasGlow         = false;
	static inline bool isPixelArtFrame = false;

	static inline std::shared_ptr<Shader> brightPassShader;
	static inline std::shared_ptr<Shader> blurShader;
	static inline std::shared_ptr<Shader> compositeShader;
	static inline std::shared_ptr<Shader> pixelArtShader;
	// The pixel art's low resolution pictures: the scene brought down to them, then inked
	// ([0] and [2] take turns as the picture brought down: the other one is the last frame's, the palette's memory;
	// their second picture keeps the colors before the palette, for the temporal blend)
	static inline std::shared_ptr<Framebuffer> pixelTargets[3];
	static inline int       pixelDownIndex      = 0;
	static inline bool      hasPixelHistory     = false;
	static inline glm::ivec2 pixelHistorySize   = glm::ivec2(0);
	static inline glm::mat4 lastViewProjection  = glm::mat4(1.0f);

	// Two triangles over the whole screen
	static inline std::shared_ptr<VertexArray> screenQuad;

	static void EnsureInitialized();
	static void EnsureTargets(int width, int height);
	static void DrawScreenQuad();

	// Returns which of the two bloom targets holds the blurred glow
	static int MakeBloom(const PostProcessSettings& settings);
	static void DrawPixelArt(const PostProcessSettings& settings, int bloom);
};

}
