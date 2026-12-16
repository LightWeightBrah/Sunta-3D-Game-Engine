#include "Core/SuntaPreCompiled.h"
#include "UIRenderer.h"

#include <glm/gtc/matrix_transform.hpp>

#include "ElementBuffer.h"
#include "Font.h"
#include "Renderer.h"
#include "RendererDevice.h"
#include "ScopedVertexArrayBind.h"
#include "Shader.h"
#include "Texture.h"
#include "VertexArray.h"
#include "VertexBuffer.h"
#include "VertexLayouts.h"
#include "Core/VirtualFileSystem.h"

namespace Sunta
{

namespace
{

constexpr const char* ShaderPath = "@engine/Shaders/UI.shader";
constexpr const char* FontPath   = "@engine/Fonts/Crimson_Text/CrimsonText-SemiBold.ttf";

// The letters are drawn into the font texture at this size, smaller and bigger text is scaled from it
constexpr float FontBakedPixelHeight = 72.0f;

// The shadow under text: how far down and right it is (part of the letter height) and how dark
constexpr float TextShadowOffset = 0.06f;
const glm::vec4 TextShadowColor  = glm::vec4(0.0f, 0.0f, 0.0f, 0.75f);
constexpr float TextEdgeSize     = 0.045f; // the soft edge around letters, a part of their height
constexpr float TextEdgeAlpha    = 0.45f;
constexpr int   FadeSlices       = 24;     // a fading band is drawn as this many strips

const glm::vec4 WholeTexture = glm::vec4(0.0f, 0.0f, 1.0f, 1.0f);

// A square from 0,0 to 1,1 that the shader stretches over each rectangle
const glm::vec3 QuadCorners[] =
{
	{ 0.0f, 0.0f, 0.0f },
	{ 1.0f, 0.0f, 0.0f },
	{ 1.0f, 1.0f, 0.0f },
	{ 0.0f, 1.0f, 0.0f }
};

const unsigned int QuadIndices[] = { 0, 1, 2, 2, 3, 0 };

}

void UIRenderer::Begin(const glm::vec2& newScreenSize)
{
	EnsureInitialized();

	screenSize = newScreenSize;

	RendererDevice& rendererDevice = Renderer::GetDevice();
	rendererDevice.SetDepthTest(false);
	rendererDevice.SetAlphaBlending(true);

	shader->Bind();
	shader->SetUniformMatrix4fv("projection", glm::ortho(0.0f, screenSize.x, screenSize.y, 0.0f));
}

void UIRenderer::End()
{
	RendererDevice& rendererDevice = Renderer::GetDevice();
	rendererDevice.SetAlphaBlending(false);
	rendererDevice.SetDepthTest(true);
}

void UIRenderer::EnsureInitialized()
{
	if (shader)
		return;

	RendererDevice& rendererDevice = Renderer::GetDevice();

	CreateQuad();
	shader = rendererDevice.CreateShader(VirtualFileSystem::Resolve(ShaderPath));

	font = std::make_shared<Font>();
	font->TryLoad(rendererDevice, VirtualFileSystem::Resolve(FontPath), FontBakedPixelHeight);
	fontPath = std::string(FontPath) + "#" + std::to_string(0.0f);
	fonts[FontPath] = font;
	bodyFont = font;
}

void UIRenderer::CreateQuad()
{
	RendererDevice& rendererDevice = Renderer::GetDevice();

	quad = rendererDevice.CreateVertexArray();
	ScopedVertexArrayBind vertexArrayGuard(*quad);

	BufferDescriptor vertexBufferDescriptor;
	vertexBufferDescriptor.data = QuadCorners;
	vertexBufferDescriptor.size = sizeof(QuadCorners);

	auto vertexBuffer = rendererDevice.CreateVertexBuffer(vertexBufferDescriptor);
	vertexBuffer->SetLayout(VertexLayouts::GetPositionOnlyLayout());

	BufferDescriptor elementBufferDescriptor;
	elementBufferDescriptor.data = QuadIndices;
	elementBufferDescriptor.size = sizeof(QuadIndices);

	quad->AddVertexBuffer(vertexBuffer);
	quad->SetElementBuffer(rendererDevice.CreateElementBuffer(elementBufferDescriptor));
}

void UIRenderer::DrawQuad(const glm::vec2& topLeft, const glm::vec2& size, const glm::vec4& color, const Texture* texture, const glm::vec4& textureArea)
{
	shader->SetUniform4f("rectangle", topLeft.x, topLeft.y, size.x, size.y);
	shader->SetUniform4f("textureArea", textureArea.x, textureArea.y, textureArea.z, textureArea.w);
	shader->SetUniform4f("color", color.r, color.g, color.b, color.a);
	shader->SetUniformBool("hasTexture", texture != nullptr);

	if (texture)
	{
		texture->Bind(0);
		shader->SetUniform1i("image", 0);
	}

	Renderer::GetDevice().DrawElements(*quad);
}

void UIRenderer::DrawRectangle(const glm::vec2& topLeft, const glm::vec2& size, const glm::vec4& color)
{
	DrawQuad(topLeft, size, color, nullptr, WholeTexture);
}

void UIRenderer::DrawImage(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& tint)
{
	DrawQuad(topLeft, size, tint, &texture, WholeTexture);
}

void UIRenderer::DrawImageArea(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& area, const glm::vec4& tint)
{
	DrawQuad(topLeft, size, tint, &texture, area);
}

void UIRenderer::DrawNineSlice(const glm::vec2& topLeft, const glm::vec2& size, const Texture& texture, const glm::vec4& borders,
	float borderScale, const glm::vec4& tint)
{
	const glm::vec2 textureSize = glm::vec2((float)texture.GetWidth(), (float)texture.GetHeight());
	if (textureSize.x <= 0.0f || textureSize.y <= 0.0f)
		return;

	// Where the three columns and the three rows begin and end: in the texture (0..1) and on the screen (pixels)
	const float textureX[4] = { 0.0f, borders.x / textureSize.x, 1.0f - borders.z / textureSize.x, 1.0f };
	const float textureY[4] = { 0.0f, borders.y / textureSize.y, 1.0f - borders.w / textureSize.y, 1.0f };

	const float screenX[4] = { topLeft.x, topLeft.x + borders.x * borderScale, topLeft.x + size.x - borders.z * borderScale, topLeft.x + size.x };
	const float screenY[4] = { topLeft.y, topLeft.y + borders.y * borderScale, topLeft.y + size.y - borders.w * borderScale, topLeft.y + size.y };

	for (int row = 0; row < 3; ++row)
	{
		for (int column = 0; column < 3; ++column)
		{
			const glm::vec2 pieceSize = glm::vec2(screenX[column + 1] - screenX[column], screenY[row + 1] - screenY[row]);
			if (pieceSize.x <= 0.0f || pieceSize.y <= 0.0f)
				continue;

			const glm::vec4 area = glm::vec4(textureX[column], textureY[row], textureX[column + 1] - textureX[column], textureY[row + 1] - textureY[row]);
			DrawQuad(glm::vec2(screenX[column], screenY[row]), pieceSize, tint, &texture, area);
		}
	}
}

std::shared_ptr<Texture> UIRenderer::GetImage(const std::string& path, bool isPixelArt)
{
	if (path.empty())
		return nullptr;

	// (the same file as pixel art is another texture: its own filtering)
	const std::string key = isPixelArt ? path + "|pixels" : path;
	auto found = images.find(key);
	if (found == images.end())
	{
		// Loaded once, also when it failed (the error is logged once, not every frame)
		// Not flipped: the first row of the picture is its top, like the UI's coordinates
		std::shared_ptr<Texture> texture = Renderer::GetDevice().CreateTexture(VirtualFileSystem::Resolve(path), false, isPixelArt);
		found = images.emplace(key, texture && texture->GetWidth() > 0 ? texture : nullptr).first;
	}

	return found->second;
}

void UIRenderer::DrawRectangleOutline(const glm::vec2& topLeft, const glm::vec2& size, float thickness, const glm::vec4& color)
{
	DrawRectangle(topLeft, glm::vec2(size.x, thickness), color);
	DrawRectangle(glm::vec2(topLeft.x, topLeft.y + size.y - thickness), glm::vec2(size.x, thickness), color);
	DrawRectangle(topLeft, glm::vec2(thickness, size.y), color);
	DrawRectangle(glm::vec2(topLeft.x + size.x - thickness, topLeft.y), glm::vec2(thickness, size.y), color);
}

// (a disc of one-pixel-high strips: the UI draws only rectangles; translucent strips must not overlap, so each row is
// one strip)
void UIRenderer::DrawDisc(const glm::vec2& center, float radius, const glm::vec4& color)
{
	const int rows = glm::max(static_cast<int>(radius * 2.0f), 1);
	for (int row = 0; row < rows; row++)
	{
		const float y     = -radius + (static_cast<float>(row) + 0.5f) * (2.0f * radius / static_cast<float>(rows));
		const float halfX = std::sqrt(glm::max(radius * radius - y * y, 0.0f));
		DrawRectangle(glm::vec2(center.x - halfX, center.y + y - radius / static_cast<float>(rows)),
			glm::vec2(halfX * 2.0f, 2.0f * radius / static_cast<float>(rows)), color);
	}
}

// (small squares close together along the arc)
void UIRenderer::DrawRing(const glm::vec2& center, float radius, float thickness, float fraction, const glm::vec4& color)
{
	fraction = glm::clamp(fraction, 0.0f, 1.0f);
	if (fraction <= 0.0f)
		return;
	const float circumference = 2.0f * 3.14159265f * radius;
	const int   steps         = glm::max(static_cast<int>(circumference * fraction / (thickness * 0.35f)), 1);
	for (int step = 0; step <= steps; step++)
	{
		const float angle = 2.0f * 3.14159265f * fraction * static_cast<float>(step) / static_cast<float>(steps);
		const glm::vec2 point = center + glm::vec2(std::sin(angle), -std::cos(angle)) * radius;
		DrawRectangle(point - glm::vec2(thickness * 0.5f), glm::vec2(thickness), color);
	}
}

void UIRenderer::DrawLetters(const std::string& text, const glm::vec2& topLeft, float pixelHeight, const glm::vec4& color)
{
	if (letterSpacing <= 0.0f)
	{
		for (const Font::LetterQuad& letter : font->LayOut(text, topLeft, pixelHeight))
			DrawQuad(letter.position, letter.size, color, &font->GetTexture(), letter.textureArea);
		return;
	}
	// Spaced: letter by letter, each moved on by its own width and the spacing
	glm::vec2 pen = topLeft;
	for (char c : text)
	{
		const std::string letter(1, c);
		for (const Font::LetterQuad& quad : font->LayOut(letter, pen, pixelHeight))
			DrawQuad(quad.position, quad.size, color, &font->GetTexture(), quad.textureArea);
		pen.x += font->MeasureWidth(letter, pixelHeight) + SpacingOf(pixelHeight);
	}
}

float UIRenderer::SpacingOf(float pixelHeight)
{
	const float spacing = letterSpacing * pixelHeight;
	if (!font || !font->IsPixelFont())
		return spacing;
	// (a pixel font: whole pixels of it)
	const float size = font->GetPixelSize(pixelHeight);
	return std::round(spacing / size) * size;
}

std::shared_ptr<Font> UIRenderer::LoadFont(const std::string& path, float pixelsPerEm)
{
	const std::string wanted = path.empty() ? std::string(FontPath) : path;
	const std::string key    = wanted + (pixelsPerEm > 0.0f ? "#" + std::to_string(pixelsPerEm) : std::string());
	auto found = fonts.find(key);
	if (found == fonts.end())
	{
		auto loaded = std::make_shared<Font>();
		if (!loaded->TryLoad(Renderer::GetDevice(), VirtualFileSystem::Resolve(wanted), FontBakedPixelHeight, pixelsPerEm))
			return nullptr;
		found = fonts.emplace(key, loaded).first;
	}
	return found->second;
}

void UIRenderer::UseFont(const std::string& path, float pixelsPerEm, float minPixelSize)
{
	EnsureInitialized();
	const std::string key = (path.empty() ? std::string(FontPath) : path) + "#" + std::to_string(pixelsPerEm);
	if (key == fontPath)
	{
		font->SetMinPixelSize(minPixelSize);
		return;
	}
	if (std::shared_ptr<Font> loaded = LoadFont(path, pixelsPerEm))
	{
		loaded->SetMinPixelSize(minPixelSize);
		font     = loaded;
		bodyFont = loaded;
		fontPath = key;
	}
}

void UIRenderer::SetTitleFont(const std::string& path, float pixelsPerEm, float minPixelSize)
{
	EnsureInitialized();
	titleFont = path.empty() ? nullptr : LoadFont(path, pixelsPerEm);
	if (titleFont)
		titleFont->SetMinPixelSize(minPixelSize);
}

void UIRenderer::BeginTitle(float letterSpacingOfTitle)
{
	if (titleFont)
		font = titleFont;
	letterSpacing = letterSpacingOfTitle;
}

void UIRenderer::EndTitle()
{
	if (bodyFont)
		font = bodyFont;
	letterSpacing = 0.0f;
}

void UIRenderer::DrawTextAt(const std::string& text, const glm::vec2& topLeft, float pixelHeight, const glm::vec4& color)
{
	if (!font->IsLoaded())
		return;

	// A pixel font: a hard outline one of its pixels wide all around (eight copies), then the letters - on whole pixels
	if (font->IsPixelFont())
	{
		const float size = font->GetPixelSize(pixelHeight);
		// (a line taller or shorter than asked keeps its bottom where the layout put it)
		const glm::vec2 at = glm::round(topLeft + glm::vec2(0.0f, pixelHeight - font->GetDrawnHeight(pixelHeight)));
		const glm::vec4 outline = glm::vec4(glm::vec3(TextShadowColor) + glm::vec3(0.06f, 0.03f, 0.08f), 0.92f * color.a);
		for (int y = -1; y <= 1; y++)
			for (int x = -1; x <= 1; x++)
				if (x != 0 || y != 0)
					DrawLetters(text, at + glm::vec2((float)x, (float)y) * size, pixelHeight, outline);
		DrawLetters(text, at + glm::vec2(0.0f, size), pixelHeight, outline);
		DrawLetters(text, at, pixelHeight, color);
		return;
	}

	const glm::vec2 shadowOffset = glm::vec2(pixelHeight * TextShadowOffset);
	const glm::vec4 shadowColor  = glm::vec4(glm::vec3(TextShadowColor), TextShadowColor.a * color.a);

	// A soft edge all around (four faint copies a hair off each side), then the drop shadow, then the letters
	const float edge = glm::max(1.0f, pixelHeight * TextEdgeSize);
	const glm::vec4 edgeColor = glm::vec4(glm::vec3(TextShadowColor), TextEdgeAlpha * color.a);
	for (const glm::vec2 direction : { glm::vec2(-1.0f, 0.0f), glm::vec2(1.0f, 0.0f), glm::vec2(0.0f, -1.0f), glm::vec2(0.0f, 1.0f) })
		DrawLetters(text, topLeft + direction * edge, pixelHeight, edgeColor);
	DrawLetters(text, topLeft + shadowOffset, pixelHeight, shadowColor);
	DrawLetters(text, topLeft, pixelHeight, color);
}

void UIRenderer::DrawTextCentered(const std::string& text, const glm::vec2& center, float pixelHeight, const glm::vec4& color)
{
	const float drawnHeight = font ? font->GetDrawnHeight(pixelHeight) : pixelHeight;
	// (centered on the line as drawn: DrawTextAt moves a pixel font's line by the difference back)
	const glm::vec2 topLeft = center - glm::vec2(MeasureText(text, pixelHeight), drawnHeight) * 0.5f
		- glm::vec2(0.0f, pixelHeight - drawnHeight);
	DrawTextAt(text, topLeft, pixelHeight, color);
}

void UIRenderer::DrawFadeBand(const glm::vec2& center, const glm::vec2& size, const glm::vec4& color)
{
	// Strips from the middle out to both ends, each fainter (smooth: the square of the distance)
	const float half  = size.x * 0.5f;
	const float strip = half / (float)FadeSlices;
	const float top   = center.y - size.y * 0.5f;
	for (int i = 0; i < FadeSlices; i++)
	{
		const float k     = ((float)i + 0.5f) / (float)FadeSlices;
		const glm::vec4 c = glm::vec4(glm::vec3(color), color.a * (1.0f - k * k));
		DrawRectangle(glm::vec2(center.x + i * strip, top), glm::vec2(strip + 0.5f, size.y), c);
		DrawRectangle(glm::vec2(center.x - (i + 1) * strip, top), glm::vec2(strip + 0.5f, size.y), c);
	}
}

void UIRenderer::DrawFadeLine(const glm::vec2& center, float width, float thickness, const glm::vec4& color)
{
	DrawFadeBand(center, glm::vec2(width, thickness), color);
}

float UIRenderer::MeasureText(const std::string& text, float pixelHeight)
{
	if (!font || !font->IsLoaded())
		return 0.0f;
	const float spaced = text.empty() ? 0.0f : SpacingOf(pixelHeight) * (float)(text.size() - 1);
	return font->MeasureWidth(text, pixelHeight) + glm::max(spaced, 0.0f);
}

float UIRenderer::MeasureTextHeight(float pixelHeight)
{
	return (font && font->IsLoaded()) ? font->GetDrawnHeight(pixelHeight) : pixelHeight;
}

bool UIRenderer::TryProjectToScreen(const glm::vec3& worldPoint, const glm::mat4& viewProjection, glm::vec2& outPixel)
{
	const glm::vec4 clip = viewProjection * glm::vec4(worldPoint, 1.0f);
	if (clip.w <= 0.0f)
		return false;

	const glm::vec2 normalized = glm::vec2(clip) / clip.w; // -1..1, y up

	outPixel = glm::vec2((normalized.x * 0.5f + 0.5f) * screenSize.x, (0.5f - normalized.y * 0.5f) * screenSize.y);
	return true;
}

}
