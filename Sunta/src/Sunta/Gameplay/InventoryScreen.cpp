#include "Core/SuntaPreCompiled.h"
#include "InventoryScreen.h"

#include "BonfireSystem.h"
#include "CharacterControllerSystem.h"
#include "CutsceneSystem.h"
#include "HUDSystem.h"
#include "Narration.h"
#include "PickupComponent.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Core/InputManager.h"
#include "Core/KeyCodes.h"
#include "Renderer/UIRenderer.h"

namespace Sunta
{

namespace
{

constexpr int OpenKey = SUNTA_KEY_I;

const glm::vec4 ShadeColor        = glm::vec4(0.0f, 0.0f, 0.0f, 0.66f);
const glm::vec4 PanelColor        = glm::vec4(0.04f, 0.03f, 0.04f, 0.88f);
const glm::vec4 LineColor         = glm::vec4(0.75f, 0.62f, 0.38f, 0.8f);
const glm::vec4 TitleColor        = glm::vec4(0.95f, 0.85f, 0.62f, 1.0f);
const glm::vec4 TextColor         = glm::vec4(0.84f, 0.80f, 0.72f, 1.0f);
const glm::vec4 DimColor          = glm::vec4(0.62f, 0.58f, 0.52f, 1.0f);
const glm::vec4 SelectedBandColor = glm::vec4(0.55f, 0.3f, 0.85f, 0.28f);

// Parts of the height of the game's area (the screen scales with the window)
constexpr float HeaderHeight   = 0.05f;
constexpr float RowHeight      = 0.045f;
constexpr float RowTextHeight  = 0.028f;
constexpr float BodyTextHeight = 0.027f;
constexpr float LineSpacing    = 1.45f;
constexpr float HintHeight     = 0.021f;
constexpr float Margin         = 0.03f;

std::vector<std::string> WrapWords(const std::string& text, float width, float pixelHeight)
{
	std::vector<std::string> lines;
	std::string line;
	std::string word;
	auto flushWord = [&]()
	{
		if (word.empty())
			return;
		const std::string longer = line.empty() ? word : line + " " + word;
		if (!line.empty() && UIRenderer::MeasureText(longer, pixelHeight) > width)
		{
			lines.push_back(line);
			line = word;
		}
		else
			line = longer;
		word.clear();
	};
	for (char letter : text)
	{
		if (letter == ' ')
			flushWord();
		else if (letter == '\n')
		{
			flushWord();
			lines.push_back(line);
			line.clear();
		}
		else
			word += letter;
	}
	flushWord();
	if (!line.empty())
		lines.push_back(line);
	return lines;
}

InventoryComponent* FindPlayerInventory(EntityManager& entityManager)
{
	unsigned int playerID = 0;
	return CharacterControllerSystem::TryFindPlayer(entityManager, playerID) ? entityManager.GetComponent<InventoryComponent>(playerID) : nullptr;
}

bool CanOpen(EntityManager& entityManager)
{
	unsigned int playerID = 0;
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		return false;
	const HealthComponent* health = entityManager.GetComponent<HealthComponent>(playerID);
	return !(health && health->isDead) && !CutsceneSystem::IsPlaying(entityManager) && !BonfireSystem::IsPlayerResting(entityManager);
}

void ReadAloud(const InventoryEntry& entry)
{
	if (Narration::IsReading(entry.name))
		Narration::Stop();
	else
		Narration::Start(entry.name, entry.voiceSound, entry.readSeconds);
}

}

void InventoryScreen::Update(EntityManager& entityManager)
{
	const bool wantsToggle = InputManager::IsKeyDown(OpenKey) || (isOpen && InputManager::IsKeyDown(SUNTA_KEY_ESCAPE));
	if (wantsToggle && (isOpen || CanOpen(entityManager)))
	{
		isOpen = !isOpen;
		return;
	}
	if (!isOpen)
		return;

	InventoryComponent* inventory = FindPlayerInventory(entityManager);
	const int count = inventory ? (int)inventory->entries.size() : 0;
	if (count == 0)
		return;

	if (InputManager::IsKeyDown(SUNTA_KEY_W) || InputManager::IsKeyDown(SUNTA_KEY_UP))
		selected = (selected + count - 1) % count;
	if (InputManager::IsKeyDown(SUNTA_KEY_S) || InputManager::IsKeyDown(SUNTA_KEY_DOWN))
		selected = (selected + 1) % count;
	selected = glm::clamp(selected, 0, count - 1);

	const InventoryEntry& entry = inventory->entries[selected];
	const bool hasWords = !entry.text.empty();
	if (hasWords && (InputManager::IsKeyDown(SUNTA_KEY_ENTER) || InputManager::IsKeyDown(SUNTA_KEY_SPACE)))
		ReadAloud(entry);
}

void InventoryScreen::Draw(EntityManager& entityManager, const glm::vec2& areaTopLeft, const glm::vec2& areaSize)
{
	if (!isOpen)
		return;

	const float unit = areaSize.y;
	UIRenderer::DrawRectangle(areaTopLeft, areaSize, ShadeColor);

	// Two panels: the list on the left, the chosen thing on the right
	const float margin = unit * Margin;
	const glm::vec2 listTopLeft = areaTopLeft + glm::vec2(areaSize.x * 0.08f, unit * 0.1f);
	const glm::vec2 listSize(areaSize.x * 0.26f, unit * 0.72f);
	const glm::vec2 pageTopLeft = glm::vec2(listTopLeft.x + listSize.x + margin, listTopLeft.y);
	const glm::vec2 pageSize(areaTopLeft.x + areaSize.x * 0.92f - pageTopLeft.x, listSize.y);
	for (const auto& [topLeft, size] : { std::pair{ listTopLeft, listSize }, std::pair{ pageTopLeft, pageSize } })
	{
		if (!HUDSystem::DrawMenuPanel(topLeft, size))
		{
			UIRenderer::DrawRectangle(topLeft, size, PanelColor);
			UIRenderer::DrawRectangleOutline(topLeft, size, 1.0f, LineColor);
		}
	}

	UIRenderer::DrawTextCentered("INVENTORY", glm::vec2(listTopLeft.x + listSize.x * 0.5f, listTopLeft.y + margin + unit * HeaderHeight * 0.4f),
		unit * HeaderHeight * 0.8f, TitleColor);
	UIRenderer::DrawFadeLine(glm::vec2(listTopLeft.x + listSize.x * 0.5f, listTopLeft.y + margin + unit * HeaderHeight), listSize.x * 0.8f, 1.0f, LineColor);

	const InventoryComponent* inventory = FindPlayerInventory(entityManager);
	const int count = inventory ? (int)inventory->entries.size() : 0;
	const float hintY = listTopLeft.y + listSize.y + unit * 0.035f;
	if (count == 0)
	{
		UIRenderer::DrawTextCentered("You carry nothing yet", pageTopLeft + pageSize * 0.5f, unit * BodyTextHeight, DimColor);
		UIRenderer::DrawTextCentered("[I] / [Esc] close", glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY), unit * HintHeight, DimColor);
		return;
	}

	// The list (as many rows as fit, scrolled to keep the chosen one in sight)
	const float rowsTop = listTopLeft.y + margin + unit * HeaderHeight * 1.5f;
	const int visibleRows = glm::max(1, (int)((listTopLeft.y + listSize.y - margin - rowsTop) / (unit * RowHeight)));
	const int firstRow = glm::clamp(selected - visibleRows + 1, 0, glm::max(0, count - visibleRows));
	for (int i = firstRow; i < glm::min(count, firstRow + visibleRows); ++i)
	{
		const InventoryEntry& entry = inventory->entries[i];
		const glm::vec2 rowCenter(listTopLeft.x + listSize.x * 0.5f, rowsTop + unit * RowHeight * ((float)(i - firstRow) + 0.5f));
		if (i == selected)
			UIRenderer::DrawFadeBand(rowCenter, glm::vec2(listSize.x * 0.95f, unit * RowHeight), SelectedBandColor);
		const std::string label = Narration::IsReading(entry.name) ? entry.name + "  (reading)" : entry.name;
		UIRenderer::DrawTextAt(label, glm::vec2(listTopLeft.x + margin, rowCenter.y - unit * RowTextHeight * 0.5f), unit * RowTextHeight,
			i == selected ? TitleColor : TextColor);
	}

	// The chosen thing: a book's words, wrapped to the page
	const InventoryEntry& chosen = inventory->entries[glm::clamp(selected, 0, count - 1)];
	UIRenderer::DrawTextCentered(chosen.name, glm::vec2(pageTopLeft.x + pageSize.x * 0.5f, pageTopLeft.y + margin + unit * HeaderHeight * 0.4f),
		unit * HeaderHeight * 0.8f, TitleColor);
	UIRenderer::DrawFadeLine(glm::vec2(pageTopLeft.x + pageSize.x * 0.5f, pageTopLeft.y + margin + unit * HeaderHeight), pageSize.x * 0.7f, 1.0f, LineColor);
	const float textWidth = pageSize.x - margin * 2.0f;
	float y = pageTopLeft.y + margin + unit * HeaderHeight * 1.6f;
	const std::string& words = chosen.text.empty() ? std::string("Nothing is written on it.") : chosen.text;
	for (const std::string& line : WrapWords(words, textWidth, unit * BodyTextHeight))
	{
		if (y > pageTopLeft.y + pageSize.y - margin - unit * BodyTextHeight)
			break;
		UIRenderer::DrawTextAt(line, glm::vec2(pageTopLeft.x + margin, y), unit * BodyTextHeight, chosen.text.empty() ? DimColor : TextColor);
		y += unit * BodyTextHeight * LineSpacing;
	}

	std::string hint = "[W/S] choose      [I] / [Esc] close";
	if (!chosen.text.empty())
		hint = Narration::IsReading(chosen.name) ? "[W/S] choose      [Enter] stop reading      [I] / [Esc] close"
		                                          : "[W/S] choose      [Enter] read aloud      [I] / [Esc] close";
	UIRenderer::DrawTextCentered(hint, glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY), unit * HintHeight, DimColor);
}

void InventoryScreen::Reset()
{
	isOpen   = false;
	selected = 0;
}

}
