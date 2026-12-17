#include <cstdlib>
#include <filesystem>
#include <string>
#include <vector>

#include <Sunta/Core/Application.h>
#include <Sunta/Core/VirtualFileSystem.h>
#include <Sunta/Editor/EditorLayer.h>
#include <Sunta/Editor/EditorSettings.h>
#include <Sunta/Editor/HeadlessGameBuild.h>
#include <Sunta/Editor/ProcessLauncher.h>
#include <Sunta/Editor/ProjectLauncherLayer.h>
#include <Sunta/Editor/ProjectManager.h>

// Usage:
//   SuntaEditor                  shows the project launcher (or opens the last project, when the launcher is set to do so)
//   SuntaEditor <project folder> opens the project at once
//   SuntaEditor --launcher       always shows the project launcher
//   SuntaEditor --build-game <project folder> [--development]
//                                builds the game of the project without any window, exit code 0 = built
namespace
{

constexpr const char* BuildGameArgument   = "--build-game";
constexpr const char* DevelopmentArgument = "--development";

constexpr const char* PackagedSampleProjectFolder = "Projects/ScrapSouls";

constexpr unsigned int LauncherWindowWidth  = 1100;
constexpr unsigned int LauncherWindowHeight = 680;

struct LaunchOptions
{
	std::filesystem::path projectDirectory;
	bool                  forceLauncher    = false;
	bool                  buildGame        = false;
	bool                  developmentBuild = false;
};

LaunchOptions ParseLaunchOptions(const std::vector<std::string>& arguments)
{
	LaunchOptions options;

	// arguments[0] is the program itself
	for (size_t index = 1; index < arguments.size(); ++index)
	{
		if (arguments[index] == Sunta::ProcessLauncher::LauncherArgument)
			options.forceLauncher = true;
		else if (arguments[index] == BuildGameArgument)
			options.buildGame = true;
		else if (arguments[index] == DevelopmentArgument)
			options.developmentBuild = true;
		else
			options.projectDirectory = std::filesystem::u8path(arguments[index]);
	}

	return options;
}

// Project to open without asking, empty when the user has to choose
std::filesystem::path FindProjectToOpen(const LaunchOptions& options)
{
	using Sunta::ProjectManager;

	if (!options.projectDirectory.empty() && ProjectManager::IsProjectDirectory(options.projectDirectory))
		return options.projectDirectory;

	if (options.forceLauncher || !Sunta::EditorSettings::ShouldOpenLastProjectOnStartup())
		return std::filesystem::path();

	for (const std::filesystem::path& recentProject : Sunta::EditorSettings::GetRecentProjects())
	{
		if (ProjectManager::IsProjectDirectory(recentProject))
			return recentProject;
	}

	return std::filesystem::path();
}

void RunEditor(const std::filesystem::path& projectDirectory)
{
	Sunta::ApplicationSpecification specification;
	specification.windowTitle      = "Sunta Editor";
	// (the editor has no console window: its log is in this file and in its Console panel)
	specification.logFilePath      = Sunta::VirtualFileSystem::GetExecutablePath().replace_extension(".log");
	specification.maximized        = true;
	specification.assetSource      = Sunta::AssetSource::SourceTree;
	specification.projectDirectory = projectDirectory;
	// A scripted run (SUNTA_INPUT_SCRIPT, e.g. a recording for the documentation, Tools/Docs/record_editor.py) has a
	// hidden window of a fixed size, so the script's pointer positions always land on the same buttons
	if (const char* script = std::getenv("SUNTA_INPUT_SCRIPT"); script && *script)
	{
		specification.windowWidth  = 1600;
		specification.windowHeight = 900;
	}

	Sunta::Application application(specification);
	application.PushLayer<Sunta::EditorLayer>();
	application.Run();
}

// An engine package has the sample project next to the editor, an editor compiled from the repository uses the one in the repository
std::filesystem::path FindSampleProject()
{
	const std::filesystem::path packagedSampleProject = Sunta::VirtualFileSystem::GetExecutableDirectory() / PackagedSampleProjectFolder;

	if (Sunta::ProjectManager::IsProjectDirectory(packagedSampleProject))
		return packagedSampleProject;

	return SUNTA_DEFAULT_PROJECT_DIR;
}

void RunProjectLauncher()
{
	const std::filesystem::path sampleProject = FindSampleProject();
	Sunta::ProjectLauncherLayer::SetSampleProjectDirectory(sampleProject);

	Sunta::ApplicationSpecification specification;
	specification.windowTitle      = "Sunta Engine";
	specification.windowWidth      = LauncherWindowWidth;
	specification.windowHeight     = LauncherWindowHeight;
	specification.assetSource      = Sunta::AssetSource::SourceTree;
	specification.projectDirectory = sampleProject;   // the engine needs some project folder to start, nothing of it is used
	specification.loadEngineResources = false;        // the launcher draws only ImGui, the editor loads the resources when a project opens

	Sunta::Application application(specification);
	application.PushLayer<Sunta::ProjectLauncherLayer>();
	application.Run();
}

}

int main(int argc, char** argv)
{
	const LaunchOptions options = ParseLaunchOptions(Sunta::ProcessLauncher::GetCommandLineArguments(argc, argv));

	if (options.buildGame)
		return Sunta::HeadlessGameBuild::Run(options.projectDirectory, options.developmentBuild);

	const std::filesystem::path projectToOpen = FindProjectToOpen(options);

	if (projectToOpen.empty())
		RunProjectLauncher();
	else
		RunEditor(projectToOpen);

	return 0;
}
