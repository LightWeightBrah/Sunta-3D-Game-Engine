#include "Core/SuntaPreCompiled.h"
#include "Font.h"

#include <fstream>
#include <iterator>

#include "stb/stb_truetype.h"

#include "RendererDevice.h"
#include "Texture.h"
#include "Core/Log.h"

namespace Sunta
{

namespace
{

// The printable ASCII letters: from space to ~
constexpr int FirstCharacter = 32;
constexpr int CharacterCount = 95;

// Big enough for every letter at the sizes the UI bakes (up to about 100 pixels)
constexpr int AtlasWidth  = 1024;
constexpr int AtlasHeight = 1024;

constexpr unsigned char FullyOpaque = 255;

bool TryReadFile(const std::string& filepath, std::vector<unsigned char>& outBytes)
{
	std::ifstream file(filepath, std::ios::binary);
	if (!file)
		return false;

	outBytes.assign(std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>());
	return !outBytes.empty();
}

// The letters are white, how much a pixel is covered by a letter becomes its transparency (the color is given when drawing)
std::vector<unsigned char> CoverageToWhiteRgba(const std::vector<unsigned char>& coverage)
{
	std::vector<unsigned char> rgba(coverage.size() * 4);

	for (size_t pixel = 0; pixel < coverage.size(); pixel++)
	{
		rgba[pixel * 4 + 0] = FullyOpaque;
		rgba[pixel * 4 + 1] = FullyOpaque;
		rgba[pixel * 4 + 2] = FullyOpaque;
		rgba[pixel * 4 + 3] = coverage[pixel];
	}

	return rgba;
}

float GetAscent(const std::vector<unsigned char>& fontData, float pixelHeight)
{
	stbtt_fontinfo info;
	if (!stbtt_InitFont(&info, fontData.data(), stbtt_GetFontOffsetForIndex(fontData.data(), 0)))
		return pixelHeight;

	int ascent = 0, descent = 0, lineGap = 0;
	stbtt_GetFontVMetrics(&info, &ascent, &descent, &lineGap);

	return ascent * stbtt_ScaleForPixelHeight(&info, pixelHeight);
}

}

bool Font::TryLoad(RendererDevice& rendererDevice, const std::string& filepath, float bakedPixelHeight, float pixelsPerEm)
{
	std::vector<unsigned char> fontData;
	if (!TryReadFile(filepath, fontData))
	{
		SUNTA_ENGINE_LOG_ERROR("Font: couldn't read '{0}'", filepath);
		return false;
	}

	// A pixel font: baked with one texel per pixel of its grid (the baking takes the height of a line, ascent to descent)
	isPixelFont = false;
	if (pixelsPerEm > 0.0f)
	{
		stbtt_fontinfo info;
		if (stbtt_InitFont(&info, fontData.data(), stbtt_GetFontOffsetForIndex(fontData.data(), 0)))
		{
			int fontAscent = 0, fontDescent = 0, lineGap = 0;
			stbtt_GetFontVMetrics(&info, &fontAscent, &fontDescent, &lineGap);
			bakedPixelHeight = stbtt_ScaleForMappingEmToPixels(&info, pixelsPerEm) * (float)(fontAscent - fontDescent);
			isPixelFont = true;
		}
	}

	std::vector<unsigned char> coverage(AtlasWidth * AtlasHeight);
	std::vector<stbtt_bakedchar> bakedLetters(CharacterCount);

	const int result = stbtt_BakeFontBitmap(fontData.data(), 0, bakedPixelHeight, coverage.data(), AtlasWidth, AtlasHeight,
		FirstCharacter, CharacterCount, bakedLetters.data());

	if (result == 0)
	{
		SUNTA_ENGINE_LOG_ERROR("Font: '{0}' is not a font stb_truetype can read", filepath);
		return false;
	}

	if (result < 0)
		SUNTA_ENGINE_LOG_WARNING("Font: only {0} letters of '{1}' fit at {2} pixels", -result, filepath, bakedPixelHeight);

	letters.clear();
	for (const stbtt_bakedchar& baked : bakedLetters)
	{
		letters.push_back({ glm::vec2(baked.x0, baked.y0), glm::vec2(baked.x1, baked.y1),
			glm::vec2(baked.xoff, baked.yoff), baked.xadvance });
	}

	this->bakedPixelHeight = bakedPixelHeight;
	atlasSize = glm::vec2(AtlasWidth, AtlasHeight);
	ascent    = GetAscent(fontData, bakedPixelHeight);
	// (a pixel font: each texel all letter or none - no grey of a rounding at a letter's edge)
	if (isPixelFont)
		for (unsigned char& texel : coverage)
			texel = texel >= 128 ? FullyOpaque : 0;
	texture   = rendererDevice.CreateTexture(AtlasWidth, AtlasHeight, CoverageToWhiteRgba(coverage).data(), isPixelFont);

	return true;
}

float Font::GetPixelSize(float pixelHeight) const
{
	if (!isPixelFont || bakedPixelHeight <= 0.0f)
		return 1.0f;
	return glm::max(glm::max(1.0f, minPixelSize), std::round(pixelHeight / bakedPixelHeight));
}

float Font::GetDrawnHeight(float pixelHeight) const
{
	return isPixelFont ? GetPixelSize(pixelHeight) * bakedPixelHeight : pixelHeight;
}

float Font::GetScale(float pixelHeight) const
{
	return isPixelFont ? GetPixelSize(pixelHeight) : pixelHeight / bakedPixelHeight;
}

const Font::Letter* Font::FindLetter(char character) const
{
	const int index = static_cast<unsigned char>(character) - FirstCharacter;
	return (index >= 0 && index < static_cast<int>(letters.size())) ? &letters[index] : nullptr;
}

std::vector<Font::LetterQuad> Font::LayOut(const std::string& text, const glm::vec2& topLeft, float pixelHeight) const
{
	std::vector<LetterQuad> quads;
	if (!IsLoaded())
		return quads;

	const float scale    = GetScale(pixelHeight);
	// (a pixel font: on whole screen pixels, its letters' edges on the pixels' edges)
	const glm::vec2 start = isPixelFont ? glm::round(topLeft) : topLeft;
	const float baseline = isPixelFont ? start.y + std::round(ascent) * scale : start.y + ascent * scale;
	float penX = start.x;

	for (char character : text)
	{
		const Letter* letter = FindLetter(character);
		if (!letter)
			continue;

		const glm::vec2 atlasSizeOfLetter = letter->atlasMax - letter->atlasMin;

		LetterQuad quad;
		quad.position    = glm::vec2(penX + letter->offset.x * scale, baseline + letter->offset.y * scale);
		quad.size        = atlasSizeOfLetter * scale;
		quad.textureArea = glm::vec4(letter->atlasMin / atlasSize, atlasSizeOfLetter / atlasSize);
		quads.push_back(quad);

		penX += letter->advance * scale;
	}

	return quads;
}

float Font::MeasureWidth(const std::string& text, float pixelHeight) const
{
	float width = 0.0f;

	for (char character : text)
	{
		if (const Letter* letter = FindLetter(character))
			width += letter->advance;
	}

	return width * GetScale(pixelHeight);
}

}
