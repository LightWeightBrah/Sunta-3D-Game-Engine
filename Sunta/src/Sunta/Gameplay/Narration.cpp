#include "Core/SuntaPreCompiled.h"
#include "Narration.h"

#include "HUDSystem.h"
#include "Audio/Audio.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/KeyCodes.h"
#include "Renderer/UIRenderer.h"

namespace Sunta
{

namespace
{

constexpr int StopKey = SUNTA_KEY_X;
constexpr float StopFadeSeconds = 0.4f;
constexpr float FadeInSeconds   = 0.35f;

// Parts of the height of the game's area (the sign scales with the window)
constexpr float SignWidth    = 0.5f;
constexpr float SignHeight   = 0.1f;
constexpr float SignMargin   = 0.03f;
constexpr float TitleHeight  = 0.031f;
constexpr float HintHeight   = 0.022f;
// Over the corner's currency counter of a souls-like HUD
constexpr float SignLift     = 0.11f;

const glm::vec4 BackColor   = glm::vec4(0.03f, 0.02f, 0.03f, 0.78f);
const glm::vec4 LineColor   = glm::vec4(0.75f, 0.62f, 0.38f, 0.8f);
const glm::vec4 TitleColor  = glm::vec4(0.95f, 0.85f, 0.62f, 1.0f);
const glm::vec4 HintColor   = glm::vec4(0.72f, 0.68f, 0.62f, 1.0f);
const glm::vec4 PageColor   = glm::vec4(0.88f, 0.82f, 0.70f, 1.0f);
const glm::vec4 SpineColor  = glm::vec4(0.45f, 0.25f, 0.55f, 1.0f);

glm::vec4 Faded(glm::vec4 color, float alpha)
{
	color.a *= alpha;
	return color;
}

// An open book: two pages on a spine, as the sign of a reading
void DrawBookSign(const glm::vec2& center, float size, float alpha)
{
	const glm::vec2 page(size * 0.46f, size * 0.62f);
	UIRenderer::DrawRectangle(center - glm::vec2(size * 0.5f, page.y * 0.5f + size * 0.04f), glm::vec2(size, page.y + size * 0.08f), Faded(SpineColor, alpha));
	UIRenderer::DrawRectangle(center - glm::vec2(page.x + size * 0.02f, page.y * 0.5f), page, Faded(PageColor, alpha));
	UIRenderer::DrawRectangle(center + glm::vec2(size * 0.02f, -page.y * 0.5f), page, Faded(PageColor, alpha));
	for (int line = 1; line <= 3; ++line)
	{
		const float y = center.y - page.y * 0.5f + page.y * 0.22f * (float)line;
		UIRenderer::DrawRectangle(glm::vec2(center.x - page.x * 0.85f, y), glm::vec2(page.x * 0.65f, 1.0f), Faded(SpineColor, alpha));
		UIRenderer::DrawRectangle(glm::vec2(center.x + page.x * 0.2f, y), glm::vec2(page.x * 0.65f, 1.0f), Faded(SpineColor, alpha));
	}
}

}

void Narration::Start(const std::string& bookTitle, const std::string& voiceSound, float seconds)
{
	Stop();

	title        = bookTitle;
	isReading    = true;
	secondsLeft  = seconds;
	shownSeconds = 0.0f;
	voice        = Audio::NoVoice;
	if (!voiceSound.empty())
	{
		AudioPlayOptions options;
		options.ducksMusic = true;
		voice = Audio::Play(voiceSound, options);
	}
}

void Narration::Stop()
{
	if (voice != Audio::NoVoice)
		Audio::Stop(voice, StopFadeSeconds);
	voice     = Audio::NoVoice;
	isReading = false;
}

bool Narration::IsReading(const std::string& bookTitle)
{
	return isReading && title == bookTitle;
}

void Narration::Update(float deltaTime)
{
	if (!isReading)
		return;

	shownSeconds += deltaTime;
	secondsLeft  -= deltaTime;

	if (InputBindings::IsKeyDown(StopKey))
	{
		Stop();
		return;
	}

	// (a voice that is heard ends the reading when it ends; an unheard one after its seconds)
	const bool hasEnded = voice != Audio::NoVoice ? !Audio::IsPlaying(voice) : secondsLeft <= 0.0f;
	if (hasEnded)
		Stop();
}

void Narration::Draw(const glm::vec2& areaTopLeft, const glm::vec2& areaSize)
{
	if (!isReading)
		return;

	const float unit  = areaSize.y;
	const float alpha = glm::clamp(shownSeconds / FadeInSeconds, 0.0f, 1.0f);
	const glm::vec2 size(unit * SignWidth, unit * SignHeight);
	const glm::vec2 topLeft = areaTopLeft + areaSize - size - glm::vec2(unit * SignMargin, unit * (SignMargin + SignLift));

	if (!HUDSystem::DrawMenuPanel(topLeft, size, alpha))
	{
		UIRenderer::DrawRectangle(topLeft, size, Faded(BackColor, alpha));
		UIRenderer::DrawRectangleOutline(topLeft, size, 1.0f, Faded(LineColor, alpha));
	}

	const float signSize = size.y * 0.55f;
	DrawBookSign(topLeft + glm::vec2(size.y * 0.55f, size.y * 0.5f), signSize, alpha);

	const float textLeft = topLeft.x + size.y * 1.1f;
	UIRenderer::DrawTextAt(title, glm::vec2(textLeft, topLeft.y + size.y * 0.16f), unit * TitleHeight, Faded(TitleColor, alpha));
	UIRenderer::DrawTextAt(InputBindings::Describe("[X] stop reading      [I] read it in your inventory"), glm::vec2(textLeft, topLeft.y + size.y * 0.56f),
		unit * HintHeight, Faded(HintColor, alpha));
}

void Narration::Reset()
{
	Stop();
	title.clear();
}

}
