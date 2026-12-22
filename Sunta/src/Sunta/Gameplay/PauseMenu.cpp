#include "Core/SuntaPreCompiled.h"
#include "HUDSystem.h"
#include "PauseMenu.h"

#include "Audio/Audio.h"
#include "Core/InputManager.h"
#include "Core/Log.h"
#include "Core/VirtualFileSystem.h"
#include <nlohmann/json.hpp>
#include "Core/KeyCodes.h"
#include "Renderer/UIRenderer.h"

namespace Sunta
{

namespace
{

struct ControlsPage
{
	std::string title;
	std::vector<std::pair<std::string, std::string>> rows;
};

std::vector<ControlsPage> pages;
int currentPage = -1;
glm::vec2 navButtons[3];
glm::vec2 navSize(0.0f);

// An optional project resource. Projects without a guide keep their two-button menu.
void LoadControls()
{
	pages.clear();
	std::ifstream file(VirtualFileSystem::Resolve("@game/Controls.json"));
	if (!file)
		return;

	const auto data = nlohmann::json::parse(file, nullptr, false);
	if (data.is_array())
	{
		for (const auto& entry : data)
		{
			if (!entry.contains("title") || !entry["title"].is_string() ||
				!entry.contains("rows") || !entry["rows"].is_array())
				continue;

			ControlsPage page;
			page.title = entry["title"].get<std::string>();
			for (const auto& row : entry["rows"])
			{
				if (!row.is_array() || row.size() != 2 || !row[0].is_string() || !row[1].is_string())
					continue;

				if (page.rows.size() == 10)
				{
					pages.push_back(page);
					page.rows.clear();
				}
				page.rows.emplace_back(row[0].get<std::string>(), row[1].get<std::string>());
			}
			if (!page.rows.empty())
				pages.push_back(std::move(page));
		}
	}
	if (pages.empty())
		SUNTA_ENGINE_LOG_WARNING("No valid controls pages in @game/Controls.json");
}

int ButtonCount()
{
	return pages.empty() ? 2 : 3;
}

const glm::vec4 ShadeColor        = glm::vec4(0.0f, 0.0f, 0.0f, 0.62f);
const glm::vec4 TitleColor        = glm::vec4(0.93f, 0.86f, 0.70f, 1.0f);
const glm::vec4 LineColor         = glm::vec4(0.75f, 0.62f, 0.38f, 0.8f);
const glm::vec4 ButtonColor       = glm::vec4(0.06f, 0.05f, 0.04f, 0.85f);
const glm::vec4 SelectedColor     = glm::vec4(0.32f, 0.24f, 0.12f, 0.92f);
const glm::vec4 TextColor         = glm::vec4(0.80f, 0.76f, 0.68f, 1.0f);
const glm::vec4 SelectedTextColor = glm::vec4(1.0f, 0.93f, 0.78f, 1.0f);
const glm::vec4 HintColor         = glm::vec4(0.65f, 0.62f, 0.56f, 0.9f);

// Parts of the height of the game's area (the menu scales with the window)
constexpr float TitleHeight  = 0.075f;
constexpr float ButtonHeight = 0.065f;
constexpr float ButtonWidth  = 0.26f;
constexpr float ButtonGap    = 0.022f;
constexpr float TextHeight   = 0.036f;
constexpr float HintHeight   = 0.022f;

bool IsInside(const glm::vec2& point, const glm::vec2& topLeft, const glm::vec2& size)
{
	return point.x >= topLeft.x && point.y >= topLeft.y && point.x <= topLeft.x + size.x && point.y <= topLeft.y + size.y;
}

int HoveredNavigation()
{
	if (navSize.x > 0.0f)
		for (int i = 0; i < 3; ++i)
			if ((i == 1 || pages.size() > 1) && IsInside(InputManager::GetMousePosition(), navButtons[i], navSize))
				return i;
	return -1;
}

void UpdateControls()
{
	const int clicked = InputManager::IsMouseButtonDown(SUNTA_MOUSE_BUTTON_LEFT) ? HoveredNavigation() : -1;
	if (clicked == 1 || InputManager::IsKeyDown(SUNTA_KEY_ESCAPE) || InputManager::IsKeyDown(SUNTA_KEY_BACKSPACE))
	{
		currentPage = -1;
		return;
	}

	const int count = static_cast<int>(pages.size());
	if (clicked == 0 || InputManager::IsKeyDown(SUNTA_KEY_A) || InputManager::IsKeyDown(SUNTA_KEY_LEFT) ||
		InputManager::GetScrollOffset() > 0.0f)
		currentPage = (currentPage + count - 1) % count;
	else if (clicked == 2 || InputManager::IsKeyDown(SUNTA_KEY_D) || InputManager::IsKeyDown(SUNTA_KEY_RIGHT) ||
		InputManager::GetScrollOffset() < 0.0f)
		currentPage = (currentPage + 1) % count;
}

void DrawControls(const glm::vec2& center, const glm::vec2& areaSize)
{
	const auto& page = pages[currentPage];
	const float unit = glm::min(areaSize.y, areaSize.x / 1.48f);
	const glm::vec2 size = unit * glm::vec2(1.42f, 0.9f);
	const glm::vec2 origin = center - size * 0.5f;
	if (!HUDSystem::DrawMenuPanel(origin, size))
	{
		UIRenderer::DrawRectangle(origin, size, glm::vec4(0.04f, 0.036f, 0.032f, 0.96f));
		UIRenderer::DrawRectangleOutline(origin, size, 1.0f, LineColor);
	}

	const std::string heading = "CONTROLS     " + std::to_string(currentPage + 1) + " / " + std::to_string(pages.size());
	UIRenderer::DrawTextCentered(heading, { center.x, origin.y + unit * 0.065f }, unit * 0.03f, TitleColor);
	UIRenderer::DrawTextCentered(page.title, { center.x, origin.y + unit * 0.117f }, unit * 0.048f, SelectedTextColor);
	UIRenderer::DrawFadeLine({ center.x, origin.y + unit * 0.16f }, unit * 1.29f, 2.0f, LineColor);

	// Size each column uniformly, even when a pixel font snaps to a whole-number scale.
	float keySize = unit * 0.035f, actionSize = keySize;
	for (const auto& row : page.rows)
	{
		while (keySize > 1.0f && UIRenderer::MeasureText(row.first, keySize) > unit * 0.30f)
			keySize -= 1.0f;
		while (actionSize > 1.0f && UIRenderer::MeasureText(row.second, actionSize) > unit * 0.89f)
			actionSize -= 1.0f;
	}

	float y = origin.y + unit * 0.205f;
	for (const auto& row : page.rows)
	{
		const glm::vec2 keyCenter(center.x - 0.465f * unit, y);
		const glm::vec2 keyBox = unit * glm::vec2(0.33f, 0.046f);
		UIRenderer::DrawRectangle(keyCenter - keyBox * 0.5f, keyBox, glm::vec4(0.8f, 0.65f, 0.4f, 0.12f));
		UIRenderer::DrawTextCentered(row.first, keyCenter, keySize, TitleColor);
		const float x = center.x - 0.265f * unit + UIRenderer::MeasureText(row.second, actionSize) * 0.5f;
		UIRenderer::DrawTextCentered(row.second, { x, y }, actionSize, SelectedTextColor);
		y += unit * 0.055f;
	}

	UIRenderer::DrawFadeLine({ center.x, origin.y + unit * 0.745f }, unit * 1.29f, 1.0f, LineColor);
	navSize = unit * glm::vec2(0.34f, 0.062f);
	for (int i = 0; i < 3; ++i)
		navButtons[i] = glm::vec2(center.x + (i - 1) * unit * 0.43f, origin.y + unit * 0.806f) - navSize * 0.5f;
	const int hovered = HoveredNavigation();
	const char* labels[] = { "A   Previous", "Esc   Back", "Next   D" };
	for (int i = 0; i < 3; ++i)
	{
		if (i != 1 && pages.size() == 1)
			continue;
		UIRenderer::DrawRectangle(navButtons[i], navSize, hovered == i ? SelectedColor : ButtonColor);
		UIRenderer::DrawRectangleOutline(navButtons[i], navSize, 1.0f, LineColor);
		UIRenderer::DrawTextCentered(labels[i], navButtons[i] + navSize * 0.5f, unit * 0.034f, TitleColor);
	}
}

}

void PauseMenu::SetPaused(bool paused)
{
	if (paused == isPaused)
		return;

	isPaused = paused;
	currentPage = -1;
	buttonSize = glm::vec2(0.0f);
	if (paused)
		LoadControls();
	selected = 0;
	Audio::SetPaused(paused);
}

void PauseMenu::Update(bool isEscapeTaken)
{
	if (currentPage >= 0)
	{
		UpdateControls();
		return;
	}

	if (InputManager::IsKeyDown(SUNTA_KEY_ESCAPE) && (isPaused || !isEscapeTaken))
	{
		SetPaused(!isPaused);
		return;
	}

	if (!isPaused)
		return;

	const int count = ButtonCount();
	if (InputManager::IsKeyDown(SUNTA_KEY_W) || InputManager::IsKeyDown(SUNTA_KEY_UP))
		selected = (selected + count - 1) % count;
	if (InputManager::IsKeyDown(SUNTA_KEY_S) || InputManager::IsKeyDown(SUNTA_KEY_DOWN))
		selected = (selected + 1) % count;

	// The mouse picks the button it is over (where the buttons were drawn last frame)
	const glm::vec2 mouse = InputManager::GetMousePosition();
	int underMouse = -1;
	for (int i = 0; i < count; ++i)
	{
		if (buttonSize.x > 0.0f && IsInside(mouse, buttonTopLeft[i], buttonSize))
			underMouse = i;
	}
	if (underMouse >= 0 && glm::length(InputManager::GetMouseDelta()) > 0.0f)
		selected = underMouse;

	const bool clicked   = underMouse >= 0 && InputManager::IsMouseButtonDown(SUNTA_MOUSE_BUTTON_LEFT);
	const bool confirmed = InputManager::IsKeyDown(SUNTA_KEY_ENTER) || InputManager::IsKeyDown(SUNTA_KEY_SPACE);
	if (!clicked && !confirmed)
		return;

	const int chosen = clicked ? underMouse : selected;
	if (chosen == 0)
		SetPaused(false);
	else if (chosen == 1 && !pages.empty())
	{
		selected = 1;
		currentPage = 0;
		navSize = glm::vec2(0.0f);
	}
	else
		isQuitRequested = true;
}

void PauseMenu::Draw(const glm::vec2& areaTopLeft, const glm::vec2& areaSize)
{
	if (!isPaused)
		return;

	const float unit = areaSize.y;
	const glm::vec2 center = areaTopLeft + areaSize * 0.5f;

	UIRenderer::DrawRectangle(areaTopLeft, areaSize, ShadeColor);

	if (currentPage >= 0)
	{
		DrawControls(center, areaSize);
		return;
	}

	const int count = ButtonCount();
	const char* labels[] = { "Resume", pages.empty() ? "Quit" : "Controls", "Quit" };
	const float titleY = center.y - unit * (count == 3 ? 0.215f : 0.17f);
	// The game's framed panel behind the title and the buttons, when its HUD style has one
	const bool isFramed = HUDSystem::DrawMenuPanel(glm::vec2(center.x - unit * ButtonWidth * 0.9f, titleY - unit * TitleHeight * 1.1f),
		glm::vec2(unit * ButtonWidth * 1.8f, unit * (TitleHeight * 2.2f + 0.06f + count * (ButtonHeight + ButtonGap)) + unit * 0.12f));
	UIRenderer::DrawTextCentered("PAUSED", glm::vec2(center.x, titleY), unit * TitleHeight, TitleColor);
	const float lineWidth = unit * ButtonWidth * 1.3f;
	UIRenderer::DrawRectangle(glm::vec2(center.x - lineWidth * 0.5f, titleY + unit * TitleHeight * 0.75f), glm::vec2(lineWidth, 2.0f), LineColor);

	buttonSize = glm::vec2(unit * ButtonWidth, unit * ButtonHeight);
	float top = titleY + unit * 0.11f;
	for (int i = 0; i < count; ++i)
	{
		const bool isSelected = i == selected;
		buttonTopLeft[i] = glm::vec2(center.x - buttonSize.x * 0.5f, top);

		if (isFramed)
		{
			// In a framed panel: the words alone, the chosen one on a soft band between two fading lines
			if (isSelected)
			{
				const glm::vec2 middle = buttonTopLeft[i] + buttonSize * 0.5f;
				UIRenderer::DrawFadeBand(middle, glm::vec2(buttonSize.x * 1.3f, buttonSize.y), glm::vec4(0.55f, 0.3f, 0.85f, 0.28f));
				UIRenderer::DrawFadeLine(middle - glm::vec2(0.0f, buttonSize.y * 0.5f), buttonSize.x, 1.0f, LineColor);
				UIRenderer::DrawFadeLine(middle + glm::vec2(0.0f, buttonSize.y * 0.5f), buttonSize.x, 1.0f, LineColor);
			}
		}
		else
		{
			UIRenderer::DrawRectangle(buttonTopLeft[i], buttonSize, isSelected ? SelectedColor : ButtonColor);
			UIRenderer::DrawRectangleOutline(buttonTopLeft[i], buttonSize, isSelected ? 2.0f : 1.0f, LineColor);
		}
		UIRenderer::DrawTextCentered(labels[i], buttonTopLeft[i] + buttonSize * 0.5f, unit * TextHeight,
			isSelected ? SelectedTextColor : TextColor);

		top += buttonSize.y + unit * ButtonGap;
	}

	UIRenderer::DrawTextCentered("Esc  resume      W/S  choose      Enter  confirm", glm::vec2(center.x, top + unit * 0.04f),
		unit * HintHeight, HintColor);
}

bool PauseMenu::TakeQuitRequest()
{
	const bool wasRequested = isQuitRequested;
	isQuitRequested = false;
	return wasRequested;
}

void PauseMenu::Reset()
{
	SetPaused(false);
	isQuitRequested = false;
}

}
