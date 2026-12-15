#pragma once

#include <memory>
#include <string>
#include <unordered_map>
#include <glm/glm.hpp>

namespace Sunta
{

class Font;
class Shader;
class Texture;
class VertexArray;

// Draws the game's UI (the HUD): flat rectangles and text over the 3D scene, in pixels of the screen
// 0,0 is the top left corner of the screen, x goes right, y goes down
//
// Everything between Begin and End is drawn on top of the scene, in the order it is called (later things cover earlier ones)
// The shader and the font are loaded the first time something is drawn, so a program that never draws UI loads nothing
class UIRenderer
{
public:
	static void Begin(const glm::vec2& screenSize);
	static void End();

	static glm::vec2 GetScreenSize() { return screenSize; }

	static void DrawRectangle(const glm::vec2& topLeft, const glm::vec2& size, const glm::vec4& color);
	// A picture (e.g. a frame of a video) stretched over the rectangle, its colors multiplied by 'tint'
	static void DrawImage(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& tint = glm::vec4(1.0f));

	// A part of a picture: 'area' is u, v, width, height in 0..1 of the texture (v = 0 is the top row)
	static void DrawImageArea(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& area,
		const glm::vec4& tint = glm::vec4(1.0f));

	// A frame that can be any size (nine-slice): the corners of the picture keep their shape, the edges stretch along
	// their length and the middle stretches both ways. 'borders' is left, top, right, bottom in pixels of the texture,
	// 'borderScale' how big one texture pixel of the borders is on the screen. A border of 0 makes that side stretch
	// (left/right only = three-slice, e.g. a bar whose ornate ends keep their shape however long the bar grows)
	static void DrawNineSlice(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& borders,
		float borderScale, const glm::vec4& tint = glm::vec4(1.0f));

	// A picture for the UI from a file (@game/... or @engine/...), loaded once and kept. nullptr when it can't be read
	// 'isPixelArt': drawn with hard pixels (nearest), never blurred when scaled - a picture of pixel art
	static std::shared_ptr<Texture> GetImage(const std::string& path, bool isPixelArt = false);

	static void DrawRectangleOutline(const glm::vec2& topLeft, const glm::vec2& size, float thickness, const glm::vec4& color);

	// A filled circle, and a ring of 'thickness' pixels drawn clockwise from the top for 'fraction' (0..1) of its way
	static void DrawDisc(const glm::vec2& center, float radius, const glm::vec4& color);
	static void DrawRing(const glm::vec2& center, float radius, float thickness, float fraction, const glm::vec4& color);

	// Letters 'pixelHeight' tall with a soft dark shadow, so the text can be read over a bright scene
	// A band of color that fades out to its left and right ends (behind a line of text: no hard box)
	static void DrawFadeBand(const glm::vec2& center, const glm::vec2& size, const glm::vec4& color);
	// A thin line that fades out to its ends (an ornament above and below a message)
	static void DrawFadeLine(const glm::vec2& center, float width, float thickness, const glm::vec4& color);

	// Text with a soft dark edge around its letters (readable over a bright sky as over a dark wall)
	static void DrawTextAt(const std::string& text, const glm::vec2& topLeft, float pixelHeight, const glm::vec4& color);
	static void DrawTextCentered(const std::string& text, const glm::vec2& center, float pixelHeight, const glm::vec4& color);
	static float MeasureText(const std::string& text, float pixelHeight);
	// How tall a line asked at 'pixelHeight' is drawn (a pixel font: whole multiples of its pixels, often taller)
	static float MeasureTextHeight(float pixelHeight);

	// The font of the UI from now on (a game's own, e.g. @game/UI/Fonts/...ttf); an empty path or a file that can't be
	// read keeps the engine's. Loaded once per path. 'pixelsPerEm' > 0: a pixel font (see Font::TryLoad) - crisp, at
	// whole multiples of its pixels, outlined by a hard line of one of its pixels instead of a soft edge
	static void UseFont(const std::string& path, float pixelsPerEm = 0.0f, float minPixelSize = 1.0f);
	// The font of titles (a boss's name, a death or victory message), used between BeginTitle and EndTitle with the
	// letter spacing of titles; an empty path: titles in the UI's font
	static void SetTitleFont(const std::string& path, float pixelsPerEm = 0.0f, float minPixelSize = 1.0f);
	static void BeginTitle(float letterSpacingOfTitle);
	static void EndTitle();

	// Space added between letters, a part of the letter height (0 = as the font sets them): spaced capitals read as
	// carved titles. Stays until changed back: set it around the text that wants it
	static void SetLetterSpacing(float partOfHeight) { letterSpacing = partOfHeight; }

	// Where a point of the world is on the screen (pixels). False when it is behind the camera
	static bool TryProjectToScreen(const glm::vec3& worldPoint, const glm::mat4& viewProjection, glm::vec2& outPixel);

private:
	static inline std::shared_ptr<VertexArray> quad;
	static inline std::shared_ptr<Shader>      shader;
	static inline std::shared_ptr<Font>        font;
	static inline glm::vec2                    screenSize = glm::vec2(0.0f);
	static inline float                        letterSpacing = 0.0f;
	static inline std::string                  fontPath;
	static inline std::shared_ptr<Font>        bodyFont;
	static inline std::shared_ptr<Font>        titleFont;
	static inline std::unordered_map<std::string, std::shared_ptr<Font>> fonts;
	static inline std::unordered_map<std::string, std::shared_ptr<Texture>> images;

	static void EnsureInitialized();
	static std::shared_ptr<Font> LoadFont(const std::string& path, float pixelsPerEm);
	// The space between letters at this height (a pixel font: whole pixels of it)
	static float SpacingOf(float pixelHeight);
	static void CreateQuad();
	static void DrawQuad(const glm::vec2& topLeft, const glm::vec2& size, const glm::vec4& color, const Texture* texture, const glm::vec4& textureArea);
	static void DrawLetters(const std::string& text, const glm::vec2& topLeft, float pixelHeight, const glm::vec4& color);
};

}
