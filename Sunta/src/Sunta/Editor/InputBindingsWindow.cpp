#include "Core/SuntaPreCompiled.h"
#include "InputBindingsWindow.h"

#include <algorithm>
#include <cfloat>
#include <imgui/imgui.h>

#include "Gameplay/InputBindings.h"

namespace Sunta::InputBindingsWindow
{
namespace
{

using InputBindings::Binding;
using InputBindings::Bindings;

struct WindowState
{
	bool open = false;
	bool dirty = false;
	bool focus = false;
	bool saveFailed = false;
	Bindings bindings;
};

WindowState state;

void MarkEdited()
{
	state.dirty = true;
	state.saveFailed = false;
}

void Reload()
{
	state.bindings = InputBindings::ProjectDefaults();
	state.dirty = false;
	state.saveFailed = false;
}

const Binding* FindPhysical(int code)
{
	for (const auto& binding : state.bindings)
		if (binding.physical == code)
			return &binding;
	return nullptr;
}

void DrawPicker(const Binding& binding)
{
	ImGui::SetNextItemWidth(-1.0f);
	if (!ImGui::BeginCombo("##Default", InputBindings::Name(binding.physical).c_str(), ImGuiComboFlags_HeightLarge))
		return;

	for (int code : InputBindings::Codes())
	{
		const bool selected = binding.physical == code;
		const auto* other = FindPhysical(code);
		ImGui::PushID(code);
		if (ImGui::Selectable(InputBindings::Name(code).c_str(), selected) && !selected)
		{
			if (InputBindings::Assign(state.bindings, binding.logical, code))
				MarkEdited();
		}
		if (selected)
			ImGui::SetItemDefaultFocus();
		else if (other && ImGui::IsItemHovered())
			ImGui::SetTooltip("Swap with %s", other->label.c_str());
		ImGui::PopID();
	}
	ImGui::EndCombo();
}

// Offer only logical inputs that are missing. A remap may already occupy their original key.
bool DrawAddInput()
{
	const auto& codes = InputBindings::Codes();
	bool added = false;
	ImGui::BeginDisabled(state.bindings.size() >= codes.size());
	if (ImGui::Button("Add Input..."))
		ImGui::OpenPopup("AvailableInputs");
	ImGui::EndDisabled();

	if (ImGui::BeginPopup("AvailableInputs"))
	{
		ImGui::TextDisabled("Logical input for gameplay or Lua");
		ImGui::Separator();
		ImGui::BeginChild("##Available", ImVec2(ImGui::GetFontSize() * 15, ImGui::GetTextLineHeightWithSpacing() * 10));
		for (int code : codes)
		{
			if (std::any_of(state.bindings.begin(), state.bindings.end(), [code](const Binding& b) { return b.logical == code; }))
				continue;

			const std::string name = InputBindings::Name(code);
			if (!ImGui::Selectable(name.c_str()))
				continue;

			const auto available = std::find_if(codes.begin(), codes.end(), [](int key) { return !FindPhysical(key); });
			if (available != codes.end())
			{
				state.bindings.push_back({ code, FindPhysical(code) ? *available : code, name });
				MarkEdited();
				added = true;
			}
			break;
		}
		ImGui::EndChild();
		if (added)
			ImGui::CloseCurrentPopup();
		ImGui::EndPopup();
	}
	return added;
}

void DrawBindings(bool added)
{
	const float height = ImGui::GetContentRegionAvail().y - ImGui::GetFrameHeightWithSpacing() * 2;
	const auto flags = ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersInnerV | ImGuiTableFlags_ScrollY;
	if (!ImGui::BeginTable("##Bindings", 4, flags, ImVec2(0, std::max(height, 100.0f))))
		return;

	ImGui::TableSetupScrollFreeze(0, 1);
	ImGui::TableSetupColumn("Logical input", ImGuiTableColumnFlags_WidthFixed, ImGui::GetFontSize() * 8);
	ImGui::TableSetupColumn("Action label", ImGuiTableColumnFlags_WidthStretch, 1.5f);
	ImGui::TableSetupColumn("Default button", ImGuiTableColumnFlags_WidthStretch);
	ImGui::TableSetupColumn("##Remove", ImGuiTableColumnFlags_WidthFixed, ImGui::CalcTextSize("Remove").x + 2 * ImGui::GetStyle().FramePadding.x);
	ImGui::TableHeadersRow();

	auto removed = state.bindings.end();
	for (auto it = state.bindings.begin(); it != state.bindings.end(); ++it)
	{
		ImGui::PushID(it->logical);
		ImGui::TableNextRow();
		ImGui::TableNextColumn();
		ImGui::AlignTextToFramePadding();
		ImGui::TextUnformatted(InputBindings::Name(it->logical).c_str());
		if (added && it->logical == state.bindings.back().logical)
			ImGui::SetScrollHereY(1.0f);

		ImGui::TableNextColumn();
		char label[49] = {};
		std::copy_n(it->label.data(), std::min(it->label.size(), sizeof(label) - 1), label);
		ImGui::SetNextItemWidth(-1.0f);
		if (ImGui::InputTextWithHint("##Label", "Action name", label, sizeof(label)))
		{
			it->label = label;
			MarkEdited();
		}

		ImGui::TableNextColumn();
		DrawPicker(*it);

		ImGui::TableNextColumn();
		ImGui::BeginDisabled(state.bindings.size() == 1);
		if (ImGui::Button("Remove"))
			removed = it;
		ImGui::EndDisabled();
		ImGui::PopID();
	}
	ImGui::EndTable();

	if (removed != state.bindings.end())
	{
		state.bindings.erase(removed);
		MarkEdited();
	}
}

void DrawActions()
{
	const bool missingLabel = std::any_of(state.bindings.begin(), state.bindings.end(), [](const Binding& b)
	{
		return b.label.find_first_not_of(" \t") == std::string::npos;
	});
	ImGui::BeginDisabled(!state.dirty || missingLabel);
	if (ImGui::Button("Save Project Bindings"))
	{
		state.saveFailed = !InputBindings::SaveProject(state.bindings);
		state.dirty = state.saveFailed;
	}
	ImGui::EndDisabled();
	ImGui::SameLine();
	if (ImGui::Button("Reload"))
		Reload();
	ImGui::SameLine();
	if (ImGui::Button("Engine Defaults"))
	{
		state.bindings = InputBindings::EngineDefaults();
		MarkEdited();
	}

	if (missingLabel)
		ImGui::TextColored(ImVec4(1, 0.75f, 0.38f, 1), "Enter an action label for every input.");
	else if (state.saveFailed)
		ImGui::TextColored(ImVec4(1, 0.45f, 0.4f, 1), "Could not save bindings. Check the project folder and log.");
	else if (state.dirty)
		ImGui::TextDisabled("Unsaved bindings. Save or reload before building, switching projects or closing.");
	else
		ImGui::TextDisabled("Players can customize these defaults in Controls.");
}

}

void DrawMenuItem()
{
	if (ImGui::MenuItem("Input Bindings..."))
	{
		if (!state.dirty)
			Reload();
		state.open = true;
	}
}

bool RequireSaved()
{
	if (!state.dirty) return true;
	state.open = state.focus = true;
	return false;
}

void Draw()
{
	if (!state.open)
		return;

	if (state.focus) ImGui::SetNextWindowFocus();
	state.focus = false;
	ImGui::SetNextWindowSize(ImVec2(760, 560), ImGuiCond_FirstUseEver);
	ImGui::SetNextWindowSizeConstraints(ImVec2(560, 340), ImVec2(FLT_MAX, FLT_MAX));
	if (ImGui::Begin("Input Bindings", &state.open, state.dirty ? ImGuiWindowFlags_UnsavedDocument : 0))
	{
		ImGui::TextWrapped("Engine systems and Lua read the logical input. Choose the key or mouse button players press. "
			"Choosing an assigned button swaps the two actions.");
		const bool added = DrawAddInput();
		ImGui::SameLine();
		ImGui::TextDisabled("Removing an input disables it for gameplay.");
		DrawBindings(added);
		DrawActions();
	}
	ImGui::End();
}

}
