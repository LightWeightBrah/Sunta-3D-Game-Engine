#include "Core/SuntaPreCompiled.h"
#include "ProjectSetupDialog.h"

#include <fstream>

#include <imgui/imgui.h>
#include <nlohmann/json.hpp>

#include "Core/Log.h"
#include "Core/Platform.h"

namespace Sunta
{

namespace
{

namespace fs = std::filesystem;

constexpr const char* SetupFile   = "Tools/project_setup.json";
constexpr const char* PopupTitle  = "Project setup";
constexpr float       ButtonWidth = 140.0f;

bool        shouldOpenPopup = false;
std::string title;
std::string message;
fs::path    commandPath;
std::string missingFile;

}

void ProjectSetupDialog::CheckProject(const fs::path& projectDirectory)
{
	const fs::path setupPath = projectDirectory / SetupFile;

	std::error_code error;
	if (!fs::exists(setupPath, error))
		return;

	nlohmann::json setup;
	try
	{
		std::ifstream file(setupPath);
		file >> setup;
	}
	catch (const std::exception& exception)
	{
		SUNTA_ENGINE_LOG_WARNING("ProjectSetupDialog: Couldn't read '{0}': {1}", setupPath.string(), exception.what());
		return;
	}

	missingFile.clear();
	for (const auto& checkFile : setup.value("check_files", nlohmann::json::array()))
	{
		if (checkFile.is_string() && !fs::exists(projectDirectory / fs::u8path(checkFile.get<std::string>()), error))
		{
			missingFile = checkFile.get<std::string>();
			break;
		}
	}

	if (missingFile.empty())
		return;

#if defined(SUNTA_PLATFORM_WINDOWS)
	const std::string command = setup.value("command_windows", "");
#else
	const std::string command = setup.value("command_unix", "");
#endif

	if (command.empty())
		return;

	title           = setup.value("title", "Missing files");
	message         = setup.value("message", "This project needs files that are not in its folder yet.");
	commandPath     = projectDirectory / fs::u8path(command);
	shouldOpenPopup = true;

	SUNTA_ENGINE_LOG_INFO("ProjectSetupDialog: '{0}' is missing, offering '{1}'", missingFile, commandPath.string());
}

void ProjectSetupDialog::Draw()
{
	if (shouldOpenPopup)
	{
		ImGui::OpenPopup(PopupTitle);
		shouldOpenPopup = false;
	}

	ImGui::SetNextWindowPos(ImGui::GetMainViewport()->GetCenter(), ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));

	if (!ImGui::BeginPopupModal(PopupTitle, nullptr, ImGuiWindowFlags_AlwaysAutoResize))
		return;

	ImGui::TextUnformatted(title.c_str());
	ImGui::Spacing();
	ImGui::PushTextWrapPos(ImGui::GetFontSize() * 32.0f);
	ImGui::TextUnformatted(message.c_str());
	ImGui::Spacing();
	ImGui::TextDisabled("Missing: %s", missingFile.c_str());
	ImGui::TextDisabled("Runs: %s", commandPath.filename().string().c_str());
	ImGui::PopTextWrapPos();
	ImGui::Spacing();
	ImGui::Separator();
	ImGui::Spacing();

	const ImVec2 buttonSize(ButtonWidth, 0.0f);

	if (ImGui::Button("Download now", buttonSize))
	{
		if (!Platform::Get().OpenFileExternally(commandPath.string()))
			SUNTA_ENGINE_LOG_ERROR("ProjectSetupDialog: Couldn't run '{0}'", commandPath.string());

		ImGui::CloseCurrentPopup();
	}

	ImGui::SameLine();

	if (ImGui::Button("Later", buttonSize))
		ImGui::CloseCurrentPopup();

	ImGui::EndPopup();
}

}
