#include "Core/SuntaPreCompiled.h"
#include "InventoryScreen.h"

#include "BonfireSystem.h"
#include "CharacterControllerSystem.h"
#include "CutsceneSystem.h"
#include "HUDSystem.h"
#include "Narration.h"
#include "PickupComponent.h"
#include "PreparationComponent.h"
#include "PreparationSystem.h"
#include "WeaponFormsComponent.h"
#include "WeaponFormsSystem.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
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
	// (only a game that has one: something carried, weapon forms or a boss to prepare for - in a game without any, I
	// opened an empty screen and stopped the game)
	const bool hasPages = entityManager.GetComponent<InventoryComponent>(playerID) || entityManager.GetComponent<WeaponFormsComponent>(playerID)
	                   || !entityManager.GetAllComponents<PreparationComponent>().empty();
	return hasPages && !(health && health->isDead) && !CutsceneSystem::IsPlaying(entityManager) && !BonfireSystem::IsPlayerResting(entityManager);
}

// A row of the weapon page: a form, or a skill (under its form)
struct WeaponRow
{
	bool isSkill = false;
	int  index   = 0;
};

WeaponFormsComponent* FindPlayerWeapon(EntityManager& entityManager, unsigned int& playerID)
{
	if (!CharacterControllerSystem::TryFindPlayer(entityManager, playerID))
		return nullptr;
	WeaponFormsComponent* weapon = entityManager.GetComponent<WeaponFormsComponent>(playerID);
	return weapon && !weapon->pageTitle.empty() && !weapon->forms.empty() ? weapon : nullptr;
}

std::vector<WeaponRow> WeaponRows(const WeaponFormsComponent& weapon)
{
	std::vector<WeaponRow> rows;
	for (int form = 0; form < (int)weapon.forms.size(); ++form)
	{
		rows.push_back({ false, form });
		for (int skill = 0; skill < (int)weapon.skills.size(); ++skill)
			if (weapon.skills[skill].form == form)
				rows.push_back({ true, skill });
	}
	return rows;
}

// The bosses on the readiness page, in the scene's order
std::vector<PreparationComponent*> Preparations(EntityManager& entityManager)
{
	std::vector<PreparationComponent*> found;
	for (PreparationComponent& preparation : entityManager.GetAllComponents<PreparationComponent>())
		found.push_back(&preparation);
	return found;
}

// The pages there are: the things carried always, the weapon and the readiness when the game has them
std::vector<int> Pages(EntityManager& entityManager, bool hasWeapon)
{
	std::vector<int> pages = { 0 };
	if (hasWeapon)
		pages.push_back(1);
	if (!Preparations(entityManager).empty())
		pages.push_back(2);
	return pages;
}

std::string PageTitle(EntityManager& entityManager, int page, const WeaponFormsComponent* weapon)
{
	if (page == 1 && weapon)
		return weapon->pageTitle;
	if (page == 2)
	{
		const std::vector<PreparationComponent*> preparations = Preparations(entityManager);
		if (!preparations.empty())
			return preparations.front()->pageTitle;
	}
	return "INVENTORY";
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
	const bool wantsToggle = InputBindings::IsKeyDown(OpenKey) || (isOpen && InputBindings::IsKeyDown(SUNTA_KEY_ESCAPE));
	if (wantsToggle && (isOpen || CanOpen(entityManager)))
	{
		isOpen = !isOpen;
		return;
	}
	if (!isOpen)
		return;

	unsigned int playerID = 0;
	const WeaponFormsComponent* weapon = FindPlayerWeapon(entityManager, playerID);
	const std::vector<int> pages = Pages(entityManager, weapon != nullptr);
	int at = (int)(std::find(pages.begin(), pages.end(), page) - pages.begin());
	if (at >= (int)pages.size())
		at = 0;
	if (InputBindings::IsKeyDown(SUNTA_KEY_D) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_RIGHT))
		at = (at + 1) % (int)pages.size();
	if (InputBindings::IsKeyDown(SUNTA_KEY_A) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_LEFT))
		at = (at + (int)pages.size() - 1) % (int)pages.size();
	page = pages[at];

	if (page == 2)
	{
		const int bosses = (int)Preparations(entityManager).size();
		if (InputBindings::IsKeyDown(SUNTA_KEY_W) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_UP))
			selectedBoss = (selectedBoss + bosses - 1) % bosses;
		if (InputBindings::IsKeyDown(SUNTA_KEY_S) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_DOWN))
			selectedBoss = (selectedBoss + 1) % bosses;
		selectedBoss = glm::clamp(selectedBoss, 0, bosses - 1);
		return;
	}

	if (page == 1 && weapon)
	{
		const int rows = (int)WeaponRows(*weapon).size();
		if (InputBindings::IsKeyDown(SUNTA_KEY_W) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_UP))
			selectedWeapon = (selectedWeapon + rows - 1) % rows;
		if (InputBindings::IsKeyDown(SUNTA_KEY_S) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_DOWN))
			selectedWeapon = (selectedWeapon + 1) % rows;
		selectedWeapon = glm::clamp(selectedWeapon, 0, rows - 1);
		const WeaponRow row = WeaponRows(*weapon)[selectedWeapon];
		if (row.isSkill && (InputBindings::IsKeyDown(SUNTA_KEY_ENTER) || InputBindings::IsKeyDown(SUNTA_KEY_SPACE)))
			WeaponFormsSystem::ChooseSkill(entityManager, playerID, row.index);
		return;
	}

	InventoryComponent* inventory = FindPlayerInventory(entityManager);
	const int count = inventory ? (int)inventory->entries.size() : 0;
	if (count == 0)
		return;

	if (InputBindings::IsKeyDown(SUNTA_KEY_W) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_UP))
		selected = (selected + count - 1) % count;
	if (InputBindings::IsKeyDown(SUNTA_KEY_S) || InputBindings::IsUnassignedKeyDown(SUNTA_KEY_DOWN))
		selected = (selected + 1) % count;
	selected = glm::clamp(selected, 0, count - 1);

	const InventoryEntry& entry = inventory->entries[selected];
	const bool hasWords = !entry.text.empty();
	if (hasWords && (InputBindings::IsKeyDown(SUNTA_KEY_ENTER) || InputBindings::IsKeyDown(SUNTA_KEY_SPACE)))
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

	unsigned int playerID = 0;
	const WeaponFormsComponent* weapon = FindPlayerWeapon(entityManager, playerID);
	const bool weaponPage = weapon && page == 1;
	const std::vector<int> pages = Pages(entityManager, weapon != nullptr);
	UIRenderer::DrawTextCentered(PageTitle(entityManager, page, weapon),
		glm::vec2(listTopLeft.x + listSize.x * 0.5f, listTopLeft.y + margin + unit * HeaderHeight * 0.4f), unit * HeaderHeight * 0.8f, TitleColor);
	UIRenderer::DrawFadeLine(glm::vec2(listTopLeft.x + listSize.x * 0.5f, listTopLeft.y + margin + unit * HeaderHeight), listSize.x * 0.8f, 1.0f, LineColor);
	const float hintY = listTopLeft.y + listSize.y + unit * 0.035f;
	// [A/D] and the next page's name
	std::string pageHint;
	if (pages.size() > 1)
	{
		const int at = (int)(std::find(pages.begin(), pages.end(), page) - pages.begin());
		pageHint = "[A/D] " + PageTitle(entityManager, pages[(at + 1) % (int)pages.size()], weapon) + "      ";
	}
	if (page == 2)
	{
		DrawPreparationPage(entityManager, listTopLeft, listSize, pageTopLeft, pageSize, unit);
		UIRenderer::DrawTextCentered(InputBindings::Describe("[W/S] choose      " + pageHint + "[I] / [Esc] close"), glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY),
			unit * HintHeight, DimColor);
		return;
	}
	if (weaponPage)
	{
		DrawWeaponPage(entityManager, playerID, *weapon, listTopLeft, listSize, pageTopLeft, pageSize, unit);
		UIRenderer::DrawTextCentered(InputBindings::Describe("[W/S] choose      " + pageHint + "[I] / [Esc] close"), glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY),
			unit * HintHeight, DimColor);
		return;
	}

	const InventoryComponent* inventory = FindPlayerInventory(entityManager);
	const int count = inventory ? (int)inventory->entries.size() : 0;
	if (count == 0)
	{
		UIRenderer::DrawTextCentered("You carry nothing yet", pageTopLeft + pageSize * 0.5f, unit * BodyTextHeight, DimColor);
		UIRenderer::DrawTextCentered(InputBindings::Describe(pageHint + "[I] / [Esc] close"), glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY), unit * HintHeight, DimColor);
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

	std::string hint = "[W/S] choose      " + pageHint + "[I] / [Esc] close";
	if (!chosen.text.empty())
		hint = Narration::IsReading(chosen.name) ? "[W/S] choose      [Enter] stop reading      " + pageHint + "[I] / [Esc] close"
		                                          : "[W/S] choose      [Enter] read aloud      " + pageHint + "[I] / [Esc] close";
	UIRenderer::DrawTextCentered(InputBindings::Describe(hint), glm::vec2(areaTopLeft.x + areaSize.x * 0.5f, hintY), unit * HintHeight, DimColor);
}

void InventoryScreen::DrawWeaponPage(EntityManager& entityManager, unsigned int playerID, const WeaponFormsComponent& weapon,
	const glm::vec2& listTopLeft, const glm::vec2& listSize, const glm::vec2& pageTopLeft, const glm::vec2& pageSize, float unit)
{
	const float margin = unit * Margin;
	const std::vector<WeaponRow> rows = WeaponRows(weapon);
	const int count = (int)rows.size();
	const int chosenRow = glm::clamp(selectedWeapon, 0, count - 1);
	auto isUnlocked = [&](const WeaponRow& row)
	{
		return row.isSkill ? WeaponFormsSystem::IsSkillUnlocked(entityManager, playerID, row.index)
		                   : WeaponFormsSystem::IsFormUnlocked(entityManager, playerID, row.index);
	};
	auto nameOf = [&](const WeaponRow& row)
	{
		return row.isSkill ? weapon.skills[row.index].displayName : weapon.forms[row.index].displayName;
	};

	// The list: forms, each with its skills under it (indented); the form held now marked
	const float rowsTop = listTopLeft.y + margin + unit * HeaderHeight * 1.5f;
	const int visibleRows = glm::max(1, (int)((listTopLeft.y + listSize.y - margin - rowsTop) / (unit * RowHeight)));
	const int firstRow = glm::clamp(chosenRow - visibleRows + 1, 0, glm::max(0, count - visibleRows));
	for (int i = firstRow; i < glm::min(count, firstRow + visibleRows); ++i)
	{
		const WeaponRow& row = rows[i];
		const bool unlocked = isUnlocked(row);
		const glm::vec2 rowCenter(listTopLeft.x + listSize.x * 0.5f, rowsTop + unit * RowHeight * ((float)(i - firstRow) + 0.5f));
		if (i == chosenRow)
			UIRenderer::DrawFadeBand(rowCenter, glm::vec2(listSize.x * 0.95f, unit * RowHeight), SelectedBandColor);
		const float indent = row.isSkill ? margin * 1.4f : 0.0f;
		const float textLeft = listTopLeft.x + margin + indent;
		if (!row.isSkill && row.index == weapon.currentForm)
		{
			const float mark = unit * RowTextHeight * 0.3f;
			UIRenderer::DrawRectangle(glm::vec2(textLeft - mark * 2.2f, rowCenter.y - mark * 0.5f), glm::vec2(mark), TitleColor);
		}
		const glm::vec4 color = !unlocked ? DimColor : (i == chosenRow ? TitleColor : TextColor);
		UIRenderer::DrawTextAt(unlocked ? nameOf(row) : weapon.lockedName, glm::vec2(textLeft, rowCenter.y - unit * RowTextHeight * 0.5f),
			unit * RowTextHeight, color);
		// The skill its form uses under Z
		if (row.isSkill && unlocked && WeaponFormsSystem::ChosenSkill(entityManager, playerID, weapon.skills[row.index].form) == row.index)
			UIRenderer::DrawTextAt("[Z]", glm::vec2(listTopLeft.x + listSize.x - margin - UIRenderer::MeasureText("[Z]", unit * RowTextHeight),
				rowCenter.y - unit * RowTextHeight * 0.5f), unit * RowTextHeight, DimColor);
	}

	// The chosen one: its name, what it is, its words (or the locked words), and its key
	const WeaponRow& chosen = rows[chosenRow];
	const bool unlocked = isUnlocked(chosen);
	const float pageCenterX = pageTopLeft.x + pageSize.x * 0.5f;
	UIRenderer::DrawTextCentered(unlocked ? nameOf(chosen) : weapon.lockedName,
		glm::vec2(pageCenterX, pageTopLeft.y + margin + unit * HeaderHeight * 0.4f), unit * HeaderHeight * 0.8f, TitleColor);
	UIRenderer::DrawFadeLine(glm::vec2(pageCenterX, pageTopLeft.y + margin + unit * HeaderHeight), pageSize.x * 0.7f, 1.0f, LineColor);
	float y = pageTopLeft.y + margin + unit * HeaderHeight * 1.6f;
	std::string kind = weapon.formLabel;
	if (chosen.isSkill)
	{
		const int form = weapon.skills[chosen.index].form;
		const bool formKnown = WeaponFormsSystem::IsFormUnlocked(entityManager, playerID, form);
		kind = weapon.skillLabel + " - " + (form >= 0 && form < (int)weapon.forms.size() && formKnown ? weapon.forms[form].displayName : weapon.lockedName);
	}
	else if (chosen.index == weapon.currentForm)
		kind += " - held";
	UIRenderer::DrawTextAt(kind, glm::vec2(pageTopLeft.x + margin, y), unit * BodyTextHeight, DimColor);
	y += unit * BodyTextHeight * LineSpacing * 1.4f;

	const float textWidth = pageSize.x - margin * 2.0f;
	const std::string& description = chosen.isSkill ? weapon.skills[chosen.index].description : weapon.forms[chosen.index].description;
	const std::string words = unlocked ? description : weapon.lockedText;
	for (const std::string& line : WrapWords(words, textWidth, unit * BodyTextHeight))
	{
		if (y > pageTopLeft.y + pageSize.y - margin - unit * BodyTextHeight * 3.0f)
			break;
		UIRenderer::DrawTextAt(line, glm::vec2(pageTopLeft.x + margin, y), unit * BodyTextHeight, unlocked ? TextColor : DimColor);
		y += unit * BodyTextHeight * LineSpacing;
	}

	if (!unlocked)
		return;
	std::string use;
	if (chosen.isSkill)
	{
		const WeaponSkill& skill = weapon.skills[chosen.index];
		const bool isChosen = WeaponFormsSystem::ChosenSkill(entityManager, playerID, skill.form) == chosen.index;
		use = isChosen ? "[Z] use" : "[Enter] use under [Z]";
		if (skill.wrathCost > 0.0f)
			use += "      cost " + std::to_string((int)std::round(skill.wrathCost)) + " wrath";
		if (skill.staminaCost > 0.0f)
			use += "      " + std::to_string((int)std::round(skill.staminaCost)) + " stamina";
	}
	else if (chosen.index != weapon.currentForm)
		use = "[T] change to this form";
	if (!use.empty())
		UIRenderer::DrawTextAt(use, glm::vec2(pageTopLeft.x + margin, pageTopLeft.y + pageSize.y - margin - unit * BodyTextHeight * 1.2f),
			unit * BodyTextHeight, DimColor);
}

void InventoryScreen::DrawPreparationPage(EntityManager& entityManager, const glm::vec2& listTopLeft, const glm::vec2& listSize,
	const glm::vec2& pageTopLeft, const glm::vec2& pageSize, float unit)
{
	const float margin = unit * Margin;
	const std::vector<PreparationComponent*> preparations = Preparations(entityManager);
	const int count = (int)preparations.size();
	const int chosenRow = glm::clamp(selectedBoss, 0, count - 1);
	auto percentOf = [](float fraction) { return std::to_string((int)std::round(fraction * 100.0f)) + "%"; };

	// The list: each boss and its readiness at the right (a fallen one: its 'doneText')
	const float rowsTop = listTopLeft.y + margin + unit * HeaderHeight * 1.5f;
	const int visibleRows = glm::max(1, (int)((listTopLeft.y + listSize.y - margin - rowsTop) / (unit * RowHeight)));
	const int firstRow = glm::clamp(chosenRow - visibleRows + 1, 0, glm::max(0, count - visibleRows));
	for (int i = firstRow; i < glm::min(count, firstRow + visibleRows); ++i)
	{
		const PreparationComponent& preparation = *preparations[i];
		const bool isFallen = PreparationSystem::IsBossDefeated(entityManager, preparation);
		const glm::vec2 rowCenter(listTopLeft.x + listSize.x * 0.5f, rowsTop + unit * RowHeight * ((float)(i - firstRow) + 0.5f));
		if (i == chosenRow)
			UIRenderer::DrawFadeBand(rowCenter, glm::vec2(listSize.x * 0.95f, unit * RowHeight), SelectedBandColor);
		const glm::vec4 color = isFallen ? DimColor : (i == chosenRow ? TitleColor : TextColor);
		const std::string value = isFallen ? preparation.doneText : percentOf(preparation.readiness);
		const float valueWidth = UIRenderer::MeasureText(value, unit * RowTextHeight);
		// (a long name is cut short of the value)
		std::string name = PreparationSystem::NameOf(entityManager, preparation);
		const float nameRoom = listSize.x - margin * 3.0f - valueWidth;
		while (name.size() > 4 && UIRenderer::MeasureText(name, unit * RowTextHeight) > nameRoom)
			name = name.substr(0, name.size() - 4) + "..";
		UIRenderer::DrawTextAt(name, glm::vec2(listTopLeft.x + margin, rowCenter.y - unit * RowTextHeight * 0.5f), unit * RowTextHeight, color);
		UIRenderer::DrawTextAt(value, glm::vec2(listTopLeft.x + listSize.x - margin - valueWidth, rowCenter.y - unit * RowTextHeight * 0.5f),
			unit * RowTextHeight, isFallen ? DimColor : TitleColor);
	}

	// The chosen boss: its name, a line about it, the readiness bar, the steps, and what the readiness gives
	const PreparationComponent& chosen = *preparations[chosenRow];
	const bool isFallen = PreparationSystem::IsBossDefeated(entityManager, chosen);
	const float pageCenterX = pageTopLeft.x + pageSize.x * 0.5f;
	UIRenderer::DrawTextCentered(PreparationSystem::NameOf(entityManager, chosen),
		glm::vec2(pageCenterX, pageTopLeft.y + margin + unit * HeaderHeight * 0.4f), unit * HeaderHeight * 0.8f, TitleColor);
	UIRenderer::DrawFadeLine(glm::vec2(pageCenterX, pageTopLeft.y + margin + unit * HeaderHeight), pageSize.x * 0.7f, 1.0f, LineColor);
	float y = pageTopLeft.y + margin + unit * HeaderHeight * 1.6f;
	const float textWidth = pageSize.x - margin * 2.0f;
	for (const std::string& line : WrapWords(chosen.description, textWidth, unit * BodyTextHeight))
	{
		UIRenderer::DrawTextAt(line, glm::vec2(pageTopLeft.x + margin, y), unit * BodyTextHeight, DimColor);
		y += unit * BodyTextHeight * LineSpacing;
	}
	y += unit * BodyTextHeight * 0.5f;

	// The bar: how ready, out of all there is to do
	const std::string readiness = isFallen ? chosen.doneText : percentOf(chosen.readiness);
	const float barHeight = unit * 0.014f;
	const float barWidth  = textWidth - UIRenderer::MeasureText("100%", unit * BodyTextHeight) - margin;
	const glm::vec2 barTopLeft(pageTopLeft.x + margin, y + unit * BodyTextHeight * 0.5f - barHeight * 0.5f);
	UIRenderer::DrawRectangle(barTopLeft, glm::vec2(barWidth, barHeight), glm::vec4(0.0f, 0.0f, 0.0f, 0.6f));
	UIRenderer::DrawRectangle(barTopLeft, glm::vec2(barWidth * (isFallen ? 1.0f : chosen.readiness), barHeight),
		isFallen ? DimColor : glm::vec4(0.62f, 0.38f, 0.95f, 1.0f));
	UIRenderer::DrawRectangleOutline(barTopLeft, glm::vec2(barWidth, barHeight), 1.0f, LineColor);
	UIRenderer::DrawTextAt(readiness, glm::vec2(barTopLeft.x + barWidth + margin, y), unit * BodyTextHeight, isFallen ? DimColor : TitleColor);
	y += unit * BodyTextHeight * LineSpacing * 1.5f;

	// The steps: a box ticked when done (half full while partly done), the label, and where to do the rest
	const float box = unit * BodyTextHeight * 0.6f;
	const float bottom = pageTopLeft.y + pageSize.y - margin - unit * BodyTextHeight * 2.6f;
	for (const PreparationStep& step : chosen.steps)
	{
		if (y > bottom)
			break;
		const bool isDone = step.progress >= 0.999f;
		const glm::vec2 boxTopLeft(pageTopLeft.x + margin, y + (unit * BodyTextHeight - box) * 0.5f);
		UIRenderer::DrawRectangleOutline(boxTopLeft, glm::vec2(box), 1.0f, LineColor);
		if (step.progress > 0.0f)
		{
			const float inset = box * 0.22f;
			const float fill = box - inset * 2.0f;
			UIRenderer::DrawRectangle(boxTopLeft + glm::vec2(inset, inset + fill * (1.0f - step.progress)), glm::vec2(fill, fill * step.progress), TitleColor);
		}
		std::string label = step.label;
		if (!isDone && step.progress > 0.0f)
			label += "  (" + percentOf(step.progress) + ")";
		const float textLeft = boxTopLeft.x + box + margin * 0.6f;
		UIRenderer::DrawTextAt(label, glm::vec2(textLeft, y), unit * BodyTextHeight, isDone ? TitleColor : TextColor);
		y += unit * BodyTextHeight * LineSpacing;
		if (!isDone && !step.hint.empty() && !isFallen)
			for (const std::string& line : WrapWords(step.hint, pageTopLeft.x + pageSize.x - margin - textLeft, unit * HintHeight * 1.15f))
			{
				if (y > bottom)
					break;
				UIRenderer::DrawTextAt(line, glm::vec2(textLeft, y), unit * HintHeight * 1.15f, DimColor);
				y += unit * HintHeight * 1.15f * LineSpacing;
			}
		y += unit * BodyTextHeight * 0.3f;
	}

	if (isFallen)
		return;
	std::string bonus = PreparationSystem::Fill(chosen.bonusText, "health", (int)std::round(chosen.healthCutAtFull * chosen.readiness * 100.0f));
	bonus = PreparationSystem::Fill(bonus, "wrath", (int)std::round(chosen.wrathAtFull * chosen.readiness * 100.0f));
	float bonusY = pageTopLeft.y + pageSize.y - margin - unit * BodyTextHeight * 1.2f;
	const std::vector<std::string> lines = WrapWords(bonus, textWidth, unit * BodyTextHeight);
	bonusY -= unit * BodyTextHeight * LineSpacing * (float)glm::max(0, (int)lines.size() - 1);
	for (const std::string& line : lines)
	{
		UIRenderer::DrawTextAt(line, glm::vec2(pageTopLeft.x + margin, bonusY), unit * BodyTextHeight, chosen.readiness > 0.0f ? TextColor : DimColor);
		bonusY += unit * BodyTextHeight * LineSpacing;
	}
}

void InventoryScreen::Reset()
{
	isOpen         = false;
	selected       = 0;
	page           = 0;
	selectedWeapon = 0;
	selectedBoss   = 0;
}

}
